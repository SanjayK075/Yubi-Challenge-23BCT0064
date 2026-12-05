"""Risk manager: sits between the strategy and the exchange.

The strategy can return anything; only quotes that pass these checks reach
the book. Guarantees (tested in tests/test_risk.py and tests/test_invariants.py):

1. |position| <= max_position at every step. Before new quotes are placed,
   all old ones are cancelled, so the worst case is that one side fills
   completely. The bid size is capped at max_position - position and the
   ask size at max_position + position.
2. Order size <= max_order_size, prices > 0, bid < ask.
3. Post-only: quotes never cross other participants' best prices.
4. Prices stay within price_band ticks of the mid.
5. Kill switch: once mark-to-market PnL <= -max_loss the agent may only
   place orders that reduce its position, and it stays in that mode.
   Note: a sudden price jump can push the loss beyond max_loss before the
   switch reacts; the guarantee is that risk stops growing, not that the
   loss can never exceed the threshold.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from .models import EMPTY_QUOTE, MarketView, Quote


@dataclass(frozen=True)
class RiskLimits:
    max_position: int = 50
    max_order_size: int = 10
    max_loss: float = 3000.0       # ticks of cash (3000 ticks = 30.00 at tick 0.01)
    price_band: int = 60           # ticks away from mid


class RiskManager:
    def __init__(self, limits: RiskLimits = RiskLimits()) -> None:
        self.limits = limits
        self.killed = False
        self.adjustments = 0       # how many times a quote had to be changed

    def mark_to_market(self, view: MarketView) -> float:
        return view.cash + view.position * view.mid

    def approve(self, quote: Quote, view: MarketView) -> Quote:
        lim = self.limits
        if self.mark_to_market(view) <= -lim.max_loss:
            self.killed = True

        q = view.position
        bid_p, bid_s = quote.bid_price, _clean_size(quote.bid_size, lim.max_order_size)
        ask_p, ask_s = quote.ask_price, _clean_size(quote.ask_size, lim.max_order_size)

        # 1. position limit, assuming the worst case (the whole side fills)
        bid_s = min(bid_s, max(0, lim.max_position - q))
        ask_s = min(ask_s, max(0, lim.max_position + q))

        # 5. kill switch: reduce-only
        if self.killed:
            bid_s = min(bid_s, max(0, -q))
            ask_s = min(ask_s, max(0, q))

        # 4. price band around the mid, and positive prices
        if not math.isfinite(view.mid):
            return EMPTY_QUOTE
        lo, hi = view.mid - lim.price_band, view.mid + lim.price_band
        bid_p = _clean_price(bid_p, lo, hi, math.floor)
        ask_p = _clean_price(ask_p, lo, hi, math.ceil)

        # 3. post-only: never cross other participants
        if bid_p is not None and view.best_ask is not None and bid_p >= view.best_ask:
            bid_p = view.best_ask - 1
        if ask_p is not None and view.best_bid is not None and ask_p <= view.best_bid:
            ask_p = view.best_bid + 1

        # 2. our own bid must stay below our own ask
        if bid_p is not None and ask_p is not None and bid_p >= ask_p:
            bid_p = ask_p = None

        if bid_p is None or bid_p <= 0 or bid_s <= 0:
            bid_p, bid_s = None, 0
        if ask_p is None or ask_p <= 0 or ask_s <= 0:
            ask_p, ask_s = None, 0
        approved = Quote(bid_p, bid_s, ask_p, ask_s)
        if approved != quote:
            self.adjustments += 1
        return approved


def _clean_price(price: object, lo: float, hi: float, rounding) -> int | None:
    """Return an integer tick price inside [lo, hi], or None if invalid."""
    if price is None:
        return None
    try:
        p = float(price)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if not math.isfinite(p) or not (lo <= p <= hi):
        return None
    return int(rounding(p))


def _clean_size(size: object, max_size: int) -> int:
    try:
        s = int(size)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        return 0
    return max(0, min(s, max_size))
