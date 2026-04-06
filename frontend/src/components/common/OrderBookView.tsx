import type { BookSnapshot } from '../../types';
import { formatPrice, formatQty } from '../../utils/format';

interface OrderBookViewProps {
  snapshot: BookSnapshot | null;
}

export function OrderBookView({ snapshot }: OrderBookViewProps) {
  if (!snapshot) {
    return <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-4 text-gray-500 text-sm">Waiting for book data...</div>;
  }

  const maxQty = Math.max(
    ...snapshot.asks.map(l => l.quantity),
    ...snapshot.bids.map(l => l.quantity),
    1,
  );

  return (
    <div className="bg-[#141820] border border-[#1e2430] rounded-lg p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-sm font-medium text-gray-300">Order Book</h3>
        <div className="flex gap-3 text-xs text-gray-500">
          <span>Spread: {snapshot.spread != null ? snapshot.spread.toFixed(2) : '—'}</span>
          <span>Imb: {(snapshot.imbalance * 100).toFixed(1)}%</span>
        </div>
      </div>

      <table className="w-full text-xs font-mono">
        <thead>
          <tr className="text-gray-500 border-b border-[#1e2430]">
            <th className="text-left py-1 font-normal">Price</th>
            <th className="text-right py-1 font-normal">Qty</th>
            <th className="text-right py-1 font-normal w-24">Depth</th>
          </tr>
        </thead>
        <tbody>
          {[...snapshot.asks].reverse().map((level, i) => (
            <tr key={`ask-${i}`} className="text-red-400/90">
              <td className="text-left py-0.5">{formatPrice(level.price)}</td>
              <td className="text-right py-0.5">{formatQty(level.quantity)}</td>
              <td className="text-right py-0.5 relative">
                <div
                  className="absolute right-0 top-0 bottom-0 bg-red-500/10"
                  style={{ width: `${(level.quantity / maxQty) * 100}%` }}
                />
                <span className="relative">{level.order_count}</span>
              </td>
            </tr>
          ))}
          <tr className="border-y border-[#1e2430]">
            <td colSpan={3} className="text-center py-1 text-gray-500 text-[10px]">
              {snapshot.mid_price ? `Mid: ${formatPrice(snapshot.mid_price)}` : '—'}
            </td>
          </tr>
          {snapshot.bids.map((level, i) => (
            <tr key={`bid-${i}`} className="text-emerald-400/90">
              <td className="text-left py-0.5">{formatPrice(level.price)}</td>
              <td className="text-right py-0.5">{formatQty(level.quantity)}</td>
              <td className="text-right py-0.5 relative">
                <div
                  className="absolute right-0 top-0 bottom-0 bg-emerald-500/10"
                  style={{ width: `${(level.quantity / maxQty) * 100}%` }}
                />
                <span className="relative">{level.order_count}</span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
