import { useState } from 'react';
import type { StepEvent } from '../../types';
import { severityColor } from '../../utils/format';

interface EventFeedProps {
  events: StepEvent[];
  maxVisible?: number;
}

type EventFilter = 'all' | 'fills' | 'decisions' | 'alerts' | 'book';

const FILTERS: { key: EventFilter; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'fills', label: 'Fills' },
  { key: 'decisions', label: 'Decisions' },
  { key: 'alerts', label: 'Alerts' },
];

function eventFilterMatch(evt: StepEvent, filter: EventFilter): boolean {
  if (filter === 'all') return evt.event_type !== 'book_snapshot' && evt.event_type !== 'health_status';
  if (filter === 'fills') return evt.event_type === 'child_order_filled';
  if (filter === 'decisions') return evt.event_type === 'strategy_decision';
  if (filter === 'alerts') return evt.event_type === 'supervisor_alert';
  if (filter === 'book') return evt.event_type === 'book_snapshot';
  return true;
}

function eventColor(type: string): string {
  switch (type) {
    case 'child_order_filled': return 'text-emerald-400';
    case 'strategy_decision': return 'text-blue-400';
    case 'supervisor_alert': return 'text-amber-400';
    case 'trade': return 'text-gray-500';
    default: return 'text-gray-500';
  }
}

function eventLabel(type: string): string {
  switch (type) {
    case 'child_order_filled': return 'FILL';
    case 'strategy_decision': return 'DECISION';
    case 'supervisor_alert': return 'ALERT';
    case 'trade': return 'TRADE';
    case 'order_placed': return 'ORDER';
    case 'order_cancelled': return 'CANCEL';
    case 'market_tick': return 'TICK';
    default: return type.toUpperCase().slice(0, 8);
  }
}

function formatEventSummary(evt: StepEvent): string {
  const d = evt.data;
  switch (evt.event_type) {
    case 'child_order_filled':
      return `Filled ${d.fill_quantity} @ ${Number(d.fill_price).toFixed(4)} · Cum: ${d.cumulative_filled}`;
    case 'strategy_decision': {
      const rationale = d.rationale as { summary?: string } | undefined;
      if (rationale?.summary) return rationale.summary;
      return `${d.action} ${d.quantity || ''} ${d.reason || ''}`.trim();
    }
    case 'supervisor_alert':
      return String(d.message || '');
    case 'trade':
      return `${d.quantity} @ ${Number(d.price).toFixed(4)}`;
    default:
      return JSON.stringify(d).slice(0, 80);
  }
}

export function EventFeed({ events, maxVisible = 30 }: EventFeedProps) {
  const [filter, setFilter] = useState<EventFilter>('all');
  const [showRaw, setShowRaw] = useState(false);

  const filtered = events.filter(e => eventFilterMatch(e, filter)).slice(-maxVisible).reverse();

  return (
    <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-sm font-medium text-gray-300">Event Feed</h3>
        <div className="flex items-center gap-2">
          <div className="flex gap-0.5">
            {FILTERS.map(f => (
              <button
                key={f.key}
                onClick={() => setFilter(f.key)}
                className={`px-2 py-0.5 text-[10px] rounded transition-colors ${
                  filter === f.key ? 'bg-[#252b3a] text-white' : 'text-gray-500 hover:text-gray-300'
                }`}
              >
                {f.label}
              </button>
            ))}
          </div>
          <button
            onClick={() => setShowRaw(!showRaw)}
            className="text-[10px] text-gray-500 hover:text-gray-300 transition-colors"
          >
            {showRaw ? 'Formatted' : 'Raw'}
          </button>
        </div>
      </div>

      <div className="max-h-56 overflow-y-auto space-y-0.5">
        {filtered.length === 0 ? (
          <div className="text-xs text-gray-500 py-4 text-center">No events yet</div>
        ) : filtered.map((evt, i) => (
          <div key={i} className="flex gap-2 items-start text-[11px] py-0.5 hover:bg-[#0d1017]/50 px-1 rounded transition-colors">
            <span className="text-gray-600 w-7 shrink-0 text-right">#{evt.step}</span>
            <span className={`shrink-0 w-16 font-medium ${eventColor(evt.event_type)}`}>
              {eventLabel(evt.event_type)}
            </span>
            {evt.event_type === 'supervisor_alert' && (
              <span className={`shrink-0 text-[9px] font-medium uppercase ${severityColor(String(evt.data.severity || 'info'))}`}>
                {String(evt.data.severity || '').slice(0, 4)}
              </span>
            )}
            <span className="text-gray-400 truncate">
              {showRaw ? JSON.stringify(evt.data).slice(0, 120) : formatEventSummary(evt)}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
