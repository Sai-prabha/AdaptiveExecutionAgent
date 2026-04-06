"""Tests for the order book and matching engine."""

import pytest
from app.engine.order_book import OrderBook
from app.models.orders import Order, Side, OrderType, OrderStatus


class TestPriceTimePriority:
    """Verify price-time priority matching."""

    def test_best_bid_ask(self):
        book = OrderBook()
        book.submit_order(Order(side=Side.BUY, order_type=OrderType.LIMIT,
                                price=99.0, quantity=10), step=0)
        book.submit_order(Order(side=Side.BUY, order_type=OrderType.LIMIT,
                                price=100.0, quantity=10), step=0)
        book.submit_order(Order(side=Side.SELL, order_type=OrderType.LIMIT,
                                price=101.0, quantity=10), step=0)
        book.submit_order(Order(side=Side.SELL, order_type=OrderType.LIMIT,
                                price=102.0, quantity=10), step=0)

        assert book.best_bid == 100.0
        assert book.best_ask == 101.0
        assert book.spread == 1.0

    def test_time_priority_fifo(self):
        book = OrderBook()
        first = Order(side=Side.SELL, order_type=OrderType.LIMIT,
                      price=100.0, quantity=10)
        second = Order(side=Side.SELL, order_type=OrderType.LIMIT,
                       price=100.0, quantity=10)
        book.submit_order(first, step=0)
        book.submit_order(second, step=1)

        # Buy market should fill against first order first
        buy = Order(side=Side.BUY, order_type=OrderType.MARKET, quantity=5)
        fills = book.submit_order(buy, step=2)

        aggressor_fills = [f for f in fills if f.aggressor]
        assert len(aggressor_fills) == 1
        assert aggressor_fills[0].quantity == 5
        assert first.filled_quantity == 5
        assert second.filled_quantity == 0

    def test_price_priority(self):
        book = OrderBook()
        # Sell at 101 (better for buyer) and 102
        book.submit_order(Order(side=Side.SELL, order_type=OrderType.LIMIT,
                                price=102.0, quantity=10), step=0)
        book.submit_order(Order(side=Side.SELL, order_type=OrderType.LIMIT,
                                price=101.0, quantity=10), step=0)

        buy = Order(side=Side.BUY, order_type=OrderType.MARKET, quantity=5)
        fills = book.submit_order(buy, step=1)

        aggressor_fills = [f for f in fills if f.aggressor]
        assert aggressor_fills[0].price == 101.0  # Matched at better price


class TestPartialFills:
    """Verify partial execution behavior."""

    def test_partial_fill_limit(self):
        book = OrderBook()
        book.submit_order(Order(side=Side.SELL, order_type=OrderType.LIMIT,
                                price=100.0, quantity=5), step=0)

        buy = Order(side=Side.BUY, order_type=OrderType.LIMIT,
                    price=100.0, quantity=10)
        fills = book.submit_order(buy, step=1)

        assert buy.filled_quantity == 5
        assert buy.remaining == 5
        assert buy.status == OrderStatus.PARTIALLY_FILLED

    def test_partial_fill_across_levels(self):
        book = OrderBook()
        book.submit_order(Order(side=Side.SELL, order_type=OrderType.LIMIT,
                                price=100.0, quantity=5), step=0)
        book.submit_order(Order(side=Side.SELL, order_type=OrderType.LIMIT,
                                price=101.0, quantity=5), step=0)

        buy = Order(side=Side.BUY, order_type=OrderType.MARKET, quantity=8)
        fills = book.submit_order(buy, step=1)

        aggressor_fills = [f for f in fills if f.aggressor]
        assert len(aggressor_fills) == 2
        assert aggressor_fills[0].price == 100.0
        assert aggressor_fills[0].quantity == 5
        assert aggressor_fills[1].price == 101.0
        assert aggressor_fills[1].quantity == 3

    def test_market_order_unfilled_in_empty_book(self):
        book = OrderBook()
        buy = Order(side=Side.BUY, order_type=OrderType.MARKET, quantity=10)
        fills = book.submit_order(buy, step=0)
        assert len(fills) == 0
        assert buy.status == OrderStatus.CANCELLED


class TestCancellation:
    """Verify order cancellation."""

    def test_cancel_resting_order(self):
        book = OrderBook()
        order = Order(side=Side.BUY, order_type=OrderType.LIMIT,
                      price=99.0, quantity=10)
        book.submit_order(order, step=0)
        assert book.best_bid == 99.0

        success = book.cancel_order(order.order_id)
        assert success
        assert book.best_bid is None

    def test_cancel_nonexistent(self):
        book = OrderBook()
        assert not book.cancel_order("nonexistent")


class TestSnapshot:
    """Verify book snapshot correctness."""

    def test_snapshot_depth(self):
        book = OrderBook()
        for i in range(5):
            book.submit_order(Order(side=Side.BUY, order_type=OrderType.LIMIT,
                                    price=100.0 - i, quantity=10), step=0)
            book.submit_order(Order(side=Side.SELL, order_type=OrderType.LIMIT,
                                    price=101.0 + i, quantity=10), step=0)

        snap = book.snapshot(depth=3)
        assert len(snap.bids) == 3
        assert len(snap.asks) == 3
        assert snap.bids[0].price == 100.0
        assert snap.asks[0].price == 101.0

    def test_imbalance(self):
        book = OrderBook()
        book.submit_order(Order(side=Side.BUY, order_type=OrderType.LIMIT,
                                price=99.0, quantity=100), step=0)
        book.submit_order(Order(side=Side.SELL, order_type=OrderType.LIMIT,
                                price=101.0, quantity=50), step=0)

        snap = book.snapshot()
        assert snap.imbalance > 0  # bid-heavy
