"""Rationale engine — generates human-readable explanations for adaptive strategy decisions.

Each decision step produces a structured rationale that explains:
- What action was chosen
- Why it was chosen (which signals drove it)
- What alternatives were considered
- Key market/execution signals at the time
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.strategies.base import ExecutionState, StrategyAction, ActionType
from app.models.orders import Side


@dataclass
class DecisionSignals:
    """Snapshot of interpretable signals at a decision point."""

    step: int
    urgency: float
    spread_bps: float
    top_bid_depth: int
    top_ask_depth: int
    imbalance: float
    remaining_quantity: int
    fill_pct: float
    slippage_bps: float
    time_remaining_pct: float
    aggression_score: float
    regime: str  # "passive", "neutral", "aggressive", "override"
    consecutive_waits: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "step": self.step,
            "urgency": round(self.urgency, 3),
            "spread_bps": round(self.spread_bps, 2),
            "top_bid_depth": self.top_bid_depth,
            "top_ask_depth": self.top_ask_depth,
            "imbalance": round(self.imbalance, 3),
            "remaining_quantity": self.remaining_quantity,
            "fill_pct": round(self.fill_pct, 1),
            "slippage_bps": round(self.slippage_bps, 2),
            "time_remaining_pct": round(self.time_remaining_pct, 1),
            "aggression_score": round(self.aggression_score, 3),
            "regime": self.regime,
            "consecutive_waits": self.consecutive_waits,
        }


@dataclass
class DecisionRationale:
    """Human-readable rationale for a single strategy decision."""

    step: int
    action_type: str
    regime: str
    summary: str  # one-line human-readable explanation
    signals: DecisionSignals
    factors: list[str]  # contributing factor descriptions
    alternatives_rejected: list[str]  # why other actions weren't chosen

    def to_dict(self) -> dict[str, Any]:
        return {
            "step": self.step,
            "action_type": self.action_type,
            "regime": self.regime,
            "summary": self.summary,
            "signals": self.signals.to_dict(),
            "factors": self.factors,
            "alternatives_rejected": self.alternatives_rejected,
        }


def compute_signals(
    state: ExecutionState,
    aggression: float,
    regime: str,
    consecutive_waits: int,
) -> DecisionSignals:
    """Extract interpretable signals from execution state."""
    snap = state.book_snapshot
    spread_bps = 0.0
    if snap.spread is not None and snap.mid_price and snap.mid_price > 0:
        spread_bps = snap.spread / snap.mid_price * 10000

    return DecisionSignals(
        step=state.step,
        urgency=state.urgency,
        spread_bps=spread_bps,
        top_bid_depth=snap.bids[0].quantity if snap.bids else 0,
        top_ask_depth=snap.asks[0].quantity if snap.asks else 0,
        imbalance=snap.imbalance,
        remaining_quantity=state.remaining_quantity,
        fill_pct=state.fill_pct,
        slippage_bps=state.slippage_bps,
        time_remaining_pct=state.time_remaining_pct,
        aggression_score=aggression,
        regime=regime,
        consecutive_waits=consecutive_waits,
    )


def generate_rationale(
    state: ExecutionState,
    actions: list[StrategyAction],
    aggression: float,
    regime: str,
    consecutive_waits: int,
) -> DecisionRationale:
    """Generate a structured rationale for a set of strategy actions."""

    signals = compute_signals(state, aggression, regime, consecutive_waits)
    factors = _describe_factors(signals, state)
    alternatives = _describe_rejected_alternatives(signals, regime)

    primary_action = actions[-1] if actions else StrategyAction(action_type=ActionType.WAIT, reason="no_action")
    summary = _build_summary(primary_action, signals, state)

    return DecisionRationale(
        step=state.step,
        action_type=primary_action.action_type.value,
        regime=regime,
        summary=summary,
        signals=signals,
        factors=factors,
        alternatives_rejected=alternatives,
    )


def _build_summary(action: StrategyAction, signals: DecisionSignals, state: ExecutionState) -> str:
    """Build a human-readable one-line summary."""

    side_word = "buy" if state.parent_side == Side.BUY else "sell"

    if action.action_type == ActionType.PLACE_MARKET:
        if signals.regime == "override":
            if signals.urgency > 0.85:
                return (
                    f"Switched to aggressive market order because urgency reached "
                    f"{signals.urgency:.0%} with {signals.remaining_quantity} units remaining "
                    f"and only {signals.time_remaining_pct:.0f}% time left."
                )
            return (
                f"Deadline sweep: placed market order for remaining {signals.remaining_quantity} "
                f"units as execution window is closing."
            )
        return (
            f"Placed aggressive market {side_word} for {action.quantity} units — "
            f"urgency {signals.urgency:.0%}, spread {signals.spread_bps:.1f}bps."
        )

    if action.action_type == ActionType.PLACE_LIMIT:
        if signals.regime == "aggressive":
            return (
                f"Crossed the spread with marketable limit {side_word} for {action.quantity} units — "
                f"aggression score {signals.aggression_score:.2f} driven by "
                f"{'high urgency' if signals.urgency > 0.5 else 'adverse conditions'}."
            )
        if signals.regime == "neutral":
            return (
                f"Placed passive limit {side_word} at touch for {action.quantity} units — "
                f"spread is {'tight' if signals.spread_bps < 10 else 'moderate'} at "
                f"{signals.spread_bps:.1f}bps, depth is {'healthy' if signals.top_ask_depth > 30 else 'thin'}."
            )
        # passive
        return (
            f"Placed limit {side_word} behind touch for {action.quantity} units — "
            f"low urgency ({signals.urgency:.0%}), spread tight at {signals.spread_bps:.1f}bps, "
            f"no immediate pressure to execute."
        )

    if action.action_type == ActionType.CANCEL:
        return (
            f"Cancelled stale resting order to reprice — "
            f"market has moved since placement."
        )

    if action.action_type == ActionType.WAIT:
        if action.reason == "resting_active":
            return "Holding position — resting limit order is still active and within reprice tolerance."
        if action.reason == "cooldown":
            return "Waiting during cooldown period before placing next order."
        return (
            f"Waiting — conditions favor patience. "
            f"Urgency {signals.urgency:.0%}, fill progress {signals.fill_pct:.0f}%."
        )

    return f"Executed {action.action_type.value}: {action.reason}"


def _describe_factors(signals: DecisionSignals, state: ExecutionState) -> list[str]:
    """List the contributing factors that influenced the decision."""
    factors = []

    # Urgency
    if signals.urgency > 0.7:
        factors.append(f"High urgency ({signals.urgency:.0%}): significant fill deficit relative to time elapsed")
    elif signals.urgency > 0.4:
        factors.append(f"Moderate urgency ({signals.urgency:.0%}): execution is on track but monitoring")
    else:
        factors.append(f"Low urgency ({signals.urgency:.0%}): ahead of schedule or early in window")

    # Spread
    if signals.spread_bps < 5:
        factors.append(f"Very tight spread ({signals.spread_bps:.1f}bps): favorable for crossing")
    elif signals.spread_bps < 10:
        factors.append(f"Tight spread ({signals.spread_bps:.1f}bps): reasonable execution costs")
    elif signals.spread_bps < 20:
        factors.append(f"Moderate spread ({signals.spread_bps:.1f}bps): crossing is costly")
    else:
        factors.append(f"Wide spread ({signals.spread_bps:.1f}bps): passive placement preferred")

    # Depth
    exec_side_depth = signals.top_ask_depth if state.parent_side == Side.BUY else signals.top_bid_depth
    if exec_side_depth > signals.remaining_quantity * 0.5:
        factors.append(f"Strong depth ({exec_side_depth} units at top): can execute without impact")
    elif exec_side_depth > signals.remaining_quantity * 0.2:
        factors.append(f"Moderate depth ({exec_side_depth} units at top): partial fills expected")
    else:
        factors.append(f"Thin depth ({exec_side_depth} units at top): slicing required to avoid impact")

    # Imbalance
    if state.parent_side == Side.BUY:
        if signals.imbalance < -0.2:
            factors.append("Ask-heavy imbalance: favorable for buyer")
        elif signals.imbalance > 0.2:
            factors.append("Bid-heavy imbalance: adverse for buyer, ask liquidity may thin")
    else:
        if signals.imbalance > 0.2:
            factors.append("Bid-heavy imbalance: favorable for seller")
        elif signals.imbalance < -0.2:
            factors.append("Ask-heavy imbalance: adverse for seller, bid liquidity may thin")

    # Slippage
    if signals.slippage_bps < 0:
        factors.append(f"Positive slippage ({signals.slippage_bps:.1f}bps): executing better than benchmark")
    elif signals.slippage_bps < 5:
        factors.append(f"Minimal slippage ({signals.slippage_bps:.1f}bps): execution quality is strong")
    elif signals.slippage_bps < 15:
        factors.append(f"Moderate slippage ({signals.slippage_bps:.1f}bps): within tolerance")
    else:
        factors.append(f"Elevated slippage ({signals.slippage_bps:.1f}bps): reducing aggression")

    # Consecutive waits
    if signals.consecutive_waits > 5:
        factors.append(f"Extended wait ({signals.consecutive_waits} consecutive): patience penalty applied")

    return factors


def _describe_rejected_alternatives(signals: DecisionSignals, regime: str) -> list[str]:
    """Explain why alternative action modes were not chosen."""
    rejected = []

    if regime == "aggressive":
        rejected.append(
            "Passive placement rejected: urgency or adverse conditions require faster execution"
        )
        if signals.spread_bps > 15:
            rejected.append(
                "Market order considered but spread is wide — used marketable limit instead"
            )
    elif regime == "neutral":
        rejected.append(
            f"Aggressive crossing rejected: urgency ({signals.urgency:.0%}) does not justify spread cost"
        )
        rejected.append(
            "Deep passive rejected: fill rate would fall too far behind schedule"
        )
    elif regime == "passive":
        rejected.append(
            f"Aggressive execution rejected: low urgency ({signals.urgency:.0%}) and favorable conditions allow patience"
        )
        rejected.append(
            f"At-touch placement rejected: spread ({signals.spread_bps:.1f}bps) and depth allow improved pricing"
        )
    elif regime == "override":
        rejected.append("All passive strategies rejected due to critical urgency or deadline proximity")

    return rejected


def generate_rationale_from_events(
    events: list[dict],
    parent_side: str,
    parent_quantity: int,
    horizon_steps: int,
) -> list[dict]:
    """Generate rationales from stored event log (post-hoc for replay).

    Reconstructs rationale from strategy_decision and book_snapshot events.
    """
    rationales: list[dict] = []
    book_state: dict = {}
    filled_qty = 0
    benchmark_price = 0.0

    for evt in events:
        etype = evt.get("event_type", "")
        data = evt.get("data", {})
        step = evt.get("step", 0)

        if etype == "simulation_started":
            benchmark_price = data.get("benchmark_price", 0)

        if etype == "book_snapshot":
            book_state = data

        if etype == "child_order_filled":
            filled_qty += data.get("fill_quantity", 0)

        if etype == "strategy_decision":
            action = data.get("action", "wait")
            reason = data.get("reason", "")

            # Reconstruct signals from available book state
            mid_price = book_state.get("mid_price", benchmark_price) or benchmark_price
            spread = book_state.get("spread", 0) or 0
            spread_bps = (spread / mid_price * 10000) if mid_price > 0 else 0

            bids = book_state.get("bids", [])
            asks = book_state.get("asks", [])
            imbalance = book_state.get("imbalance", 0)
            remaining = parent_quantity - filled_qty
            fill_pct = (filled_qty / parent_quantity * 100) if parent_quantity > 0 else 0
            time_pct = max(0, (horizon_steps - step) / horizon_steps * 100) if horizon_steps > 0 else 0

            # Determine regime from action/reason
            regime = "neutral"
            if "aggressive" in reason or "high_urgency" in reason:
                regime = "aggressive"
            elif "passive" in reason:
                regime = "passive"
            elif "deadline" in reason:
                regime = "override"

            # Compute approximate urgency
            time_frac = step / max(horizon_steps, 1)
            fill_frac = filled_qty / max(parent_quantity, 1)
            behind = max(0, time_frac - fill_frac)
            urgency = min(1.0, behind * 2 + (time_frac ** 2) * 0.5)

            # Build summary
            summary = _build_post_hoc_summary(action, reason, spread_bps, urgency, remaining, time_pct, data)

            rationales.append({
                "step": step,
                "action_type": action,
                "regime": regime,
                "summary": summary,
                "signals": {
                    "step": step,
                    "urgency": round(urgency, 3),
                    "spread_bps": round(spread_bps, 2),
                    "top_bid_depth": bids[0]["quantity"] if bids else 0,
                    "top_ask_depth": asks[0]["quantity"] if asks else 0,
                    "imbalance": round(imbalance, 3),
                    "remaining_quantity": remaining,
                    "fill_pct": round(fill_pct, 1),
                    "slippage_bps": 0,  # not reconstructable without full fill data
                    "time_remaining_pct": round(time_pct, 1),
                    "aggression_score": 0,  # not stored in events
                    "regime": regime,
                    "consecutive_waits": 0,
                },
            })

    return rationales


def _build_post_hoc_summary(
    action: str, reason: str, spread_bps: float,
    urgency: float, remaining: int, time_pct: float,
    data: dict,
) -> str:
    """Build summary from stored event data."""
    qty = data.get("quantity", 0)

    if "deadline_sweep" in reason:
        return f"Deadline sweep: market order for remaining {remaining} units as window closes."

    if "high_urgency" in reason:
        return (
            f"Urgency-driven market order for {qty} units — urgency {urgency:.0%}, "
            f"{time_pct:.0f}% time remaining."
        )

    if action == "place_limit":
        if "aggressive" in reason:
            return (
                f"Crossed spread with limit order for {qty} units — "
                f"aggression triggered by {'urgency' if urgency > 0.5 else 'market conditions'}."
            )
        if "passive" in reason:
            return (
                f"Placed passive limit behind touch for {qty} units — "
                f"low urgency ({urgency:.0%}), spread {spread_bps:.1f}bps."
            )
        if "neutral" in reason or "touch" in reason:
            return (
                f"Placed limit at touch for {qty} units — "
                f"spread {spread_bps:.1f}bps, moderate aggression."
            )
        return f"Placed limit order for {qty} units: {reason}."

    if action == "place_market":
        return f"Market order for {qty} units — urgency {urgency:.0%}."

    if action == "wait":
        if "resting" in reason:
            return "Holding — resting order active."
        if "cooldown" in reason:
            return "Cooldown period before next placement."
        return f"Waiting — urgency {urgency:.0%}, conditions favor patience."

    if action == "cancel":
        return "Cancelled stale resting order for repricing."

    return f"{action}: {reason}"
