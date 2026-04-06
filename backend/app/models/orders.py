"""Order domain models."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class Side(str, enum.Enum):
    BUY = "buy"
    SELL = "sell"


class OrderType(str, enum.Enum):
    LIMIT = "limit"
    MARKET = "market"


class OrderStatus(str, enum.Enum):
    PENDING = "pending"
    ACTIVE = "active"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    CANCELLED = "cancelled"


class Order(BaseModel):
    """Represents an order in the limit order book."""

    order_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    side: Side
    order_type: OrderType
    price: float | None = None  # None for market orders
    quantity: int
    filled_quantity: int = 0
    status: OrderStatus = OrderStatus.PENDING
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    is_child_order: bool = False
    parent_strategy: str | None = None

    @property
    def remaining(self) -> int:
        return self.quantity - self.filled_quantity

    @property
    def is_complete(self) -> bool:
        return self.status in (OrderStatus.FILLED, OrderStatus.CANCELLED)

    model_config = {"frozen": False}
