"""Tests for comparison and experiment services."""

import pytest
from app.services.simulation_service import SimulationService
from app.services.comparison_service import ComparisonService
from app.services.experiment_service import ExperimentService, ExperimentConfig
from app.models.run import SimulationConfig
from app.storage.repositories import RunRepository
from pathlib import Path
import tempfile


@pytest.fixture
def temp_repo():
    with tempfile.TemporaryDirectory() as d:
        yield RunRepository(base_dir=Path(d))


@pytest.fixture
def sim_service(temp_repo):
    return SimulationService(temp_repo)


class TestComparisonService:
    def test_compare_two_runs(self, sim_service, temp_repo):
        # Run two strategies
        c1 = SimulationConfig(side="buy", parent_quantity=200, horizon_steps=50, strategy="twap", scenario_name="calm", seed=42)
        c2 = SimulationConfig(side="buy", parent_quantity=200, horizon_steps=50, strategy="adaptive", scenario_name="calm", seed=42)

        r1, _ = sim_service.run_simulation(c1)
        r2, _ = sim_service.run_simulation(c2)

        comp = ComparisonService(temp_repo)
        result = comp.compare_runs([r1.run_id, r2.run_id])

        assert len(result.runs) == 2
        assert len(result.metric_comparisons) > 0
        assert len(result.summary) > 0

        # Each metric comparison should have both run IDs
        for mc in result.metric_comparisons:
            assert r1.run_id in mc.values
            assert r2.run_id in mc.values

    def test_compare_with_win_matrix(self, sim_service, temp_repo):
        c1 = SimulationConfig(side="buy", parent_quantity=200, horizon_steps=50, strategy="twap", scenario_name="calm", seed=42)
        c2 = SimulationConfig(side="buy", parent_quantity=200, horizon_steps=50, strategy="vwap", scenario_name="calm", seed=42)

        r1, _ = sim_service.run_simulation(c1)
        r2, _ = sim_service.run_simulation(c2)

        comp = ComparisonService(temp_repo)
        result = comp.compare_runs([r1.run_id, r2.run_id])

        assert "twap" in result.win_matrix or "vwap" in result.win_matrix

    def test_serialization(self, sim_service, temp_repo):
        c1 = SimulationConfig(side="buy", parent_quantity=200, horizon_steps=50, strategy="twap", scenario_name="calm", seed=42)
        r1, _ = sim_service.run_simulation(c1)

        comp = ComparisonService(temp_repo)
        result = comp.compare_runs([r1.run_id])
        d = result.to_dict()
        assert "runs" in d
        assert "summary" in d


class TestExperimentService:
    def test_small_experiment(self, temp_repo):
        exp = ExperimentService(temp_repo)
        config = ExperimentConfig(
            side="buy",
            parent_quantity=200,
            horizon_steps=50,
            strategies=["twap", "adaptive"],
            scenarios=["calm"],
            seeds=[42, 43],
        )
        result = exp.run_experiment(config)

        assert result.total_runs == 4  # 2 strategies × 1 scenario × 2 seeds
        assert result.completed_runs == 4
        assert result.failed_runs == 0
        assert "twap" in result.strategy_results
        assert "adaptive" in result.strategy_results

        # Check aggregates
        twap_agg = result.strategy_results["twap"]
        assert twap_agg.run_count == 2
        assert "slippage_bps" in twap_agg.aggregates
        slip = twap_agg.aggregates["slippage_bps"]
        assert slip.count == 2
        assert slip.min <= slip.mean <= slip.max

    def test_win_rates(self, temp_repo):
        exp = ExperimentService(temp_repo)
        config = ExperimentConfig(
            side="buy",
            parent_quantity=200,
            horizon_steps=50,
            strategies=["twap", "adaptive"],
            scenarios=["calm"],
            seeds=[42, 43, 44],
        )
        result = exp.run_experiment(config)
        assert len(result.win_rates) > 0

        for wr in result.win_rates:
            assert wr.a_wins + wr.b_wins + wr.ties == wr.total
            assert 0 <= wr.a_win_pct <= 100

    def test_experiment_summary(self, temp_repo):
        exp = ExperimentService(temp_repo)
        config = ExperimentConfig(
            side="buy",
            parent_quantity=200,
            horizon_steps=50,
            strategies=["twap", "vwap"],
            scenarios=["calm"],
            seeds=[42],
        )
        result = exp.run_experiment(config)
        assert len(result.summary) > 0
        assert "Experiment completed" in result.summary

    def test_serialization(self, temp_repo):
        exp = ExperimentService(temp_repo)
        config = ExperimentConfig(
            side="buy", parent_quantity=200, horizon_steps=50,
            strategies=["twap"], scenarios=["calm"], seeds=[42],
        )
        result = exp.run_experiment(config)
        d = result.to_dict()
        assert "experiment_id" in d
        assert "strategy_results" in d
        assert "win_rates" in d
