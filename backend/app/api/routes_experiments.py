"""Experiment and comparison API endpoints."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.services.experiment_service import ExperimentService, ExperimentConfig
from app.services.comparison_service import ComparisonService
from app.storage.repositories import RunRepository

router = APIRouter(prefix="/api", tags=["experiments"])

repo = RunRepository()
experiment_service = ExperimentService(repo)
comparison_service = ComparisonService(repo)


class ExperimentRequest(BaseModel):
    side: str = "buy"
    parent_quantity: int = 1000
    horizon_steps: int = 200
    strategies: list[str] = ["twap", "vwap", "adaptive"]
    scenarios: list[str] = ["calm"]
    seeds: list[int] = [42, 43, 44, 45, 46, 47, 48, 49, 50, 51]


@router.post("/experiments")
async def create_experiment(req: ExperimentRequest):
    """Run a batch experiment across multiple strategies, scenarios, and seeds."""
    config = ExperimentConfig(
        side=req.side,
        parent_quantity=req.parent_quantity,
        horizon_steps=req.horizon_steps,
        strategies=req.strategies,
        scenarios=req.scenarios,
        seeds=req.seeds,
    )

    if config.total_runs() > 100:
        raise HTTPException(
            status_code=400,
            detail=f"Experiment would require {config.total_runs()} runs. Maximum is 100.",
        )

    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(None, experiment_service.run_experiment, config)

    return result.to_dict()


@router.get("/comparisons")
async def compare_runs(
    run_ids: str = Query(None, description="Comma-separated run IDs"),
    scenario: str = Query(None, description="Filter by scenario"),
    seed: int = Query(None, description="Filter by seed"),
):
    """Compare metrics across runs."""
    if run_ids:
        ids = [r.strip() for r in run_ids.split(",") if r.strip()]
        result = comparison_service.compare_runs(ids)
    elif scenario or seed is not None:
        result = comparison_service.compare_strategies(scenario=scenario, seed=seed)
    else:
        raise HTTPException(
            status_code=400,
            detail="Provide either run_ids or scenario/seed filters",
        )

    return result.to_dict()


@router.get("/comparisons/strategies")
async def compare_strategies(
    scenario: str = Query("calm", description="Market scenario"),
    seed: int = Query(None, description="Optional seed filter"),
):
    """Compare all strategies for a given scenario."""
    result = comparison_service.compare_strategies(scenario=scenario, seed=seed)
    return result.to_dict()
