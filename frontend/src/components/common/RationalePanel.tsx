import type { DecisionRationale } from '../../types';
import { regimeBadgeClass, formatBps, formatPct } from '../../utils/format';

interface RationalePanelProps {
  rationale: DecisionRationale | null;
  compact?: boolean;
}

export function RationalePanel({ rationale, compact }: RationalePanelProps) {
  if (!rationale) {
    return (
      <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-4">
        <h3 className="text-sm font-medium text-gray-300 mb-2">Strategy Rationale</h3>
        <p className="text-xs text-gray-500">Waiting for strategy decisions...</p>
      </div>
    );
  }

  const { signals } = rationale;

  return (
    <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-sm font-medium text-gray-300">Strategy Rationale</h3>
        <div className="flex items-center gap-2">
          <span className="text-[10px] text-gray-500">Step {rationale.step}</span>
          <span className={`inline-flex items-center px-2 py-0.5 rounded text-[10px] font-medium border ${regimeBadgeClass(rationale.regime)}`}>
            {rationale.regime.toUpperCase()}
          </span>
        </div>
      </div>

      {/* Summary */}
      <p className="text-xs text-gray-300 leading-relaxed mb-3">{rationale.summary}</p>

      {/* Signal grid */}
      {!compact && (
        <div className="grid grid-cols-3 sm:grid-cols-4 gap-2 mb-3">
          <Signal label="Urgency" value={formatPct(signals.urgency * 100)} warn={signals.urgency > 0.5} critical={signals.urgency > 0.8} />
          <Signal label="Spread" value={formatBps(signals.spread_bps)} warn={signals.spread_bps > 10} />
          <Signal label="Fill %" value={formatPct(signals.fill_pct)} good={signals.fill_pct > 80} />
          <Signal label="Time Left" value={formatPct(signals.time_remaining_pct)} warn={signals.time_remaining_pct < 20} />
          <Signal label="Aggression" value={signals.aggression_score.toFixed(2)} warn={signals.aggression_score > 0.6} />
          <Signal label="Imbalance" value={(signals.imbalance * 100).toFixed(1) + '%'} />
          <Signal label="Ask Depth" value={String(signals.top_ask_depth)} warn={signals.top_ask_depth < 20} />
          <Signal label="Bid Depth" value={String(signals.top_bid_depth)} warn={signals.top_bid_depth < 20} />
        </div>
      )}

      {/* Factors */}
      {!compact && rationale.factors && rationale.factors.length > 0 && (
        <div className="mt-2">
          <div className="text-[10px] uppercase tracking-wider text-gray-500 mb-1">Contributing Factors</div>
          <ul className="space-y-0.5">
            {rationale.factors.map((f, i) => (
              <li key={i} className="text-[11px] text-gray-400 leading-relaxed flex gap-1.5">
                <span className="text-gray-600 shrink-0">•</span>
                {f}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function Signal({ label, value, warn, critical, good }: {
  label: string;
  value: string;
  warn?: boolean;
  critical?: boolean;
  good?: boolean;
}) {
  let color = 'text-gray-300';
  if (critical) color = 'text-red-400';
  else if (warn) color = 'text-amber-400';
  else if (good) color = 'text-emerald-400';

  return (
    <div className="bg-[#0d1017] rounded px-2 py-1.5">
      <div className="text-[9px] uppercase tracking-wider text-gray-500">{label}</div>
      <div className={`text-xs font-medium ${color}`}>{value}</div>
    </div>
  );
}
