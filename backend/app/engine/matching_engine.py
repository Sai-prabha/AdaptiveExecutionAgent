"""Matching engine facade over the order book."""

from __future__ import annotations

from datetime import datetime

from app.engine.order_book import OrderBook
from app.models.orders import Order, Side, OrderType, OrderStatus
from app.models.fills import Fill
from app.models.book import BookSnapshot
from app.core.events import SimulationEvent, EventType


class MatchingEngine:
    """
    Wraps the OrderBook and produces a structured event stream
    for every operation.
    """

    def __init__(self) -> None:
        self.book = OrderBook()
        self.all_fills: list[Fill] = []
        self.total_market_volume: int = 0

    def submit_order(self, order: Order, step: int) -> tuple[list[Fill], list[SimulationEvent]]:
        """Submit an order, return fills and events."""
        events: list[SimulationEvent] = []
        now = datetime.utcnow()

        events.append(SimulationEvent(
            timestamp=now,
            step=step,
            event_type=EventType.ORDER_PLACED,
            data={
                "order_id": order.order_id,
                "side": order.side.value,
                "type": order.order_type.value,
                "price": order.price,
                "quantity": order.quantity,
                "is_child": order.is_child_order,
            },
        ))

        fills = self.book.submit_order(order, step)

        for f in fills:
            self.all_fills.append(f)
            # Count each trade once (aggressor side)
            if f.aggressor:
                self.total_market_volume += f.quantity

            events.append(SimulationEvent(
                timestamp=now,
                step=step,
                event_type=EventType.TRADE,
                data={
                    "fill_id": f.fill_id,
                    "order_id": f.order_id,
                    "side": f.side.value,
                    "price": f.price,
                    "quantity": f.quantity,
                    "aggressor": f.aggressor,
                    "is_child_fill": f.is_child_fill,
                },
            ))

        return fills, events

    def cancel_order(self, order_id: str, step: int) -> tuple[bool, list[SimulationEvent]]:
        events: list[SimulationEvent] = []
        success = self.book.cancel_order(order_id)
        if success:
            events.append(SimulationEvent(
                timestamp=datetime.utcnow(),
                step=step,
                event_type=EventType.ORDER_CANCELLED,
                data={"order_id": order_id},
            ))
        return success, events

    def snapshot(self, depth: int = 5) -> BookSnapshot:
        return self.book.snapshot(depth)
