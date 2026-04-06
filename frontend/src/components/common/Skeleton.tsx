interface SkeletonProps {
  className?: string;
}

export function Skeleton({ className = '' }: SkeletonProps) {
  return (
    <div className={`animate-pulse bg-[#1e2430] rounded ${className}`} />
  );
}

export function MetricCardSkeleton() {
  return (
    <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-4">
      <Skeleton className="h-3 w-20 mb-2" />
      <Skeleton className="h-7 w-24" />
    </div>
  );
}

export function ChartSkeleton({ height = 'h-60' }: { height?: string }) {
  return (
    <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-4">
      <Skeleton className="h-4 w-32 mb-4" />
      <Skeleton className={`w-full ${height} rounded`} />
    </div>
  );
}

export function TableSkeleton({ rows = 5 }: { rows?: number }) {
  return (
    <div className="bg-[#141820] border border-[#1e2430] rounded-lg overflow-hidden">
      <div className="p-3 border-b border-[#1e2430]">
        <Skeleton className="h-4 w-48" />
      </div>
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="flex gap-4 p-3 border-b border-[#1e2430]/50">
          <Skeleton className="h-4 w-24" />
          <Skeleton className="h-4 w-32" />
          <Skeleton className="h-4 w-16" />
          <Skeleton className="h-4 w-20 ml-auto" />
        </div>
      ))}
    </div>
  );
}

export function PageSkeleton() {
  return (
    <div className="max-w-7xl mx-auto py-8 px-4 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <Skeleton className="h-6 w-64 mb-2" />
          <Skeleton className="h-3 w-48" />
        </div>
        <Skeleton className="h-8 w-24 rounded" />
      </div>
      <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3">
        {Array.from({ length: 6 }).map((_, i) => <MetricCardSkeleton key={i} />)}
      </div>
      <ChartSkeleton />
    </div>
  );
}
