interface MetricCardProps {
  label: string;
  value: string;
  sublabel?: string;
  colorClass?: string;
  size?: 'sm' | 'md' | 'lg';
  trend?: 'up' | 'down' | 'neutral';
  highlight?: boolean;
}

export function MetricCard({ label, value, sublabel, colorClass, size = 'md', highlight }: MetricCardProps) {
  const valueSize = size === 'lg' ? 'text-3xl' : size === 'sm' ? 'text-lg' : 'text-2xl';

  return (
    <div className={`bg-[#141820] border rounded-lg p-4 transition-colors ${
      highlight ? 'border-blue-700/50 bg-blue-900/5' : 'border-[#1e2430]'
    }`}>
      <div className="text-[11px] uppercase tracking-wider text-gray-500 mb-1.5 font-medium">{label}</div>
      <div className={`${valueSize} font-semibold tracking-tight ${colorClass || 'text-white'}`}>{value}</div>
      {sublabel && <div className="text-[11px] text-gray-500 mt-1">{sublabel}</div>}
    </div>
  );
}
