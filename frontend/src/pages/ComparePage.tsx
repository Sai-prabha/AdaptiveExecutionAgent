import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend,
  RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis, Radar,
} from 'recharts';
import type { ComparisonResult, RunHistoryEntry } from '../types';
import { compareRuns, compareStrategies, listRuns } from '../api/client';
import { PageSkeleton } from '../components/common/Skeleton';
import { EmptyState, ErrorState } from '../components/common/EmptyState';
import { formatBps, formatPct, formatPrice, bpsColor, strategyLabel, scenarioLabel, strategyColor, metricLabel } from '../utils/format';

export function ComparePage() {
  const [params] = useSearchParams();
  const [runs, setRuns] = useState<RunHistoryEntry[]>([]);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [comparison, setComparison] = useState<ComparisonResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Load runs for selection
  useEffect(() => {
    listRuns().then(r => {
      setRuns(r.filter(x => x.run.status === 'completed'));
    }).catch(() => {});
  }, []);

  // Auto-load from URL params
  useEffect(() => {
    const ids = params.get('run_ids');
    if (ids) {
      const idList = ids.split(',').filter(Boolean);
      setSelectedIds(new Set(idList));
      loadComparison(idList);
    }
  }, [params.get('run_ids')]);

  async function loadComparison(ids: string[]) {
    if (ids.length < 2) return;
    setLoading(true);
    setError(null);
    try {
      const result = await compareRuns(ids);
      setComparison(result);
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }

  async function loadStrategyComparison(scenario?: string) {
    setLoading(true);
    setError(null);
    try {
      const result = await compareStrategies(scenario);
      setComparison(result);
      if (result.runs.length > 0) {
        setSelectedIds(new Set(result.runs.map(r => r.run_id)));
      }
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }

  function toggleRun(runId: string) {
    setSelectedIds(prev => {
      const next = new Set(prev);
      if (next.has(runId)) next.delete(runId);
      else next.add(runId);
      return next;
    });
  }

  function handleCompare() {
    const ids = Array.from(selectedIds);
    if (ids.length >= 2) loadComparison(ids);
  }

  // Key metrics for comparison chart
  const comparisonMetrics = comparison ? [
    'slippage_bps', 'implementation_shortfall_bps', 'fill_completion_pct',
    'avg_spread_paid_bps', 'market_impact_bps',
  ] : [];

  const stratColors: Record<string, string> = {};
  comparison?.runs.forEach(r => {
    stratColors[r.run_id] = strategyColor(r.strategy);
  });

  // Build bar chart data
  const barData = comparisonMetrics.map(metric => {
    const entry: Record<string, unknown> = { metric: metricLabel(metric) };
    comparison?.runs.forEach(r => {
      entry[r.run_id] = (r.metrics as unknown as Record<string, unknown>)[metric];
    });
    return entry;
  });

  // Radar data per run
  const radarData = comparison ? [
    { metric: 'Fill Rate' },
    { metric: 'Low Slip.' },
    { metric: 'Low IS' },
    { metric: 'Low Impact' },
    { metric: 'Low Spread' },
  ].map(d => {
    const entry: Record<string, unknown> = { ...d };
    comparison.runs.forEach(r => {
      const m = r.metrics;
      if (d.metric === 'Fill Rate') entry[r.run_id] = m.fill_completion_pct;
      else if (d.metric === 'Low Slip.') entry[r.run_id] = Math.max(0, 100 - Math.abs(m.slippage_bps) * 5);
      else if (d.metric === 'Low IS') entry[r.run_id] = Math.max(0, 100 - Math.abs(m.implementation_shortfall_bps) * 3);
      else if (d.metric === 'Low Impact') entry[r.run_id] = Math.max(0, 100 - Math.abs(m.market_impact_bps) * 5);
      else if (d.metric === 'Low Spread') entry[r.run_id] = Math.max(0, 100 - m.avg_spread_paid_bps * 5);
    });
    return entry;
  }) : [];

  return (
    <div className="max-w-[1440px] mx-auto py-8 px-4 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-white">Strategy Comparison</h1>
          <p className="text-xs text-gray-500 mt-1">Compare execution quality across strategies, scenarios, and seeds</p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => loadStrategyComparison('calm')} className="px-3 py-1.5 text-xs bg-[#1e2430] text-gray-300 rounded hover:bg-[#252b3a] transition-colors">
            Compare Calm
          </button>
          <button onClick={() => loadStrategyComparison('volatile')} className="px-3 py-1.5 text-xs bg-[#1e2430] text-gray-300 rounded hover:bg-[#252b3a] transition-colors">
            Compare Volatile
          </button>
          <button onClick={() => loadStrategyComparison('thin')} className="px-3 py-1.5 text-xs bg-[#1e2430] text-gray-300 rounded hover:bg-[#252b3a] transition-colors">
            Compare Thin
          </button>
        </div>
      </div>

      {/* ── Run selector ────────────────────────────────────── */}
      <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-4">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-sm font-medium text-gray-300">Select Runs to Compare</h3>
          <div className="flex gap-2">
            <span className="text-xs text-gray-500">{selectedIds.size} selected</span>
            <button
              onClick={handleCompare}
              disabled={selectedIds.size < 2}
              className="px-3 py-1 text-xs bg-blue-600 text-white rounded hover:bg-blue-500 disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
            >
              Compare
            </button>
          </div>
        </div>
        <div className="max-h-48 overflow-y-auto space-y-1">
          {runs.length === 0 ? (
            <p className="text-xs text-gray-500 py-2">No completed runs. Run simulations first.</p>
          ) : runs.map(({ run, metrics_summary: ms }) => (
            <label
              key={run.run_id}
              className={`flex items-center gap-3 px-3 py-2 rounded cursor-pointer transition-colors text-xs ${
                selectedIds.has(run.run_id) ? 'bg-blue-900/20 border border-blue-800/30' : 'hover:bg-[#1a1f2e] border border-transparent'
              }`}
            >
              <input
                type="checkbox"
                checked={selectedIds.has(run.run_id)}
                onChange={() => toggleRun(run.run_id)}
                className="accent-blue-500"
              />
              <span className="font-mono text-gray-500 w-16">{run.run_id}</span>
              <span className="text-white w-28">{strategyLabel(run.config.strategy)}</span>
              <span className="text-gray-400 w-24">{scenarioLabel(run.config.scenario_name)}</span>
              <span className="text-gray-500 w-12">#{run.config.seed}</span>
              {ms && (
                <>
                  <span className={`w-20 text-right ${bpsColor(ms.slippage_bps)}`}>{formatBps(ms.slippage_bps)}</span>
                  <span className={`w-20 text-right ${bpsColor(ms.implementation_shortfall_bps)}`}>{formatBps(ms.implementation_shortfall_bps)}</span>
                  <span className="w-16 text-right text-emerald-400">{formatPct(ms.fill_completion_pct)}</span>
                </>
              )}
            </label>
          ))}
        </div>
      </div>

      {error && <ErrorState message={error} />}
      {loading && <PageSkeleton />}

      {/* ── Comparison results ──────────────────────────────── */}
      {comparison && comparison.runs.length >= 2 && (
        <>
          {/* Summary */}
          <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-5">
            <p className="text-sm text-gray-300 leading-relaxed">{comparison.summary}</p>
          </div>

          {/* Comparison table */}
          <div className="bg-[#141820] border border-[#1e2430] rounded-lg overflow-hidden">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-[#1e2430] text-gray-500 uppercase tracking-wider">
                  <th className="text-left p-3 font-medium">Metric</th>
                  {comparison.runs.map(r => (
                    <th key={r.run_id} className="text-right p-3 font-medium">
                      <span style={{ color: strategyColor(r.strategy) }}>{strategyLabel(r.strategy)}</span>
                      <span className="text-gray-600 block text-[9px] normal-case">
                        {scenarioLabel(r.scenario)} · #{r.seed}
                      </span>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {comparison.metric_comparisons.map(mc => (
                  <tr key={mc.metric_name} className="border-b border-[#1e2430]/50 hover:bg-[#1a1f2e] transition-colors">
                    <td className="p-3 text-gray-300 font-medium">{metricLabel(mc.metric_name)}</td>
                    {comparison.runs.map(r => {
                      const val = mc.values[r.run_id];
                      const isBest = r.run_id === mc.best_run_id;
                      const isWorst = r.run_id === mc.worst_run_id && mc.spread > 0.01;
                      return (
                        <td
                          key={r.run_id}
                          className={`p-3 text-right font-mono ${
                            isBest ? 'text-emerald-400' : isWorst ? 'text-red-400' : 'text-gray-300'
                          }`}
                        >
                          {val != null ? (
                            mc.metric_name.endsWith('_bps') ? formatBps(val) :
                            mc.metric_name.endsWith('_pct') ? formatPct(val) :
                            mc.metric_name === 'participation_rate' ? formatPct(val * 100) :
                            mc.metric_name.includes('price') || mc.metric_name.includes('vwap') ? formatPrice(val) :
                            String(val)
                          ) : '—'}
                          {isBest && mc.spread > 0.01 && <span className="text-[9px] ml-1">best</span>}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Charts */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {/* Bar comparison */}
            <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-6">
              <h3 className="text-sm font-medium text-gray-300 mb-4">Cost Comparison (bps)</h3>
              <ResponsiveContainer width="100%" height={280}>
                <BarChart data={barData.filter(d => d.metric !== 'Fill Completion')} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e2430" />
                  <XAxis type="number" tick={{ fill: '#6b7280', fontSize: 10 }} />
                  <YAxis dataKey="metric" type="category" tick={{ fill: '#9ca3af', fontSize: 10 }} width={100} />
                  <Tooltip contentStyle={{ background: '#141820', border: '1px solid #1e2430', borderRadius: 6, fontSize: 11 }} />
                  <Legend wrapperStyle={{ fontSize: 10 }} />
                  {comparison.runs.map(r => (
                    <Bar key={r.run_id} dataKey={r.run_id} name={`${strategyLabel(r.strategy)} #${r.seed}`} fill={strategyColor(r.strategy)} radius={[0, 3, 3, 0]} />
                  ))}
                </BarChart>
              </ResponsiveContainer>
            </div>

            {/* Radar comparison */}
            <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-6">
              <h3 className="text-sm font-medium text-gray-300 mb-4">Quality Profile Overlay</h3>
              <ResponsiveContainer width="100%" height={280}>
                <RadarChart data={radarData}>
                  <PolarGrid stroke="#1e2430" />
                  <PolarAngleAxis dataKey="metric" tick={{ fill: '#9ca3af', fontSize: 10 }} />
                  <PolarRadiusAxis domain={[0, 100]} tick={false} axisLine={false} />
                  {comparison.runs.map(r => (
                    <Radar key={r.run_id} dataKey={r.run_id} name={strategyLabel(r.strategy)}
                      stroke={strategyColor(r.strategy)} fill={strategyColor(r.strategy)} fillOpacity={0.08} strokeWidth={1.5} />
                  ))}
                  <Legend wrapperStyle={{ fontSize: 10 }} />
                </RadarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Win matrix */}
          {Object.keys(comparison.win_matrix).length > 0 && (
            <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-5">
              <h3 className="text-sm font-medium text-gray-300 mb-3">Win Matrix (Key Metrics)</h3>
              <div className="grid grid-cols-3 gap-3">
                {Object.entries(comparison.win_matrix).map(([strategy, record]) => (
                  <div key={strategy} className="bg-[#0d1017] rounded-lg p-3 border border-[#1e2430]/50">
                    <div className="text-xs font-medium mb-2" style={{ color: strategyColor(strategy) }}>
                      {strategyLabel(strategy)}
                    </div>
                    <div className="flex gap-3 text-xs">
                      <span className="text-emerald-400">{record.wins}W</span>
                      <span className="text-red-400">{record.losses}L</span>
                      <span className="text-gray-500">{record.ties}T</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}

      {!comparison && !loading && (
        <EmptyState
          title="No comparison loaded"
          description="Select at least 2 runs above and click Compare, or use the quick compare buttons to compare all strategies for a scenario."
        />
      )}
    </div>
  );
}
