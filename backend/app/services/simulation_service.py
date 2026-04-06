"""Simulation orchestration service."""

from __future__ import annotations

import random
from datetime import datetime

from app.engine.matching_engine import MatchingEngine
from app.engine.market_simulator import MarketSimulator
from app.engine.execution_engine import ExecutionEngine
from app.models.orders import Side
from app.models.run import SimulationConfig, SimulationRun, RunStatus
from app.models.metrics import ExecutionMetrics
from app.strategies.base import BaseStrategy
from app.strategies.twap import TWAPStrategy
from app.strategies.vwap import VWAPStrategy
from app.strategies.adaptive_agent import AdaptiveAgent
from app.services.metrics_service import compute_metrics
from app.storage.scenarios import get_scenario
from app.storage.repositories import RunRepository
from app.core.events import SimulationEvent
from app.core.logging import logger


def create_strategy(name: str) -> BaseStrategy:
    strategies = {
        "twap": TWAPStrategy,
        "vwap": VWAPStrategy,
        "adaptive": AdaptiveAgent,
    }
    cls = strategies.get(name)
    if cls is None:
        raise ValueError(f"Unknown strategy '{name}'. Available: {list(strategies.keys())}")
    return cls()


class SimulationService:
    """Runs and persists simulation executions."""

    def __init__(self, repo: RunRepository | None = None) -> None:
        self.repo = repo or RunRepository()

    def run_simulation(self, config: SimulationConfig) -> tuple[SimulationRun, ExecutionMetrics]:
        """Execute a full simulation synchronously. Returns run record and metrics."""

        # Create run record
        run = SimulationRun(config=config)
        run.status = RunStatus.RUNNING
        self.repo.save_run(run)

        try:
            scenario = get_scenario(config.scenario_name)
            rng = random.Random(config.seed)
            parent_side = Side.BUY if config.side == "buy" else Side.SELL

            # Build components
            engine = MatchingEngine()
            market = MarketSimulator(engine, scenario, rng)
            strategy = create_strategy(config.strategy)

            # Generate volume profile for VWAP
            volume_profile = market.generate_volume_profile(config.horizon_steps)
            if isinstance(strategy, VWAPStrategy):
                strategy.set_volume_profile(volume_profile)

            exec_engine = ExecutionEngine(
                engine=engine,
                market=market,
                strategy=strategy,
                parent_side=parent_side,
                parent_quantity=config.parent_quantity,
                horizon_steps=config.horizon_steps,
            )

            # Run
            events = exec_engine.run()

            # Compute metrics
            metrics = compute_metrics(
                benchmark_price=exec_engine.benchmark_price,
                parent_side=parent_side,
                parent_quantity=config.parent_quantity,
                child_fills=exec_engine.child_fills,
                event_log=events,
                total_market_volume=engine.total_market_volume,
                horizon_steps=config.horizon_steps,
            )

            # Persist
            run.status = RunStatus.COMPLETED
            run.completed_at = datetime.utcnow()
            self.repo.save_run(run)
            self.repo.save_metrics(run.run_id, metrics)
            self.repo.save_events(run.run_id, events)

            logger.info(f"Run {run.run_id} completed: {metrics.fill_completion_pct}% filled, "
                        f"IS={metrics.implementation_shortfall_bps:.1f}bps")

            return run, metrics

        except Exception as e:
            run.status = RunStatus.FAILED
            run.error = str(e)
            self.repo.save_run(run)
            logger.error(f"Run {run.run_id} failed: {e}")
            raise

    def create_streaming_engine(self, config: SimulationConfig) -> tuple[SimulationRun, ExecutionEngine, MatchingEngine]:
        """Create an execution engine for step-by-step streaming. Returns run, exec engine, matching engine."""
        run = SimulationRun(config=config)
        run.status = RunStatus.RUNNING
        self.repo.save_run(run)

        scenario = get_scenario(config.scenario_name)
        rng = random.Random(config.seed)
        parent_side = Side.BUY if config.side == "buy" else Side.SELL

        engine = MatchingEngine()
        market = MarketSimulator(engine, scenario, rng)
        strategy = create_strategy(config.strategy)

        volume_profile = market.generate_volume_profile(config.horizon_steps)
        if isinstance(strategy, VWAPStrategy):
            strategy.set_volume_profile(volume_profile)

        exec_engine = ExecutionEngine(
            engine=engine,
            market=market,
            strategy=strategy,
            parent_side=parent_side,
            parent_quantity=config.parent_quantity,
            horizon_steps=config.horizon_steps,
        )

        # Initialize book
        init_events = market.initialize_book(step=0)
        exec_engine.event_log.extend(init_events)
        snap = engine.snapshot()
        exec_engine.benchmark_price = snap.mid_price or market.reference_price

        return run, exec_engine, engine
