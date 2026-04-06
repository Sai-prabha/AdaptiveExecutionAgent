"""Comparison Service — side-by-side strategy and run comparison.

Provides structured comparison data across multiple runs:
- Metric-by-metric comparison
- Win/loss tracking
- Aggregate statistics
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.models.metrics import ExecutionMetrics
from app.models.run import SimulationRun
from app.storage.repositories import RunRepository


@dataclass
class RunComparisonEntry:
    """A single run's data for comparison."""
    run_id: str
    strategy: str
    scenario: str
    seed: int
    metrics: ExecutionMetrics

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "strategy": self.strategy,
            "scenario": self.scenario,
            "seed": self.seed,
            "metrics": self.metrics.model_dump(),
        }


@dataclass
class MetricComparison:
    """Comparison of a single metric across runs."""
    metric_name: str
    values: dict[str, float]  # run_id -> value
    best_run_id: str
    worst_run_id: str
    spread: float  # max - min

    def to_dict(self) -> dict[str, Any]:
        return {
            "metric_name": self.metric_name,
            "values": self.values,
            "best_run_id": self.best_run_id,
            "worst_run_id": self.worst_run_id,
            "spread": round(self.spread, 4),
        }


@dataclass
class ComparisonResult:
    """Full comparison result."""
    runs: list[RunComparisonEntry]
    metric_comparisons: list[MetricComparison]
    win_matrix: dict[str, dict[str, int]]  # strategy -> {wins, losses, ties}
    summary: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "runs": [r.to_dict() for r in self.runs],
            "metric_comparisons": [m.to_dict() for m in self.metric_comparisons],
            "win_matrix": self.win_matrix,
            "summary": self.summary,
        }


# Metrics where lower is better (for buy side; sell is inverted where needed)
LOWER_IS_BETTER = {
    "slippage_bps", "implementation_shortfall_bps", "avg_spread_paid_bps",
    "market_impact_bps", "participation_rate",
}
HIGHER_IS_BETTER = {"fill_completion_pct"}

COMPARISON_METRICS = [
    ("benchmark_price", "Benchmark Price", "price"),
    ("average_execution_price", "Avg Execution Price", "price"),
    ("fill_completion_pct", "Fill Completion %", "pct"),
    ("slippage_bps", "Slippage (bps)", "bps"),
    ("implementation_shortfall_bps", "Impl. Shortfall (bps)", "bps"),
    ("participation_rate", "Participation Rate", "rate"),
    ("num_child_orders", "Child Orders", "count"),
    ("avg_spread_paid_bps", "Avg Spread Paid (bps)", "bps"),
    ("market_impact_bps", "Market Impact (bps)", "bps"),
    ("vwap_market", "Market VWAP", "price"),
    ("vwap_execution", "Execution VWAP", "price"),
]


class ComparisonService:
    """Generates structured comparisons between runs."""

    def __init__(self, repo: RunRepository | None = None):
        self.repo = repo or RunRepository()

    def compare_runs(self, run_ids: list[str]) -> ComparisonResult:
        """Compare metrics across specified runs."""
        entries: list[RunComparisonEntry] = []

        for rid in run_ids:
            run = self.repo.load_run(rid)
            metrics = self.repo.load_metrics(rid)
            if run and metrics:
                entries.append(RunComparisonEntry(
                    run_id=rid,
                    strategy=run.config.strategy,
                    scenario=run.config.scenario_name,
                    seed=run.config.seed,
                    metrics=metrics,
                ))

        if not entries:
            return ComparisonResult(runs=[], metric_comparisons=[], win_matrix={}, summary="No runs found.")

        # Compare each metric
        metric_comparisons = []
        for attr, label, fmt in COMPARISON_METRICS:
            values = {}
            for e in entries:
                val = getattr(e.metrics, attr, None)
                if val is not None:
                    values[e.run_id] = val

            if not values:
                continue

            is_lower_better = attr in LOWER_IS_BETTER
            is_higher_better = attr in HIGHER_IS_BETTER

            if is_lower_better:
                best_id = min(values, key=lambda k: values[k])
                worst_id = max(values, key=lambda k: values[k])
            elif is_higher_better:
                best_id = max(values, key=lambda k: values[k])
                worst_id = min(values, key=lambda k: values[k])
            else:
                # Neutral metric — just pick min/max
                best_id = min(values, key=lambda k: values[k])
                worst_id = max(values, key=lambda k: values[k])

            spread = max(values.values()) - min(values.values())
            metric_comparisons.append(MetricComparison(
                metric_name=attr,
                values=values,
                best_run_id=best_id,
                worst_run_id=worst_id,
                spread=spread,
            ))

        # Win matrix (on key metrics)
        win_matrix = self._compute_win_matrix(entries)

        # Summary
        summary = self._generate_summary(entries, metric_comparisons, win_matrix)

        return ComparisonResult(
            runs=entries,
            metric_comparisons=metric_comparisons,
            win_matrix=win_matrix,
            summary=summary,
        )

    def compare_strategies(
        self,
        scenario: str | None = None,
        seed: int | None = None,
    ) -> ComparisonResult:
        """Compare all strategies for a given scenario/seed combination."""
        all_runs = self.repo.list_runs()
        run_ids = []
        for run in all_runs:
            if run.status.value != "completed":
                continue
            if scenario and run.config.scenario_name != scenario:
                continue
            if seed is not None and run.config.seed != seed:
                continue
            run_ids.append(run.run_id)

        return self.compare_runs(run_ids)

    def _compute_win_matrix(self, entries: list[RunComparisonEntry]) -> dict:
        """Compute pairwise win/loss on key metrics."""
        key_metrics = ["slippage_bps", "implementation_shortfall_bps", "fill_completion_pct"]
        strategy_wins: dict[str, dict[str, int]] = {}

        strategies = set(e.strategy for e in entries)
        for s in strategies:
            strategy_wins[s] = {"wins": 0, "losses": 0, "ties": 0}

        for attr in key_metrics:
            is_lower_better = attr in LOWER_IS_BETTER
            values = [(e.strategy, getattr(e.metrics, attr)) for e in entries]

            if len(values) < 2:
                continue

            if is_lower_better:
                best_val = min(v[1] for v in values)
                worst_val = max(v[1] for v in values)
            else:
                best_val = max(v[1] for v in values)
                worst_val = min(v[1] for v in values)

            for strategy, val in values:
                if val == best_val and best_val != worst_val:
                    strategy_wins[strategy]["wins"] += 1
                elif val == worst_val and best_val != worst_val:
                    strategy_wins[strategy]["losses"] += 1
                else:
                    strategy_wins[strategy]["ties"] += 1

        return strategy_wins

    def _generate_summary(
        self,
        entries: list[RunComparisonEntry],
        comparisons: list[MetricComparison],
        win_matrix: dict,
    ) -> str:
        if len(entries) < 2:
            return "Need at least 2 runs for meaningful comparison."

        strategies = list(set(e.strategy for e in entries))
        strategy_names = {"twap": "TWAP", "vwap": "VWAP", "adaptive": "Adaptive Agent"}

        # Find best strategy by wins
        if win_matrix:
            best_strategy = max(win_matrix, key=lambda s: win_matrix[s].get("wins", 0))
            best_wins = win_matrix[best_strategy]["wins"]
            best_name = strategy_names.get(best_strategy, best_strategy)

            # Get the IS comparison
            is_comp = next((c for c in comparisons if c.metric_name == "implementation_shortfall_bps"), None)
            if is_comp:
                best_is = is_comp.values.get(is_comp.best_run_id, 0)
                worst_is = is_comp.values.get(is_comp.worst_run_id, 0)
                return (
                    f"{best_name} leads with {best_wins} metric wins. "
                    f"Implementation shortfall ranges from {best_is:.1f}bps to {worst_is:.1f}bps "
                    f"across compared runs (spread: {is_comp.spread:.1f}bps)."
                )

            return f"{best_name} leads with {best_wins} metric wins across key execution quality metrics."

        return f"Compared {len(entries)} runs across {len(strategies)} strategies."
