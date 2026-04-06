import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import type { RunHistoryEntry } from '../types';
import { listRuns } from '../api/client';
import { StatusBadge } from '../components/common/StatusBadge';
import { EmptyState } from '../components/common/EmptyState';
import { TableSkeleton } from '../components/common/Skeleton';
import { formatPrice, formatBps, formatPct, strategyLabel, scenarioLabel, bpsColor } from '../utils/format';

type SortKey = 'created_at' | 'strategy' | 'scenario' | 'slippage' | 'shortfall' | 'fill';
type FilterStrategy = 'all' | 'twap' | 'vwap' | 'adaptive';
type FilterScenario = 'all' | 'calm' | 'volatile' | 'thin';

export function HistoryPage() {
  const navigate = useNavigate();
  const [runs, setRuns] = useState<RunHistoryEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [sortKey, setSortKey] = useState<SortKey>('created_at');
  const [sortAsc, setSortAsc] = useState(false);
  const [filterStrategy, setFilterStrategy] = useState<FilterStrategy>('all');
  const [filterScenario, setFilterScenario] = useState<FilterScenario>('all');
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());

  useEffect(() => {
    listRuns().then(setRuns).catch(() => {}).finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="max-w-7xl mx-auto py-8 px-4"><TableSkeleton rows={8} /></div>;

  // Filter
  let filtered = runs;
  if (filterStrategy !== 'all') filtered = filtered.filter(r => r.run.config.strategy === filterStrategy);
  if (filterScenario !== 'all') filtered = filtered.filter(r => r.run.config.scenario_name === filterScenario);

  // Sort
  filtered = [...filtered].sort((a, b) => {
    const dir = sortAsc ? 1 : -1;
    switch (sortKey) {
      case 'strategy': return dir * a.run.config.strategy.localeCompare(b.run.config.strategy);
      case 'scenario': return dir * a.run.config.scenario_name.localeCompare(b.run.config.scenario_name);
      case 'slippage': return dir * ((a.metrics_summary?.slippage_bps ?? 999) - (b.metrics_summary?.slippage_bps ?? 999));
      case 'shortfall': return dir * ((a.metrics_summary?.implementation_shortfall_bps ?? 999) - (b.metrics_summary?.implementation_shortfall_bps ?? 999));
      case 'fill': return dir * ((a.metrics_summary?.fill_completion_pct ?? 0) - (b.metrics_summary?.fill_completion_pct ?? 0));
      default: return dir * a.run.created_at.localeCompare(b.run.created_at);
    }
  });

  function handleSort(key: SortKey) {
    if (sortKey === key) setSortAsc(!sortAsc);
    else { setSortKey(key); setSortAsc(key === 'fill'); }
  }

  function toggleSelect(id: string) {
    setSelectedIds(prev => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function handleCompareSelected() {
    const ids = Array.from(selectedIds);
    if (ids.length >= 2) navigate(`/compare?run_ids=${ids.join(',')}`);
  }

  const sortIcon = (key: SortKey) => sortKey === key ? (sortAsc ? ' ↑' : ' ↓') : '';

  return (
    <div className="max-w-[1440px] mx-auto py-8 px-4 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-white">Run History</h1>
          <p className="text-xs text-gray-500 mt-1">{runs.length} simulation runs · {filtered.length} visible</p>
        </div>
        <div className="flex gap-2">
          {selectedIds.size >= 2 && (
            <button
              onClick={handleCompareSelected}
              className="px-3 py-1.5 text-xs bg-violet-600 text-white rounded hover:bg-violet-500 transition-colors"
            >
              Compare {selectedIds.size} runs
            </button>
          )}
          <button onClick={() => navigate('/')} className="px-3 py-1.5 text-xs bg-blue-600 text-white rounded hover:bg-blue-500 transition-colors">New Run</button>
        </div>
      </div>

      {/* ── Filters ─────────────────────────────────────────── */}
      <div className="flex gap-4 items-center">
        <div className="flex gap-1">
          <span className="text-[10px] uppercase tracking-wider text-gray-500 self-center mr-1">Strategy:</span>
          {(['all', 'twap', 'vwap', 'adaptive'] as const).map(s => (
            <button
              key={s}
              onClick={() => setFilterStrategy(s)}
              className={`px-2 py-0.5 text-[10px] rounded transition-colors ${
                filterStrategy === s ? 'bg-[#252b3a] text-white' : 'text-gray-500 hover:text-gray-300'
              }`}
            >
              {s === 'all' ? 'All' : strategyLabel(s)}
            </button>
          ))}
        </div>
        <div className="flex gap-1">
          <span className="text-[10px] uppercase tracking-wider text-gray-500 self-center mr-1">Scenario:</span>
          {(['all', 'calm', 'volatile', 'thin'] as const).map(s => (
            <button
              key={s}
              onClick={() => setFilterScenario(s)}
              className={`px-2 py-0.5 text-[10px] rounded transition-colors ${
                filterScenario === s ? 'bg-[#252b3a] text-white' : 'text-gray-500 hover:text-gray-300'
              }`}
            >
              {s === 'all' ? 'All' : scenarioLabel(s)}
            </button>
          ))}
        </div>
      </div>

      {filtered.length === 0 ? (
        <EmptyState
          title="No simulation runs"
          description="Start a simulation from the setup page, or adjust your filters."
          action={{ label: 'New Run', onClick: () => navigate('/') }}
        />
      ) : (
        <div className="bg-[#141820] border border-[#1e2430] rounded-lg overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-[#1e2430] text-xs text-gray-500 uppercase tracking-wider">
                <th className="p-3 w-8"><span className="sr-only">Select</span></th>
                <th className="text-left p-3 font-medium">Run ID</th>
                <th className="text-left p-3 font-medium cursor-pointer hover:text-gray-300" onClick={() => handleSort('strategy')}>
                  Strategy{sortIcon('strategy')}
                </th>
                <th className="text-left p-3 font-medium cursor-pointer hover:text-gray-300" onClick={() => handleSort('scenario')}>
                  Scenario{sortIcon('scenario')}
                </th>
                <th className="text-right p-3 font-medium">Seed</th>
                <th className="text-center p-3 font-medium">Status</th>
                <th className="text-right p-3 font-medium">Avg Price</th>
                <th className="text-right p-3 font-medium cursor-pointer hover:text-gray-300" onClick={() => handleSort('fill')}>
                  Fill %{sortIcon('fill')}
                </th>
                <th className="text-right p-3 font-medium cursor-pointer hover:text-gray-300" onClick={() => handleSort('slippage')}>
                  Slippage{sortIcon('slippage')}
                </th>
                <th className="text-right p-3 font-medium cursor-pointer hover:text-gray-300" onClick={() => handleSort('shortfall')}>
                  Impl. Shortfall{sortIcon('shortfall')}
                </th>
                <th className="text-right p-3 font-medium">Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map(({ run, metrics_summary: ms }) => (
                <tr key={run.run_id} className={`border-b border-[#1e2430]/50 hover:bg-[#1a1f2e] transition-colors ${
                  selectedIds.has(run.run_id) ? 'bg-blue-900/10' : ''
                }`}>
                  <td className="p-3">
                    <input
                      type="checkbox"
                      checked={selectedIds.has(run.run_id)}
                      onChange={() => toggleSelect(run.run_id)}
                      className="accent-blue-500"
                    />
                  </td>
                  <td className="p-3 font-mono text-xs text-gray-400">{run.run_id}</td>
                  <td className="p-3 text-white text-xs">{strategyLabel(run.config.strategy)}</td>
                  <td className="p-3 text-gray-300 text-xs">{scenarioLabel(run.config.scenario_name)}</td>
                  <td className="p-3 text-right font-mono text-gray-500 text-xs">{run.config.seed}</td>
                  <td className="p-3 text-center"><StatusBadge status={run.status} size="sm" /></td>
                  <td className="p-3 text-right font-mono text-gray-300 text-xs">{ms ? formatPrice(ms.avg_execution_price) : '—'}</td>
                  <td className="p-3 text-right text-xs">{ms ? <span className="text-emerald-400">{formatPct(ms.fill_completion_pct)}</span> : '—'}</td>
                  <td className={`p-3 text-right text-xs ${ms ? bpsColor(ms.slippage_bps) : 'text-gray-500'}`}>{ms ? formatBps(ms.slippage_bps) : '—'}</td>
                  <td className={`p-3 text-right text-xs ${ms ? bpsColor(ms.implementation_shortfall_bps) : 'text-gray-500'}`}>{ms ? formatBps(ms.implementation_shortfall_bps) : '—'}</td>
                  <td className="p-3 text-right">
                    <div className="flex gap-1 justify-end">
                      <button onClick={() => navigate(`/metrics/${run.run_id}`)} className="px-2 py-1 text-[10px] bg-[#1e2430] text-gray-400 rounded hover:text-white transition-colors">Report</button>
                      <button onClick={() => navigate(`/replay/${run.run_id}`)} className="px-2 py-1 text-[10px] bg-[#1e2430] text-gray-400 rounded hover:text-white transition-colors">Replay</button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
