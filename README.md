# Adaptive Execution Agent on a Limit Order Book Simulator

A professional-grade execution intelligence platform that simulates large order execution against a realistic limit order book, featuring multi-agent orchestration, decision explainability, post-run analytics, and batch experimentation.

Benchmarks TWAP, VWAP, and an adaptive execution agent across configurable market scenarios with full decision transparency, supervisor monitoring, and analyst-grade diagnostics.

## Platform Capabilities

| Capability | Description |
|---|---|
| **Live Execution Dashboard** | Real-time streaming with rationale, health monitoring, and event feed |
| **Decision Explainability** | Human-readable rationale for every adaptive agent decision |
| **Supervisor Agent** | Runtime risk detection: behind-schedule, slippage, spread blowout, deadline pressure |
| **Analyst Agent** | Post-run diagnostics with quality scoring, insights, and recommendations |
| **Strategy Comparison** | Side-by-side metric comparison with win matrices and radar overlays |
| **Batch Experiments** | Multi-seed/strategy/scenario runs with aggregate statistics and win rates |
| **Replay with Annotations** | Step-through replay with clickable event markers and synchronized views |
| **Run History** | Sortable, filterable history with quick comparison actions |

## Architecture

```
backend/
  app/
    api/             # FastAPI routes (simulations, runs, replay, metrics, analysis, experiments)
    core/            # Config, events, logging
    engine/          # Order book, matching engine, market simulator, execution engine
    strategies/      # TWAP, VWAP, Adaptive Agent (pluggable strategy interface)
    models/          # Pydantic domain models (orders, fills, book, run, metrics)
    services/        # Orchestration, metrics, replay, rationale, supervisor, analyst,
                     #   comparison, experiment
    storage/         # File-based persistence, scenario definitions
  tests/             # pytest suite — 62 tests across all services

frontend/
  src/
    api/             # HTTP + WebSocket client with typed endpoints
    components/      # Reusable UI: MetricCard, OrderBookView, StatusBadge, RationalePanel,
                     #   HealthPanel, EventFeed, AlertBanner, Skeleton, EmptyState
    hooks/           # useSimulation — manages live/sync execution state + rationale/health
    pages/           # Setup, Simulation, Metrics, Replay, History, Compare, Experiment
    types/           # TypeScript interfaces mirroring all backend models
    utils/           # Formatting, color semantics, label mappings
```

## Agentic System Design

The platform uses a multi-agent architecture with clear separation of responsibility:

### Execution Agent (Adaptive Strategy)
The core decision-maker. Observes order book state and execution progress, then selects actions based on a multi-signal rule engine:
- Computes aggression score from urgency, spread, depth, imbalance, and fill quality
- Selects regime: passive, neutral, aggressive, or override
- Every decision generates a structured rationale with contributing factors

### Supervisor Agent
Monitors execution health in real-time. Detects and alerts on:
- Behind-schedule execution (fill deficit vs time elapsed)
- Excessive slippage (drift from benchmark)
- Spread blowout (sustained wide spreads)
- Low fill progress (execution stalls)
- Adverse imbalance persistence
- Deadline pressure (unfilled quantity with little time remaining)
- Depth depletion (thin execution-side liquidity)

Outputs a composite risk score and health status (healthy / caution / at risk) per step.

### Analyst Agent
Post-run diagnostic engine. Generates grounded, metric-specific analysis:
- **Quality score** (0-100) based on slippage, shortfall, fill rate, impact, spread cost
- **Execution drivers**: what caused the observed performance
- **Decision patterns**: action distribution, aggression profile, fill efficiency
- **Risk events**: summary of supervisor alerts during execution
- **Recommendations**: specific parameter tuning suggestions based on actual metrics

All summaries reference actual run data — no generic filler text.

## Key Design Decisions

- **Event-driven simulation**: Every action emits an immutable `SimulationEvent`. Enables replay, streaming, supervisor monitoring, and audit.
- **Pluggable strategy interface**: `BaseStrategy.on_step()` returns `StrategyAction` objects. An RL policy can replace the rule engine without changing the execution loop.
- **Deterministic runs**: Seeded `random.Random` ensures same config → identical results, enabling fair cross-strategy comparison.
- **Separated concerns**: Matching engine knows nothing about strategies. Strategies know nothing about execution mechanics. Supervisor and analyst operate on execution state, not engine internals.

## How It Works

1. **Configure**: Side, quantity, horizon, strategy, scenario, seed
2. **Execute**: Engine initializes book → each step: market generates flow → strategy observes state → strategy emits actions → actions execute against book → supervisor checks health
3. **Analyze**: Metrics computed from fill log → analyst generates summary → comparison available across runs
4. **Experiment**: Batch runs across seeds/strategies/scenarios → aggregate stats → win rates

## Execution Strategies

### TWAP (Time-Weighted Average Price)
Splits the parent order into equal-sized child orders distributed evenly across the horizon. Places limit orders at best bid/ask. Sweeps remaining quantity near deadline.

### VWAP (Volume-Weighted Average Price)
Allocates child orders according to a U-shaped volume profile. Targets cumulative fill percentages tracking the market's expected volume curve.

### Adaptive Agent
Multi-signal rule-based policy that dynamically adjusts aggressiveness:

| Signal | Effect |
|---|---|
| **Urgency** (time + fill deficit) | High → increase aggression |
| **Spread** | Tight → passive ok, Wide → need to cross |
| **Depth** | Healthy → passive, Thin → reduce impact |
| **Imbalance** | Adverse → act faster |
| **Fill quality** | Poor → reduce aggression |

Produces human-readable rationale per decision step, including contributing factors and rejected alternatives.

## Metrics

| Metric | Description |
|---|---|
| **Benchmark Price** | Mid-price at parent order arrival |
| **Average Execution Price** | Volume-weighted average of all child fills |
| **Fill Completion %** | Filled quantity / parent quantity |
| **Slippage (bps)** | Avg exec price vs benchmark |
| **Implementation Shortfall (bps)** | Total cost vs paper execution at benchmark, including opportunity cost |
| **Participation Rate** | Our child volume / total market volume |
| **Avg Spread Paid (bps)** | Average distance from mid-price at fill time |
| **Market Impact (bps)** | Mid-price drift from start to end |
| **Market VWAP** | Volume-weighted average of all market trades |
| **Execution VWAP** | Our fill VWAP |

## Market Scenarios

| Scenario | Spread | Depth | Volatility | Character |
|---|---|---|---|---|
| **Calm** | Tight (2 ticks) | Deep (150/level) | Low (0.05%) | Tests patience and passive execution |
| **Volatile** | Wide (5 ticks) | Medium (80/level) | High (0.3%) | Tests adaptive aggression under uncertainty |
| **Thin** | Medium (4 ticks) | Shallow (30/level) | Moderate (0.15%) | Tests execution in fragile liquidity |

## Running Locally

### Backend

```bash
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The frontend dev server proxies `/api` to `localhost:8000`.

### Tests

```bash
cd backend
python -m pytest tests/ -v
```

62 tests covering order book mechanics, strategy logic, metrics computation, rationale generation, supervisor risk detection, analyst summary heuristics, comparison consistency, and experiment aggregation.

## API Endpoints

### Core Simulation
| Method | Path | Description |
|---|---|---|
| POST | `/api/simulations` | Run simulation synchronously |
| GET | `/api/simulations/{run_id}` | Get run metadata |
| GET | `/api/simulations/{run_id}/metrics` | Get execution metrics |
| WS | `/api/simulations/{run_id}/stream` | Stream live events + rationale + health |
| GET | `/api/runs` | List all runs with summary |
| GET | `/api/scenarios` | Available market scenarios |

### Analysis
| Method | Path | Description |
|---|---|---|
| GET | `/api/runs/{run_id}/analysis` | Analyst summary + recommendations |
| GET | `/api/runs/{run_id}/rationale` | Decision rationale timeline |
| GET | `/api/runs/{run_id}/alerts` | Supervisor alert history |
| GET | `/api/runs/{run_id}/annotations` | Annotated key events for replay |

### Replay
| Method | Path | Description |
|---|---|---|
| GET | `/api/simulations/{run_id}/replay` | Full event log grouped by step |
| GET | `/api/simulations/{run_id}/fills` | Child order fills |
| GET | `/api/simulations/{run_id}/decisions` | Strategy decisions |

### Comparison & Experiments
| Method | Path | Description |
|---|---|---|
| GET | `/api/comparisons?run_ids=a,b` | Compare specific runs |
| GET | `/api/comparisons/strategies` | Compare all strategies for a scenario |
| POST | `/api/experiments` | Run batch experiment |

## Tech Stack

| Layer | Technology |
|---|---|
| **Backend** | Python, FastAPI, Pydantic, WebSockets |
| **Frontend** | React 18, TypeScript, Vite, TailwindCSS, Recharts |
| **Testing** | pytest (62 tests) |
| **Storage** | File-based JSON (PostgreSQL-ready via repository pattern) |

## Role Relevance

This project demonstrates competencies relevant to:

- **Agentic AI Systems**: Multi-agent orchestration with execution, supervisor, and analyst agents operating on shared state with clear responsibility boundaries
- **Operational Intelligence**: Real-time health monitoring, risk alerting, composite scoring, and phase-aware status tracking
- **Decision Transparency**: Structured rationale generation with signal decomposition, contributing factors, and rejected alternatives
- **Full-Stack Product Engineering**: Professional dark-themed analytics dashboard with live streaming, comparison workflows, batch experimentation, and replay capabilities
- **Quantitative Finance**: Order book simulation, market microstructure, execution quality metrics, implementation shortfall analysis
- **Experimentation Platforms**: Batch runs with aggregate statistics, distribution analysis, pairwise win rates, and scenario benchmarking

## Future Extensions

- **RL policy**: The `BaseStrategy` interface supports drop-in replacement with a trained RL agent
- **Multi-asset simulation**: Extend matching engine to support correlated order books
- **PostgreSQL persistence**: Repository layer is abstracted for database migration
- **Historical replay**: Ingest real L2 market data instead of synthetic flow
- **Strategy parameter optimization**: Grid search or Bayesian optimization over adaptive agent hyperparameters
- **LLM-powered analyst**: Replace heuristic analyst with Claude API for richer natural language diagnostics
