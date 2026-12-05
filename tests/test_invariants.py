"""Whole-system invariants, checked at every step of full simulations.

Each test runs real markets (all regimes, including held-out and adversarial
ones) with Market(check_invariants=True), which asserts every step that:
  - the book is never crossed
  - no units or cash are created or lost (double-entry ledger)
  - every agent's |position| <= max_position
  - no resting agent order exceeds max_order_size
"""
import numpy as np
import pytest

from mm.agents import AdaptiveMarketMaker, FixedSpreadAgent
from mm.market import REGIMES, Fees, Market
from mm.models import Quote
from mm.risk import RiskLimits


class ChaosAgent:
    """Adversarial strategy: returns random, often invalid quotes."""

    def __init__(self, seed: int, name: str = "chaos") -> None:
        self.name = name
        self.rng = np.random.default_rng(seed)

    def on_tick(self, view):
        r = self.rng
        choices = [None, float("nan"), float("inf"), -5, view.mid + r.integers(-80, 80)]
        return Quote(choices[r.integers(len(choices))], int(r.integers(-20, 200)),
                     choices[r.integers(len(choices))], int(r.integers(-20, 200)))


class CrashingAgent:
    name = "crash"

    def on_tick(self, view):
        raise RuntimeError("strategy bug")


@pytest.mark.parametrize("regime", sorted(REGIMES))
def test_invariants_hold_in_every_regime(regime):
    agents = [AdaptiveMarketMaker(), FixedSpreadAgent(), ChaosAgent(seed=3)]
    m = Market(REGIMES[regime], seed=42, steps=600, agents=agents, check_invariants=True)
    m.run()
    for slot in m.slots.values():
        assert max(abs(p) for p in slot.position) <= m.limits.max_position


def test_tight_limits_with_fees_still_hold():
    limits = RiskLimits(max_position=5, max_order_size=3, max_loss=500, price_band=20)
    fees = Fees(maker=0.3, taker=0.5)
    agents = [AdaptiveMarketMaker(), ChaosAgent(seed=9)]
    Market(REGIMES["toxic"], 5, 800, agents, limits, fees, check_invariants=True).run()


def test_agents_never_take_liquidity():
    agents = [AdaptiveMarketMaker(), FixedSpreadAgent(), ChaosAgent(seed=1)]
    m = Market(REGIMES["volatile"], 8, 500, agents)
    taker_owners = []
    original = m._record

    def spy(fills):
        taker_owners.extend(f.taker for f in fills)
        original(fills)

    m._record = spy
    m.run()
    assert not set(taker_owners) & set(m.slots)


def test_crashing_strategy_does_not_crash_market():
    m = Market(REGIMES["calm"], 1, 200, [CrashingAgent(), AdaptiveMarketMaker()],
               check_invariants=True).run()
    assert m.book.orders_of("crash") == []
    assert all(p == 0 for p in m.slots["crash"].position)


def test_kill_switch_stops_risk_growing():
    limits = RiskLimits(max_loss=50)            # tiny, so it triggers
    m = Market(REGIMES["jumpy"], 3, 1500, [FixedSpreadAgent()], limits,
               check_invariants=True).run()
    slot = m.slots["fixed"]
    assert slot.risk.killed
    killed_at = next(i for i, v in enumerate(slot.mtm) if v <= -limits.max_loss)
    after = [abs(p) for p in slot.position[killed_at + 1:]]
    assert all(b <= a for a, b in zip(after, after[1:])), "|position| grew after kill"


def test_same_seed_gives_identical_results():
    def once():
        m = Market(REGIMES["toxic"], 77, 400, [AdaptiveMarketMaker(), FixedSpreadAgent()]).run()
        return [m.final_pnl(n) for n in m.slots], m.mid_series

    assert once() == once()


def test_duplicate_agent_names_rejected():
    with pytest.raises(ValueError):
        Market(REGIMES["calm"], 1, 10, [FixedSpreadAgent(), FixedSpreadAgent()])
