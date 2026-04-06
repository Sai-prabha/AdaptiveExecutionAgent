"""Volume-Weighted Average Price execution strategy."""

from __future__ import annotations

from app.models.orders import Side
from app.strategies.base import (
    BaseStrategy, StrategyAction, ActionType, ExecutionState,
)


class VWAPStrategy(BaseStrategy):
    """
    Allocates child orders according to an expected volume profile.

    The volume profile is provided by the MarketSimulator
    (U-shaped intraday curve). The strategy targets cumulative fill
    percentages that track the cumulative volume curve.
    """

    name = "vwap"

    def __init__(self, volume_profile: list[float] | None = None) -> None:
        self._volume_profile: list[float] = volume_profile or []
        self._cumulative_target: list[float] = []
        self._initialized = False
        self._last_order_step: int = -10

    def set_volume_profile(self, profile: list[float]) -> None:
        self._volume_profile = profile
        self._build_cumulative()

    def reset(self) -> None:
        self._initialized = False
        self._last_order_step = -10

    def on_step(self, state: ExecutionState) -> list[StrategyAction]:
        if not self._initialized:
            self._initialize(state)

        actions: list[StrategyAction] = []

        if state.remaining_quantity <= 0:
            return actions

        # Compute target fill at this step
        target_fill = self._target_fill_at_step(state.step, state.parent_quantity)
        deficit = target_fill - state.filled_quantity

        # Minimum interval between orders to avoid flooding
        min_interval = max(1, state.total_steps // 50)

        if deficit > 0 and (state.step - self._last_order_step) >= min_interval:
            qty = max(1, min(int(deficit), state.remaining_quantity))
            action = self._build_order_action(state, qty)
            actions.append(action)
            self._last_order_step = state.step

        # Final sweep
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
        if not self._volume_profile:
            # Flat fallback
            n = state.total_steps
            self._volume_profile = [1.0 / n] * n
        self._build_cumulative()
        self._initialized = True

    def _build_cumulative(self) -> None:
        cum = 0.0
        self._cumulative_target = []
        for w in self._volume_profile:
            cum += w
            self._cumulative_target.append(cum)

    def _target_fill_at_step(self, step: int, parent_qty: int) -> int:
        if not self._cumulative_target:
            return 0
        idx = min(step, len(self._cumulative_target) - 1)
        return int(self._cumulative_target[idx] * parent_qty)

    def _build_order_action(self, state: ExecutionState, qty: int) -> StrategyAction:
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
            reason="vwap_slice",
        )
