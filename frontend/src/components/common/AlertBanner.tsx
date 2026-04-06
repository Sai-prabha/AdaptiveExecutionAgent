import { severityColor, severityBgColor } from '../../utils/format';
import type { SupervisorAlert } from '../../types';

interface AlertBannerProps {
  alerts: SupervisorAlert[];
  maxVisible?: number;
}

export function AlertBanner({ alerts, maxVisible = 3 }: AlertBannerProps) {
  if (alerts.length === 0) return null;

  const visible = alerts.slice(-maxVisible);

  return (
    <div className="space-y-1">
      {visible.map((alert, i) => (
        <div
          key={`${alert.step}-${alert.alert_type}-${i}`}
          className={`flex items-start gap-2 px-3 py-2 rounded border text-xs ${severityBgColor(alert.severity)}`}
        >
          <span className={`shrink-0 font-medium uppercase text-[10px] tracking-wider ${severityColor(alert.severity)}`}>
            {alert.severity}
          </span>
          <span className="text-gray-300">{alert.message}</span>
          <span className="ml-auto shrink-0 text-gray-500">#{alert.step}</span>
        </div>
      ))}
    </div>
  );
}
