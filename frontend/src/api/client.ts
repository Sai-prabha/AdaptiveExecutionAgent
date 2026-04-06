import type {
  SimulationConfig,
  SimulationResponse,
  RunHistoryEntry,
  ExecutionMetrics,
  ReplayData,
  MarketScenario,
  SimulationRun,
  AnalystSummary,
  ComparisonResult,
  ExperimentResult,
  ReplayAnnotation,
  SupervisorAlert,
  DecisionRationale,
} from '../types';

const BASE = '/api';

async function fetchJSON<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`API error ${res.status}: ${body}`);
  }
  return res.json();
}

// ── Simulations ────────────────────────────────────────────

export async function runSimulation(config: SimulationConfig): Promise<SimulationResponse> {
  return fetchJSON<SimulationResponse>(`${BASE}/simulations`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(config),
  });
}

export async function getSimulation(runId: string): Promise<SimulationRun> {
  return fetchJSON<SimulationRun>(`${BASE}/simulations/${runId}`);
}

export async function getMetrics(runId: string): Promise<ExecutionMetrics> {
  return fetchJSON<ExecutionMetrics>(`${BASE}/simulations/${runId}/metrics`);
}

export async function getReplay(runId: string): Promise<ReplayData> {
  return fetchJSON<ReplayData>(`${BASE}/simulations/${runId}/replay`);
}

export async function listRuns(): Promise<RunHistoryEntry[]> {
  return fetchJSON<RunHistoryEntry[]>(`${BASE}/runs`);
}

export async function listScenarios(): Promise<Record<string, MarketScenario>> {
  return fetchJSON<Record<string, MarketScenario>>(`${BASE}/scenarios`);
}

export function createSimulationStream(config: SimulationConfig): WebSocket {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const ws = new WebSocket(`${protocol}//${window.location.host}/api/simulations/live/stream`);

  ws.onopen = () => {
    ws.send(JSON.stringify(config));
  };

  return ws;
}

// ── Analysis ───────────────────────────────────────────────

export async function getRunAnalysis(runId: string): Promise<AnalystSummary> {
  return fetchJSON<AnalystSummary>(`${BASE}/runs/${runId}/analysis`);
}

export async function getRunRationale(runId: string): Promise<{ run_id: string; rationales: DecisionRationale[] }> {
  return fetchJSON(`${BASE}/runs/${runId}/rationale`);
}

export async function getRunAlerts(runId: string): Promise<{ run_id: string; alerts: SupervisorAlert[] }> {
  return fetchJSON(`${BASE}/runs/${runId}/alerts`);
}

export async function getRunAnnotations(runId: string): Promise<{ run_id: string; annotations: ReplayAnnotation[] }> {
  return fetchJSON(`${BASE}/runs/${runId}/annotations`);
}

// ── Comparisons ────────────────────────────────────────────

export async function compareRuns(runIds: string[]): Promise<ComparisonResult> {
  return fetchJSON<ComparisonResult>(`${BASE}/comparisons?run_ids=${runIds.join(',')}`);
}

export async function compareStrategies(scenario?: string, seed?: number): Promise<ComparisonResult> {
  const params = new URLSearchParams();
  if (scenario) params.set('scenario', scenario);
  if (seed !== undefined) params.set('seed', String(seed));
  return fetchJSON<ComparisonResult>(`${BASE}/comparisons/strategies?${params.toString()}`);
}

// ── Experiments ────────────────────────────────────────────

export interface ExperimentRequest {
  side?: string;
  parent_quantity?: number;
  horizon_steps?: number;
  strategies?: string[];
  scenarios?: string[];
  seeds?: number[];
}

export async function runExperiment(config: ExperimentRequest): Promise<ExperimentResult> {
  return fetchJSON<ExperimentResult>(`${BASE}/experiments`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(config),
  });
}
