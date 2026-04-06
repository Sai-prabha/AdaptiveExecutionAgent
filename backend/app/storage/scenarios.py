"""Built-in market scenario definitions."""

from app.models.run import MarketScenario

SCENARIOS: dict[str, MarketScenario] = {
    "calm": MarketScenario(
        name="calm",
        description="Calm market: tight spread, deep book, low volatility",
        initial_mid_price=100.0,
        tick_size=0.01,
        initial_spread_ticks=2,
        book_depth_levels=10,
        base_level_quantity=150,
        volatility=0.0005,
        mean_reversion_strength=0.08,
        order_arrival_rate=0.7,
        cancel_rate=0.08,
        aggressive_order_ratio=0.25,
        depth_replenish_rate=0.5,
    ),
    "volatile": MarketScenario(
        name="volatile",
        description="Volatile market: wider spread, frequent price shifts, less predictable flow",
        initial_mid_price=100.0,
        tick_size=0.01,
        initial_spread_ticks=5,
        book_depth_levels=8,
        base_level_quantity=80,
        volatility=0.003,
        mean_reversion_strength=0.03,
        order_arrival_rate=0.8,
        cancel_rate=0.15,
        aggressive_order_ratio=0.4,
        depth_replenish_rate=0.35,
    ),
    "thin": MarketScenario(
        name="thin",
        description="Thin liquidity: shallow depth, higher impact, fragile liquidity",
        initial_mid_price=100.0,
        tick_size=0.01,
        initial_spread_ticks=4,
        book_depth_levels=5,
        base_level_quantity=30,
        volatility=0.0015,
        mean_reversion_strength=0.05,
        order_arrival_rate=0.4,
        cancel_rate=0.2,
        aggressive_order_ratio=0.35,
        depth_replenish_rate=0.2,
    ),
}


def get_scenario(name: str) -> MarketScenario:
    if name not in SCENARIOS:
        raise ValueError(f"Unknown scenario '{name}'. Available: {list(SCENARIOS.keys())}")
    return SCENARIOS[name].model_copy()
