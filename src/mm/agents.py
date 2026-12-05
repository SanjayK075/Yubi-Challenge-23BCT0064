"""Market-making strategies.

FixedSpreadAgent      baseline: mid +/- a fixed number of ticks, no inventory control.
AdaptiveMarketMaker   main agent, built in layers that can be switched off for ablations:
    1. fair value   = mid + capped micro-price tilt + order-flow tilt
    2. inventory    = Avellaneda-Stoikov reservation price with a rolling horizon
    3. spread       = Avellaneda-Stoikov spread from estimated volatility
    4. toxicity     = score in [0, 1] from one-sided flow and adverse markouts;
                      widens the spread and shrinks size, and decays when flow calms
The agent never sees the simulator's true value or who is informed. It only
uses the public book, public trades and its own fills.
"""
from __future__ import annotations

import math
from collections import deque
from dataclasses import asdict, dataclass

from .models import EMPTY_QUOTE, MarketView, Quote


class FixedSpreadAgent:
    def __init__(self, half_spread: int = 3, size: int = 5, name: str = "fixed") -> None:
        self.name = name
        self.half_spread = half_spread
        self.size = size

    def on_tick(self, view: MarketView) -> Quote:
        if not math.isfinite(view.mid):
            return EMPTY_QUOTE
        mid = round(view.mid)
        return Quote(mid - self.half_spread, self.size, mid + self.half_spread, self.size)


@dataclass
class MMParams:
    base_size: int = 5
    # Avellaneda-Stoikov
    gamma: float = 0.02          # risk aversion
    horizon: float = 30.0        # rolling horizon in steps (no fixed end time)
    k: float = 0.5               # how fast fill probability falls with distance (per tick)
    min_half_spread: float = 1.0
    max_half_spread: float = 12.0
    vol_alpha: float = 0.05      # EWMA weight for volatility
    # fair value
    micro_weight: float = 0.5
    micro_cap: float = 1.5       # ticks: limits how far large resting orders can pull fair value
    flow_alpha: float = 0.15     # EWMA weight for trade flow
    flow_coef: float = 1.0       # ticks of fair-value shift at fully one-sided flow
    # toxicity
    markout_horizon: int = 5     # steps after a fill before judging it
    tox_alpha: float = 0.1       # EWMA weight for adverse fills
    tox_flow_weight: float = 0.5
    tox_widen: float = 1.5       # half spread x (1 + tox_widen * toxicity)
    tox_size_cut: float = 0.5    # size x (1 - tox_size_cut * toxicity)
    inventory_soft_limit: int = 40

    @classmethod
    def from_dict(cls, d: dict) -> "MMParams":
        fields = cls.__dataclass_fields__
        return cls(**{k: v for k, v in d.items() if k in fields})

    def to_dict(self) -> dict:
        return asdict(self)


def as_only_params(p: MMParams) -> MMParams:
    """Ablation: Avellaneda-Stoikov only (no micro-price, flow or toxicity)."""
    d = p.to_dict()
    d.update(micro_weight=0.0, flow_coef=0.0, tox_widen=0.0, tox_size_cut=0.0)
    return MMParams.from_dict(d)


class AdaptiveMarketMaker:
    def __init__(self, params: MMParams | None = None, name: str = "adaptive",
                 record: bool = False) -> None:
        self.name = name
        self.p = params or MMParams()
        self.var = 1.0               # EWMA of squared mid changes (ticks^2 per step)
        self.flow_signed = 0.0       # EWMA of signed traded volume
        self.flow_total = 1e-9       # EWMA of total traded volume
        self.adverse = 0.0           # EWMA of "this fill went against us"
        self.toxicity = 0.0
        self.last_mid: float | None = None
        self.pending: deque = deque()     # fills waiting to be marked out
        self.record = record
        self.history: list[dict] = []

    # ---------------------------------------------------------------- update
    def _update_state(self, view: MarketView) -> None:
        p = self.p
        mid = view.mid
        if self.last_mid is not None:
            d = mid - self.last_mid
            self.var = (1 - p.vol_alpha) * self.var + p.vol_alpha * d * d
        self.last_mid = mid

        signed = sum(side * qty for side, _, qty in view.trades)
        total = sum(qty for _, _, qty in view.trades)
        self.flow_signed = (1 - p.flow_alpha) * self.flow_signed + p.flow_alpha * signed
        self.flow_total = (1 - p.flow_alpha) * self.flow_total + p.flow_alpha * total

        for f in view.new_fills:
            self.pending.append(f)
        while self.pending and view.step - self.pending[0].step >= p.markout_horizon:
            f = self.pending.popleft()
            markout = f.side * (mid - f.price)      # > 0 means the fill was good for us
            bad = 1.0 if markout < -1.0 else 0.0
            self.adverse = (1 - p.tox_alpha) * self.adverse + p.tox_alpha * bad

        imbalance = abs(self.flow_signed) / max(self.flow_total, 1e-9)
        self.toxicity = min(1.0, max(0.0, p.tox_flow_weight * min(imbalance, 1.0)
                                     + (1 - p.tox_flow_weight) * self.adverse))

    def fair_value(self, view: MarketView) -> float:
        p = self.p
        fair = view.mid
        if (view.best_bid is not None and view.best_ask is not None
                and view.best_bid_size + view.best_ask_size > 0):
            micro = ((view.best_bid * view.best_ask_size + view.best_ask * view.best_bid_size)
                     / (view.best_bid_size + view.best_ask_size))
            tilt = max(-p.micro_cap, min(p.micro_cap, micro - view.mid))
            fair += p.micro_weight * tilt
        flow = self.flow_signed / max(self.flow_total, 1e-9)
        fair += p.flow_coef * max(-1.0, min(1.0, flow))
        return fair

    # ---------------------------------------------------------------- decide
    def on_tick(self, view: MarketView) -> Quote:
        if not math.isfinite(view.mid):
            return EMPTY_QUOTE
        self._update_state(view)
        p = self.p
        q = view.position

        fair = self.fair_value(view)
        risk_term = p.gamma * self.var * p.horizon
        reservation = fair - q * risk_term
        half = 0.5 * risk_term + (1.0 / p.gamma) * math.log(1.0 + p.gamma / p.k)
        half *= 1.0 + p.tox_widen * self.toxicity
        half = max(p.min_half_spread, min(p.max_half_spread, half))

        bid = math.floor(reservation - half)
        ask = math.ceil(reservation + half)
        if ask <= bid:
            ask = bid + 1

        size = p.base_size * (1.0 - p.tox_size_cut * self.toxicity)
        soft = max(1, p.inventory_soft_limit)
        bid_size = int(round(size * max(0.0, 1.0 - max(q, 0) / soft)))
        ask_size = int(round(size * max(0.0, 1.0 - max(-q, 0) / soft)))

        if self.record:
            self.history.append(dict(step=view.step, mid=view.mid, fair=fair,
                                     reservation=reservation, half=half, bid=bid, ask=ask,
                                     toxicity=self.toxicity, position=q))
        return Quote(bid, bid_size, ask, ask_size)
