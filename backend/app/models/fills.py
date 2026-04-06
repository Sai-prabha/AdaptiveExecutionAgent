"""Fill / trade domain models."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.orders import Side


class Fill(BaseModel):
    """A single executed trade."""

    fill_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    order_id: str
    side: Side
    price: float
    quantity: int
    timestamp: datetime
    step: int
    is_child_fill: bool = False
    aggressor: bool = False  # True if this fill came from a marketable order
