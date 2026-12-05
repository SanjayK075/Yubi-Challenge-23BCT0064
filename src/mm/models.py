"""Data passed between the market and an agent.

This is the only contract an agent depends on. To plug the agent into a
different exchange (for example the tournament's), write an adapter that
builds a MarketView and turns a Quote into that exchange's orders.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class OwnFill:
    step: int
    side: int      # +1 the agent bought, -1 the agent sold
    price: int
    qty: int


@dataclass(frozen=True)
class MarketView:
    step: int
    best_bid: int | None          # best price of OTHER participants
    best_bid_size: int
    best_ask: int | None
    best_ask_size: int
    mid: float                     # last known mid of the full book
    trades: tuple[tuple[int, int, int], ...]   # public trades: (aggressor side, price, qty)
    position: int
    cash: float                    # in ticks
    new_fills: tuple[OwnFill, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class Quote:
    """What the agent wants resting in the book. None price = no order on that side."""
    bid_price: int | None = None
    bid_size: int = 0
    ask_price: int | None = None
    ask_size: int = 0


EMPTY_QUOTE = Quote()
