import type { RunHealthStatus, SupervisorAlert } from '../../types';
import { healthStatusColor, healthStatusBg, severityColor, phaseLabel, phaseBadgeClass, formatPct } from '../../utils/format';

interface HealthPanelProps {
  health: RunHealthStatus | null;
  allAlerts: SupervisorAlert[];
  compact?: boolean;
}

export function HealthPanel({ health, allAlerts, compact }: HealthPanelProps) {
  if (!health) {
    return (
      <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-4">
        <h3 className="text-sm font-medium text-gray-300 mb-2">Supervisor Agent</h3>
        <p className="text-xs text-gray-500">Monitoring will begin when simulation starts...</p>
      </div>
    );
  }

  const statusLabel = health.status === 'at_risk' ? 'AT RISK' : health.status.toUpperCase();

  return (
    <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-sm font-medium text-gray-300">Supervisor Agent</h3>
        <div className="flex items-center gap-2">
          <span className={`inline-flex items-center px-2 py-0.5 rounded text-[10px] font-medium border ${phaseBadgeClass(health.phase)}`}>
            {phaseLabel(health.phase)}
          </span>
        </div>
      </div>

      {/* Health status bar */}
      <div className={`flex items-center gap-3 px-3 py-2 rounded ${healthStatusBg(health.status)} mb-3`}>
        <div className={`w-2 h-2 rounded-full ${health.status === 'healthy' ? 'bg-emerald-400' : health.status === 'caution' ? 'bg-amber-400' : 'bg-red-400'}`} />
        <span className={`text-xs font-medium ${healthStatusColor(health.status)}`}>{statusLabel}</span>
        <span className="text-[11px] text-gray-500 ml-auto">
          Risk: {(health.risk_score * 100).toFixed(0)}%
        </span>
        {health.fill_deficit_pct > 0 && (
          <span className="text-[11px] text-amber-400">
            Deficit: {formatPct(health.fill_deficit_pct)}
          </span>
        )}
      </div>

      {/* Active alerts */}
      {health.active_alerts.length > 0 && (
        <div className="space-y-1 mb-2">
          {health.active_alerts.map((alert, i) => (
            <div key={i} className="flex items-start gap-2 text-[11px]">
              <span className={`shrink-0 font-medium uppercase text-[9px] tracking-wider mt-0.5 ${severityColor(alert.severity)}`}>
                {alert.severity === 'critical' ? '!!' : alert.severity === 'warning' ? '!' : '·'}
              </span>
              <span className="text-gray-400">{alert.message}</span>
            </div>
          ))}
        </div>
      )}

      {/* Alert history summary */}
      {!compact && allAlerts.length > 0 && (
        <div className="border-t border-[#1e2430] pt-2 mt-2">
          <div className="text-[10px] uppercase tracking-wider text-gray-500 mb-1">
            Alert History ({allAlerts.length} total)
          </div>
          <div className="flex gap-3 text-[11px]">
            <span className="text-red-400">
              {allAlerts.filter(a => a.severity === 'critical').length} critical
            </span>
            <span className="text-amber-400">
              {allAlerts.filter(a => a.severity === 'warning').length} warning
            </span>
            <span className="text-blue-400">
              {allAlerts.filter(a => a.severity === 'info').length} info
            </span>
          </div>
        </div>
      )}
    </div>
  );
}
