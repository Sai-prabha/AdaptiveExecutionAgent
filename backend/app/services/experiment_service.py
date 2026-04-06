"""Experiment Service — batch execution across multiple seeds, strategies, scenarios.

Provides:
- Batch run orchestration
- Aggregate statistics (min, max, mean, median, stddev)
- Distribution analysis
- Win-rate comparisons
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from typing import Any
from datetime import datetime

from app.models.run import SimulationConfig
from app.models.metrics import ExecutionMetrics
from app.services.simulation_service import SimulationService
from app.storage.repositories import RunRepository
from app.core.logging import logger


@dataclass
class AggregateMetrics:
    """Statistical summary of a metric across multiple runs."""
    metric_name: str
    count: int
    mean: float
    median: float
    min: float
    max: float
    stddev: float
    values: list[float]

    def to_dict(self) -> dict[str, Any]:
        return {
            "metric_name": self.metric_name,
            "count": self.count,
            "mean": round(self.mean, 4),
            "median": round(self.median, 4),
            "min": round(self.min, 4),
            "max": round(self.max, 4),
            "stddev": round(self.stddev, 4),
            "values": [round(v, 4) for v in self.values],
        }


@dataclass
class StrategyAggregates:
    """Aggregated results for one strategy in an experiment."""
    strategy: str
    run_count: int
    run_ids: list[str]
    aggregates: dict[str, AggregateMetrics]

    def to_dict(self) -> dict[str, Any]:
        return {
            "strategy": self.strategy,
            "run_count": self.run_count,
            "run_ids": self.run_ids,
            "aggregates": {k: v.to_dict() for k, v in self.aggregates.items()},
        }


@dataclass
class WinRate:
    """Win-rate comparison between two strategies on a metric."""
    strategy_a: str
    strategy_b: str
    metric: str
    a_wins: int
    b_wins: int
    ties: int
    total: int
    a_win_pct: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "strategy_a": self.strategy_a,
            "strategy_b": self.strategy_b,
            "metric": self.metric,
            "a_wins": self.a_wins,
            "b_wins": self.b_wins,
            "ties": self.ties,
            "total": self.total,
            "a_win_pct": round(self.a_win_pct, 1),
        }


@dataclass
class ExperimentConfig:
    """Configuration for a batch experiment."""
    side: str = "buy"
    parent_quantity: int = 1000
    horizon_steps: int = 200
    strategies: list[str] = field(default_factory=lambda: ["twap", "vwap", "adaptive"])
    scenarios: list[str] = field(default_factory=lambda: ["calm"])
    seeds: list[int] = field(default_factory=lambda: list(range(42, 52)))

    def total_runs(self) -> int:
        return len(self.strategies) * len(self.scenarios) * len(self.seeds)


@dataclass
class ExperimentResult:
    """Complete experiment result with aggregates and comparisons."""
    experiment_id: str
    config: ExperimentConfig
    total_runs: int
    completed_runs: int
    failed_runs: int
    strategy_results: dict[str, StrategyAggregates]
    win_rates: list[WinRate]
    summary: str
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "experiment_id": self.experiment_id,
            "config": {
                "side": self.config.side,
                "parent_quantity": self.config.parent_quantity,
                "horizon_steps": self.config.horizon_steps,
                "strategies": self.config.strategies,
                "scenarios": self.config.scenarios,
                "seeds": self.config.seeds,
            },
            "total_runs": self.total_runs,
            "completed_runs": self.completed_runs,
            "failed_runs": self.failed_runs,
            "strategy_results": {k: v.to_dict() for k, v in self.strategy_results.items()},
            "win_rates": [w.to_dict() for w in self.win_rates],
            "summary": self.summary,
            "created_at": self.created_at,
        }


AGGREGATE_METRICS = [
    "slippage_bps", "implementation_shortfall_bps", "fill_completion_pct",
    "participation_rate", "avg_spread_paid_bps", "market_impact_bps",
    "num_child_orders",
]

LOWER_IS_BETTER = {
    "slippage_bps", "implementation_shortfall_bps", "avg_spread_paid_bps",
    "market_impact_bps", "participation_rate",
}


class ExperimentService:
    """Runs batch experiments and computes aggregate analytics."""

    def __init__(self, repo: RunRepository | None = None):
        self.repo = repo or RunRepository()
        self.sim_service = SimulationService(self.repo)

    def run_experiment(self, config: ExperimentConfig) -> ExperimentResult:
        """Execute a full batch experiment."""
        import uuid
        experiment_id = uuid.uuid4().hex[:10]

        # Run all combinations
        strategy_runs: dict[str, list[tuple[str, ExecutionMetrics]]] = {
            s: [] for s in config.strategies
        }
        completed = 0
        failed = 0

        for scenario in config.scenarios:
            for seed in config.seeds:
                for strategy in config.strategies:
                    sim_config = SimulationConfig(
                        side=config.side,
                        parent_quantity=config.parent_quantity,
                        horizon_steps=config.horizon_steps,
                        strategy=strategy,
                        scenario_name=scenario,
                        seed=seed,
                    )
                    try:
                        run, metrics = self.sim_service.run_simulation(sim_config)
                        strategy_runs[strategy].append((run.run_id, metrics))
                        completed += 1
                    except Exception as e:
                        logger.error(f"Experiment run failed: {strategy}/{scenario}/{seed}: {e}")
                        failed += 1

        # Compute aggregates per strategy
        strategy_results = {}
        for strategy, runs in strategy_runs.items():
            if not runs:
                continue
            strategy_results[strategy] = self._compute_aggregates(strategy, runs)

        # Compute win rates
        win_rates = self._compute_win_rates(strategy_runs, config)

        # Generate summary
        summary = self._generate_summary(strategy_results, win_rates, config)

        return ExperimentResult(
            experiment_id=experiment_id,
            config=config,
            total_runs=config.total_runs(),
            completed_runs=completed,
            failed_runs=failed,
            strategy_results=strategy_results,
            win_rates=win_rates,
            summary=summary,
            created_at=datetime.utcnow().isoformat(),
        )

    def _compute_aggregates(
        self, strategy: str, runs: list[tuple[str, ExecutionMetrics]]
    ) -> StrategyAggregates:
        """Compute aggregate statistics for a set of runs."""
        run_ids = [r[0] for r in runs]
        metrics_list = [r[1] for r in runs]

        aggregates: dict[str, AggregateMetrics] = {}
        for attr in AGGREGATE_METRICS:
            values = [getattr(m, attr) for m in metrics_list]
            if not values:
                continue

            aggregates[attr] = AggregateMetrics(
                metric_name=attr,
                count=len(values),
                mean=statistics.mean(values),
                median=statistics.median(values),
                min=min(values),
                max=max(values),
                stddev=statistics.stdev(values) if len(values) > 1 else 0.0,
                values=values,
            )

        return StrategyAggregates(
            strategy=strategy,
            run_count=len(runs),
            run_ids=run_ids,
            aggregates=aggregates,
        )

    def _compute_win_rates(
        self,
        strategy_runs: dict[str, list[tuple[str, ExecutionMetrics]]],
        config: ExperimentConfig,
    ) -> list[WinRate]:
        """Compute pairwise win rates on key metrics."""
        win_rates = []
        strategies = [s for s in config.strategies if s in strategy_runs and strategy_runs[s]]

        if len(strategies) < 2:
            return win_rates

        key_metrics = ["slippage_bps", "implementation_shortfall_bps", "fill_completion_pct"]

        for metric in key_metrics:
            is_lower_better = metric in LOWER_IS_BETTER

            for i, sa in enumerate(strategies):
                for sb in strategies[i + 1:]:
                    a_runs = strategy_runs[sa]
                    b_runs = strategy_runs[sb]

                    # Match by seed for fair comparison
                    a_wins = b_wins = ties = 0
                    min_len = min(len(a_runs), len(b_runs))

                    for idx in range(min_len):
                        a_val = getattr(a_runs[idx][1], metric)
                        b_val = getattr(b_runs[idx][1], metric)

                        if abs(a_val - b_val) < 0.01:
                            ties += 1
                        elif is_lower_better:
                            if a_val < b_val:
                                a_wins += 1
                            else:
                                b_wins += 1
                        else:
                            if a_val > b_val:
                                a_wins += 1
                            else:
                                b_wins += 1

                    total = a_wins + b_wins + ties
                    win_rates.append(WinRate(
                        strategy_a=sa,
                        strategy_b=sb,
                        metric=metric,
                        a_wins=a_wins,
                        b_wins=b_wins,
                        ties=ties,
                        total=total,
                        a_win_pct=(a_wins / total * 100) if total > 0 else 50.0,
                    ))

        return win_rates

    def _generate_summary(
        self,
        results: dict[str, StrategyAggregates],
        win_rates: list[WinRate],
        config: ExperimentConfig,
    ) -> str:
        """Generate a human-readable experiment summary."""
        names = {"twap": "TWAP", "vwap": "VWAP", "adaptive": "Adaptive Agent"}

        parts = []
        total = config.total_runs()
        parts.append(f"Experiment completed: {total} runs across {len(config.strategies)} strategies, "
                     f"{len(config.scenarios)} scenarios, {len(config.seeds)} seeds.")

        # Key metric comparisons
        for strategy, agg in results.items():
            name = names.get(strategy, strategy)
            is_agg = agg.aggregates.get("implementation_shortfall_bps")
            slip_agg = agg.aggregates.get("slippage_bps")
            if is_agg and slip_agg:
                parts.append(
                    f"{name}: mean IS {is_agg.mean:.1f}bps (σ={is_agg.stddev:.1f}), "
                    f"mean slippage {slip_agg.mean:+.1f}bps."
                )

        # Win rate highlights
        for wr in win_rates:
            if wr.metric == "implementation_shortfall_bps" and wr.total > 0:
                a_name = names.get(wr.strategy_a, wr.strategy_a)
                b_name = names.get(wr.strategy_b, wr.strategy_b)
                parts.append(
                    f"{a_name} beat {b_name} on impl. shortfall in "
                    f"{wr.a_win_pct:.0f}% of runs ({wr.a_wins}/{wr.total})."
                )

        return " ".join(parts)
