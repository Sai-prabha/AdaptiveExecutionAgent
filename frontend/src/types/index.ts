export interface BookLevel {
  price: number;
  quantity: number;
  order_count: number;
}

export interface BookSnapshot {
  step: number;
  best_bid: number | null;
  best_ask: number | null;
  spread: number | null;
  mid_price: number | null;
  bids: BookLevel[];
  asks: BookLevel[];
  bid_depth: number;
  ask_depth: number;
  imbalance: number;
}

export interface ExecutionMetrics {
  benchmark_price: number;
  average_execution_price: number;
  filled_quantity: number;
  remaining_quantity: number;
  fill_completion_pct: number;
  execution_duration_steps: number;
  slippage_bps: number;
  implementation_shortfall_bps: number;
  participation_rate: number;
  num_child_orders: number;
  avg_spread_paid_bps: number;
  market_impact_bps: number;
  vwap_market: number;
  vwap_execution: number;
}

export interface SimulationConfig {
  side: 'buy' | 'sell';
  parent_quantity: number;
  horizon_steps: number;
  strategy: 'twap' | 'vwap' | 'adaptive';
  scenario_name: 'calm' | 'volatile' | 'thin';
  seed: number;
}

export interface SimulationRun {
  run_id: string;
  config: SimulationConfig;
  status: 'pending' | 'running' | 'completed' | 'failed';
  created_at: string;
  completed_at: string | null;
  error: string | null;
}

export interface SimulationResponse {
  run: SimulationRun;
  metrics: ExecutionMetrics;
}

export interface StepEvent {
  timestamp: string;
  step: number;
  event_type: string;
  data: Record<string, unknown>;
}

// ── Rationale types ────────────────────────────────────────

export interface DecisionSignals {
  step: number;
  urgency: number;
  spread_bps: number;
  top_bid_depth: number;
  top_ask_depth: number;
  imbalance: number;
  remaining_quantity: number;
  fill_pct: number;
  slippage_bps: number;
  time_remaining_pct: number;
  aggression_score: number;
  regime: string;
  consecutive_waits: number;
}

export interface DecisionRationale {
  step: number;
  action_type: string;
  regime: string;
  summary: string;
  signals: DecisionSignals;
  factors?: string[];
  alternatives_rejected?: string[];
}

// ── Supervisor types ───────────────────────────────────────

export interface SupervisorAlert {
  step: number;
  alert_type: string;
  severity: 'info' | 'warning' | 'critical';
  message: string;
  details?: Record<string, unknown>;
}

export interface RunHealthStatus {
  status: 'healthy' | 'caution' | 'at_risk';
  fill_deficit_pct: number;
  risk_score: number;
  active_alerts: SupervisorAlert[];
  phase: 'starting' | 'active' | 'near_deadline' | 'completed';
}

// ── Stream message types ───────────────────────────────────

export interface StreamStepMessage {
  type: 'step';
  step: number;
  events: StepEvent[];
  book_snapshot: BookSnapshot;
  filled_quantity: number;
  remaining_quantity: number;
  avg_execution_price: number;
  rationale?: DecisionRationale;
  health?: RunHealthStatus;
  alerts?: SupervisorAlert[];
}

export interface StreamInitMessage {
  type: 'init';
  run_id: string;
  benchmark_price: number;
  book_snapshot: BookSnapshot;
}

export interface StreamCompletedMessage {
  type: 'completed';
  run_id: string;
  metrics: ExecutionMetrics;
}

export type StreamMessage = StreamInitMessage | StreamStepMessage | StreamCompletedMessage | { type: 'error'; message: string };

// ── History types ──────────────────────────────────────────

export interface RunHistoryEntry {
  run: SimulationRun;
  metrics_summary: {
    avg_execution_price: number;
    fill_completion_pct: number;
    slippage_bps: number;
    implementation_shortfall_bps: number;
  } | null;
}

// ── Replay types ───────────────────────────────────────────

export interface ReplayData {
  run_id: string;
  steps: { step: number; events: StepEvent[] }[];
  total_steps: number;
}

export interface MarketScenario {
  name: string;
  description: string;
  initial_mid_price: number;
  volatility: number;
  initial_spread_ticks: number;
  book_depth_levels: number;
  base_level_quantity: number;
}

// ── Annotation types ───────────────────────────────────────

export interface ReplayAnnotation {
  step: number;
  type: 'alert' | 'decision' | 'fill';
  severity: 'info' | 'warning' | 'critical' | 'positive';
  label: string;
  description: string;
}

// ── Analyst types ──────────────────────────────────────────

export interface AnalystInsight {
  category: 'performance' | 'risk' | 'pattern' | 'recommendation';
  severity: 'positive' | 'neutral' | 'negative';
  title: string;
  detail: string;
  metric_refs: string[];
}

export interface AnalystSummary {
  headline: string;
  quality_grade: 'excellent' | 'good' | 'fair' | 'poor';
  quality_score: number;
  execution_drivers: string[];
  risk_events: string[];
  decision_patterns: string[];
  insights: AnalystInsight[];
  recommendations: string[];
}

// ── Comparison types ───────────────────────────────────────

export interface MetricComparison {
  metric_name: string;
  values: Record<string, number>;
  best_run_id: string;
  worst_run_id: string;
  spread: number;
}

export interface ComparisonResult {
  runs: {
    run_id: string;
    strategy: string;
    scenario: string;
    seed: number;
    metrics: ExecutionMetrics;
  }[];
  metric_comparisons: MetricComparison[];
  win_matrix: Record<string, { wins: number; losses: number; ties: number }>;
  summary: string;
}

// ── Experiment types ───────────────────────────────────────

export interface AggregateMetrics {
  metric_name: string;
  count: number;
  mean: number;
  median: number;
  min: number;
  max: number;
  stddev: number;
  values: number[];
}

export interface StrategyAggregates {
  strategy: string;
  run_count: number;
  run_ids: string[];
  aggregates: Record<string, AggregateMetrics>;
}

export interface WinRate {
  strategy_a: string;
  strategy_b: string;
  metric: string;
  a_wins: number;
  b_wins: number;
  ties: number;
  total: number;
  a_win_pct: number;
}

export interface ExperimentResult {
  experiment_id: string;
  config: {
    side: string;
    parent_quantity: number;
    horizon_steps: number;
    strategies: string[];
    scenarios: string[];
    seeds: number[];
  };
  total_runs: number;
  completed_runs: number;
  failed_runs: number;
  strategy_results: Record<string, StrategyAggregates>;
  win_rates: WinRate[];
  summary: string;
  created_at: string;
}
