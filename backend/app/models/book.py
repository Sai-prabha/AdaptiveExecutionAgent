"""Order book snapshot models."""

from __future__ import annotations

from pydantic import BaseModel


class BookLevel(BaseModel):
    price: float
    quantity: int
    order_count: int


class BookSnapshot(BaseModel):
    """Point-in-time snapshot of the top of book."""

    step: int
    best_bid: float | None = None
    best_ask: float | None = None
    spread: float | None = None
    mid_price: float | None = None
    bids: list[BookLevel] = []
    asks: list[BookLevel] = []
    bid_depth: int = 0
    ask_depth: int = 0
    imbalance: float = 0.0  # positive = bid-heavy, negative = ask-heavy
