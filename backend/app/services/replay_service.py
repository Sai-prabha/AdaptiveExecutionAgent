"""Replay service for completed simulation runs."""

from __future__ import annotations

from app.core.events import SimulationEvent, EventType
from app.storage.repositories import RunRepository


class ReplayService:
    """Provides structured replay data from a completed run's event log."""

    def __init__(self, repo: RunRepository | None = None) -> None:
        self.repo = repo or RunRepository()

    def get_replay_data(self, run_id: str) -> dict:
        """Return the full event log grouped by step for frontend replay."""
        events = self.repo.load_events(run_id)
        if not events:
            return {"run_id": run_id, "steps": [], "total_steps": 0}

        # Group events by step
        steps_map: dict[int, list[dict]] = {}
        for event in events:
            step = event.step
            if step not in steps_map:
                steps_map[step] = []
            steps_map[step].append(event.model_dump(mode="json"))

        # Build ordered step list
        sorted_steps = sorted(steps_map.keys())
        step_list = []
        for s in sorted_steps:
            step_list.append({
                "step": s,
                "events": steps_map[s],
            })

        return {
            "run_id": run_id,
            "steps": step_list,
            "total_steps": sorted_steps[-1] if sorted_steps else 0,
        }

    def get_events_by_type(self, run_id: str, event_type: EventType) -> list[dict]:
        """Filter events by type — useful for getting just fills, snapshots, etc."""
        events = self.repo.load_events(run_id)
        return [e.model_dump(mode="json") for e in events if e.event_type == event_type]
