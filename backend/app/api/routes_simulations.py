"""Simulation API endpoints."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from app.models.run import SimulationConfig, SimulationRun, RunStatus
from app.models.metrics import ExecutionMetrics
from app.models.orders import Side
from app.services.simulation_service import SimulationService
from app.services.metrics_service import compute_metrics
from app.storage.repositories import RunRepository
from app.core.events import EventType

router = APIRouter(prefix="/api", tags=["simulations"])

repo = RunRepository()
sim_service = SimulationService(repo)


class SimulationRequest(BaseModel):
    side: str = "buy"
    parent_quantity: int = 1000
    horizon_steps: int = 200
    strategy: str = "twap"
    scenario_name: str = "calm"
    seed: int = 42


class SimulationResponse(BaseModel):
    run: SimulationRun
    metrics: ExecutionMetrics


@router.post("/simulations", response_model=SimulationResponse)
async def create_simulation(req: SimulationRequest) -> SimulationResponse:
    """Run a simulation synchronously and return results."""
    config = SimulationConfig(**req.model_dump())

    # Run in thread pool to avoid blocking
    loop = asyncio.get_event_loop()
    run, metrics = await loop.run_in_executor(
        None, sim_service.run_simulation, config
    )

    return SimulationResponse(run=run, metrics=metrics)


@router.get("/simulations/{run_id}")
async def get_simulation(run_id: str):
    run = repo.load_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    return run


@router.get("/simulations/{run_id}/metrics")
async def get_metrics(run_id: str):
    metrics = repo.load_metrics(run_id)
    if not metrics:
        raise HTTPException(status_code=404, detail=f"Metrics for run {run_id} not found")
    return metrics


@router.websocket("/simulations/{run_id}/stream")
async def stream_simulation(websocket: WebSocket, run_id: str):
    """WebSocket endpoint for streaming live simulation events."""
    await websocket.accept()

    try:
        # Receive config from client
        data = await websocket.receive_text()
        req = SimulationRequest.model_validate_json(data)
        config = SimulationConfig(**req.model_dump())

        run, exec_engine, engine = sim_service.create_streaming_engine(config)
        parent_side = Side.BUY if config.side == "buy" else Side.SELL

        # Send initial state
        snap = engine.snapshot(depth=5)
        await websocket.send_json({
            "type": "init",
            "run_id": run.run_id,
            "benchmark_price": exec_engine.benchmark_price,
            "book_snapshot": snap.model_dump(),
        })

        # Step through simulation
        for step in range(1, config.horizon_steps + 1):
            if exec_engine.filled_quantity >= config.parent_quantity:
                break

            events = exec_engine.run_step(step)

            # Send step events
            event_data = []
            rationale_data = None
            health_data = None
            alerts_data = []

            for e in events:
                ed = e.model_dump(mode="json")
                event_data.append(ed)

                # Extract rationale from strategy decision
                if e.event_type == EventType.STRATEGY_DECISION:
                    if "rationale" in e.data:
                        rationale_data = e.data["rationale"]

                # Extract supervisor alerts
                if e.event_type == EventType.SUPERVISOR_ALERT:
                    alerts_data.append(e.data)

                # Extract health status
                if e.event_type == EventType.HEALTH_STATUS:
                    health_data = e.data

            snap = engine.snapshot(depth=5)

            msg = {
                "type": "step",
                "step": step,
                "events": event_data,
                "book_snapshot": snap.model_dump(),
                "filled_quantity": exec_engine.filled_quantity,
                "remaining_quantity": config.parent_quantity - exec_engine.filled_quantity,
                "avg_execution_price": exec_engine._avg_execution_price(),
            }

            # Attach rationale and health data
            if rationale_data:
                msg["rationale"] = rationale_data
            if health_data:
                msg["health"] = health_data
            if alerts_data:
                msg["alerts"] = alerts_data

            await websocket.send_json(msg)

            # Small delay for visual effect
            await asyncio.sleep(0.03)

        # Compute final metrics
        metrics = compute_metrics(
            benchmark_price=exec_engine.benchmark_price,
            parent_side=parent_side,
            parent_quantity=config.parent_quantity,
            child_fills=exec_engine.child_fills,
            event_log=exec_engine.event_log,
            total_market_volume=engine.total_market_volume,
            horizon_steps=config.horizon_steps,
        )

        # Persist
        run.status = RunStatus.COMPLETED
        run.completed_at = datetime.utcnow()
        repo.save_run(run)
        repo.save_metrics(run.run_id, metrics)
        repo.save_events(run.run_id, exec_engine.event_log)

        await websocket.send_json({
            "type": "completed",
            "run_id": run.run_id,
            "metrics": metrics.model_dump(),
        })

    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass
