"""Tests for the rationale engine."""

import pytest
from app.strategies.base import ExecutionState, StrategyAction, ActionType
from app.models.orders import Side
from app.models.book import BookSnapshot, BookLevel
from app.services.rationale_service import (
    compute_signals,
    generate_rationale,
    generate_rationale_from_events,
    DecisionSignals,
    DecisionRationale,
)


def _make_snapshot(
    mid=100.0, spread=0.02, bid_depth=500, ask_depth=500, imbalance=0.0
) -> BookSnapshot:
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


def _make_state(
    step=50, total_steps=200, filled=300, parent_qty=1000,
    mid=100.0, spread=0.02, imbalance=0.0, slippage=2.0,
) -> ExecutionState:
    snap = _make_snapshot(mid=mid, spread=spread, imbalance=imbalance)
    return ExecutionState(
        step=step,
        total_steps=total_steps,
        parent_side=Side.BUY,
        parent_quantity=parent_qty,
        filled_quantity=filled,
        remaining_quantity=parent_qty - filled,
        benchmark_price=mid,
        avg_execution_price=mid + slippage * mid / 10000,
        book_snapshot=snap,
        active_child_order_ids=[],
        recent_fills_count=3,
        slippage_bps=slippage,
        total_market_volume=5000,
    )


class TestComputeSignals:
    def test_basic_signal_computation(self):
        state = _make_state()
        signals = compute_signals(state, aggression=0.5, regime="neutral", consecutive_waits=0)
        assert isinstance(signals, DecisionSignals)
        assert signals.step == 50
        assert 0 <= signals.urgency <= 1
        assert signals.spread_bps >= 0
        assert signals.remaining_quantity == 700
        assert signals.fill_pct == pytest.approx(30.0, abs=0.1)

    def test_high_urgency_signals(self):
        state = _make_state(step=180, filled=200)  # behind schedule
        signals = compute_signals(state, aggression=0.8, regime="aggressive", consecutive_waits=3)
        assert signals.urgency > 0.5
        assert signals.time_remaining_pct < 20
        assert signals.regime == "aggressive"


class TestGenerateRationale:
    def test_passive_rationale(self):
        state = _make_state(step=20, filled=100)
        actions = [StrategyAction(
            action_type=ActionType.PLACE_LIMIT,
            side=Side.BUY,
            price=99.99,
            quantity=50,
            reason="passive_behind_touch",
        )]
        rationale = generate_rationale(state, actions, aggression=0.2, regime="passive", consecutive_waits=0)
        assert isinstance(rationale, DecisionRationale)
        assert rationale.regime == "passive"
        assert "limit" in rationale.summary.lower() or "behind" in rationale.summary.lower()
        assert len(rationale.factors) > 0

    def test_aggressive_rationale(self):
        state = _make_state(step=180, filled=200)
        actions = [StrategyAction(
            action_type=ActionType.PLACE_LIMIT,
            side=Side.BUY,
            price=100.01,
            quantity=100,
            reason="aggressive_cross_spread",
        )]
        rationale = generate_rationale(state, actions, aggression=0.8, regime="aggressive", consecutive_waits=1)
        assert rationale.regime == "aggressive"
        assert "crossed" in rationale.summary.lower() or "aggressive" in rationale.summary.lower() or "spread" in rationale.summary.lower()

    def test_deadline_sweep_rationale(self):
        # Use step=200 with very low urgency so the deadline path is hit (not urgency override)
        state = _make_state(step=200, total_steps=200, filled=800)
        actions = [StrategyAction(
            action_type=ActionType.PLACE_MARKET,
            side=Side.BUY,
            quantity=200,
            reason="deadline_sweep",
        )]
        rationale = generate_rationale(state, actions, aggression=1.0, regime="override", consecutive_waits=0)
        assert rationale.regime == "override"
        # At urgency > 0.85 the urgency message fires; at deadline the sweep message fires
        assert "urgency" in rationale.summary.lower() or "deadline" in rationale.summary.lower() or "sweep" in rationale.summary.lower()

    def test_wait_rationale(self):
        state = _make_state(step=30, filled=200)
        actions = [StrategyAction(action_type=ActionType.WAIT, reason="resting_active")]
        rationale = generate_rationale(state, actions, aggression=0.3, regime="neutral", consecutive_waits=2)
        assert "wait" in rationale.action_type or "resting" in rationale.summary.lower()

    def test_alternatives_rejected(self):
        state = _make_state()
        actions = [StrategyAction(
            action_type=ActionType.PLACE_LIMIT, side=Side.BUY,
            price=99.99, quantity=50, reason="neutral_at_touch",
        )]
        rationale = generate_rationale(state, actions, aggression=0.5, regime="neutral", consecutive_waits=0)
        assert len(rationale.alternatives_rejected) > 0


class TestRationaleFromEvents:
    def test_reconstructs_rationale_from_events(self):
        events = [
            {"event_type": "simulation_started", "step": 0, "data": {"benchmark_price": 100.0}},
            {"event_type": "book_snapshot", "step": 10, "data": {
                "mid_price": 100.0, "spread": 0.02, "bids": [{"quantity": 200}],
                "asks": [{"quantity": 200}], "imbalance": 0.0,
            }},
            {"event_type": "strategy_decision", "step": 10, "data": {
                "action": "place_limit", "reason": "neutral_at_touch",
                "quantity": 50, "price": 99.99,
            }},
            {"event_type": "child_order_filled", "step": 10, "data": {"fill_quantity": 30}},
            {"event_type": "strategy_decision", "step": 20, "data": {
                "action": "place_market", "reason": "high_urgency_0.90",
                "quantity": 100,
            }},
        ]
        rationales = generate_rationale_from_events(
            events, parent_side="buy", parent_quantity=1000, horizon_steps=200,
        )
        assert len(rationales) == 2
        assert rationales[0]["action_type"] == "place_limit"
        assert rationales[1]["regime"] == "aggressive"
        assert rationales[1]["step"] == 20
