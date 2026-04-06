"""
Adaptive Execution Agent — rule-based intelligent execution policy.

Adapts aggressiveness based on:
- urgency (time remaining vs fill progress)
- order book state (spread, depth, imbalance)
- recent fill quality (slippage trend)
- remaining inventory

Architecture note: the decision function is isolated so an RL policy
could replace the rule engine without changing the execution interface.
"""

from __future__ import annotations

from app.models.orders import Side
from app.strategies.base import (
    BaseStrategy, StrategyAction, ActionType, ExecutionState,
)
from app.services.rationale_service import (
    generate_rationale, DecisionRationale,
)


class AdaptiveAgent(BaseStrategy):
    """
    Multi-signal adaptive execution agent.

    Decision tree:
    1. Compute urgency (time pressure + fill deficit)
    2. Assess market conditions (spread, depth, imbalance)
    3. Choose aggression level: passive, neutral, aggressive
    4. Select action: limit at touch, limit inside, market, wait, cancel+reprice
    """

    name = "adaptive"

    def __init__(self) -> None:
        self._last_action_step: int = -10
        self._resting_order_id: str | None = None
        self._resting_price: float | None = None
        self._consecutive_waits: int = 0
        self._fill_prices: list[float] = []
        self._last_rationale: DecisionRationale | None = None
        self._last_aggression: float = 0.0
        self._last_regime: str = "neutral"

    def reset(self) -> None:
        self._last_action_step = -10
        self._resting_order_id = None
        self._resting_price = None
        self._consecutive_waits = 0
        self._fill_prices = []
        self._last_rationale = None
        self._last_aggression = 0.0
        self._last_regime = "neutral"

    @property
    def last_rationale(self) -> DecisionRationale | None:
        return self._last_rationale

    @property
    def last_aggression(self) -> float:
        return self._last_aggression

    @property
    def last_regime(self) -> str:
        return self._last_regime

    def on_fill(self, state: ExecutionState, fill_price: float, fill_qty: int) -> None:
        self._fill_prices.append(fill_price)
        if state.remaining_quantity <= 0:
            self._resting_order_id = None

    def on_step(self, state: ExecutionState) -> list[StrategyAction]:
        if state.remaining_quantity <= 0:
            return []

        actions: list[StrategyAction] = []
        snap = state.book_snapshot

        # Compute decision signals
        urgency = state.urgency
        spread_tight = self._is_spread_tight(snap)
        depth_healthy = self._is_depth_healthy(state)
        imbalance_favorable = self._is_imbalance_favorable(state)
        fill_quality_ok = self._is_fill_quality_ok(state)
        steps_since_action = state.step - self._last_action_step

        # Determine aggression level
        aggression = self._compute_aggression(
            urgency, spread_tight, depth_healthy,
            imbalance_favorable, fill_quality_ok,
        )
        self._last_aggression = aggression

        # Final deadline sweep
        steps_left = state.total_steps - state.step
        if steps_left <= 2 and state.remaining_quantity > 0:
            self._last_regime = "override"
            self._cancel_resting(actions)
            actions.append(StrategyAction(
                action_type=ActionType.PLACE_MARKET,
                side=state.parent_side,
                quantity=state.remaining_quantity,
                reason="deadline_sweep",
            ))
            self._last_action_step = state.step
            self._generate_and_store_rationale(state, actions, aggression, "override")
            return actions

        # High urgency override
        if urgency > 0.85 and state.remaining_quantity > 0:
            self._last_regime = "override"
            self._cancel_resting(actions)
            qty = self._aggressive_qty(state)
            actions.append(StrategyAction(
                action_type=ActionType.PLACE_MARKET,
                side=state.parent_side,
                quantity=qty,
                reason=f"high_urgency_{urgency:.2f}",
            ))
            self._last_action_step = state.step
            self._generate_and_store_rationale(state, actions, aggression, "override")
            return actions

        # Action selection based on aggression level
        if aggression >= 0.7:
            self._last_regime = "aggressive"
            actions.extend(self._act_aggressive(state, steps_since_action))
        elif aggression >= 0.4:
            self._last_regime = "neutral"
            actions.extend(self._act_neutral(state, steps_since_action))
        else:
            self._last_regime = "passive"
            actions.extend(self._act_passive(state, steps_since_action))

        if actions and actions[-1].action_type != ActionType.WAIT:
            self._last_action_step = state.step
            self._consecutive_waits = 0
        else:
            self._consecutive_waits += 1

        self._generate_and_store_rationale(state, actions, aggression, self._last_regime)
        return actions

    def _generate_and_store_rationale(
        self, state: ExecutionState, actions: list[StrategyAction],
        aggression: float, regime: str,
    ) -> None:
        self._last_rationale = generate_rationale(
            state, actions, aggression, regime, self._consecutive_waits,
        )

    # ── Signal computation ──────────────────────────────────────────

    def _is_spread_tight(self, snap) -> bool:
        if snap.spread is None or snap.mid_price is None:
            return False
        spread_bps = snap.spread / snap.mid_price * 10000
        return spread_bps < 10  # < 10 bps is tight

    def _is_depth_healthy(self, state: ExecutionState) -> bool:
        snap = state.book_snapshot
        if state.parent_side == Side.BUY:
            return snap.ask_depth > state.remaining_quantity * 0.3
        return snap.bid_depth > state.remaining_quantity * 0.3

    def _is_imbalance_favorable(self, state: ExecutionState) -> bool:
        """Favorable = liquidity is available on our execution side."""
        imb = state.book_snapshot.imbalance
        if state.parent_side == Side.BUY:
            return imb < 0.1  # ask-heavy or balanced = good for buyer
        return imb > -0.1  # bid-heavy or balanced = good for seller

    def _is_fill_quality_ok(self, state: ExecutionState) -> bool:
        return state.slippage_bps < 15  # tolerable slippage threshold

    def _compute_aggression(self, urgency: float, spread_tight: bool,
                            depth_healthy: bool, imbalance_ok: bool,
                            fill_quality_ok: bool) -> float:
        """Return aggression score 0 (passive) to 1 (aggressive)."""
        score = urgency * 0.5  # base from urgency

        if not spread_tight:
            score += 0.05  # slightly more aggressive in wide spread (need to cross)
        if not depth_healthy:
            score -= 0.1  # reduce aggression in thin book
        if not imbalance_ok:
            score += 0.1  # adverse flow, act faster
        if not fill_quality_ok:
            score -= 0.05  # poor fills, slow down

        # Patience penalty: if we've waited too long, increase aggression
        if self._consecutive_waits > 5:
            score += 0.15

        return max(0.0, min(1.0, score))

    # ── Action modes ────────────────────────────────────────────────

    def _act_aggressive(self, state: ExecutionState,
                        steps_since: int) -> list[StrategyAction]:
        """Cross the spread with a market or marketable limit order."""
        actions: list[StrategyAction] = []
        self._cancel_resting(actions)

        qty = self._aggressive_qty(state)
        snap = state.book_snapshot

        # Use marketable limit if spread is reasonable, else market
        if snap.best_ask and snap.best_bid and state.parent_side == Side.BUY:
            actions.append(StrategyAction(
                action_type=ActionType.PLACE_LIMIT,
                side=Side.BUY,
                price=snap.best_ask,  # cross the spread
                quantity=qty,
                reason="aggressive_cross_spread",
            ))
        elif snap.best_bid and snap.best_ask and state.parent_side == Side.SELL:
            actions.append(StrategyAction(
                action_type=ActionType.PLACE_LIMIT,
                side=Side.SELL,
                price=snap.best_bid,  # cross the spread
                quantity=qty,
                reason="aggressive_cross_spread",
            ))
        else:
            actions.append(StrategyAction(
                action_type=ActionType.PLACE_MARKET,
                side=state.parent_side,
                quantity=qty,
                reason="aggressive_market",
            ))

        return actions

    def _act_neutral(self, state: ExecutionState,
                     steps_since: int) -> list[StrategyAction]:
        """Place limit at the touch or slightly inside."""
        actions: list[StrategyAction] = []
        snap = state.book_snapshot

        # Reprice resting order if stale
        if self._resting_order_id and steps_since > 8:
            self._cancel_resting(actions)

        if self._resting_order_id:
            # Already have a resting order, wait
            return [StrategyAction(action_type=ActionType.WAIT, reason="resting_active")]

        if steps_since < 3:
            return [StrategyAction(action_type=ActionType.WAIT, reason="cooldown")]

        qty = self._neutral_qty(state)
        price = self._touch_price(state)

        action = StrategyAction(
            action_type=ActionType.PLACE_LIMIT,
            side=state.parent_side,
            price=price,
            quantity=qty,
            reason="neutral_at_touch",
        )
        actions.append(action)
        return actions

    def _act_passive(self, state: ExecutionState,
                     steps_since: int) -> list[StrategyAction]:
        """Place limit order behind the touch to provide liquidity."""
        actions: list[StrategyAction] = []
        snap = state.book_snapshot

        if self._resting_order_id and steps_since > 15:
            self._cancel_resting(actions)

        if self._resting_order_id:
            return [StrategyAction(action_type=ActionType.WAIT, reason="resting_active")]

        if steps_since < 5:
            return [StrategyAction(action_type=ActionType.WAIT, reason="cooldown")]

        qty = self._passive_qty(state)
        price = self._passive_price(state)

        action = StrategyAction(
            action_type=ActionType.PLACE_LIMIT,
            side=state.parent_side,
            price=price,
            quantity=qty,
            reason="passive_behind_touch",
        )
        actions.append(action)
        return actions

    # ── Helpers ──────────────────────────────────────────────────────

    def _cancel_resting(self, actions: list[StrategyAction]) -> None:
        if self._resting_order_id:
            actions.append(StrategyAction(
                action_type=ActionType.CANCEL,
                order_id_to_cancel=self._resting_order_id,
                reason="cancel_stale_resting",
            ))
            self._resting_order_id = None
            self._resting_price = None

    def _aggressive_qty(self, state: ExecutionState) -> int:
        """Larger slices when aggressive."""
        target = int(state.remaining_quantity * 0.3)
        return max(1, min(target, state.remaining_quantity))

    def _neutral_qty(self, state: ExecutionState) -> int:
        remaining_steps = max(1, state.total_steps - state.step)
        target = int(state.remaining_quantity / (remaining_steps / 10))
        return max(1, min(target, state.remaining_quantity))

    def _passive_qty(self, state: ExecutionState) -> int:
        remaining_steps = max(1, state.total_steps - state.step)
        target = int(state.remaining_quantity / (remaining_steps / 5))
        return max(1, min(target, state.remaining_quantity))

    def _touch_price(self, state: ExecutionState) -> float:
        snap = state.book_snapshot
        if state.parent_side == Side.BUY:
            return snap.best_bid or state.benchmark_price
        return snap.best_ask or state.benchmark_price

    def _passive_price(self, state: ExecutionState) -> float:
        snap = state.book_snapshot
        tick = 0.01
        if state.parent_side == Side.BUY:
            base = snap.best_bid or state.benchmark_price
            return round(base - tick, 2)
        base = snap.best_ask or state.benchmark_price
        return round(base + tick, 2)
