interface EmptyStateProps {
  title: string;
  description?: string;
  action?: { label: string; onClick: () => void };
}

export function EmptyState({ title, description, action }: EmptyStateProps) {
  return (
    <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-12 text-center">
      <div className="w-10 h-10 rounded-full bg-[#1e2430] mx-auto mb-4 flex items-center justify-center">
        <div className="w-4 h-4 rounded-full bg-[#252b3a]" />
      </div>
      <h3 className="text-sm font-medium text-gray-300 mb-1">{title}</h3>
      {description && <p className="text-xs text-gray-500 mb-4 max-w-md mx-auto">{description}</p>}
      {action && (
        <button
          onClick={action.onClick}
          className="px-4 py-2 text-xs bg-blue-600 text-white rounded hover:bg-blue-500 transition-colors"
        >
          {action.label}
        </button>
      )}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="bg-red-900/10 border border-red-800/30 rounded-lg p-8 text-center">
      <h3 className="text-sm font-medium text-red-400 mb-1">Something went wrong</h3>
      <p className="text-xs text-red-400/70 mb-4">{message}</p>
      {onRetry && (
        <button
          onClick={onRetry}
          className="px-4 py-2 text-xs bg-red-900/40 text-red-400 rounded border border-red-800/50 hover:bg-red-900/60 transition-colors"
        >
          Retry
        </button>
      )}
    </div>
  );
}
