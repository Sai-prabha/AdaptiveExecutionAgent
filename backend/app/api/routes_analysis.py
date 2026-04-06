"""Analysis API endpoints — analyst summaries, rationale, supervisor alerts, annotations."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.storage.repositories import RunRepository
from app.services.analyst_service import generate_analyst_summary
from app.services.rationale_service import generate_rationale_from_events
from app.services.supervisor_service import evaluate_from_events
from app.core.events import EventType

router = APIRouter(prefix="/api", tags=["analysis"])

repo = RunRepository()


@router.get("/runs/{run_id}/analysis")
async def get_run_analysis(run_id: str):
    """Get comprehensive analyst summary for a completed run."""
    run = repo.load_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    metrics = repo.load_metrics(run_id)
    if not metrics:
        raise HTTPException(status_code=404, detail=f"Metrics for run {run_id} not found")

    events = repo.load_events(run_id)
    event_dicts = [e.model_dump(mode="json") for e in events]

    # Get supervisor alerts from events
    alerts = [
        e.data for e in events
        if e.event_type == EventType.SUPERVISOR_ALERT
    ]

    summary = generate_analyst_summary(
        metrics=metrics,
        config=run.config,
        events=event_dicts,
        alerts=alerts,
    )

    return summary.to_dict()


@router.get("/runs/{run_id}/rationale")
async def get_run_rationale(run_id: str):
    """Get decision rationale for all strategy decisions in a run."""
    run = repo.load_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    events = repo.load_events(run_id)
    event_dicts = [e.model_dump(mode="json") for e in events]

    rationales = generate_rationale_from_events(
        events=event_dicts,
        parent_side=run.config.side,
        parent_quantity=run.config.parent_quantity,
        horizon_steps=run.config.horizon_steps,
    )

    return {"run_id": run_id, "rationales": rationales}


@router.get("/runs/{run_id}/alerts")
async def get_run_alerts(run_id: str):
    """Get all supervisor alerts for a run."""
    run = repo.load_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    events = repo.load_events(run_id)

    # Extract alerts from events
    alerts = [
        {**e.data, "step": e.step}
        for e in events
        if e.event_type == EventType.SUPERVISOR_ALERT
    ]

    # If no embedded alerts (old runs), compute post-hoc
    if not alerts:
        event_dicts = [e.model_dump(mode="json") for e in events]
        alerts = evaluate_from_events(
            events=event_dicts,
            parent_side=run.config.side,
            parent_quantity=run.config.parent_quantity,
            horizon_steps=run.config.horizon_steps,
        )

    return {"run_id": run_id, "alerts": alerts}


@router.get("/runs/{run_id}/annotations")
async def get_run_annotations(run_id: str):
    """Get annotated events for replay — key moments during execution."""
    run = repo.load_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    events = repo.load_events(run_id)
    annotations = []

    for evt in events:
        annotation = None

        if evt.event_type == EventType.SUPERVISOR_ALERT:
            annotation = {
                "step": evt.step,
                "type": "alert",
                "severity": evt.data.get("severity", "info"),
                "label": evt.data.get("alert_type", "alert"),
                "description": evt.data.get("message", ""),
            }

        elif evt.event_type == EventType.STRATEGY_DECISION:
            reason = evt.data.get("reason", "")
            regime = evt.data.get("regime", "")

            # Only annotate significant decisions
            if reason in ("deadline_sweep", "aggressive_cross_spread", "aggressive_market") or \
               "high_urgency" in reason:
                annotation = {
                    "step": evt.step,
                    "type": "decision",
                    "severity": "warning" if "urgency" in reason or "deadline" in reason else "info",
                    "label": reason,
                    "description": evt.data.get("rationale", {}).get("summary", reason),
                }

        elif evt.event_type == EventType.CHILD_ORDER_FILLED:
            fill_qty = evt.data.get("fill_quantity", 0)
            cum = evt.data.get("cumulative_filled", 0)
            # Only annotate large fills
            if fill_qty > run.config.parent_quantity * 0.1:
                annotation = {
                    "step": evt.step,
                    "type": "fill",
                    "severity": "positive",
                    "label": f"Major fill: {fill_qty} units",
                    "description": f"Filled {fill_qty} units at {evt.data.get('fill_price', 0):.4f}. "
                                  f"Cumulative: {cum}/{run.config.parent_quantity}",
                }

        if annotation:
            annotations.append(annotation)

    return {"run_id": run_id, "annotations": annotations}
