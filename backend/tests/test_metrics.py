"""Tests for metric calculations."""

import pytest
from app.services.metrics_service import compute_metrics
from app.models.orders import Side
from app.models.fills import Fill
from app.core.events import SimulationEvent, EventType
from datetime import datetime


def make_fill(price: float, quantity: int, step: int, side: Side = Side.BUY) -> Fill:
    return Fill(
        order_id="test",
        side=side,
        price=price,
        quantity=quantity,
        timestamp=datetime.utcnow(),
        step=step,
        is_child_fill=True,
        aggressor=True,
    )


def make_market_tick(step: int, mid_price: float) -> SimulationEvent:
    return SimulationEvent(
        timestamp=datetime.utcnow(),
        step=step,
        event_type=EventType.MARKET_TICK,
        data={"mid_price": mid_price, "best_bid": mid_price - 0.5, "best_ask": mid_price + 0.5},
    )


class TestMetrics:
    def test_basic_metrics(self):
        fills = [
            make_fill(100.1, 500, step=10),
            make_fill(100.2, 500, step=50),
        ]
        events = [make_market_tick(i, 100.0 + i * 0.001) for i in range(100)]
        # Add a trade event for market VWAP
        events.append(SimulationEvent(
            timestamp=datetime.utcnow(), step=1, event_type=EventType.TRADE,
            data={"price": 100.0, "quantity": 100, "aggressor": True},
        ))

        m = compute_metrics(
            benchmark_price=100.0,
            parent_side=Side.BUY,
            parent_quantity=1000,
            child_fills=fills,
            event_log=events,
            total_market_volume=5000,
            horizon_steps=100,
        )

        assert m.filled_quantity == 1000
        assert m.remaining_quantity == 0
        assert m.fill_completion_pct == 100.0
        assert m.average_execution_price == pytest.approx(100.15, abs=0.01)
        assert m.slippage_bps > 0  # bought above benchmark
        assert m.participation_rate == 0.2  # 1000 / 5000

    def test_partial_fill_metrics(self):
        fills = [make_fill(100.1, 300, step=10)]
        events = [make_market_tick(i, 100.0) for i in range(100)]

        m = compute_metrics(
            benchmark_price=100.0,
            parent_side=Side.BUY,
            parent_quantity=1000,
            child_fills=fills,
            event_log=events,
            total_market_volume=3000,
            horizon_steps=100,
        )

        assert m.filled_quantity == 300
        assert m.remaining_quantity == 700
        assert m.fill_completion_pct == 30.0

    def test_sell_side_slippage(self):
        fills = [make_fill(99.9, 500, step=10, side=Side.SELL)]
        events = [make_market_tick(i, 100.0) for i in range(100)]

        m = compute_metrics(
            benchmark_price=100.0,
            parent_side=Side.SELL,
            parent_quantity=500,
            child_fills=fills,
            event_log=events,
            total_market_volume=3000,
            horizon_steps=100,
        )

        assert m.slippage_bps > 0  # sold below benchmark
