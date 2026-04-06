export function formatPrice(price: number | null | undefined): string {
  if (price == null) return '—';
  return price.toFixed(4);
}

export function formatBps(bps: number | null | undefined): string {
  if (bps == null) return '—';
  const sign = bps >= 0 ? '+' : '';
  return `${sign}${bps.toFixed(1)} bps`;
}

export function formatPct(pct: number | null | undefined): string {
  if (pct == null) return '—';
  return `${pct.toFixed(1)}%`;
}

export function formatQty(qty: number | null | undefined): string {
  if (qty == null) return '—';
  return qty.toLocaleString();
}

export function formatNumber(n: number | null | undefined, decimals = 2): string {
  if (n == null) return '—';
  return n.toFixed(decimals);
}

export function bpsColor(bps: number): string {
  if (Math.abs(bps) < 2) return 'text-gray-400';
  if (bps < 0) return 'text-emerald-400';
  if (bps < 10) return 'text-amber-400';
  return 'text-red-400';
}

export function bpsBgColor(bps: number): string {
  if (Math.abs(bps) < 2) return 'bg-gray-500/10';
  if (bps < 0) return 'bg-emerald-500/10';
  if (bps < 10) return 'bg-amber-500/10';
  return 'bg-red-500/10';
}

export function severityColor(severity: string): string {
  switch (severity) {
    case 'critical': return 'text-red-400';
    case 'warning': return 'text-amber-400';
    case 'positive': return 'text-emerald-400';
    default: return 'text-blue-400';
  }
}

export function severityBgColor(severity: string): string {
  switch (severity) {
    case 'critical': return 'bg-red-500/10 border-red-500/20';
    case 'warning': return 'bg-amber-500/10 border-amber-500/20';
    case 'positive': return 'bg-emerald-500/10 border-emerald-500/20';
    default: return 'bg-blue-500/10 border-blue-500/20';
  }
}

export function healthStatusColor(status: string): string {
  switch (status) {
    case 'healthy': return 'text-emerald-400';
    case 'caution': return 'text-amber-400';
    case 'at_risk': return 'text-red-400';
    default: return 'text-gray-400';
  }
}

export function healthStatusBg(status: string): string {
  switch (status) {
    case 'healthy': return 'bg-emerald-500/10';
    case 'caution': return 'bg-amber-500/10';
    case 'at_risk': return 'bg-red-500/10';
    default: return 'bg-gray-500/10';
  }
}

export function gradeColor(grade: string): string {
  switch (grade) {
    case 'excellent': return 'text-emerald-400';
    case 'good': return 'text-blue-400';
    case 'fair': return 'text-amber-400';
    case 'poor': return 'text-red-400';
    default: return 'text-gray-400';
  }
}

export function regimeColor(regime: string): string {
  switch (regime) {
    case 'aggressive': return 'text-red-400';
    case 'neutral': return 'text-blue-400';
    case 'passive': return 'text-emerald-400';
    case 'override': return 'text-amber-400';
    default: return 'text-gray-400';
  }
}

export function regimeBadgeClass(regime: string): string {
  switch (regime) {
    case 'aggressive': return 'bg-red-900/40 text-red-400 border-red-800/50';
    case 'neutral': return 'bg-blue-900/40 text-blue-400 border-blue-800/50';
    case 'passive': return 'bg-emerald-900/40 text-emerald-400 border-emerald-800/50';
    case 'override': return 'bg-amber-900/40 text-amber-400 border-amber-800/50';
    default: return 'bg-gray-900/40 text-gray-400 border-gray-800/50';
  }
}

export function strategyLabel(s: string): string {
  const labels: Record<string, string> = {
    twap: 'TWAP',
    vwap: 'VWAP',
    adaptive: 'Adaptive Agent',
  };
  return labels[s] || s;
}

export function scenarioLabel(s: string): string {
  const labels: Record<string, string> = {
    calm: 'Calm Market',
    volatile: 'Volatile Market',
    thin: 'Thin Liquidity',
  };
  return labels[s] || s;
}

export function strategyColor(s: string): string {
  switch (s) {
    case 'twap': return '#3b82f6';
    case 'vwap': return '#8b5cf6';
    case 'adaptive': return '#10b981';
    default: return '#6b7280';
  }
}

export function metricLabel(key: string): string {
  const labels: Record<string, string> = {
    slippage_bps: 'Slippage',
    implementation_shortfall_bps: 'Impl. Shortfall',
    fill_completion_pct: 'Fill Completion',
    participation_rate: 'Participation',
    avg_spread_paid_bps: 'Avg Spread Paid',
    market_impact_bps: 'Market Impact',
    num_child_orders: 'Child Orders',
    benchmark_price: 'Benchmark',
    average_execution_price: 'Avg Exec Price',
    vwap_market: 'Market VWAP',
    vwap_execution: 'Exec VWAP',
  };
  return labels[key] || key;
}

export function metricUnit(key: string): string {
  if (key.endsWith('_bps')) return 'bps';
  if (key.endsWith('_pct')) return '%';
  if (key === 'participation_rate') return '';
  if (key.includes('price') || key.includes('vwap')) return '';
  return '';
}

export function phaseLabel(phase: string): string {
  const labels: Record<string, string> = {
    starting: 'Starting',
    active: 'Active',
    near_deadline: 'Near Deadline',
    completed: 'Completed',
  };
  return labels[phase] || phase;
}

export function phaseBadgeClass(phase: string): string {
  switch (phase) {
    case 'starting': return 'bg-blue-900/40 text-blue-400 border-blue-800/50';
    case 'active': return 'bg-emerald-900/40 text-emerald-400 border-emerald-800/50';
    case 'near_deadline': return 'bg-amber-900/40 text-amber-400 border-amber-800/50';
    case 'completed': return 'bg-gray-800/40 text-gray-400 border-gray-700/50';
    default: return 'bg-gray-900/40 text-gray-400 border-gray-800/50';
  }
}
