"""Strategy behaviour: inventory skew, toxicity response, edge cases."""
import math

import pytest

from mm.agents import AdaptiveMarketMaker, MMParams
from mm.backtest import run_suite
from mm.models import MarketView, OwnFill


def view(step=0, position=0, mid=10000.0, bid=9998, ask=10002, bid_size=10, ask_size=10,
         trades=(), fills=()):
    return MarketView(step=step, best_bid=bid, best_bid_size=bid_size, best_ask=ask,
                      best_ask_size=ask_size, mid=mid, trades=tuple(trades), position=position,
                      cash=0.0, new_fills=tuple(fills))


def test_inventory_skews_quotes_towards_flat():
    flat = AdaptiveMarketMaker().on_tick(view(position=0))
    long = AdaptiveMarketMaker().on_tick(view(position=30))
    short = AdaptiveMarketMaker().on_tick(view(position=-30))
    assert long.bid_price < flat.bid_price and long.ask_price < flat.ask_price
    assert short.bid_price > flat.bid_price and short.ask_price > flat.ask_price
    # and it buys less when long, sells less when short
    assert long.bid_size < flat.bid_size and short.ask_size < flat.ask_size


def test_one_sided_flow_raises_toxicity_and_spread_then_decays():
    agent = AdaptiveMarketMaker()
    calm = agent.on_tick(view(step=0, trades=[(1, 10002, 2), (-1, 9998, 2)]))
    calm_width = calm.ask_price - calm.bid_price
    for t in range(1, 30):                       # everyone is buying
        q = agent.on_tick(view(step=t, trades=[(1, 10002, 5)]))
    assert agent.toxicity > 0.3
    assert q.ask_price - q.bid_price > calm_width
    for t in range(30, 120):                     # balanced flow again
        agent.on_tick(view(step=t, trades=[(1, 10002, 2), (-1, 9998, 2)]))
    assert agent.toxicity < 0.1


def test_adverse_fills_raise_toxicity():
    p = MMParams(tox_flow_weight=0.0)            # isolate the markout signal
    agent = AdaptiveMarketMaker(p)
    mid = 10000.0
    for t in range(60):
        fills = [OwnFill(t, 1, int(mid), 2)]     # we buy ...
        mid -= 1.0                               # ... and the price keeps falling
        agent.on_tick(view(step=t, mid=mid, bid=int(mid) - 2, ask=int(mid) + 2, fills=fills))
    assert agent.toxicity > 0.5


def test_fake_size_moves_fair_value_only_a_little():
    p = MMParams(micro_weight=1.0, micro_cap=1.5, flow_coef=0.0)
    agent = AdaptiveMarketMaker(p)
    spoofed = view(bid_size=10_000, ask_size=1)  # huge fake bid
    assert agent.fair_value(spoofed) - spoofed.mid <= 1.5 + 1e-9


@pytest.mark.parametrize("bid,ask", [(None, 10002), (9998, None), (None, None)])
def test_one_sided_or_empty_book_does_not_crash(bid, ask):
    q = AdaptiveMarketMaker().on_tick(view(bid=bid, ask=ask, bid_size=0 if bid is None else 5,
                                           ask_size=0 if ask is None else 5))
    assert q.bid_price < q.ask_price


def test_unknown_mid_means_no_quotes():
    q = AdaptiveMarketMaker().on_tick(view(mid=math.nan))
    assert q.bid_price is None and q.ask_price is None


def test_generalises_to_unseen_seeds_and_regimes():
    """On seeds and regimes never used in tuning, the adaptive agent should
    carry less inventory risk than the fixed-spread baseline and stay profitable
    in the toxic regime. Guards against over-fitting to the tuning set."""
    rows = run_suite(["fixed", "adaptive"], ["toxic", "trend", "thin"], range(2000, 2003),
                     MMParams(), steps=1500)
    by = {}
    for r in rows:
        by.setdefault(r.agent, []).append(r)
    mean = lambda xs: sum(xs) / len(xs)  # noqa: E731
    assert mean([r.max_drawdown for r in by["adaptive"]]) < mean([r.max_drawdown for r in by["fixed"]])
    assert mean([r.mean_abs_inventory for r in by["adaptive"]]) < mean(
        [r.mean_abs_inventory for r in by["fixed"]])
    assert mean([r.pnl for r in by["adaptive"] if r.regime == "toxic"]) > 0
