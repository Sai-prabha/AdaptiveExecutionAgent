import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell,
  RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis, Radar,
} from 'recharts';
import type { ExecutionMetrics, SimulationRun, AnalystSummary, SupervisorAlert } from '../types';
import { getMetrics, getSimulation, getRunAnalysis, getRunAlerts } from '../api/client';
import { MetricCard } from '../components/common/MetricCard';
import { PageSkeleton } from '../components/common/Skeleton';
import { ErrorState } from '../components/common/EmptyState';
import { formatPrice, formatBps, formatPct, formatQty, bpsColor, strategyLabel, scenarioLabel, gradeColor } from '../utils/format';

export function MetricsPage() {
  const { runId } = useParams<{ runId: string }>();
  const navigate = useNavigate();
  const [metrics, setMetrics] = useState<ExecutionMetrics | null>(null);
  const [run, setRun] = useState<SimulationRun | null>(null);
  const [analysis, setAnalysis] = useState<AnalystSummary | null>(null);
  const [alerts, setAlerts] = useState<SupervisorAlert[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!runId) return;
    Promise.all([
      getMetrics(runId),
      getSimulation(runId),
      getRunAnalysis(runId).catch(() => null),
      getRunAlerts(runId).then(r => r.alerts).catch(() => []),
    ])
      .then(([m, r, a, al]) => { setMetrics(m); setRun(r); setAnalysis(a); setAlerts(al); })
      .catch(e => setError(String(e)));
  }, [runId]);

  if (error) return <div className="max-w-6xl mx-auto py-8 px-4"><ErrorState message={error} /></div>;
  if (!metrics || !run) return <PageSkeleton />;

  const bpsMetrics = [
    { name: 'Slippage', value: metrics.slippage_bps },
    { name: 'Impl. Shortfall', value: metrics.implementation_shortfall_bps },
    { name: 'Avg Spread', value: metrics.avg_spread_paid_bps },
    { name: 'Market Impact', value: metrics.market_impact_bps },
  ];

  // Radar data: normalize metrics to 0-100 scale for visual
  const radarData = [
    { metric: 'Fill Rate', value: metrics.fill_completion_pct },
    { metric: 'Low Slippage', value: Math.max(0, 100 - Math.abs(metrics.slippage_bps) * 5) },
    { metric: 'Low Shortfall', value: Math.max(0, 100 - Math.abs(metrics.implementation_shortfall_bps) * 3) },
    { metric: 'Low Impact', value: Math.max(0, 100 - Math.abs(metrics.market_impact_bps) * 5) },
    { metric: 'Low Spread Cost', value: Math.max(0, 100 - metrics.avg_spread_paid_bps * 5) },
    { metric: 'Efficiency', value: Math.min(100, (metrics.num_child_orders > 0 ? metrics.filled_quantity / metrics.num_child_orders / 10 : 0) * 100) },
  ];

  return (
    <div className="max-w-[1440px] mx-auto py-8 px-4 space-y-6">
      {/* ── Header ──────────────────────────────────────────── */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-white">
            Execution Report — {strategyLabel(run.config.strategy)}
          </h1>
          <p className="text-xs text-gray-500 mt-1">
            Run {runId} · {scenarioLabel(run.config.scenario_name)} · Seed {run.config.seed} · {run.config.side.toUpperCase()} {formatQty(run.config.parent_quantity)}
          </p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => navigate(`/replay/${runId}`)} className="px-3 py-1.5 text-xs bg-[#1e2430] text-gray-300 rounded hover:bg-[#252b3a] transition-colors">Replay</button>
          <button onClick={() => navigate('/history')} className="px-3 py-1.5 text-xs bg-[#1a1f2e] text-gray-400 rounded hover:text-white transition-colors">History</button>
          <button onClick={() => navigate('/')} className="px-3 py-1.5 text-xs bg-[#1a1f2e] text-gray-400 rounded hover:text-white transition-colors">New Run</button>
        </div>
      </div>

      {/* ── Analyst headline ────────────────────────────────── */}
      {analysis && (
        <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-5">
          <div className="flex items-start justify-between mb-3">
            <div>
              <div className="text-[10px] uppercase tracking-wider text-gray-500 mb-1">Analyst Assessment</div>
              <p className="text-sm text-gray-200 leading-relaxed">{analysis.headline}</p>
            </div>
            <div className="text-right shrink-0 ml-6">
              <div className="text-[10px] uppercase tracking-wider text-gray-500 mb-1">Quality</div>
              <div className={`text-2xl font-bold ${gradeColor(analysis.quality_grade)}`}>
                {analysis.quality_score.toFixed(0)}
              </div>
              <div className={`text-[10px] font-medium ${gradeColor(analysis.quality_grade)}`}>
                {analysis.quality_grade.toUpperCase()}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ── Primary metrics ─────────────────────────────────── */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
        <MetricCard label="Benchmark Price" value={formatPrice(metrics.benchmark_price)} />
        <MetricCard label="Avg Exec Price" value={formatPrice(metrics.average_execution_price)} />
        <MetricCard label="Fill Completion" value={formatPct(metrics.fill_completion_pct)} colorClass="text-emerald-400" highlight />
        <MetricCard label="Filled / Total" value={`${formatQty(metrics.filled_quantity)} / ${formatQty(metrics.filled_quantity + metrics.remaining_quantity)}`} />
        <MetricCard label="Duration" value={`${metrics.execution_duration_steps} steps`} />
        <MetricCard label="Child Orders" value={String(metrics.num_child_orders)} />
      </div>

      {/* ── Cost metrics ────────────────────────────────────── */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <MetricCard label="Slippage" value={formatBps(metrics.slippage_bps)} colorClass={bpsColor(metrics.slippage_bps)} highlight />
        <MetricCard label="Implementation Shortfall" value={formatBps(metrics.implementation_shortfall_bps)} colorClass={bpsColor(metrics.implementation_shortfall_bps)} highlight />
        <MetricCard label="Avg Spread Paid" value={formatBps(metrics.avg_spread_paid_bps)} />
        <MetricCard label="Market Impact" value={formatBps(metrics.market_impact_bps)} colorClass={bpsColor(metrics.market_impact_bps)} />
      </div>

      {/* ── VWAP & participation ─────────────────────────── */}
      <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
        <MetricCard label="Market VWAP" value={formatPrice(metrics.vwap_market)} />
        <MetricCard label="Execution VWAP" value={formatPrice(metrics.vwap_execution)} />
        <MetricCard label="Participation Rate" value={formatPct(metrics.participation_rate * 100)} />
      </div>

      {/* ── Charts row ──────────────────────────────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Cost breakdown */}
        <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-6">
          <h3 className="text-sm font-medium text-gray-300 mb-4">Execution Cost Breakdown (bps)</h3>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={bpsMetrics} layout="vertical">
              <CartesianGrid strokeDasharray="3 3" stroke="#1e2430" />
              <XAxis type="number" tick={{ fill: '#6b7280', fontSize: 11 }} />
              <YAxis dataKey="name" type="category" tick={{ fill: '#9ca3af', fontSize: 11 }} width={110} />
              <Tooltip
                contentStyle={{ background: '#141820', border: '1px solid #1e2430', borderRadius: 6, fontSize: 12 }}
                formatter={(v) => `${Number(v).toFixed(1)} bps`}
              />
              <Bar dataKey="value" radius={[0, 4, 4, 0]}>
                {bpsMetrics.map((entry, idx) => (
                  <Cell key={idx} fill={entry.value < 0 ? '#10b981' : entry.value < 5 ? '#3b82f6' : entry.value < 15 ? '#f59e0b' : '#ef4444'} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Radar */}
        <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-6">
          <h3 className="text-sm font-medium text-gray-300 mb-4">Execution Quality Profile</h3>
          <ResponsiveContainer width="100%" height={240}>
            <RadarChart data={radarData}>
              <PolarGrid stroke="#1e2430" />
              <PolarAngleAxis dataKey="metric" tick={{ fill: '#9ca3af', fontSize: 10 }} />
              <PolarRadiusAxis domain={[0, 100]} tick={false} axisLine={false} />
              <Radar dataKey="value" stroke="#3b82f6" fill="#3b82f6" fillOpacity={0.15} strokeWidth={1.5} />
            </RadarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* ── Analyst insights ────────────────────────────────── */}
      {analysis && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {/* Execution Drivers */}
          <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-5">
            <h3 className="text-sm font-medium text-gray-300 mb-3">Execution Drivers</h3>
            <ul className="space-y-2">
              {analysis.execution_drivers.map((d, i) => (
                <li key={i} className="text-xs text-gray-400 leading-relaxed flex gap-2">
                  <span className="text-blue-400 shrink-0 mt-0.5">&#9679;</span>
                  {d}
                </li>
              ))}
            </ul>
          </div>

          {/* Decision Patterns */}
          <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-5">
            <h3 className="text-sm font-medium text-gray-300 mb-3">Decision Patterns</h3>
            <ul className="space-y-2">
              {analysis.decision_patterns.map((p, i) => (
                <li key={i} className="text-xs text-gray-400 leading-relaxed flex gap-2">
                  <span className="text-violet-400 shrink-0 mt-0.5">&#9679;</span>
                  {p}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {/* ── Risk events & Recommendations ───────────────────── */}
      {analysis && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {/* Risk events */}
          <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-5">
            <h3 className="text-sm font-medium text-gray-300 mb-3">Risk Events</h3>
            {analysis.risk_events.length > 0 ? (
              <ul className="space-y-2">
                {analysis.risk_events.map((r, i) => (
                  <li key={i} className="text-xs text-gray-400 leading-relaxed flex gap-2">
                    <span className="text-amber-400 shrink-0 mt-0.5">&#9679;</span>
                    {r}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-xs text-gray-500">No significant risk events.</p>
            )}
            {/* Alert count summary */}
            {alerts.length > 0 && (
              <div className="mt-3 pt-3 border-t border-[#1e2430] text-[11px] text-gray-500">
                {alerts.length} supervisor alerts during execution:
                <span className="text-red-400 ml-2">
                  {alerts.filter(a => a.severity === 'critical').length} critical
                </span>
                <span className="text-amber-400 ml-2">
                  {alerts.filter(a => a.severity === 'warning').length} warning
                </span>
              </div>
            )}
          </div>

          {/* Recommendations */}
          <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-5">
            <h3 className="text-sm font-medium text-gray-300 mb-3">Recommendations</h3>
            <ul className="space-y-2">
              {analysis.recommendations.map((r, i) => (
                <li key={i} className="text-xs text-gray-400 leading-relaxed flex gap-2">
                  <span className="text-emerald-400 shrink-0 mt-0.5">&#9679;</span>
                  {r}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {/* ── Analyst insights cards ──────────────────────────── */}
      {analysis && analysis.insights.length > 0 && (
        <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-5">
          <h3 className="text-sm font-medium text-gray-300 mb-3">Key Insights</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {analysis.insights.map((insight, i) => (
              <div key={i} className="bg-[#0d1017] rounded-lg p-4 border border-[#1e2430]/50">
                <div className="flex items-center gap-2 mb-1">
                  <span className={`text-xs font-medium ${
                    insight.severity === 'positive' ? 'text-emerald-400' :
                    insight.severity === 'negative' ? 'text-red-400' : 'text-gray-400'
                  }`}>
                    {insight.title}
                  </span>
                  <span className="text-[9px] uppercase tracking-wider text-gray-600 bg-[#1e2430] px-1.5 py-0.5 rounded">
                    {insight.category}
                  </span>
                </div>
                <p className="text-[11px] text-gray-400 leading-relaxed">{insight.detail}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
