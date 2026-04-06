import { useState } from 'react';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend,
  ScatterChart, Scatter, ZAxis,
} from 'recharts';
import type { ExperimentResult } from '../types';
import { runExperiment, type ExperimentRequest } from '../api/client';
import { MetricCard } from '../components/common/MetricCard';
import { EmptyState, ErrorState } from '../components/common/EmptyState';
import { formatBps, formatPct, strategyLabel, strategyColor, metricLabel } from '../utils/format';

const DEFAULT_SEEDS = [42, 43, 44, 45, 46, 47, 48, 49, 50, 51];

export function ExperimentPage() {
  const [config, setConfig] = useState<ExperimentRequest>({
    side: 'buy',
    parent_quantity: 1000,
    horizon_steps: 200,
    strategies: ['twap', 'vwap', 'adaptive'],
    scenarios: ['calm'],
    seeds: DEFAULT_SEEDS,
  });
  const [result, setResult] = useState<ExperimentResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const totalRuns = (config.strategies?.length || 0) * (config.scenarios?.length || 0) * (config.seeds?.length || 0);

  async function handleRun() {
    setLoading(true);
    setError(null);
    try {
      const r = await runExperiment(config);
      setResult(r);
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }

  function toggleStrategy(s: string) {
    setConfig(prev => {
      const strats = prev.strategies || [];
      return { ...prev, strategies: strats.includes(s) ? strats.filter(x => x !== s) : [...strats, s] };
    });
  }

  function toggleScenario(s: string) {
    setConfig(prev => {
      const scens = prev.scenarios || [];
      return { ...prev, scenarios: scens.includes(s) ? scens.filter(x => x !== s) : [...scens, s] };
    });
  }

  // Build aggregate chart data
  const aggMetrics = ['slippage_bps', 'implementation_shortfall_bps', 'fill_completion_pct', 'avg_spread_paid_bps'];
  const aggData = result ? aggMetrics.map(metric => {
    const entry: Record<string, unknown> = { metric: metricLabel(metric) };
    Object.entries(result.strategy_results).forEach(([strategy, agg]) => {
      const m = agg.aggregates[metric];
      if (m) entry[strategy] = m.mean;
    });
    return entry;
  }) : [];

  // Distribution scatter data
  const distData = result ? Object.entries(result.strategy_results).flatMap(([strategy, agg]) => {
    const slip = agg.aggregates['slippage_bps'];
    const is_agg = agg.aggregates['implementation_shortfall_bps'];
    if (!slip || !is_agg) return [];
    return slip.values.map((s, i) => ({
      strategy,
      slippage: s,
      shortfall: is_agg.values[i] ?? 0,
    }));
  }) : [];

  return (
    <div className="max-w-[1440px] mx-auto py-8 px-4 space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-white">Batch Experiment</h1>
        <p className="text-xs text-gray-500 mt-1">
          Run multiple simulations across strategies, scenarios, and seeds. Compare aggregate performance.
        </p>
      </div>

      {/* ── Config panel ────────────────────────────────────── */}
      <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-5 space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {/* Strategies */}
          <div>
            <label className="block text-[11px] font-medium text-gray-400 mb-2 uppercase tracking-wider">Strategies</label>
            <div className="flex gap-2">
              {['twap', 'vwap', 'adaptive'].map(s => (
                <button
                  key={s}
                  onClick={() => toggleStrategy(s)}
                  className={`flex-1 py-2 rounded text-xs font-medium transition-colors border ${
                    config.strategies?.includes(s)
                      ? 'bg-blue-900/30 text-blue-400 border-blue-700'
                      : 'bg-[#1a1f2e] text-gray-500 border-[#1e2430]'
                  }`}
                >
                  {strategyLabel(s)}
                </button>
              ))}
            </div>
          </div>

          {/* Scenarios */}
          <div>
            <label className="block text-[11px] font-medium text-gray-400 mb-2 uppercase tracking-wider">Scenarios</label>
            <div className="flex gap-2">
              {['calm', 'volatile', 'thin'].map(s => (
                <button
                  key={s}
                  onClick={() => toggleScenario(s)}
                  className={`flex-1 py-2 rounded text-xs transition-colors border ${
                    config.scenarios?.includes(s)
                      ? 'bg-[#1e2430] text-white border-gray-600'
                      : 'bg-[#1a1f2e] text-gray-500 border-[#1e2430]'
                  }`}
                >
                  {s.charAt(0).toUpperCase() + s.slice(1)}
                </button>
              ))}
            </div>
          </div>

          {/* Seeds */}
          <div>
            <label className="block text-[11px] font-medium text-gray-400 mb-2 uppercase tracking-wider">
              Seeds ({config.seeds?.length || 0})
            </label>
            <div className="flex gap-2">
              {[5, 10, 20].map(n => (
                <button
                  key={n}
                  onClick={() => setConfig(prev => ({ ...prev, seeds: Array.from({ length: n }, (_, i) => 42 + i) }))}
                  className={`flex-1 py-2 rounded text-xs border transition-colors ${
                    config.seeds?.length === n
                      ? 'bg-[#1e2430] text-white border-gray-600'
                      : 'bg-[#1a1f2e] text-gray-500 border-[#1e2430]'
                  }`}
                >
                  {n} seeds
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="flex items-center justify-between pt-2 border-t border-[#1e2430]">
          <span className="text-xs text-gray-500">
            {totalRuns} total runs ({config.strategies?.length} strategies × {config.scenarios?.length} scenarios × {config.seeds?.length} seeds)
          </span>
          <button
            onClick={handleRun}
            disabled={loading || totalRuns === 0 || totalRuns > 100}
            className="px-4 py-2 text-xs bg-blue-600 text-white rounded hover:bg-blue-500 disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
          >
            {loading ? 'Running...' : 'Run Experiment'}
          </button>
        </div>
      </div>

      {error && <ErrorState message={error} />}

      {loading && (
        <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-12 text-center">
          <div className="animate-spin w-6 h-6 border-2 border-blue-500 border-t-transparent rounded-full mx-auto mb-3" />
          <p className="text-sm text-gray-400">Running {totalRuns} simulations...</p>
          <p className="text-xs text-gray-500 mt-1">This may take a moment.</p>
        </div>
      )}

      {/* ── Results ─────────────────────────────────────────── */}
      {result && (
        <>
          {/* Summary */}
          <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-5">
            <div className="flex items-center gap-3 mb-2">
              <span className="text-[10px] uppercase tracking-wider text-gray-500 font-medium">Experiment Result</span>
              <span className="text-[10px] text-gray-600">{result.completed_runs}/{result.total_runs} completed</span>
            </div>
            <p className="text-sm text-gray-300 leading-relaxed">{result.summary}</p>
          </div>

          {/* Aggregate metric cards per strategy */}
          {Object.entries(result.strategy_results).map(([strategy, agg]) => {
            const slip = agg.aggregates['slippage_bps'];
            const is_m = agg.aggregates['implementation_shortfall_bps'];
            const fill = agg.aggregates['fill_completion_pct'];
            const spread = agg.aggregates['avg_spread_paid_bps'];

            return (
              <div key={strategy} className="space-y-2">
                <h3 className="text-sm font-medium" style={{ color: strategyColor(strategy) }}>
                  {strategyLabel(strategy)} — {agg.run_count} runs
                </h3>
                <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-8 gap-2">
                  {slip && <MetricCard size="sm" label="Mean Slip." value={formatBps(slip.mean)} sublabel={`σ=${slip.stddev.toFixed(1)}`} />}
                  {slip && <MetricCard size="sm" label="Min/Max Slip." value={`${formatBps(slip.min)} / ${formatBps(slip.max)}`} />}
                  {is_m && <MetricCard size="sm" label="Mean IS" value={formatBps(is_m.mean)} sublabel={`σ=${is_m.stddev.toFixed(1)}`} />}
                  {is_m && <MetricCard size="sm" label="Min/Max IS" value={`${formatBps(is_m.min)} / ${formatBps(is_m.max)}`} />}
                  {fill && <MetricCard size="sm" label="Mean Fill" value={formatPct(fill.mean)} colorClass="text-emerald-400" />}
                  {fill && <MetricCard size="sm" label="Min Fill" value={formatPct(fill.min)} />}
                  {spread && <MetricCard size="sm" label="Mean Spread" value={formatBps(spread.mean)} />}
                  {spread && <MetricCard size="sm" label="Median Spread" value={formatBps(spread.median)} />}
                </div>
              </div>
            );
          })}

          {/* Charts */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {/* Mean metrics comparison */}
            <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-6">
              <h3 className="text-sm font-medium text-gray-300 mb-4">Mean Metrics by Strategy</h3>
              <ResponsiveContainer width="100%" height={280}>
                <BarChart data={aggData} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e2430" />
                  <XAxis type="number" tick={{ fill: '#6b7280', fontSize: 10 }} />
                  <YAxis dataKey="metric" type="category" tick={{ fill: '#9ca3af', fontSize: 10 }} width={100} />
                  <Tooltip contentStyle={{ background: '#141820', border: '1px solid #1e2430', borderRadius: 6, fontSize: 11 }} />
                  <Legend wrapperStyle={{ fontSize: 10 }} />
                  {Object.keys(result.strategy_results).map(s => (
                    <Bar key={s} dataKey={s} name={strategyLabel(s)} fill={strategyColor(s)} radius={[0, 3, 3, 0]} />
                  ))}
                </BarChart>
              </ResponsiveContainer>
            </div>

            {/* Distribution scatter */}
            <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-6">
              <h3 className="text-sm font-medium text-gray-300 mb-4">Slippage vs Shortfall Distribution</h3>
              <ResponsiveContainer width="100%" height={280}>
                <ScatterChart>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e2430" />
                  <XAxis dataKey="slippage" name="Slippage (bps)" tick={{ fill: '#6b7280', fontSize: 10 }} label={{ value: 'Slippage (bps)', fill: '#6b7280', fontSize: 10, position: 'bottom' }} />
                  <YAxis dataKey="shortfall" name="Shortfall (bps)" tick={{ fill: '#6b7280', fontSize: 10 }} label={{ value: 'IS (bps)', fill: '#6b7280', fontSize: 10, angle: -90 }} />
                  <ZAxis range={[30, 30]} />
                  <Tooltip contentStyle={{ background: '#141820', border: '1px solid #1e2430', borderRadius: 6, fontSize: 11 }} />
                  <Legend wrapperStyle={{ fontSize: 10 }} />
                  {Object.keys(result.strategy_results).map(s => (
                    <Scatter
                      key={s}
                      name={strategyLabel(s)}
                      data={distData.filter(d => d.strategy === s)}
                      fill={strategyColor(s)}
                    />
                  ))}
                </ScatterChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Win rates */}
          {result.win_rates.length > 0 && (
            <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-5">
              <h3 className="text-sm font-medium text-gray-300 mb-3">Win Rates</h3>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                {result.win_rates.map((wr, i) => (
                  <div key={i} className="bg-[#0d1017] rounded-lg p-3 border border-[#1e2430]/50">
                    <div className="text-[10px] uppercase tracking-wider text-gray-500 mb-1.5">{metricLabel(wr.metric)}</div>
                    <div className="flex items-center justify-between text-xs">
                      <span style={{ color: strategyColor(wr.strategy_a) }}>{strategyLabel(wr.strategy_a)}</span>
                      <span className="text-gray-500">vs</span>
                      <span style={{ color: strategyColor(wr.strategy_b) }}>{strategyLabel(wr.strategy_b)}</span>
                    </div>
                    <div className="mt-1.5 h-1.5 bg-[#1e2430] rounded-full overflow-hidden flex">
                      <div className="h-full rounded-l-full" style={{ width: `${wr.a_win_pct}%`, backgroundColor: strategyColor(wr.strategy_a) }} />
                      <div className="h-full rounded-r-full flex-1" style={{ backgroundColor: strategyColor(wr.strategy_b) }} />
                    </div>
                    <div className="flex justify-between text-[10px] mt-1">
                      <span style={{ color: strategyColor(wr.strategy_a) }}>{wr.a_wins}W ({wr.a_win_pct.toFixed(0)}%)</span>
                      <span className="text-gray-600">{wr.ties}T</span>
                      <span style={{ color: strategyColor(wr.strategy_b) }}>{wr.b_wins}W ({(100 - wr.a_win_pct).toFixed(0)}%)</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}

      {!result && !loading && !error && (
        <EmptyState
          title="Configure and run an experiment"
          description="Select strategies, scenarios, and seed count above. The system will run all combinations and compute aggregate statistics."
        />
      )}
    </div>
  );
}
