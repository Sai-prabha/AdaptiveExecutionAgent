"""Simulation run and configuration models."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class RunStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class MarketScenario(BaseModel):
    """Configurable market scenario parameters."""

    name: str
    description: str = ""

    # Price
    initial_mid_price: float = 100.0
    tick_size: float = 0.01

    # Spread & depth
    initial_spread_ticks: int = 2
    book_depth_levels: int = 10
    base_level_quantity: int = 100

    # Volatility and flow
    volatility: float = 0.001  # per-step price drift sigma
    mean_reversion_strength: float = 0.05
    order_arrival_rate: float = 0.6  # probability of new order per step
    cancel_rate: float = 0.1
    aggressive_order_ratio: float = 0.3  # fraction of arriving orders that are marketable

    # Scenario-specific
    depth_replenish_rate: float = 0.4


class SimulationConfig(BaseModel):
    """User-specified simulation parameters."""

    side: str = "buy"  # buy or sell
    parent_quantity: int = 1000
    horizon_steps: int = 200
    strategy: str = "twap"  # twap, vwap, adaptive
    scenario_name: str = "calm"
    seed: int = 42


class SimulationRun(BaseModel):
    """Persisted record of a simulation run."""

    run_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    config: SimulationConfig
    status: RunStatus = RunStatus.PENDING
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: datetime | None = None
    error: str | None = None
