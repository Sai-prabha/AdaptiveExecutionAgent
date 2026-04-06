"""Base strategy interface for execution algorithms."""

from __future__ import annotations

import enum
from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.models.orders import Side
from app.models.book import BookSnapshot


class ActionType(str, enum.Enum):
    PLACE_LIMIT = "place_limit"
    PLACE_MARKET = "place_market"
    CANCEL = "cancel"
    AMEND = "amend"
    WAIT = "wait"


@dataclass
class StrategyAction:
    """A decision returned by a strategy at each step."""

    action_type: ActionType
    side: Side | None = None
    price: float | None = None
    quantity: int = 0
    order_id_to_cancel: str | None = None
    order_id_to_amend: str | None = None
    new_price: float | None = None
    reason: str = ""


@dataclass
class ExecutionState:
    """Snapshot of execution progress passed to the strategy."""

    step: int
    total_steps: int
    parent_side: Side
    parent_quantity: int
    filled_quantity: int
    remaining_quantity: int
    benchmark_price: float
    avg_execution_price: float
    book_snapshot: BookSnapshot
    active_child_order_ids: list[str]
    recent_fills_count: int
    slippage_bps: float
    total_market_volume: int

    @property
    def fill_pct(self) -> float:
        return (self.filled_quantity / self.parent_quantity * 100) if self.parent_quantity > 0 else 0

    @property
    def time_remaining_pct(self) -> float:
        return max(0, (self.total_steps - self.step) / self.total_steps * 100) if self.total_steps > 0 else 0

    @property
    def urgency(self) -> float:
        """0 to 1 urgency score: high when lots to fill and little time."""
        time_frac = self.step / max(self.total_steps, 1)
        fill_frac = self.filled_quantity / max(self.parent_quantity, 1)
        behind = max(0, time_frac - fill_frac)
        return min(1.0, behind * 2 + (time_frac ** 2) * 0.5)


class BaseStrategy(ABC):
    """Interface that all execution strategies must implement."""

    name: str = "base"

    @abstractmethod
    def on_step(self, state: ExecutionState) -> list[StrategyAction]:
        """Return zero or more actions for this simulation step."""
        ...

    def on_fill(self, state: ExecutionState, fill_price: float, fill_qty: int) -> None:
        """Optional callback when a child order fills."""
        pass

    def reset(self) -> None:
        """Reset internal state for a new run."""
        pass
