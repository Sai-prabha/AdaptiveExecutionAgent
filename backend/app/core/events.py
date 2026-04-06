"""Domain event definitions for the simulation event log."""

from __future__ import annotations

import enum
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class EventType(str, enum.Enum):
    # Order book events
    ORDER_PLACED = "order_placed"
    ORDER_CANCELLED = "order_cancelled"
    ORDER_AMENDED = "order_amended"
    TRADE = "trade"

    # Execution engine events
    CHILD_ORDER_SUBMITTED = "child_order_submitted"
    CHILD_ORDER_FILLED = "child_order_filled"
    CHILD_ORDER_PARTIALLY_FILLED = "child_order_partially_filled"
    CHILD_ORDER_CANCELLED = "child_order_cancelled"

    # Strategy events
    STRATEGY_DECISION = "strategy_decision"

    # Market events
    MARKET_TICK = "market_tick"
    BOOK_SNAPSHOT = "book_snapshot"

    # Supervisor events
    SUPERVISOR_ALERT = "supervisor_alert"
    HEALTH_STATUS = "health_status"

    # Simulation lifecycle
    SIMULATION_STARTED = "simulation_started"
    SIMULATION_COMPLETED = "simulation_completed"


class SimulationEvent(BaseModel):
    """Immutable event emitted during simulation."""

    timestamp: datetime
    step: int
    event_type: EventType
    data: dict[str, Any] = Field(default_factory=dict)

    model_config = {"frozen": True}
