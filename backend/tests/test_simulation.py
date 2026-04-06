"""Integration test: deterministic simulation runs."""

import pytest
from app.services.simulation_service import SimulationService
from app.models.run import SimulationConfig
from app.storage.repositories import RunRepository
from pathlib import Path
import tempfile


@pytest.fixture
def service(tmp_path):
    repo = RunRepository(base_dir=tmp_path / "runs")
    return SimulationService(repo)


class TestDeterministicRuns:
    """Runs with the same seed must produce identical results."""

    def test_twap_deterministic(self, service):
        config = SimulationConfig(
            side="buy", parent_quantity=500, horizon_steps=100,
            strategy="twap", scenario_name="calm", seed=12345,
        )
        _, m1 = service.run_simulation(config)
        _, m2 = service.run_simulation(config)

        assert m1.average_execution_price == m2.average_execution_price
        assert m1.filled_quantity == m2.filled_quantity
        assert m1.implementation_shortfall_bps == m2.implementation_shortfall_bps

    def test_vwap_deterministic(self, service):
        config = SimulationConfig(
            side="sell", parent_quantity=500, horizon_steps=100,
            strategy="vwap", scenario_name="calm", seed=99,
        )
        _, m1 = service.run_simulation(config)
        _, m2 = service.run_simulation(config)

        assert m1.average_execution_price == m2.average_execution_price
        assert m1.filled_quantity == m2.filled_quantity

    def test_adaptive_deterministic(self, service):
        config = SimulationConfig(
            side="buy", parent_quantity=500, horizon_steps=100,
            strategy="adaptive", scenario_name="volatile", seed=42,
        )
        _, m1 = service.run_simulation(config)
        _, m2 = service.run_simulation(config)

        assert m1.average_execution_price == m2.average_execution_price
        assert m1.filled_quantity == m2.filled_quantity


class TestSimulationCompleteness:
    """Verify simulations produce sensible results."""

    @pytest.mark.parametrize("strategy", ["twap", "vwap", "adaptive"])
    def test_fills_nonzero(self, service, strategy):
        config = SimulationConfig(
            side="buy", parent_quantity=200, horizon_steps=200,
            strategy=strategy, scenario_name="calm", seed=42,
        )
        _, metrics = service.run_simulation(config)
        assert metrics.filled_quantity > 0
        assert metrics.average_execution_price > 0

    @pytest.mark.parametrize("scenario", ["calm", "volatile", "thin"])
    def test_all_scenarios(self, service, scenario):
        config = SimulationConfig(
            side="buy", parent_quantity=200, horizon_steps=200,
            strategy="adaptive", scenario_name=scenario, seed=42,
        )
        _, metrics = service.run_simulation(config)
        assert metrics.filled_quantity > 0
