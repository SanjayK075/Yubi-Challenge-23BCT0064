"""Limit order book with price-time priority.

Prices are integer ticks, so there is no floating-point error in matching.
Every order has an owner. An owner never trades with itself (self-trade
prevention): its own resting orders are skipped, and if the rest of an
incoming order would still cross its own resting order, that rest is
cancelled instead of resting. This keeps the book from ever being crossed.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass

BUY = 1
SELL = -1


@dataclass
class Order:
    order_id: int
    owner: str
    side: int          # BUY or SELL
    price: int         # ticks
    qty: int           # remaining quantity
    original_qty: int
    step: int


@dataclass(frozen=True)
class Fill:
    step: int
    price: int
    qty: int
    aggressor_side: int      # side of the incoming (taker) order
    maker: str
    taker: str
    maker_order_id: int
    taker_order_id: int


class OrderBook:
    def __init__(self) -> None:
        self.bids: dict[int, list[Order]] = {}
        self.asks: dict[int, list[Order]] = {}
        self.live: dict[int, Order] = {}
        self._ids = itertools.count(1)

    # ------------------------------------------------------------ queries
    def _side_book(self, side: int) -> dict[int, list[Order]]:
        return self.bids if side == BUY else self.asks

    def best(self, side: int, exclude: str | None = None) -> tuple[int | None, int]:
        """Best price and total size on one side, optionally ignoring one owner."""
        book = self._side_book(side)
        prices = sorted(book, reverse=(side == BUY))
        for p in prices:
            size = sum(o.qty for o in book[p] if o.owner != exclude)
            if size > 0:
                return p, size
        return None, 0

    def best_bid(self, exclude: str | None = None) -> int | None:
        return self.best(BUY, exclude)[0]

    def best_ask(self, exclude: str | None = None) -> int | None:
        return self.best(SELL, exclude)[0]

    def orders_of(self, owner: str) -> list[Order]:
        return [o for o in self.live.values() if o.owner == owner]

    # ------------------------------------------------------------ actions
    def cancel(self, order_id: int) -> bool:
        order = self.live.pop(order_id, None)
        if order is None:
            return False
        book = self._side_book(order.side)
        level = book[order.price]
        level.remove(order)
        if not level:
            del book[order.price]
        return True

    def cancel_all(self, owner: str) -> int:
        ids = [o.order_id for o in self.live.values() if o.owner == owner]
        for oid in ids:
            self.cancel(oid)
        return len(ids)

    def submit_limit(self, owner: str, side: int, price: int, qty: int, step: int,
                     post_only: bool = False) -> tuple[int | None, list[Fill]]:
        """Submit a limit order. Returns (resting order id or None, fills)."""
        if qty <= 0 or price <= 0:
            return None, []
        crosses = self._crosses(side, price, exclude=owner)
        if post_only and crosses:
            return None, []          # rejected, never takes liquidity
        oid = next(self._ids)
        fills, remaining = self._match(owner, oid, side, qty, price, step)
        if remaining > 0:
            if self._crosses(side, price, exclude=None):
                return None, fills   # would cross own order: cancel the rest
            order = Order(oid, owner, side, price, remaining, qty, step)
            self._side_book(side).setdefault(price, []).append(order)
            self.live[oid] = order
            return oid, fills
        return None, fills

    def submit_ioc(self, owner: str, side: int, qty: int, limit: int | None,
                   step: int) -> list[Fill]:
        """Immediate-or-cancel order. limit=None means a pure market order."""
        if qty <= 0:
            return []
        oid = next(self._ids)
        fills, _ = self._match(owner, oid, side, qty, limit, step)
        return fills

    # ------------------------------------------------------------ matching
    def _crosses(self, side: int, price: int, exclude: str | None) -> bool:
        if side == BUY:
            ask = self.best_ask(exclude)
            return ask is not None and price >= ask
        bid = self.best_bid(exclude)
        return bid is not None and price <= bid

    def _match(self, owner: str, oid: int, side: int, qty: int, limit: int | None,
               step: int) -> tuple[list[Fill], int]:
        opposite = self._side_book(-side)
        fills: list[Fill] = []
        for price in sorted(opposite, reverse=(side == SELL)):
            if qty == 0:
                break
            if limit is not None and ((side == BUY and price > limit) or
                                      (side == SELL and price < limit)):
                break
            level = opposite[price]
            for resting in list(level):
                if qty == 0:
                    break
                if resting.owner == owner:      # self-trade prevention
                    continue
                traded = min(qty, resting.qty)
                resting.qty -= traded
                qty -= traded
                fills.append(Fill(step, price, traded, side, resting.owner, owner,
                                  resting.order_id, oid))
                if resting.qty == 0:
                    level.remove(resting)
                    del self.live[resting.order_id]
            if not level:
                del opposite[price]
        return fills, qty
