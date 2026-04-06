"""Tests for the analyst service."""

import pytest
from app.models.metrics import ExecutionMetrics
from app.models.run import SimulationConfig
from app.services.analyst_service import generate_analyst_summary, AnalystSummary


def _make_metrics(**overrides) -> ExecutionMetrics:
    defaults = {
        "benchmark_price": 100.0,
        "average_execution_price": 100.03,
        "filled_quantity": 1000,
        "remaining_quantity": 0,
        "fill_completion_pct": 100.0,
        "execution_duration_steps": 180,
        "slippage_bps": 3.0,
        "implementation_shortfall_bps": 2.5,
        "participation_rate": 0.15,
        "num_child_orders": 20,
        "avg_spread_paid_bps": 2.0,
        "market_impact_bps": 1.5,
        "vwap_market": 100.02,
        "vwap_execution": 100.03,
    }
    defaults.update(overrides)
    return ExecutionMetrics(**defaults)


def _make_config(**overrides) -> SimulationConfig:
    defaults = {
        "side": "buy",
        "parent_quantity": 1000,
        "horizon_steps": 200,
        "strategy": "adaptive",
        "scenario_name": "calm",
        "seed": 42,
    }
    defaults.update(overrides)
    return SimulationConfig(**defaults)


class TestAnalystSummary:
    def test_excellent_execution(self):
        metrics = _make_metrics(slippage_bps=1.0, implementation_shortfall_bps=0.5)
        config = _make_config()
        summary = generate_analyst_summary(metrics, config)
        assert isinstance(summary, AnalystSummary)
        assert summary.quality_grade == "excellent"
        assert summary.quality_score > 85
        assert len(summary.headline) > 0
        assert "excellent" in summary.headline.lower() or "Adaptive" in summary.headline

    def test_poor_execution(self):
        metrics = _make_metrics(
            slippage_bps=25.0,
            implementation_shortfall_bps=30.0,
            fill_completion_pct=80.0,
            remaining_quantity=200,
        )
        summary = generate_analyst_summary(metrics, _make_config())
        assert summary.quality_grade == "poor"
        assert summary.quality_score < 50

    def test_has_drivers(self):
        summary = generate_analyst_summary(_make_metrics(), _make_config())
        assert len(summary.execution_drivers) >= 2
        assert all(isinstance(d, str) for d in summary.execution_drivers)

    def test_has_recommendations(self):
        # High slippage should produce recommendations
        metrics = _make_metrics(slippage_bps=15.0)
        summary = generate_analyst_summary(metrics, _make_config())
        assert len(summary.recommendations) >= 1

    def test_has_risk_events(self):
        summary = generate_analyst_summary(_make_metrics(), _make_config())
        assert len(summary.risk_events) >= 1  # at least "no significant risks"

    def test_decision_patterns_with_events(self):
        events = [
            {"event_type": "strategy_decision", "step": 10, "data": {"action": "place_limit", "reason": "neutral_at_touch"}},
            {"event_type": "strategy_decision", "step": 20, "data": {"action": "place_limit", "reason": "passive_behind_touch"}},
            {"event_type": "strategy_decision", "step": 30, "data": {"action": "wait", "reason": "cooldown"}},
            {"event_type": "strategy_decision", "step": 40, "data": {"action": "place_market", "reason": "aggressive_market"}},
            {"event_type": "child_order_filled", "step": 15, "data": {"fill_quantity": 50}},
        ]
        summary = generate_analyst_summary(_make_metrics(), _make_config(), events=events)
        assert len(summary.decision_patterns) >= 1

    def test_insights_for_low_slippage(self):
        metrics = _make_metrics(slippage_bps=0.5)
        summary = generate_analyst_summary(metrics, _make_config())
        has_positive = any(i.severity == "positive" for i in summary.insights)
        assert has_positive

    def test_vwap_comparison_driver(self):
        metrics = _make_metrics(vwap_execution=99.95, vwap_market=100.05)
        summary = generate_analyst_summary(metrics, _make_config())
        has_vwap = any("VWAP" in d for d in summary.execution_drivers)
        assert has_vwap

    def test_quality_score_range(self):
        # Extreme cases
        excellent = _make_metrics(slippage_bps=-5.0, implementation_shortfall_bps=-2.0)
        terrible = _make_metrics(slippage_bps=50.0, implementation_shortfall_bps=50.0, fill_completion_pct=50.0)
        s1 = generate_analyst_summary(excellent, _make_config())
        s2 = generate_analyst_summary(terrible, _make_config())
        assert 0 <= s1.quality_score <= 100
        assert 0 <= s2.quality_score <= 100
        assert s1.quality_score > s2.quality_score

    def test_serialization(self):
        summary = generate_analyst_summary(_make_metrics(), _make_config())
        d = summary.to_dict()
        assert "headline" in d
        assert "quality_grade" in d
        assert "insights" in d
        assert all("title" in i for i in d["insights"])
