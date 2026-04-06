"""Tests for execution strategies."""

import pytest
from app.strategies.twap import TWAPStrategy
from app.strategies.base import ExecutionState, ActionType
from app.models.orders import Side
from app.models.book import BookSnapshot, BookLevel


def make_state(step=50, total_steps=200, filled=0, remaining=1000,
               parent_qty=1000, best_bid=99.5, best_ask=100.5) -> ExecutionState:
    snap = BookSnapshot(
        step=step,
        best_bid=best_bid,
        best_ask=best_ask,
        spread=best_ask - best_bid,
        mid_price=(best_bid + best_ask) / 2,
        bids=[BookLevel(price=best_bid, quantity=100, order_count=5)],
        asks=[BookLevel(price=best_ask, quantity=100, order_count=5)],
        bid_depth=500,
        ask_depth=500,
        imbalance=0.0,
    )
    return ExecutionState(
        step=step,
        total_steps=total_steps,
        parent_side=Side.BUY,
        parent_quantity=parent_qty,
        filled_quantity=filled,
        remaining_quantity=remaining,
        benchmark_price=100.0,
        avg_execution_price=100.0 if filled > 0 else 0.0,
        book_snapshot=snap,
        active_child_order_ids=[],
        recent_fills_count=0,
        slippage_bps=0.0,
        total_market_volume=5000,
    )


class TestTWAP:
    def test_produces_actions(self):
        strategy = TWAPStrategy(num_slices=10)
        state = make_state(step=0)
        actions = strategy.on_step(state)
        assert len(actions) > 0
        assert actions[0].action_type in (ActionType.PLACE_LIMIT, ActionType.PLACE_MARKET)

    def test_deadline_sweep(self):
        strategy = TWAPStrategy(num_slices=10)
        # Force initialization
        strategy.on_step(make_state(step=0))
        # Near deadline with remaining
        state = make_state(step=198, total_steps=200, filled=500, remaining=500)
        actions = strategy.on_step(state)
        market_actions = [a for a in actions if a.action_type == ActionType.PLACE_MARKET]
        assert len(market_actions) > 0

    def test_no_action_when_filled(self):
        strategy = TWAPStrategy()
        state = make_state(step=50, filled=1000, remaining=0)
        actions = strategy.on_step(state)
        assert len(actions) == 0


class TestUrgency:
    def test_urgency_increases_with_time(self):
        s1 = make_state(step=10, filled=50, remaining=950)
        s2 = make_state(step=180, filled=50, remaining=950)
        assert s2.urgency > s1.urgency

    def test_urgency_low_when_on_track(self):
        state = make_state(step=100, total_steps=200, filled=500, remaining=500)
        assert state.urgency < 0.5

    def test_urgency_high_when_behind(self):
        state = make_state(step=180, total_steps=200, filled=100, remaining=900)
        assert state.urgency > 0.5
