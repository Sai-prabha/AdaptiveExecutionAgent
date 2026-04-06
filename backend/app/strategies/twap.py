"""Time-Weighted Average Price execution strategy."""

from __future__ import annotations

import math

from app.models.orders import Side
from app.strategies.base import (
    BaseStrategy, StrategyAction, ActionType, ExecutionState,
)


class TWAPStrategy(BaseStrategy):
    """
    Splits the parent order into equal-sized child orders
    distributed evenly across the execution horizon.

    Uses limit orders at or near the touch to control execution cost,
    falling back to market orders as the deadline approaches.
    """

    name = "twap"

    def __init__(self, num_slices: int | None = None) -> None:
        self._num_slices = num_slices
        self._slice_size: int = 0
        self._next_slice_step: int = 0
        self._slice_interval: int = 0
        self._initialized = False

    def reset(self) -> None:
        self._initialized = False
        self._next_slice_step = 0

    def on_step(self, state: ExecutionState) -> list[StrategyAction]:
        if not self._initialized:
            self._initialize(state)

        actions: list[StrategyAction] = []

        if state.remaining_quantity <= 0:
            return actions

        if state.step >= self._next_slice_step:
            qty = self._compute_slice_qty(state)
            if qty > 0:
                action = self._build_order_action(state, qty)
                actions.append(action)
            self._next_slice_step += self._slice_interval

        # Final sweep: if close to deadline and behind, send market order
        steps_left = state.total_steps - state.step
        if steps_left <= 3 and state.remaining_quantity > 0:
            actions.append(StrategyAction(
                action_type=ActionType.PLACE_MARKET,
                side=state.parent_side,
                quantity=state.remaining_quantity,
                reason="deadline_sweep",
            ))

        return actions

    def _initialize(self, state: ExecutionState) -> None:
        num_slices = self._num_slices or max(10, state.total_steps // 20)
        self._slice_interval = max(1, state.total_steps // num_slices)
        self._slice_size = max(1, state.parent_quantity // num_slices)
        self._next_slice_step = state.step
        self._initialized = True

    def _compute_slice_qty(self, state: ExecutionState) -> int:
        """Compute quantity for the next slice, adjusting for fill progress."""
        remaining_slices = max(1, (state.total_steps - state.step) // max(1, self._slice_interval))
        ideal = state.remaining_quantity // max(1, remaining_slices)
        return max(1, min(ideal, state.remaining_quantity))

    def _build_order_action(self, state: ExecutionState, qty: int) -> StrategyAction:
        """Place a limit order at the touch, or slightly better."""
        snap = state.book_snapshot
        if state.parent_side == Side.BUY:
            price = snap.best_bid if snap.best_bid else state.benchmark_price
        else:
            price = snap.best_ask if snap.best_ask else state.benchmark_price

        return StrategyAction(
            action_type=ActionType.PLACE_LIMIT,
            side=state.parent_side,
            price=price,
            quantity=qty,
            reason="twap_slice",
        )
