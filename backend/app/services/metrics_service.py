"""Compute professional execution quality metrics."""

from __future__ import annotations

from app.models.metrics import ExecutionMetrics
from app.models.orders import Side
from app.models.fills import Fill
from app.core.events import SimulationEvent, EventType


def compute_metrics(
    benchmark_price: float,
    parent_side: Side,
    parent_quantity: int,
    child_fills: list[Fill],
    event_log: list[SimulationEvent],
    total_market_volume: int,
    horizon_steps: int,
) -> ExecutionMetrics:
    """Compute all execution metrics from a completed run."""

    filled_qty = sum(f.quantity for f in child_fills)
    remaining_qty = parent_quantity - filled_qty
    fill_pct = (filled_qty / parent_quantity * 100) if parent_quantity > 0 else 0

    # Average execution price
    if filled_qty > 0:
        avg_price = sum(f.price * f.quantity for f in child_fills) / filled_qty
    else:
        avg_price = 0.0

    # Execution duration (steps between first and last fill)
    if child_fills:
        steps = [f.step for f in child_fills]
        duration = max(steps) - min(steps)
    else:
        duration = 0

    # Slippage: how much worse our avg price is vs benchmark
    if benchmark_price > 0 and avg_price > 0:
        if parent_side == Side.BUY:
            slippage_bps = (avg_price - benchmark_price) / benchmark_price * 10000
        else:
            slippage_bps = (benchmark_price - avg_price) / benchmark_price * 10000
    else:
        slippage_bps = 0.0

    # Implementation shortfall: total cost vs paper execution at benchmark
    if benchmark_price > 0 and filled_qty > 0:
        actual_cost = sum(f.price * f.quantity for f in child_fills)
        paper_cost = benchmark_price * filled_qty
        if parent_side == Side.BUY:
            is_bps = (actual_cost - paper_cost) / paper_cost * 10000
        else:
            is_bps = (paper_cost - actual_cost) / paper_cost * 10000
        # Add opportunity cost for unfilled
        if remaining_qty > 0:
            # Use last mid price from events as terminal price
            terminal_price = _get_terminal_mid_price(event_log, benchmark_price)
            if parent_side == Side.BUY:
                opp_cost = (terminal_price - benchmark_price) * remaining_qty
            else:
                opp_cost = (benchmark_price - terminal_price) * remaining_qty
            is_bps += opp_cost / (benchmark_price * parent_quantity) * 10000
    else:
        is_bps = 0.0

    # Participation rate
    participation = filled_qty / total_market_volume if total_market_volume > 0 else 0.0

    # Average spread paid
    avg_spread_bps = _compute_avg_spread_paid(child_fills, event_log, benchmark_price)

    # Market impact: drift in mid-price from start to end
    terminal_price = _get_terminal_mid_price(event_log, benchmark_price)
    if benchmark_price > 0:
        if parent_side == Side.BUY:
            impact_bps = (terminal_price - benchmark_price) / benchmark_price * 10000
        else:
            impact_bps = (benchmark_price - terminal_price) / benchmark_price * 10000
    else:
        impact_bps = 0.0

    # Market VWAP (all trades, not just ours)
    market_vwap = _compute_market_vwap(event_log)
    exec_vwap = avg_price

    return ExecutionMetrics(
        benchmark_price=round(benchmark_price, 6),
        average_execution_price=round(avg_price, 6),
        filled_quantity=filled_qty,
        remaining_quantity=remaining_qty,
        fill_completion_pct=round(fill_pct, 2),
        execution_duration_steps=duration,
        slippage_bps=round(slippage_bps, 2),
        implementation_shortfall_bps=round(is_bps, 2),
        participation_rate=round(participation, 4),
        num_child_orders=len(set(f.order_id for f in child_fills)),
        avg_spread_paid_bps=round(avg_spread_bps, 2),
        market_impact_bps=round(impact_bps, 2),
        vwap_market=round(market_vwap, 6),
        vwap_execution=round(exec_vwap, 6),
    )


def _get_terminal_mid_price(events: list[SimulationEvent], fallback: float) -> float:
    for event in reversed(events):
        if event.event_type == EventType.MARKET_TICK:
            mid = event.data.get("mid_price")
            if mid is not None:
                return mid
    return fallback


def _compute_market_vwap(events: list[SimulationEvent]) -> float:
    total_value = 0.0
    total_qty = 0
    for event in events:
        if event.event_type == EventType.TRADE:
            price = event.data.get("price", 0)
            qty = event.data.get("quantity", 0)
            if event.data.get("aggressor", False):
                total_value += price * qty
                total_qty += qty
    return total_value / total_qty if total_qty > 0 else 0.0


def _compute_avg_spread_paid(fills: list[Fill], events: list[SimulationEvent],
                              benchmark: float) -> float:
    """Estimate average spread cost in bps across child fills."""
    if not fills:
        return 0.0

    # Build step -> mid_price map
    mid_prices: dict[int, float] = {}
    for event in events:
        if event.event_type == EventType.MARKET_TICK:
            mid = event.data.get("mid_price")
            if mid:
                mid_prices[event.step] = mid

    total_spread_cost = 0.0
    count = 0
    for f in fills:
        mid = mid_prices.get(f.step, benchmark)
        if mid > 0:
            spread_cost = abs(f.price - mid) / mid * 10000
            total_spread_cost += spread_cost
            count += 1

    return total_spread_cost / count if count > 0 else 0.0
