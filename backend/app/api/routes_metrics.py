"""Metrics comparison endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.storage.repositories import RunRepository

router = APIRouter(prefix="/api", tags=["metrics"])

repo = RunRepository()


@router.get("/compare")
async def compare_runs(run_ids: str = Query(..., description="Comma-separated run IDs")):
    """Compare metrics across multiple runs."""
    ids = [r.strip() for r in run_ids.split(",") if r.strip()]
    results = []

    for rid in ids:
        run = repo.load_run(rid)
        metrics = repo.load_metrics(rid)
        if run and metrics:
            results.append({
                "run_id": rid,
                "strategy": run.config.strategy,
                "scenario": run.config.scenario_name,
                "seed": run.config.seed,
                "metrics": metrics.model_dump(),
            })

    if not results:
        raise HTTPException(status_code=404, detail="No matching runs found")

    return results
