interface StatusBadgeProps {
  status: string;
  size?: 'sm' | 'md';
}

const styles: Record<string, string> = {
  completed: 'bg-emerald-900/40 text-emerald-400 border-emerald-800/50',
  running: 'bg-blue-900/40 text-blue-400 border-blue-800/50',
  pending: 'bg-amber-900/40 text-amber-400 border-amber-800/50',
  failed: 'bg-red-900/40 text-red-400 border-red-800/50',
  idle: 'bg-amber-900/40 text-amber-400 border-amber-800/50',
  error: 'bg-red-900/40 text-red-400 border-red-800/50',
  healthy: 'bg-emerald-900/40 text-emerald-400 border-emerald-800/50',
  caution: 'bg-amber-900/40 text-amber-400 border-amber-800/50',
  at_risk: 'bg-red-900/40 text-red-400 border-red-800/50',
};

export function StatusBadge({ status, size = 'md' }: StatusBadgeProps) {
  const sizeClass = size === 'sm' ? 'px-1.5 py-0.5 text-[10px]' : 'px-2 py-0.5 text-xs';
  return (
    <span className={`inline-flex items-center rounded font-medium border ${sizeClass} ${styles[status] || styles.pending}`}>
      {status === 'at_risk' ? 'AT RISK' : status.toUpperCase()}
    </span>
  );
}
