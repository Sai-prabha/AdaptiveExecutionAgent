"""Replay API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.services.replay_service import ReplayService
from app.core.events import EventType

router = APIRouter(prefix="/api", tags=["replay"])

replay_service = ReplayService()


@router.get("/simulations/{run_id}/replay")
async def get_replay(run_id: str):
    """Get full replay data for a completed run."""
    data = replay_service.get_replay_data(run_id)
    if not data["steps"]:
        raise HTTPException(status_code=404, detail=f"No replay data for run {run_id}")
    return data


@router.get("/simulations/{run_id}/fills")
async def get_fills(run_id: str):
    """Get all child order fills for a run."""
    fills = replay_service.get_events_by_type(run_id, EventType.CHILD_ORDER_FILLED)
    if not fills:
        # Try TRADE events with is_child_fill
        fills = replay_service.get_events_by_type(run_id, EventType.TRADE)
        fills = [f for f in fills if f.get("data", {}).get("is_child_fill")]
    return fills


@router.get("/simulations/{run_id}/decisions")
async def get_decisions(run_id: str):
    """Get all strategy decisions for a run."""
    return replay_service.get_events_by_type(run_id, EventType.STRATEGY_DECISION)
