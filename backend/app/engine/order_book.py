"""Limit order book with price-time priority matching."""

from __future__ import annotations

import bisect
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Iterator

from app.models.orders import Order, Side, OrderType, OrderStatus
from app.models.fills import Fill
from app.models.book import BookLevel, BookSnapshot


@dataclass
class PriceLevel:
    """FIFO queue of orders at a single price."""

    price: float
    orders: list[Order] = field(default_factory=list)

    @property
    def total_quantity(self) -> int:
        return sum(o.remaining for o in self.orders)

    @property
    def order_count(self) -> int:
        return len(self.orders)

    def is_empty(self) -> bool:
        return self.total_quantity == 0


class OrderBook:
    """
    Single-asset limit order book.

    Bids sorted descending by price (best bid first).
    Asks sorted ascending by price (best ask first).
    Within each price level, orders are matched FIFO (time priority).
    """

    def __init__(self) -> None:
        # price -> PriceLevel
        self._bids: dict[float, PriceLevel] = {}
        self._asks: dict[float, PriceLevel] = {}
        # Sorted price keys for efficient lookup
        self._bid_prices: list[float] = []  # descending
        self._ask_prices: list[float] = []  # ascending
        # Order index for fast cancel / amend
        self._orders: dict[str, Order] = {}
        self._step: int = 0

    # ── Properties ──────────────────────────────────────────────────

    @property
    def best_bid(self) -> float | None:
        return self._bid_prices[0] if self._bid_prices else None

    @property
    def best_ask(self) -> float | None:
        return self._ask_prices[0] if self._ask_prices else None

    @property
    def spread(self) -> float | None:
        if self.best_bid is not None and self.best_ask is not None:
            return round(self.best_ask - self.best_bid, 10)
        return None

    @property
    def mid_price(self) -> float | None:
        if self.best_bid is not None and self.best_ask is not None:
            return round((self.best_bid + self.best_ask) / 2, 10)
        return None

    # ── Core operations ─────────────────────────────────────────────

    def submit_order(self, order: Order, step: int) -> list[Fill]:
        """Submit an order and return any resulting fills."""
        self._step = step
        order.status = OrderStatus.ACTIVE
        order.timestamp = datetime.utcnow()

        if order.order_type == OrderType.MARKET:
            return self._match_market_order(order)
        else:
            return self._match_limit_order(order)

    def cancel_order(self, order_id: str) -> bool:
        """Cancel a resting order. Returns True if found and cancelled."""
        order = self._orders.get(order_id)
        if order is None or order.is_complete:
            return False

        order.status = OrderStatus.CANCELLED
        self._remove_from_book(order)
        del self._orders[order_id]
        return True

    def amend_order(self, order_id: str, new_price: float | None = None,
                    new_quantity: int | None = None) -> bool:
        """Amend a resting order's price or quantity. Loses time priority on price change."""
        order = self._orders.get(order_id)
        if order is None or order.is_complete:
            return False

        if new_price is not None and new_price != order.price:
            self._remove_from_book(order)
            order.price = new_price
            order.timestamp = datetime.utcnow()  # loses priority
            self._add_to_book(order)

        if new_quantity is not None:
            if new_quantity <= order.filled_quantity:
                return self.cancel_order(order_id)
            order.quantity = new_quantity

        return True

    # ── Snapshot ────────────────────────────────────────────────────

    def snapshot(self, depth: int = 5) -> BookSnapshot:
        """Return a point-in-time snapshot of the top of book."""
        bid_levels = []
        for p in self._bid_prices[:depth]:
            lvl = self._bids[p]
            bid_levels.append(BookLevel(price=p, quantity=lvl.total_quantity,
                                        order_count=lvl.order_count))

        ask_levels = []
        for p in self._ask_prices[:depth]:
            lvl = self._asks[p]
            ask_levels.append(BookLevel(price=p, quantity=lvl.total_quantity,
                                        order_count=lvl.order_count))

        bid_depth = sum(l.quantity for l in bid_levels)
        ask_depth = sum(l.quantity for l in ask_levels)
        total = bid_depth + ask_depth
        imbalance = (bid_depth - ask_depth) / total if total > 0 else 0.0

        return BookSnapshot(
            step=self._step,
            best_bid=self.best_bid,
            best_ask=self.best_ask,
            spread=self.spread,
            mid_price=self.mid_price,
            bids=bid_levels,
            asks=ask_levels,
            bid_depth=bid_depth,
            ask_depth=ask_depth,
            imbalance=round(imbalance, 4),
        )

    # ── Matching logic ──────────────────────────────────────────────

    def _match_market_order(self, order: Order) -> list[Fill]:
        fills: list[Fill] = []
        contra_book = self._asks if order.side == Side.BUY else self._bids
        contra_prices = self._ask_prices if order.side == Side.BUY else self._bid_prices

        while order.remaining > 0 and contra_prices:
            best_price = contra_prices[0]
            level = contra_book[best_price]
            fills.extend(self._fill_against_level(order, level, best_price))
            self._cleanup_level(level, best_price, order.side)

        if order.remaining > 0:
            order.status = OrderStatus.PARTIALLY_FILLED if order.filled_quantity > 0 else OrderStatus.CANCELLED
        else:
            order.status = OrderStatus.FILLED

        return fills

    def _match_limit_order(self, order: Order) -> list[Fill]:
        fills: list[Fill] = []

        if order.side == Side.BUY:
            # Buy limit can match against asks <= limit price
            while (order.remaining > 0 and self._ask_prices
                   and self._ask_prices[0] <= order.price):
                price = self._ask_prices[0]
                level = self._asks[price]
                fills.extend(self._fill_against_level(order, level, price))
                self._cleanup_level(level, price, order.side)
        else:
            # Sell limit can match against bids >= limit price
            while (order.remaining > 0 and self._bid_prices
                   and self._bid_prices[0] >= order.price):
                price = self._bid_prices[0]
                level = self._bids[price]
                fills.extend(self._fill_against_level(order, level, price))
                self._cleanup_level(level, price, order.side)

        if order.remaining > 0:
            self._add_to_book(order)
            self._orders[order.order_id] = order
        else:
            order.status = OrderStatus.FILLED

        return fills

    def _fill_against_level(self, aggressor: Order, level: PriceLevel,
                            price: float) -> list[Fill]:
        """Match aggressor against resting orders at a price level (FIFO)."""
        fills: list[Fill] = []
        remaining_orders: list[Order] = []

        for resting in level.orders:
            if aggressor.remaining <= 0:
                remaining_orders.append(resting)
                continue

            fill_qty = min(aggressor.remaining, resting.remaining)

            # Update quantities
            aggressor.filled_quantity += fill_qty
            resting.filled_quantity += fill_qty

            if resting.remaining == 0:
                resting.status = OrderStatus.FILLED
                if resting.order_id in self._orders:
                    del self._orders[resting.order_id]
            else:
                resting.status = OrderStatus.PARTIALLY_FILLED
                remaining_orders.append(resting)

            if aggressor.remaining == 0:
                aggressor.status = OrderStatus.FILLED
            else:
                aggressor.status = OrderStatus.PARTIALLY_FILLED

            # Create fill records for both sides
            now = datetime.utcnow()
            fills.append(Fill(
                order_id=aggressor.order_id,
                side=aggressor.side,
                price=price,
                quantity=fill_qty,
                timestamp=now,
                step=self._step,
                is_child_fill=aggressor.is_child_order,
                aggressor=True,
            ))
            fills.append(Fill(
                order_id=resting.order_id,
                side=resting.side,
                price=price,
                quantity=fill_qty,
                timestamp=now,
                step=self._step,
                is_child_fill=resting.is_child_order,
                aggressor=False,
            ))

        level.orders = remaining_orders
        return fills

    def _cleanup_level(self, level: PriceLevel, price: float, aggressor_side: Side) -> None:
        """Remove empty price levels after matching."""
        if level.is_empty():
            if aggressor_side == Side.BUY:
                del self._asks[price]
                self._ask_prices.remove(price)
            else:
                del self._bids[price]
                self._bid_prices.remove(price)

    # ── Book management ─────────────────────────────────────────────

    def _add_to_book(self, order: Order) -> None:
        if order.side == Side.BUY:
            if order.price not in self._bids:
                self._bids[order.price] = PriceLevel(price=order.price)
                # Insert maintaining descending order
                bisect.insort(self._bid_prices, order.price)
                self._bid_prices.sort(reverse=True)
            self._bids[order.price].orders.append(order)
        else:
            if order.price not in self._asks:
                self._asks[order.price] = PriceLevel(price=order.price)
                bisect.insort(self._ask_prices, order.price)
            self._asks[order.price].orders.append(order)

    def _remove_from_book(self, order: Order) -> None:
        book = self._bids if order.side == Side.BUY else self._asks
        prices = self._bid_prices if order.side == Side.BUY else self._ask_prices

        if order.price in book:
            level = book[order.price]
            level.orders = [o for o in level.orders if o.order_id != order.order_id]
            if level.is_empty():
                del book[order.price]
                prices.remove(order.price)
