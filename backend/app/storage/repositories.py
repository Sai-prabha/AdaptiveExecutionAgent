"""File-based persistence for simulation runs."""

from __future__ import annotations

import json
from pathlib import Path

from app.core.config import settings
from app.models.run import SimulationRun
from app.models.metrics import ExecutionMetrics
from app.core.events import SimulationEvent


class RunRepository:
    """Stores and retrieves simulation runs as JSON files."""

    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir or settings.runs_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _run_dir(self, run_id: str) -> Path:
        d = self.base_dir / run_id
        d.mkdir(parents=True, exist_ok=True)
        return d

    def save_run(self, run: SimulationRun) -> None:
        path = self._run_dir(run.run_id) / "run.json"
        path.write_text(run.model_dump_json(indent=2))

    def load_run(self, run_id: str) -> SimulationRun | None:
        path = self._run_dir(run_id) / "run.json"
        if not path.exists():
            return None
        return SimulationRun.model_validate_json(path.read_text())

    def save_metrics(self, run_id: str, metrics: ExecutionMetrics) -> None:
        path = self._run_dir(run_id) / "metrics.json"
        path.write_text(metrics.model_dump_json(indent=2))

    def load_metrics(self, run_id: str) -> ExecutionMetrics | None:
        path = self._run_dir(run_id) / "metrics.json"
        if not path.exists():
            return None
        return ExecutionMetrics.model_validate_json(path.read_text())

    def save_events(self, run_id: str, events: list[SimulationEvent]) -> None:
        path = self._run_dir(run_id) / "events.jsonl"
        with path.open("w") as f:
            for event in events:
                f.write(event.model_dump_json() + "\n")

    def load_events(self, run_id: str) -> list[SimulationEvent]:
        path = self._run_dir(run_id) / "events.jsonl"
        if not path.exists():
            return []
        events = []
        for line in path.read_text().strip().split("\n"):
            if line:
                events.append(SimulationEvent.model_validate_json(line))
        return events

    def list_runs(self) -> list[SimulationRun]:
        runs = []
        if not self.base_dir.exists():
            return runs
        for d in sorted(self.base_dir.iterdir(), reverse=True):
            run_file = d / "run.json"
            if run_file.exists():
                runs.append(SimulationRun.model_validate_json(run_file.read_text()))
        return runs
