"""Order book: priority rules, cancels, self-trade prevention, no double fills."""
from collections import defaultdict

from hypothesis import given, settings
from hypothesis import strategies as st

from mm.orderbook import BUY, SELL, OrderBook


def test_price_priority():
    b = OrderBook()
    b.submit_limit("a", SELL, 101, 5, 0)
    b.submit_limit("b", SELL, 100, 5, 0)
    fills = b.submit_ioc("t", BUY, 3, None, 0)
    assert [(f.price, f.maker, f.qty) for f in fills] == [(100, "b", 3)]


def test_time_priority_at_same_price():
    b = OrderBook()
    b.submit_limit("first", BUY, 99, 2, 0)
    b.submit_limit("second", BUY, 99, 2, 1)
    fills = b.submit_ioc("t", SELL, 3, None, 2)
    assert [(f.maker, f.qty) for f in fills] == [("first", 2), ("second", 1)]


def test_partial_fill_keeps_remaining_quantity():
    b = OrderBook()
    oid, _ = b.submit_limit("m", SELL, 100, 10, 0)
    b.submit_ioc("t", BUY, 4, None, 0)
    assert b.live[oid].qty == 6
    assert b.best(SELL) == (100, 6)


def test_cancelled_order_cannot_fill():
    b = OrderBook()
    oid, _ = b.submit_limit("m", SELL, 100, 5, 0)
    assert b.cancel(oid)
    assert not b.cancel(oid)                  # second cancel is a no-op
    assert b.submit_ioc("t", BUY, 5, None, 0) == []


def test_ioc_respects_limit_and_never_rests():
    b = OrderBook()
    b.submit_limit("m", SELL, 100, 1, 0)
    b.submit_limit("m", SELL, 105, 1, 0)
    fills = b.submit_ioc("t", BUY, 5, 102, 0)
    assert sum(f.qty for f in fills) == 1
    assert b.orders_of("t") == []


def test_self_trade_prevention_and_book_not_crossed():
    b = OrderBook()
    b.submit_limit("me", BUY, 100, 5, 0)
    oid, fills = b.submit_limit("me", SELL, 99, 5, 0)    # would trade with itself
    assert fills == [] and oid is None                     # rest cancelled, not rested
    assert b.best_ask() is None


def test_post_only_rejected_when_crossing():
    b = OrderBook()
    b.submit_limit("other", SELL, 100, 5, 0)
    oid, fills = b.submit_limit("mm", BUY, 100, 5, 0, post_only=True)
    assert oid is None and fills == []
    assert b.best(SELL) == (100, 5)


def test_best_excluding_owner():
    b = OrderBook()
    b.submit_limit("me", BUY, 101, 5, 0)
    b.submit_limit("other", BUY, 100, 3, 0)
    assert b.best(BUY) == (101, 5)
    assert b.best(BUY, exclude="me") == (100, 3)


ops = st.lists(st.tuples(
    st.sampled_from(["limit", "ioc", "market", "cancel"]),
    st.sampled_from(["a", "b", "c"]),
    st.sampled_from([BUY, SELL]),
    st.integers(95, 105),
    st.integers(1, 8),
), min_size=1, max_size=80)


@settings(max_examples=300, deadline=None)
@given(ops)
def test_random_operations_keep_invariants(sequence):
    b = OrderBook()
    original: dict[int, int] = {}
    filled_as_maker = defaultdict(int)
    for kind, owner, side, price, qty in sequence:
        if kind == "limit":
            oid, fills = b.submit_limit(owner, side, price, qty, 0)
            if oid is not None:
                # part of the order may already have traded on arrival (as the taker);
                # only the remainder rests, so count maker fills against that
                original[oid] = b.live[oid].qty
        elif kind == "ioc":
            fills = b.submit_ioc(owner, side, qty, price, 0)
        elif kind == "market":
            fills = b.submit_ioc(owner, side, qty, None, 0)
        else:
            fills = []
            if b.live:
                b.cancel(next(iter(b.live)))
        # a taker never receives more than it asked for, and never trades with itself
        assert sum(f.qty for f in fills) <= qty
        assert all(f.maker != f.taker for f in fills)
        for f in fills:
            filled_as_maker[f.maker_order_id] += f.qty
        # the book is never crossed
        bid, ask = b.best_bid(), b.best_ask()
        assert bid is None or ask is None or bid < ask
        # resting orders have positive size
        assert all(o.qty > 0 for o in b.live.values())
    # no double fills: a resting order never fills more than its size
    for oid, n in filled_as_maker.items():
        if oid in original:
            assert n <= original[oid]
            if oid in b.live:
                assert b.live[oid].qty == original[oid] - n
