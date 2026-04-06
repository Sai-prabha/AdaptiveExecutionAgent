"""Run history and scenario endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from app.storage.repositories import RunRepository
from app.storage.scenarios import SCENARIOS

router = APIRouter(prefix="/api", tags=["runs"])

repo = RunRepository()


@router.get("/runs")
async def list_runs():
    """List all previous simulation runs."""
    runs = repo.list_runs()
    result = []
    for run in runs:
        metrics = repo.load_metrics(run.run_id)
        result.append({
            "run": run.model_dump(mode="json"),
            "metrics_summary": {
                "avg_execution_price": metrics.average_execution_price,
                "fill_completion_pct": metrics.fill_completion_pct,
                "slippage_bps": metrics.slippage_bps,
                "implementation_shortfall_bps": metrics.implementation_shortfall_bps,
            } if metrics else None,
        })
    return result


@router.get("/scenarios")
async def list_scenarios():
    """List available market scenarios."""
    return {name: sc.model_dump() for name, sc in SCENARIOS.items()}
