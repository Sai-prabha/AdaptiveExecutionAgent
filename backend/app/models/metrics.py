"""Execution quality metrics."""

from __future__ import annotations

from pydantic import BaseModel


class ExecutionMetrics(BaseModel):
    """Professional execution analytics computed after a run."""

    benchmark_price: float  # mid-price at parent order arrival
    average_execution_price: float
    filled_quantity: int
    remaining_quantity: int
    fill_completion_pct: float  # 0-100
    execution_duration_steps: int
    slippage_bps: float  # basis points vs benchmark
    implementation_shortfall_bps: float
    participation_rate: float  # child volume / total market volume
    num_child_orders: int
    avg_spread_paid_bps: float
    market_impact_bps: float  # mid-price drift attributed to our execution
    vwap_market: float  # market VWAP over the horizon
    vwap_execution: float  # our VWAP
