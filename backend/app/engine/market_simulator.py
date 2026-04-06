"""Synthetic market simulator that generates realistic order flow."""

from __future__ import annotations

import random
from datetime import datetime

from app.engine.matching_engine import MatchingEngine
from app.models.orders import Order, Side, OrderType
from app.models.run import MarketScenario
from app.core.events import SimulationEvent, EventType


class MarketSimulator:
    """
    Generates synthetic market activity against a MatchingEngine.

    Models:
    - Mean-reverting reference price with configurable volatility
    - Random passive limit orders that replenish liquidity
    - Random aggressive (marketable) orders that consume liquidity
    - Random cancellations of stale resting orders
    - Scenario-driven parameterization
    """

    def __init__(self, engine: MatchingEngine, scenario: MarketScenario,
                 rng: random.Random) -> None:
        self.engine = engine
        self.scenario = scenario
        self.rng = rng

        self.reference_price = scenario.initial_mid_price
        self._initial_price = scenario.initial_mid_price
        self.tick = scenario.tick_size
        self._volume_profile: list[float] = []
        self._resting_order_ids: list[str] = []

    def initialize_book(self, step: int = 0) -> list[SimulationEvent]:
        """Seed the order book with initial liquidity."""
        events: list[SimulationEvent] = []
        sc = self.scenario
        half_spread = sc.initial_spread_ticks * sc.tick_size / 2

        for i in range(sc.book_depth_levels):
            offset = half_spread + i * sc.tick_size
            qty = max(1, int(sc.base_level_quantity * (1 + self.rng.gauss(0, 0.3))))

            # Bid side
            bid_order = Order(
                side=Side.BUY,
                order_type=OrderType.LIMIT,
                price=round(self.reference_price - offset, 2),
                quantity=qty,
            )
            _, bid_events = self.engine.submit_order(bid_order, step)
            self._resting_order_ids.append(bid_order.order_id)
            events.extend(bid_events)

            # Ask side
            ask_qty = max(1, int(sc.base_level_quantity * (1 + self.rng.gauss(0, 0.3))))
            ask_order = Order(
                side=Side.SELL,
                order_type=OrderType.LIMIT,
                price=round(self.reference_price + offset, 2),
                quantity=ask_qty,
            )
            _, ask_events = self.engine.submit_order(ask_order, step)
            self._resting_order_ids.append(ask_order.order_id)
            events.extend(ask_events)

        return events

    def generate_volume_profile(self, horizon_steps: int) -> list[float]:
        """Generate a U-shaped intraday volume profile (higher at open/close)."""
        profile = []
        for i in range(horizon_steps):
            t = i / max(horizon_steps - 1, 1)
            # U-shape: higher at extremes
            u = 1.0 + 2.0 * ((t - 0.5) ** 2)
            # Add noise
            u *= max(0.2, 1.0 + self.rng.gauss(0, 0.15))
            profile.append(u)

        total = sum(profile)
        self._volume_profile = [v / total for v in profile]
        return self._volume_profile

    def get_volume_weight(self, step: int) -> float:
        """Return the volume weight for a given step."""
        if not self._volume_profile or step >= len(self._volume_profile):
            return 1.0 / max(len(self._volume_profile), 1)
        return self._volume_profile[step]

    def step(self, current_step: int) -> list[SimulationEvent]:
        """Advance the market by one step: move price, generate flow."""
        events: list[SimulationEvent] = []

        # 1. Random walk the reference price (mean-reverting)
        self._update_reference_price()

        # 2. Possibly cancel stale orders
        events.extend(self._random_cancels(current_step))

        # 3. Generate new order flow
        if self.rng.random() < self.scenario.order_arrival_rate:
            events.extend(self._generate_order(current_step))

        # 4. Replenish liquidity if book is thin
        events.extend(self._replenish_liquidity(current_step))

        # Emit market tick
        snap = self.engine.snapshot()
        events.append(SimulationEvent(
            timestamp=datetime.utcnow(),
            step=current_step,
            event_type=EventType.MARKET_TICK,
            data={
                "reference_price": round(self.reference_price, 4),
                "best_bid": snap.best_bid,
                "best_ask": snap.best_ask,
                "spread": snap.spread,
                "mid_price": snap.mid_price,
                "bid_depth": snap.bid_depth,
                "ask_depth": snap.ask_depth,
                "imbalance": snap.imbalance,
            },
        ))

        return events

    # ── Internal ────────────────────────────────────────────────────

    def _update_reference_price(self) -> None:
        sc = self.scenario
        # Mean-reverting random walk
        drift = -sc.mean_reversion_strength * (self.reference_price - self._initial_price)
        shock = self.rng.gauss(0, sc.volatility * self.reference_price)
        self.reference_price = max(
            sc.tick_size,
            round(self.reference_price + drift + shock, 4),
        )

    def _generate_order(self, step: int) -> list[SimulationEvent]:
        sc = self.scenario
        events: list[SimulationEvent] = []
        is_aggressive = self.rng.random() < sc.aggressive_order_ratio

        side = Side.BUY if self.rng.random() < 0.5 else Side.SELL
        qty = max(1, int(self.rng.gauss(sc.base_level_quantity * 0.3,
                                         sc.base_level_quantity * 0.15)))

        if is_aggressive:
            order = Order(side=side, order_type=OrderType.MARKET, quantity=qty)
        else:
            # Passive limit order near reference price
            if side == Side.BUY:
                offset = self.rng.uniform(0, sc.book_depth_levels * sc.tick_size)
                price = round(self.reference_price - offset, 2)
            else:
                offset = self.rng.uniform(0, sc.book_depth_levels * sc.tick_size)
                price = round(self.reference_price + offset, 2)
            price = max(sc.tick_size, price)
            order = Order(side=side, order_type=OrderType.LIMIT, price=price, quantity=qty)
            self._resting_order_ids.append(order.order_id)

        _, order_events = self.engine.submit_order(order, step)
        events.extend(order_events)
        return events

    def _random_cancels(self, step: int) -> list[SimulationEvent]:
        events: list[SimulationEvent] = []
        surviving: list[str] = []

        for oid in self._resting_order_ids:
            if self.rng.random() < self.scenario.cancel_rate:
                success, cancel_events = self.engine.cancel_order(oid, step)
                events.extend(cancel_events)
            else:
                surviving.append(oid)

        self._resting_order_ids = surviving
        return events

    def _replenish_liquidity(self, step: int) -> list[SimulationEvent]:
        """Add passive orders if the book becomes too thin."""
        events: list[SimulationEvent] = []
        sc = self.scenario
        snap = self.engine.snapshot()

        if self.rng.random() > sc.depth_replenish_rate:
            return events

        # Replenish bid side
        if snap.bid_depth < sc.base_level_quantity * 2:
            for i in range(self.rng.randint(1, 3)):
                offset = self.rng.uniform(sc.tick_size, sc.book_depth_levels * sc.tick_size * 1.5)
                price = round(self.reference_price - offset, 2)
                qty = max(1, int(self.rng.gauss(sc.base_level_quantity * 0.5,
                                                 sc.base_level_quantity * 0.2)))
                order = Order(side=Side.BUY, order_type=OrderType.LIMIT,
                              price=max(sc.tick_size, price), quantity=qty)
                _, evts = self.engine.submit_order(order, step)
                self._resting_order_ids.append(order.order_id)
                events.extend(evts)

        # Replenish ask side
        if snap.ask_depth < sc.base_level_quantity * 2:
            for i in range(self.rng.randint(1, 3)):
                offset = self.rng.uniform(sc.tick_size, sc.book_depth_levels * sc.tick_size * 1.5)
                price = round(self.reference_price + offset, 2)
                qty = max(1, int(self.rng.gauss(sc.base_level_quantity * 0.5,
                                                 sc.base_level_quantity * 0.2)))
                order = Order(side=Side.SELL, order_type=OrderType.LIMIT,
                              price=max(sc.tick_size, price), quantity=qty)
                _, evts = self.engine.submit_order(order, step)
                self._resting_order_ids.append(order.order_id)
                events.extend(evts)

        return events
