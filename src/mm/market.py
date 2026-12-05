"""Market simulator.

A hidden "true value" moves as a random walk (with optional jumps and drift).
Other participants trade around it:

  bg        background liquidity: a ladder of quotes around a LAGGED value,
            so it is often stale after the value moves
  noise     uninformed traders: random side, will pay up to a random
            distance from the mid (closer quotes get filled more often)
  informed  toxic traders: see the value `informed_horizon` steps ahead and
            trade only when the book is mispriced against that future value
  spoofer   (one regime only) posts large fake orders to tilt the
            micro-price, then trades the other way and cancels

Agents act once per step, after the other participants, so any new quotes
are only live from the next step (a one-step delay). Agents only post
passive orders; every fill is recorded in a double-entry ledger.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

import numpy as np

from .orderbook import BUY, SELL, Fill, OrderBook
from .risk import RiskLimits, RiskManager
from .models import EMPTY_QUOTE, MarketView, OwnFill

START_PRICE = 10_000    # ticks (100.00 with a 0.01 tick)


@dataclass(frozen=True)
class Regime:
    name: str
    sigma: float = 0.6             # std of value change per step (ticks)
    drift: float = 0.0
    jump_prob: float = 0.0
    jump_size: float = 0.0
    noise_rate: float = 1.5        # expected noise orders per step
    noise_tolerance: float = 4.0   # mean ticks a noise trader will pay from the mid
    noise_max_size: int = 4
    informed_prob: float = 0.05    # chance per step an informed trader shows up
    informed_horizon: int = 10
    informed_threshold: float = 1.0
    informed_max_size: int = 6
    bg_lag: int = 4
    bg_half_spread: int = 5
    bg_levels: int = 3
    bg_size: int = 8
    bg_refresh_prob: float = 0.3
    bg_withdraw_prob: float = 0.0  # chance a side is left empty when refreshing
    spoofer: bool = False


_BASE = dict(noise_tolerance=3.0, informed_horizon=20, informed_threshold=0.5)

REGIMES: dict[str, Regime] = {
    # used for tuning
    "calm": Regime("calm", sigma=0.6, informed_prob=0.08, **_BASE),
    "volatile": Regime("volatile", sigma=1.5, informed_prob=0.12, bg_half_spread=7, **_BASE),
    "toxic": Regime("toxic", sigma=1.0, informed_prob=0.4, informed_max_size=10, **_BASE),
    # held out: never seen during tuning
    "jumpy": Regime("jumpy", sigma=0.7, jump_prob=0.01, jump_size=25.0,
                    informed_prob=0.12, **_BASE),
    "thin": Regime("thin", sigma=0.9, noise_rate=0.8, bg_withdraw_prob=0.4, bg_size=4,
                   informed_prob=0.12, **_BASE),
    "trend": Regime("trend", sigma=0.8, drift=0.1, informed_prob=0.12, **_BASE),
    "spoof": Regime("spoof", sigma=0.7, informed_prob=0.1, spoofer=True, **_BASE),
}
TUNING_REGIMES = ("calm", "volatile", "toxic")
HELD_OUT_REGIMES = ("jumpy", "thin", "trend", "spoof")


@dataclass(frozen=True)
class Fees:
    maker: float = 0.0     # ticks per unit paid by the passive side (negative = rebate)
    taker: float = 0.2     # ticks per unit paid by the aggressive side


@dataclass
class AgentSlot:
    agent: object
    risk: RiskManager
    new_fills: list = field(default_factory=list)
    last_mid: float = float(START_PRICE)
    decide_ns: list = field(default_factory=list)   # time per decision (strategy + risk check)
    # per-step records
    mtm: list = field(default_factory=list)
    position: list = field(default_factory=list)
    volume_by_counterparty: dict = field(default_factory=dict)
    fills: list = field(default_factory=list)


class Ledger:
    """Double-entry accounts: every fill moves cash and units between two owners."""

    def __init__(self, fees: Fees) -> None:
        self.fees = fees
        self.cash: dict[str, float] = {}
        self.position: dict[str, int] = {}
        self.fee_income = 0.0

    def apply(self, f: Fill) -> None:
        buyer, seller = (f.taker, f.maker) if f.aggressor_side == BUY else (f.maker, f.taker)
        value = f.price * f.qty
        self.cash[buyer] = self.cash.get(buyer, 0.0) - value
        self.cash[seller] = self.cash.get(seller, 0.0) + value
        self.position[buyer] = self.position.get(buyer, 0) + f.qty
        self.position[seller] = self.position.get(seller, 0) - f.qty
        maker_fee, taker_fee = self.fees.maker * f.qty, self.fees.taker * f.qty
        self.cash[f.maker] = self.cash.get(f.maker, 0.0) - maker_fee
        self.cash[f.taker] = self.cash.get(f.taker, 0.0) - taker_fee
        self.fee_income += maker_fee + taker_fee


class Market:
    def __init__(self, regime: Regime, seed: int, steps: int, agents: list,
                 limits: RiskLimits = RiskLimits(), fees: Fees = Fees(),
                 check_invariants: bool = False) -> None:
        self.regime = regime
        self.limits = limits
        self.check_invariants = check_invariants
        self.steps = steps
        self.rng = np.random.default_rng(seed)
        self.book = OrderBook()
        self.ledger = Ledger(fees)
        self.slots: dict[str, AgentSlot] = {}
        for a in agents:
            if a.name in self.slots:
                raise ValueError(f"duplicate agent name {a.name}")
            self.slots[a.name] = AgentSlot(a, RiskManager(limits))
        self.value = self._value_path()
        self.mid = float(START_PRICE)
        self.mid_series: list[float] = []
        self.step_trades: list[Fill] = []
        self._spoof: tuple[int, int] | None = None   # (side, order id)
        self.step_ns: list[int] = []                  # wall time per full simulation step

    # ------------------------------------------------------------ setup
    def _value_path(self) -> np.ndarray:
        r = self.regime
        n = self.steps + r.informed_horizon + 1
        moves = r.drift + r.sigma * self.rng.standard_normal(n)
        jumps = (self.rng.random(n) < r.jump_prob) * self.rng.choice([-1.0, 1.0], n) * r.jump_size
        path = START_PRICE + np.cumsum(moves + jumps)
        return np.maximum(path, 100.0)

    # ------------------------------------------------------------ helpers
    def _record(self, fills: list[Fill]) -> None:
        for f in fills:
            self.ledger.apply(f)
            self.step_trades.append(f)
            for owner, other, side in ((f.maker, f.taker, -f.aggressor_side),
                                       (f.taker, f.maker, f.aggressor_side)):
                slot = self.slots.get(owner)
                if slot is not None:
                    own = OwnFill(f.step, side, f.price, f.qty)
                    slot.new_fills.append(own)
                    slot.fills.append(own)
                    kind = other if other not in self.slots else "agent"
                    slot.volume_by_counterparty[kind] = (
                        slot.volume_by_counterparty.get(kind, 0) + f.qty)

    def _update_mid(self) -> None:
        bid, ask = self.book.best_bid(), self.book.best_ask()
        if bid is not None and ask is not None:
            self.mid = (bid + ask) / 2.0

    # ------------------------------------------------------------ participants
    def _background(self, t: int) -> None:
        r = self.regime
        if t > 0 and self.rng.random() >= r.bg_refresh_prob:
            return
        self.book.cancel_all("bg")
        centre = self.value[max(0, t - r.bg_lag)] + self.rng.normal(0, 0.5)
        for side in (BUY, SELL):
            if self.rng.random() < r.bg_withdraw_prob:
                continue
            for lvl in range(r.bg_levels):
                if side == BUY:
                    price = math.floor(centre - r.bg_half_spread) - lvl
                else:
                    price = math.ceil(centre + r.bg_half_spread) + lvl
                self._record(self.book.submit_limit("bg", side, price, r.bg_size, t)[1])

    def _spoofer(self, t: int) -> None:
        if self._spoof is not None:                       # second step: trade, then cancel
            side, oid = self._spoof
            self._record(self.book.submit_ioc("spoofer", -side, 5, None, t))
            self.book.cancel(oid)
            self._spoof = None
        elif t % 15 == 0:                                 # first step: fake size
            side = BUY if self.rng.random() < 0.5 else SELL
            price = self.book.best_bid("spoofer") if side == BUY else self.book.best_ask("spoofer")
            if price is not None:
                oid, fills = self.book.submit_limit("spoofer", side, price, 80, t)
                self._record(fills)
                if oid is not None:
                    self._spoof = (side, oid)

    def _noise(self, t: int) -> None:
        r = self.regime
        for _ in range(self.rng.poisson(r.noise_rate)):
            side = BUY if self.rng.random() < 0.5 else SELL
            tolerance = self.rng.exponential(r.noise_tolerance)
            limit = round(self.mid + side * tolerance)
            size = int(self.rng.integers(1, r.noise_max_size + 1))
            self._record(self.book.submit_ioc("noise", side, size, limit, t))

    def _informed(self, t: int) -> None:
        r = self.regime
        if self.rng.random() >= r.informed_prob:
            return
        future = self.value[t + r.informed_horizon]
        size = int(self.rng.integers(1, r.informed_max_size + 1))
        ask, bid = self.book.best_ask(), self.book.best_bid()
        if ask is not None and future > ask + r.informed_threshold:
            self._record(self.book.submit_ioc("informed", BUY, size,
                                              math.floor(future - r.informed_threshold), t))
        elif bid is not None and future < bid - r.informed_threshold:
            self._record(self.book.submit_ioc("informed", SELL, size,
                                              math.ceil(future + r.informed_threshold), t))

    def _agent_turn(self, name: str, t: int) -> None:
        slot = self.slots[name]
        bid, bid_size = self.book.best(BUY, exclude=name)
        ask, ask_size = self.book.best(SELL, exclude=name)
        # The agent's mid excludes its own quotes. Otherwise its own quote
        # changes would look like market moves and feed back into its volatility.
        if bid is not None and ask is not None:
            slot.last_mid = (bid + ask) / 2.0
        view = MarketView(
            step=t, best_bid=bid, best_bid_size=bid_size, best_ask=ask, best_ask_size=ask_size,
            mid=slot.last_mid,
            trades=tuple((f.aggressor_side, f.price, f.qty) for f in self.step_trades),
            position=self.ledger.position.get(name, 0),
            cash=self.ledger.cash.get(name, 0.0),
            new_fills=tuple(slot.new_fills),
        )
        slot.new_fills.clear()
        t0 = time.perf_counter_ns()
        try:
            quote = slot.agent.on_tick(view)
        except Exception:            # a crashing strategy must not crash the market
            quote = None
        approved = slot.risk.approve(quote if quote is not None else EMPTY_QUOTE, view)
        slot.decide_ns.append(time.perf_counter_ns() - t0)
        self.book.cancel_all(name)
        if approved.bid_price is not None:
            self.book.submit_limit(name, BUY, approved.bid_price, approved.bid_size, t,
                                   post_only=True)
        if approved.ask_price is not None:
            self.book.submit_limit(name, SELL, approved.ask_price, approved.ask_size, t,
                                   post_only=True)

    # ------------------------------------------------------------ main loop
    def run(self) -> "Market":
        names = list(self.slots)
        for t in range(self.steps):
            t0 = time.perf_counter_ns()
            self.step_trades = []
            self._background(t)
            self._update_mid()
            if self.regime.spoofer:
                self._spoofer(t)
            self._noise(t)
            self._informed(t)
            self._update_mid()
            for i in self.rng.permutation(len(names)):
                self._agent_turn(names[i], t)
            self._update_mid()
            self.mid_series.append(self.mid)
            for name, slot in self.slots.items():
                pos = self.ledger.position.get(name, 0)
                slot.position.append(pos)
                slot.mtm.append(self.ledger.cash.get(name, 0.0) + pos * self.mid)
            self.step_ns.append(time.perf_counter_ns() - t0)
            if self.check_invariants:
                self.assert_invariants()
        return self

    def assert_invariants(self) -> None:
        """Checked every step in tests (check_invariants=True)."""
        bid, ask = self.book.best_bid(), self.book.best_ask()
        assert bid is None or ask is None or bid < ask, "book crossed"
        assert sum(self.ledger.position.values()) == 0, "units created or lost"
        total_cash = sum(self.ledger.cash.values()) + self.ledger.fee_income
        assert abs(total_cash) < 1e-6 * max(1.0, abs(self.ledger.fee_income)) + 1e-6, \
            "cash created or lost"
        for name in self.slots:
            pos = self.ledger.position.get(name, 0)
            assert abs(pos) <= self.limits.max_position, f"{name} position limit breached"
            for o in self.book.orders_of(name):
                assert o.qty <= self.limits.max_order_size

    def final_pnl(self, name: str) -> float:
        """PnL with the final position valued at the true value (not the mid)."""
        pos = self.ledger.position.get(name, 0)
        return self.ledger.cash.get(name, 0.0) + pos * float(self.value[self.steps - 1])
