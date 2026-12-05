"""Risk manager: whatever the strategy asks for, approved quotes are safe."""
import math

from hypothesis import given, settings
from hypothesis import strategies as st

from mm.models import EMPTY_QUOTE, MarketView, Quote
from mm.risk import RiskLimits, RiskManager

LIMITS = RiskLimits(max_position=50, max_order_size=10, max_loss=3000, price_band=60)


def view(position=0, cash=0.0, mid=10000.0, bid=9998, ask=10002):
    return MarketView(step=0, best_bid=bid, best_bid_size=5 if bid else 0, best_ask=ask,
                      best_ask_size=5 if ask else 0, mid=mid, trades=(), position=position,
                      cash=cash)


any_price = st.one_of(st.none(), st.integers(-100, 20000),
                      st.floats(allow_nan=True, allow_infinity=True))
any_size = st.one_of(st.integers(-1000, 1000), st.floats(allow_nan=True, allow_infinity=True))


@settings(max_examples=500, deadline=None)
@given(bid_p=any_price, bid_s=any_size, ask_p=any_price, ask_s=any_size,
       position=st.integers(-50, 50),
       book_bid=st.one_of(st.none(), st.integers(9950, 10000)),
       spread=st.integers(1, 20))
def test_any_quote_is_made_safe(bid_p, bid_s, ask_p, ask_s, position, book_bid, spread):
    book_ask = None if book_bid is None else book_bid + spread
    v = view(position=position, bid=book_bid, ask=book_ask)
    q = RiskManager(LIMITS).approve(Quote(bid_p, bid_s, ask_p, ask_s), v)
    # sizes are integers within limits, and 0 exactly when there is no price
    assert (q.bid_price is None) == (q.bid_size == 0)
    assert (q.ask_price is None) == (q.ask_size == 0)
    assert 0 <= q.bid_size <= LIMITS.max_order_size
    assert 0 <= q.ask_size <= LIMITS.max_order_size
    # worst case (whole side fills) still respects the position limit
    assert position + q.bid_size <= LIMITS.max_position
    assert position - q.ask_size >= -LIMITS.max_position
    # prices are positive ints, never cross others, and bid < ask
    for p in (q.bid_price, q.ask_price):
        assert p is None or (isinstance(p, int) and p > 0)
    if q.bid_price is not None and book_ask is not None:
        assert q.bid_price < book_ask
    if q.ask_price is not None and book_bid is not None:
        assert q.ask_price > book_bid
    if q.bid_price is not None and q.ask_price is not None:
        assert q.bid_price < q.ask_price


def test_position_at_limit_blocks_that_side():
    q = RiskManager(LIMITS).approve(Quote(9990, 10, 10010, 10), view(position=50))
    assert q.bid_price is None and q.ask_size == 10


def test_quote_outside_price_band_is_dropped():
    q = RiskManager(LIMITS).approve(Quote(9000, 5, 10010, 5), view())
    assert q.bid_price is None and q.ask_price == 10010


def test_kill_switch_is_reduce_only_and_stays_on():
    rm = RiskManager(LIMITS)
    # long 20, and losing more than max_loss
    q = rm.approve(Quote(9990, 10, 10010, 10), view(position=20, cash=-203_500))
    assert rm.killed
    assert q.bid_price is None and q.ask_size == 10
    # PnL recovers, but the switch stays on: flat means no quotes at all
    q = rm.approve(Quote(9990, 10, 10010, 10), view(position=0, cash=100_000))
    assert rm.killed and q == EMPTY_QUOTE
    # never allowed to flip from long to short
    q = rm.approve(Quote(9990, 10, 10010, 10), view(position=3, cash=0))
    assert q.ask_size == 3


def test_unknown_mid_gives_no_quote():
    q = RiskManager(LIMITS).approve(Quote(9990, 5, 10010, 5), view(mid=math.nan))
    assert q == EMPTY_QUOTE
