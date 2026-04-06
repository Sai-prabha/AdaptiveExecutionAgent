"""Analyst Agent — generates post-run diagnostics and recommendations.

Produces structured analyst-style summaries grounded in actual run metrics:
- Headline result
- What drove execution quality
- Major execution risks
- Key decision patterns
- Suggested tuning actions
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.models.metrics import ExecutionMetrics
from app.models.run import SimulationConfig
from app.core.events import SimulationEvent, EventType


@dataclass
class AnalystInsight:
    """A single insight from the analyst."""
    category: str  # "performance", "risk", "pattern", "recommendation"
    severity: str  # "positive", "neutral", "negative"
    title: str
    detail: str
    metric_refs: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "category": self.category,
            "severity": self.severity,
            "title": self.title,
            "detail": self.detail,
            "metric_refs": self.metric_refs,
        }


@dataclass
class AnalystSummary:
    """Complete post-run analyst report."""
    headline: str
    quality_grade: str  # "excellent", "good", "fair", "poor"
    quality_score: float  # 0-100
    execution_drivers: list[str]
    risk_events: list[str]
    decision_patterns: list[str]
    insights: list[AnalystInsight] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "headline": self.headline,
            "quality_grade": self.quality_grade,
            "quality_score": round(self.quality_score, 1),
            "execution_drivers": self.execution_drivers,
            "risk_events": self.risk_events,
            "decision_patterns": self.decision_patterns,
            "insights": [i.to_dict() for i in self.insights],
            "recommendations": self.recommendations,
        }


def generate_analyst_summary(
    metrics: ExecutionMetrics,
    config: SimulationConfig,
    events: list[SimulationEvent] | list[dict] | None = None,
    alerts: list[dict] | None = None,
) -> AnalystSummary:
    """Generate a comprehensive analyst summary from run results."""

    # Parse events for decision pattern analysis
    decision_counts, fill_count, total_events = _analyze_events(events or [])

    # Compute quality score
    quality_score = _compute_quality_score(metrics)
    quality_grade = _grade(quality_score)

    # Generate headline
    headline = _generate_headline(metrics, config, quality_grade)

    # Execution drivers
    drivers = _analyze_drivers(metrics, config, decision_counts)

    # Risk events
    risk_events = _analyze_risks(metrics, config, alerts or [])

    # Decision patterns
    patterns = _analyze_decision_patterns(metrics, config, decision_counts, fill_count)

    # Insights
    insights = _generate_insights(metrics, config, decision_counts, fill_count)

    # Recommendations
    recommendations = _generate_recommendations(metrics, config, decision_counts)

    return AnalystSummary(
        headline=headline,
        quality_grade=quality_grade,
        quality_score=quality_score,
        execution_drivers=drivers,
        risk_events=risk_events,
        decision_patterns=patterns,
        insights=insights,
        recommendations=recommendations,
    )


def _analyze_events(events) -> tuple[dict[str, int], int, int]:
    """Count decisions by type and total fills from events."""
    decision_counts: dict[str, int] = {}
    fill_count = 0
    total = 0

    for evt in events:
        total += 1
        if isinstance(evt, dict):
            etype = evt.get("event_type", "")
            data = evt.get("data", {})
        else:
            etype = evt.event_type.value if hasattr(evt.event_type, 'value') else str(evt.event_type)
            data = evt.data

        if etype == "strategy_decision":
            action = data.get("action", "unknown")
            reason = data.get("reason", "")
            decision_counts[action] = decision_counts.get(action, 0) + 1

            # Track specific reasons
            if reason:
                key = f"reason:{reason}"
                decision_counts[key] = decision_counts.get(key, 0) + 1

        if etype == "child_order_filled":
            fill_count += 1

    return decision_counts, fill_count, total


def _compute_quality_score(m: ExecutionMetrics) -> float:
    """0-100 score based on execution quality metrics."""
    score = 100.0

    # Slippage penalty (major factor)
    if m.slippage_bps > 0:
        score -= min(30, m.slippage_bps * 2)
    else:
        score += min(10, abs(m.slippage_bps))  # bonus for beating benchmark

    # Implementation shortfall penalty
    if m.implementation_shortfall_bps > 0:
        score -= min(25, m.implementation_shortfall_bps * 1.5)

    # Fill completion bonus/penalty
    if m.fill_completion_pct < 100:
        score -= (100 - m.fill_completion_pct) * 0.5

    # Spread paid penalty
    score -= min(10, m.avg_spread_paid_bps * 0.5)

    # Market impact penalty
    if m.market_impact_bps > 0:
        score -= min(15, m.market_impact_bps)

    # Participation rate: moderate is good, extreme is bad
    participation_pct = m.participation_rate * 100
    if participation_pct > 40:
        score -= (participation_pct - 40) * 0.5
    elif participation_pct > 25:
        score -= (participation_pct - 25) * 0.2

    return max(0, min(100, score))


def _grade(score: float) -> str:
    if score >= 85:
        return "excellent"
    if score >= 70:
        return "good"
    if score >= 50:
        return "fair"
    return "poor"


def _generate_headline(m: ExecutionMetrics, config: SimulationConfig, grade: str) -> str:
    strategy_name = {"twap": "TWAP", "vwap": "VWAP", "adaptive": "Adaptive Agent"}.get(config.strategy, config.strategy)

    if grade == "excellent":
        return (
            f"{strategy_name} achieved excellent execution: "
            f"{m.slippage_bps:+.1f}bps slippage, {m.fill_completion_pct:.0f}% fill rate, "
            f"{m.implementation_shortfall_bps:.1f}bps implementation shortfall."
        )
    if grade == "good":
        return (
            f"{strategy_name} delivered solid execution with "
            f"{m.slippage_bps:+.1f}bps slippage and {m.fill_completion_pct:.0f}% fill completion."
        )
    if grade == "fair":
        worst_metric = "slippage" if abs(m.slippage_bps) > abs(m.implementation_shortfall_bps) else "implementation shortfall"
        return (
            f"{strategy_name} execution was mixed — "
            f"{worst_metric} at {max(abs(m.slippage_bps), abs(m.implementation_shortfall_bps)):.1f}bps "
            f"but achieved {m.fill_completion_pct:.0f}% fill."
        )
    return (
        f"{strategy_name} underperformed: "
        f"{m.slippage_bps:+.1f}bps slippage, {m.implementation_shortfall_bps:.1f}bps shortfall, "
        f"{m.fill_completion_pct:.0f}% filled."
    )


def _analyze_drivers(m: ExecutionMetrics, config: SimulationConfig, decisions: dict[str, int]) -> list[str]:
    drivers = []

    # Fill rate driver
    if m.fill_completion_pct >= 99:
        drivers.append("Full execution achieved — all parent order quantity was filled within the horizon.")
    elif m.fill_completion_pct >= 90:
        drivers.append(f"Near-complete execution at {m.fill_completion_pct:.1f}% — minor residual driven by timing constraints.")
    else:
        drivers.append(f"Incomplete execution ({m.fill_completion_pct:.1f}%) — insufficient aggression or liquidity to complete within window.")

    # VWAP comparison
    if m.vwap_execution > 0 and m.vwap_market > 0:
        vwap_diff = (m.vwap_execution - m.vwap_market) / m.vwap_market * 10000
        direction = "above" if vwap_diff > 0 else "below"
        if config.side == "buy":
            quality = "adversely" if vwap_diff > 0 else "favorably"
        else:
            quality = "favorably" if vwap_diff > 0 else "adversely"
        drivers.append(
            f"Execution VWAP was {abs(vwap_diff):.1f}bps {direction} market VWAP, "
            f"pricing {quality} relative to overall market activity."
        )

    # Spread cost
    if m.avg_spread_paid_bps > 8:
        drivers.append(
            f"Spread costs were elevated at {m.avg_spread_paid_bps:.1f}bps avg, "
            f"likely from aggressive crossing or wide market conditions."
        )
    elif m.avg_spread_paid_bps < 3:
        drivers.append(
            f"Spread costs were minimal ({m.avg_spread_paid_bps:.1f}bps avg), "
            f"indicating effective passive execution or tight market."
        )

    # Market impact
    if m.market_impact_bps > 5:
        drivers.append(
            f"Market impact measured at {m.market_impact_bps:.1f}bps — "
            f"our execution moved the reference price adversely."
        )
    elif m.market_impact_bps < -2:
        drivers.append(
            f"Market moved favorably ({m.market_impact_bps:+.1f}bps impact) — "
            f"natural price movement benefited execution."
        )

    return drivers


def _analyze_risks(m: ExecutionMetrics, config: SimulationConfig, alerts: list[dict]) -> list[str]:
    risks = []

    # Summarize alert counts
    alert_types: dict[str, int] = {}
    for a in alerts:
        atype = a.get("alert_type", "unknown")
        alert_types[atype] = alert_types.get(atype, 0) + 1

    if alert_types.get("behind_schedule", 0) > 0:
        risks.append(f"Behind-schedule alerts fired {alert_types['behind_schedule']} times during execution.")
    if alert_types.get("spread_blowout", 0) > 0:
        risks.append(f"Spread blowout detected {alert_types['spread_blowout']} times — elevated crossing costs.")
    if alert_types.get("deadline_pressure", 0) > 0:
        risks.append(f"Deadline pressure alerts: {alert_types['deadline_pressure']} — forced aggressive execution near end.")

    # Participation risk
    if m.participation_rate > 0.3:
        risks.append(
            f"Participation rate of {m.participation_rate:.0%} is elevated — "
            f"increased visibility and potential market impact."
        )

    # Slippage risk
    if m.slippage_bps > 10:
        risks.append(f"Slippage of {m.slippage_bps:.1f}bps exceeded typical threshold.")

    if not risks:
        risks.append("No significant risk events detected during execution.")

    return risks


def _analyze_decision_patterns(
    m: ExecutionMetrics, config: SimulationConfig,
    decisions: dict[str, int], fill_count: int,
) -> list[str]:
    patterns = []
    total_decisions = sum(v for k, v in decisions.items() if not k.startswith("reason:"))

    if total_decisions == 0:
        return ["No decision data available for pattern analysis."]

    # Action distribution
    place_limit = decisions.get("place_limit", 0)
    place_market = decisions.get("place_market", 0)
    wait_count = decisions.get("wait", 0)
    cancel_count = decisions.get("cancel", 0)

    if place_limit > 0 or place_market > 0:
        total_orders = place_limit + place_market
        limit_pct = place_limit / total_orders * 100 if total_orders > 0 else 0
        patterns.append(
            f"Order mix: {place_limit} limit / {place_market} market orders ({limit_pct:.0f}% passive). "
            f"{cancel_count} cancellations, {wait_count} waits."
        )

    # Aggression patterns
    aggressive_reasons = sum(v for k, v in decisions.items() if k.startswith("reason:aggressive"))
    passive_reasons = sum(v for k, v in decisions.items() if k.startswith("reason:passive"))
    urgency_reasons = sum(v for k, v in decisions.items() if k.startswith("reason:high_urgency"))

    if aggressive_reasons > passive_reasons * 2:
        patterns.append("Strategy favored aggressive execution — consistent crossing of the spread.")
    elif passive_reasons > aggressive_reasons * 2:
        patterns.append("Strategy favored passive execution — patient limit placement behind the touch.")
    else:
        patterns.append("Strategy balanced passive and aggressive modes based on market conditions.")

    if urgency_reasons > 0:
        patterns.append(f"Urgency override triggered {urgency_reasons} times, forcing market orders.")

    # Fill efficiency
    if fill_count > 0 and total_orders > 0:
        fills_per_order = fill_count / total_orders
        patterns.append(f"Fill efficiency: {fills_per_order:.1f} fills per order placed.")

    return patterns


def _generate_insights(
    m: ExecutionMetrics, config: SimulationConfig,
    decisions: dict[str, int], fill_count: int,
) -> list[AnalystInsight]:
    insights = []

    # Best/worst metric
    if m.slippage_bps < 2:
        insights.append(AnalystInsight(
            category="performance", severity="positive",
            title="Low Slippage Execution",
            detail=f"Slippage of {m.slippage_bps:+.1f}bps demonstrates effective price improvement relative to arrival benchmark.",
            metric_refs=["slippage_bps"],
        ))
    elif m.slippage_bps > 10:
        insights.append(AnalystInsight(
            category="performance", severity="negative",
            title="Elevated Slippage",
            detail=f"Slippage of {m.slippage_bps:+.1f}bps indicates adverse execution — prices moved away from benchmark during execution.",
            metric_refs=["slippage_bps"],
        ))

    # Shortfall analysis
    if m.implementation_shortfall_bps > 5 and m.remaining_quantity > 0:
        opp_cost_note = " (includes opportunity cost of unfilled quantity)" if m.remaining_quantity > 0 else ""
        insights.append(AnalystInsight(
            category="performance", severity="negative",
            title="Implementation Shortfall",
            detail=f"Total shortfall of {m.implementation_shortfall_bps:.1f}bps{opp_cost_note}. "
                   f"Consider more aggressive early execution to reduce timing risk.",
            metric_refs=["implementation_shortfall_bps", "remaining_quantity"],
        ))

    # Participation insight
    if m.participation_rate > 0.25:
        insights.append(AnalystInsight(
            category="risk", severity="negative",
            title="High Market Footprint",
            detail=f"Participation rate of {m.participation_rate:.0%} means our orders represent a significant "
                   f"share of market volume. This increases information leakage risk.",
            metric_refs=["participation_rate"],
        ))

    # Spread efficiency
    if m.avg_spread_paid_bps < 3 and config.strategy == "adaptive":
        insights.append(AnalystInsight(
            category="performance", severity="positive",
            title="Efficient Spread Management",
            detail=f"Average spread paid of {m.avg_spread_paid_bps:.1f}bps shows the adaptive agent "
                   f"effectively timed passive placements to minimize crossing costs.",
            metric_refs=["avg_spread_paid_bps"],
        ))

    # VWAP relative performance
    if m.vwap_execution > 0 and m.vwap_market > 0:
        vwap_diff = (m.vwap_execution - m.vwap_market) / m.vwap_market * 10000
        if config.side == "buy" and vwap_diff < -2:
            insights.append(AnalystInsight(
                category="performance", severity="positive",
                title="Beat Market VWAP",
                detail=f"Execution VWAP was {abs(vwap_diff):.1f}bps below market VWAP — "
                       f"achieved better prices than the volume-weighted market average.",
                metric_refs=["vwap_execution", "vwap_market"],
            ))

    return insights


def _generate_recommendations(
    m: ExecutionMetrics, config: SimulationConfig,
    decisions: dict[str, int],
) -> list[str]:
    recs = []

    # Slippage-based recommendations
    if m.slippage_bps > 10:
        aggressive_count = sum(v for k, v in decisions.items() if k.startswith("reason:aggressive"))
        if aggressive_count > 5:
            recs.append(
                f"High slippage ({m.slippage_bps:.1f}bps) correlates with {aggressive_count} aggressive orders. "
                f"Consider raising the aggression threshold to reduce spread crossing."
            )
        else:
            recs.append(
                f"Slippage of {m.slippage_bps:.1f}bps may be driven by adverse price movement. "
                f"Consider earlier execution or tighter participation limits."
            )

    # Fill completion recommendations
    if m.fill_completion_pct < 95:
        recs.append(
            f"Fill rate of {m.fill_completion_pct:.1f}% indicates insufficient aggression near deadline. "
            f"Consider lowering the urgency threshold to trigger earlier aggressive execution."
        )

    # Spread cost recommendations
    if m.avg_spread_paid_bps > 8:
        recs.append(
            f"Average spread paid of {m.avg_spread_paid_bps:.1f}bps is elevated. "
            f"Consider increasing passive placement ratio or using tighter repricing tolerance."
        )

    # Participation recommendations
    if m.participation_rate > 0.3:
        recs.append(
            f"Participation rate of {m.participation_rate:.0%} is high. "
            f"Consider extending the execution horizon or reducing max slice size."
        )

    # Impact recommendations
    if m.market_impact_bps > 5:
        recs.append(
            f"Market impact of {m.market_impact_bps:.1f}bps suggests our execution moved the price. "
            f"Consider reducing order size or increasing patience between orders."
        )

    if not recs:
        recs.append("Execution quality is strong. No tuning adjustments recommended for current conditions.")

    return recs
