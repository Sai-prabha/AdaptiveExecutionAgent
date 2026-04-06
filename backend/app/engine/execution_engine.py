"""Execution engine: runs a strategy against the simulated market."""

from __future__ import annotations

from datetime import datetime

from app.engine.matching_engine import MatchingEngine
from app.engine.market_simulator import MarketSimulator
from app.models.orders import Order, Side, OrderType
from app.models.fills import Fill
from app.models.book import BookSnapshot
from app.strategies.base import (
    BaseStrategy, StrategyAction, ActionType, ExecutionState,
)
from app.core.events import SimulationEvent, EventType
from app.core.logging import logger
from app.services.supervisor_service import SupervisorService


class ExecutionEngine:
    """
    Orchestrates a single execution run:
    1. Initializes the book
    2. At each step, advances the market, then asks the strategy for actions
    3. Executes strategy actions against the book
    4. Tracks child orders and fills
    5. Monitors health via SupervisorService
    """

    def __init__(
        self,
        engine: MatchingEngine,
        market: MarketSimulator,
        strategy: BaseStrategy,
        parent_side: Side,
        parent_quantity: int,
        horizon_steps: int,
    ) -> None:
        self.engine = engine
        self.market = market
        self.strategy = strategy
        self.parent_side = parent_side
        self.parent_quantity = parent_quantity
        self.horizon_steps = horizon_steps

        # State tracking
        self.filled_quantity: int = 0
        self.child_fills: list[Fill] = []
        self.child_orders: list[Order] = []
        self.active_child_ids: set[str] = set()
        self.benchmark_price: float = 0.0
        self.event_log: list[SimulationEvent] = []
        self._recent_fill_window: list[int] = []  # steps of recent fills

        # Supervisor agent
        self.supervisor = SupervisorService()

    def run(self) -> list[SimulationEvent]:
        """Execute the full simulation loop. Returns complete event log."""
        # Initialize
        init_events = self.market.initialize_book(step=0)
        self.event_log.extend(init_events)

        snap = self.engine.snapshot()
        self.benchmark_price = snap.mid_price or self.market.reference_price

        self.event_log.append(SimulationEvent(
            timestamp=datetime.utcnow(),
            step=0,
            event_type=EventType.SIMULATION_STARTED,
            data={
                "parent_side": self.parent_side.value,
                "parent_quantity": self.parent_quantity,
                "horizon_steps": self.horizon_steps,
                "strategy": self.strategy.name,
                "benchmark_price": self.benchmark_price,
            },
        ))

        # Main loop
        for step in range(1, self.horizon_steps + 1):
            if self.filled_quantity >= self.parent_quantity:
                break

            step_events = self._run_step(step)
            self.event_log.extend(step_events)

        # Completion
        self.event_log.append(SimulationEvent(
            timestamp=datetime.utcnow(),
            step=self.horizon_steps,
            event_type=EventType.SIMULATION_COMPLETED,
            data={
                "filled_quantity": self.filled_quantity,
                "remaining_quantity": self.parent_quantity - self.filled_quantity,
                "num_child_orders": len(self.child_orders),
                "num_fills": len(self.child_fills),
            },
        ))

        return self.event_log

    def run_step(self, step: int) -> list[SimulationEvent]:
        """Run a single step and return events (for streaming)."""
        if self.filled_quantity >= self.parent_quantity:
            return []
        events = self._run_step(step)
        self.event_log.extend(events)
        return events

    def _run_step(self, step: int) -> list[SimulationEvent]:
        events: list[SimulationEvent] = []

        # 1. Market activity
        market_events = self.market.step(step)
        events.extend(market_events)

        # 2. Check if any active child orders filled from market activity
        self._reconcile_fills(step)

        # 3. Get execution state
        state = self._build_state(step)

        # 4. Ask strategy for actions
        actions = self.strategy.on_step(state)

        # 5. Execute actions
        for action in actions:
            action_events = self._execute_action(action, step, state)
            events.extend(action_events)

        # 6. Book snapshot
        snap = self.engine.snapshot(depth=5)
        events.append(SimulationEvent(
            timestamp=datetime.utcnow(),
            step=step,
            event_type=EventType.BOOK_SNAPSHOT,
            data=snap.model_dump(),
        ))

        # 7. Supervisor health check (emit alerts as events)
        state_after = self._build_state(step)
        health = self.supervisor.evaluate(state_after)
        for alert in health.active_alerts:
            events.append(SimulationEvent(
                timestamp=datetime.utcnow(),
                step=step,
                event_type=EventType.SUPERVISOR_ALERT,
                data=alert.to_dict(),
            ))

        # 8. Emit health status event
        events.append(SimulationEvent(
            timestamp=datetime.utcnow(),
            step=step,
            event_type=EventType.HEALTH_STATUS,
            data=health.to_dict(),
        ))

        return events

    def _build_state(self, step: int) -> ExecutionState:
        snap = self.engine.snapshot(depth=5)
        avg_price = self._avg_execution_price()

        # Slippage in bps
        if self.benchmark_price > 0 and avg_price > 0:
            if self.parent_side == Side.BUY:
                slippage = (avg_price - self.benchmark_price) / self.benchmark_price * 10000
            else:
                slippage = (self.benchmark_price - avg_price) / self.benchmark_price * 10000
        else:
            slippage = 0.0

        # Recent fills in last 10 steps
        recent = sum(1 for s in self._recent_fill_window if s >= step - 10)

        return ExecutionState(
            step=step,
            total_steps=self.horizon_steps,
            parent_side=self.parent_side,
            parent_quantity=self.parent_quantity,
            filled_quantity=self.filled_quantity,
            remaining_quantity=self.parent_quantity - self.filled_quantity,
            benchmark_price=self.benchmark_price,
            avg_execution_price=avg_price,
            book_snapshot=snap,
            active_child_order_ids=list(self.active_child_ids),
            recent_fills_count=recent,
            slippage_bps=round(slippage, 2),
            total_market_volume=self.engine.total_market_volume,
        )

    def _execute_action(self, action: StrategyAction, step: int, state: ExecutionState | None = None) -> list[SimulationEvent]:
        events: list[SimulationEvent] = []

        # Build strategy decision event data
        decision_data: dict = {
            "action": action.action_type.value,
            "side": action.side.value if action.side else None,
            "price": action.price,
            "quantity": action.quantity,
            "reason": action.reason,
        }

        # Include rationale from adaptive agent if available
        from app.strategies.adaptive_agent import AdaptiveAgent
        if isinstance(self.strategy, AdaptiveAgent) and self.strategy.last_rationale:
            rationale = self.strategy.last_rationale
            decision_data["rationale"] = rationale.to_dict()
            decision_data["aggression_score"] = self.strategy.last_aggression
            decision_data["regime"] = self.strategy.last_regime

        # Log strategy decision
        events.append(SimulationEvent(
            timestamp=datetime.utcnow(),
            step=step,
            event_type=EventType.STRATEGY_DECISION,
            data=decision_data,
        ))

        if action.action_type == ActionType.WAIT:
            return events

        if action.action_type == ActionType.CANCEL:
            if action.order_id_to_cancel:
                success, cancel_events = self.engine.cancel_order(
                    action.order_id_to_cancel, step)
                events.extend(cancel_events)
                if success:
                    self.active_child_ids.discard(action.order_id_to_cancel)
            return events

        if action.action_type in (ActionType.PLACE_LIMIT, ActionType.PLACE_MARKET):
            qty = min(action.quantity, self.parent_quantity - self.filled_quantity)
            if qty <= 0:
                return events

            order_type = (OrderType.LIMIT if action.action_type == ActionType.PLACE_LIMIT
                          else OrderType.MARKET)
            order = Order(
                side=action.side or self.parent_side,
                order_type=order_type,
                price=action.price,
                quantity=qty,
                is_child_order=True,
                parent_strategy=self.strategy.name,
            )
            self.child_orders.append(order)

            fills, order_events = self.engine.submit_order(order, step)
            events.extend(order_events)

            # Process child fills
            child_fills = [f for f in fills if f.order_id == order.order_id]
            for f in child_fills:
                self.child_fills.append(f)
                self.filled_quantity += f.quantity
                self._recent_fill_window.append(step)
                self.strategy.on_fill(
                    self._build_state(step), f.price, f.quantity)

                events.append(SimulationEvent(
                    timestamp=datetime.utcnow(),
                    step=step,
                    event_type=EventType.CHILD_ORDER_FILLED,
                    data={
                        "order_id": order.order_id,
                        "fill_price": f.price,
                        "fill_quantity": f.quantity,
                        "cumulative_filled": self.filled_quantity,
                        "remaining": self.parent_quantity - self.filled_quantity,
                    },
                ))

            # Track resting order
            if order.remaining > 0 and order_type == OrderType.LIMIT:
                self.active_child_ids.add(order.order_id)

        return events

    def _reconcile_fills(self, step: int) -> None:
        """Check if market activity filled any of our resting child orders."""
        filled_ids = set()
        for oid in self.active_child_ids:
            for fill in self.engine.all_fills:
                if fill.order_id == oid and fill.is_child_fill and fill not in self.child_fills:
                    self.child_fills.append(fill)
                    self.filled_quantity += fill.quantity
                    self._recent_fill_window.append(step)
                    filled_ids.add(oid)

        # Remove fully filled orders from active set
        for oid in filled_ids:
            order = self.engine.book._orders.get(oid)
            if order is None or order.remaining == 0:
                self.active_child_ids.discard(oid)

    def _avg_execution_price(self) -> float:
        if not self.child_fills:
            return 0.0
        total_cost = sum(f.price * f.quantity for f in self.child_fills)
        total_qty = sum(f.quantity for f in self.child_fills)
        return round(total_cost / total_qty, 6) if total_qty > 0 else 0.0
