import { useEffect, useMemo } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  AreaChart, Area, BarChart, Bar, ReferenceLine,
} from 'recharts';
import type { SimulationConfig } from '../types';
import { useSimulation } from '../hooks/useSimulation';
import { MetricCard } from '../components/common/MetricCard';
import { OrderBookView } from '../components/common/OrderBookView';
import { StatusBadge } from '../components/common/StatusBadge';
import { RationalePanel } from '../components/common/RationalePanel';
import { HealthPanel } from '../components/common/HealthPanel';
import { EventFeed } from '../components/common/EventFeed';
import { formatPrice, formatBps, formatPct, formatQty, strategyLabel, scenarioLabel, bpsColor, healthStatusColor, phaseLabel, phaseBadgeClass } from '../utils/format';

export function SimulationPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { state, startStreaming, startSync, reset } = useSimulation();

  const config = useMemo<SimulationConfig>(() => ({
    side: (params.get('side') as 'buy' | 'sell') || 'buy',
    parent_quantity: parseInt(params.get('parent_quantity') || '1000'),
    horizon_steps: parseInt(params.get('horizon_steps') || '200'),
    strategy: (params.get('strategy') as 'twap' | 'vwap' | 'adaptive') || 'twap',
    scenario_name: (params.get('scenario_name') as 'calm' | 'volatile' | 'thin') || 'calm',
    seed: parseInt(params.get('seed') || '42'),
  }), [params]);

  const mode = params.get('mode') || 'stream';

  useEffect(() => {
    if (state.status === 'idle') {
      if (mode === 'stream') {
        startStreaming(config);
      } else {
        startSync(config);
      }
    }
  }, [config, mode, state.status, startStreaming, startSync]);

  const progressPct = config.horizon_steps > 0 ? (state.step / config.horizon_steps) * 100 : 0;
  const fillPct = config.parent_quantity > 0 ? (state.filledQuantity / config.parent_quantity) * 100 : 0;

  const fillChart = useMemo(() => {
    const data: { step: number; price: number; cumulative: number }[] = [];
    let cum = 0;
    for (const f of state.childFills) {
      cum += f.quantity;
      data.push({ step: f.step, price: f.price, cumulative: cum });
    }
    return data;
  }, [state.childFills]);

  const decisionDist = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const d of state.decisions) {
      counts[d.action] = (counts[d.action] || 0) + 1;
    }
    return Object.entries(counts).map(([action, count]) => ({ action, count }));
  }, [state.decisions]);

  const slippageBps = state.benchmarkPrice > 0 && state.avgExecutionPrice > 0
    ? ((state.avgExecutionPrice - state.benchmarkPrice) / state.benchmarkPrice * 10000) * (config.side === 'buy' ? 1 : -1)
    : 0;

  return (
    <div className="max-w-[1440px] mx-auto py-4 px-4 space-y-4">
      {/* ── Sticky top summary bar ──────────────────────────────── */}
      <div className="sticky top-12 z-40 bg-[#0b0e14]/95 backdrop-blur-sm -mx-4 px-4 py-2 border-b border-[#1e2430]/50">
        <div className="flex items-center justify-between max-w-[1440px] mx-auto">
          <div className="flex items-center gap-3">
            <h1 className="text-base font-semibold text-white">
              {strategyLabel(config.strategy)}
            </h1>
            <span className="text-xs text-gray-500">{scenarioLabel(config.scenario_name)}</span>
            <StatusBadge status={state.status} size="sm" />
            {state.health && (
              <span className={`text-[10px] font-medium px-1.5 py-0.5 rounded border ${phaseBadgeClass(state.health.phase)}`}>
                {phaseLabel(state.health.phase)}
              </span>
            )}
          </div>
          <div className="flex items-center gap-4 text-xs">
            <span className="text-gray-500">
              Step <span className="text-gray-300">{state.step}</span>/{config.horizon_steps}
            </span>
            <span className="text-gray-500">
              Fill <span className="text-emerald-400">{formatPct(fillPct)}</span>
            </span>
            <span className="text-gray-500">
              Slip <span className={bpsColor(slippageBps)}>{formatBps(slippageBps)}</span>
            </span>
            {state.health && (
              <span className={`${healthStatusColor(state.health.status)}`}>
                {state.health.status === 'at_risk' ? 'AT RISK' : state.health.status.toUpperCase()}
              </span>
            )}
          </div>
        </div>
      </div>

      {/* ── Header ──────────────────────────────────────────────── */}
      <div className="flex items-center justify-between">
        <div>
          <p className="text-xs text-gray-500">
            {config.side.toUpperCase()} {formatQty(config.parent_quantity)} units · Seed {config.seed} · {config.horizon_steps} steps
          </p>
        </div>
        <div className="flex gap-2">
          {state.status === 'completed' && state.runId && (
            <>
              <button onClick={() => navigate(`/metrics/${state.runId}`)} className="px-3 py-1.5 text-xs bg-[#1e2430] text-gray-300 rounded hover:bg-[#252b3a] transition-colors">
                Full Report
              </button>
              <button onClick={() => navigate(`/replay/${state.runId}`)} className="px-3 py-1.5 text-xs bg-[#1e2430] text-gray-300 rounded hover:bg-[#252b3a] transition-colors">
                Replay
              </button>
            </>
          )}
          <button onClick={() => { reset(); navigate('/'); }} className="px-3 py-1.5 text-xs bg-[#1a1f2e] text-gray-400 rounded hover:text-white transition-colors">
            New Run
          </button>
        </div>
      </div>

      {/* ── Progress bar ────────────────────────────────────────── */}
      <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-3">
        <div className="flex items-center justify-between text-xs text-gray-500 mb-1">
          <span>Execution Progress</span>
          <span>{formatPct(fillPct)} filled · {formatQty(state.filledQuantity)} / {formatQty(config.parent_quantity)}</span>
        </div>
        <div className="h-1.5 bg-[#1a1f2e] rounded-full overflow-hidden">
          <div className="h-full bg-blue-500 transition-all duration-100 rounded-full" style={{ width: `${progressPct}%` }} />
        </div>
      </div>

      {/* ── Key metrics ─────────────────────────────────────────── */}
      <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3">
        <MetricCard label="Benchmark" value={formatPrice(state.benchmarkPrice)} />
        <MetricCard label="Avg Exec Price" value={formatPrice(state.avgExecutionPrice)} />
        <MetricCard label="Filled" value={formatQty(state.filledQuantity)} sublabel={`of ${formatQty(config.parent_quantity)}`} />
        <MetricCard label="Remaining" value={formatQty(state.remainingQuantity)} />
        <MetricCard label="Slippage" value={formatBps(slippageBps)} colorClass={bpsColor(slippageBps)} />
        <MetricCard label="Child Orders" value={String(state.childFills.length)} />
      </div>

      {/* ── Final metrics (on completion) ───────────────────────── */}
      {state.metrics && (
        <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3">
          <MetricCard label="Impl. Shortfall" value={formatBps(state.metrics.implementation_shortfall_bps)} colorClass={bpsColor(state.metrics.implementation_shortfall_bps)} highlight />
          <MetricCard label="Participation" value={formatPct(state.metrics.participation_rate * 100)} />
          <MetricCard label="Avg Spread Paid" value={formatBps(state.metrics.avg_spread_paid_bps)} />
          <MetricCard label="Market Impact" value={formatBps(state.metrics.market_impact_bps)} colorClass={bpsColor(state.metrics.market_impact_bps)} />
          <MetricCard label="Market VWAP" value={formatPrice(state.metrics.vwap_market)} />
          <MetricCard label="Exec VWAP" value={formatPrice(state.metrics.vwap_execution)} />
        </div>
      )}

      {/* ── Charts, Book, and Intelligence panels ────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Cumulative execution chart */}
        <div className="lg:col-span-2 bg-[#141820] border border-[#1e2430] rounded-lg p-4">
          <h3 className="text-sm font-medium text-gray-300 mb-3">Cumulative Execution</h3>
          <ResponsiveContainer width="100%" height={240}>
            <AreaChart data={fillChart}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e2430" />
              <XAxis dataKey="step" tick={{ fill: '#6b7280', fontSize: 10 }} />
              <YAxis tick={{ fill: '#6b7280', fontSize: 10 }} />
              <Tooltip contentStyle={{ background: '#141820', border: '1px solid #1e2430', borderRadius: 6, fontSize: 12 }} labelStyle={{ color: '#9ca3af' }} />
              <ReferenceLine y={config.parent_quantity} stroke="#374151" strokeDasharray="3 3" label={{ value: 'Target', fill: '#4b5563', fontSize: 10 }} />
              <Area type="stepAfter" dataKey="cumulative" stroke="#3b82f6" fill="#3b82f680" strokeWidth={1.5} name="Filled Qty" />
            </AreaChart>
          </ResponsiveContainer>
        </div>
        <OrderBookView snapshot={state.bookSnapshot} />
      </div>

      {/* ── Fill prices & decision distribution ─────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-4">
          <h3 className="text-sm font-medium text-gray-300 mb-3">Fill Prices</h3>
          <ResponsiveContainer width="100%" height={200}>
            <LineChart data={fillChart}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e2430" />
              <XAxis dataKey="step" tick={{ fill: '#6b7280', fontSize: 10 }} />
              <YAxis domain={['auto', 'auto']} tick={{ fill: '#6b7280', fontSize: 10 }} />
              <Tooltip contentStyle={{ background: '#141820', border: '1px solid #1e2430', borderRadius: 6, fontSize: 12 }} />
              {state.benchmarkPrice > 0 && (
                <ReferenceLine y={state.benchmarkPrice} stroke="#6366f1" strokeDasharray="4 4" label={{ value: 'Benchmark', fill: '#6366f1', fontSize: 9 }} />
              )}
              <Line type="monotone" dataKey="price" stroke="#10b981" dot={{ r: 2 }} strokeWidth={1} name="Fill Price" />
            </LineChart>
          </ResponsiveContainer>
        </div>

        <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-4">
          <h3 className="text-sm font-medium text-gray-300 mb-3">Strategy Decisions</h3>
          {decisionDist.length > 0 ? (
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={decisionDist}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e2430" />
                <XAxis dataKey="action" tick={{ fill: '#6b7280', fontSize: 10 }} />
                <YAxis tick={{ fill: '#6b7280', fontSize: 10 }} />
                <Tooltip contentStyle={{ background: '#141820', border: '1px solid #1e2430', borderRadius: 6, fontSize: 12 }} />
                <Bar dataKey="count" fill="#6366f1" radius={[4, 4, 0, 0]} name="Count" />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-48 flex items-center justify-center text-gray-500 text-sm">Waiting for strategy actions...</div>
          )}
        </div>
      </div>

      {/* ── Intelligence panels (Rationale + Supervisor) ──── */}
      {config.strategy === 'adaptive' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <RationalePanel rationale={state.rationale} />
          <HealthPanel health={state.health} allAlerts={state.allAlerts} />
        </div>
      )}

      {/* Non-adaptive: just show health */}
      {config.strategy !== 'adaptive' && state.health && (
        <HealthPanel health={state.health} allAlerts={state.allAlerts} />
      )}

      {/* ── Event feed ──────────────────────────────────────── */}
      <EventFeed events={state.events} />
    </div>
  );
}
