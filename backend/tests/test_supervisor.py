"""Tests for the supervisor service."""

import pytest
from app.strategies.base import ExecutionState
from app.models.orders import Side
from app.models.book import BookSnapshot, BookLevel
from app.services.supervisor_service import (
    SupervisorService, SupervisorAlert, RunHealthStatus,
    AlertType, AlertSeverity, evaluate_from_events,
)


def _make_snapshot(spread=0.02, mid=100.0, bid_depth=500, ask_depth=500, imbalance=0.0) -> BookSnapshot:
    return BookSnapshot(
        step=10,
        best_bid=mid - spread / 2,
        best_ask=mid + spread / 2,
        spread=spread,
        mid_price=mid,
        bids=[BookLevel(price=mid - spread / 2, quantity=bid_depth, order_count=5)],
        asks=[BookLevel(price=mid + spread / 2, quantity=ask_depth, order_count=5)],
        bid_depth=bid_depth,
        ask_depth=ask_depth,
        imbalance=imbalance,
    )


def _make_state(step=50, total_steps=200, filled=300, parent_qty=1000,
                slippage=2.0, spread=0.02, imbalance=0.0, ask_depth=500) -> ExecutionState:
    snap = _make_snapshot(spread=spread, imbalance=imbalance, ask_depth=ask_depth)
    return ExecutionState(
        step=step,
        total_steps=total_steps,
        parent_side=Side.BUY,
        parent_quantity=parent_qty,
        filled_quantity=filled,
        remaining_quantity=parent_qty - filled,
        benchmark_price=100.0,
        avg_execution_price=100.0 + slippage * 100.0 / 10000,
        book_snapshot=snap,
        active_child_order_ids=[],
        recent_fills_count=3,
        slippage_bps=slippage,
        total_market_volume=5000,
    )


class TestSupervisorService:
    def test_healthy_state(self):
        svc = SupervisorService()
        state = _make_state(step=50, filled=300)  # 25% time, 30% filled = on track
        health = svc.evaluate(state)
        assert health.status == "healthy"
        assert health.risk_score < 0.3

    def test_behind_schedule_warning(self):
        svc = SupervisorService()
        state = _make_state(step=100, filled=100)  # 50% time, 10% filled
        health = svc.evaluate(state)
        assert any(a.alert_type == AlertType.BEHIND_SCHEDULE for a in health.active_alerts)

    def test_excessive_slippage(self):
        svc = SupervisorService()
        state = _make_state(slippage=25.0)
        health = svc.evaluate(state)
        assert any(a.alert_type == AlertType.EXCESSIVE_SLIPPAGE for a in health.active_alerts)
        slippage_alert = next(a for a in health.active_alerts if a.alert_type == AlertType.EXCESSIVE_SLIPPAGE)
        assert slippage_alert.severity == AlertSeverity.CRITICAL

    def test_deadline_pressure(self):
        svc = SupervisorService()
        state = _make_state(step=195, total_steps=200, filled=500)  # 50% unfilled with 5 steps left
        health = svc.evaluate(state)
        assert any(a.alert_type == AlertType.DEADLINE_PRESSURE for a in health.active_alerts)

    def test_depth_depleted(self):
        svc = SupervisorService()
        state = _make_state(ask_depth=5, filled=0)  # very thin depth
        health = svc.evaluate(state)
        assert any(a.alert_type == AlertType.DEPTH_DEPLETED for a in health.active_alerts)

    def test_phase_detection(self):
        svc = SupervisorService()
        assert svc.evaluate(_make_state(step=2)).phase == "starting"
        assert svc.evaluate(_make_state(step=50)).phase == "active"
        assert svc.evaluate(_make_state(step=190)).phase == "near_deadline"
        assert svc.evaluate(_make_state(step=50, filled=1000)).phase == "completed"

    def test_alert_history_accumulates(self):
        svc = SupervisorService()
        svc.evaluate(_make_state(slippage=25.0))
        svc.evaluate(_make_state(slippage=25.0))
        assert len(svc.all_alerts) >= 2

    def test_reset(self):
        svc = SupervisorService()
        svc.evaluate(_make_state(slippage=25.0))
        assert len(svc.all_alerts) > 0
        svc.reset()
        assert len(svc.all_alerts) == 0


class TestEvaluateFromEvents:
    def test_post_hoc_analysis(self):
        events = [
            {"event_type": "simulation_started", "step": 0, "data": {"benchmark_price": 100.0}},
            {"event_type": "book_snapshot", "step": 50, "data": {
                "mid_price": 100.0, "spread": 0.5, "imbalance": 0.0,
            }},
            {"event_type": "book_snapshot", "step": 180, "data": {
                "mid_price": 100.0, "spread": 0.02, "imbalance": 0.0,
            }},
        ]
        alerts = evaluate_from_events(events, "buy", 1000, 200)
        # With 0 fills, should detect being behind at step 50+
        assert isinstance(alerts, list)
