import { ShieldAlert } from 'lucide-react';
import type { MetricValue } from '../../types';

export function formatRatioPct(ratio: number | null | undefined, denominator: number | null | undefined): string {
  if (ratio === null || ratio === undefined || denominator === null || denominator === undefined || denominator === 0) {
    return '—';
  }
  return `${(ratio * 100).toFixed(1)}%`;
}

export function formatCount(value: number | null | undefined): string {
  if (value === null || value === undefined) return 'Suppressed';
  return value.toLocaleString();
}

export function formatPeriodLabel(start: string | null, end: string | null): string {
  if (!start && !end) return 'All available dates';
  if (start && end) return `${start} to ${end}`;
  if (start) return `From ${start}`;
  return `Up to ${end}`;
}

export function formatReason(reason: string | null): string {
  switch (reason) {
    case 'below_minimum_cell_size':
      return 'Below minimum cell threshold (provisional N=10)';
    case 'complementary_suppression':
      return 'Complementary suppression to block subtraction';
    case 'differencing_risk':
      return 'Suppressed due to overlapping-filter differencing risk';
    default:
      return reason || 'Suppressed for privacy protection';
  }
}

export function SuppressionBadge({ reason }: { reason: string | null }) {
  return (
    <span
      title={formatReason(reason)}
      className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-amber-50 border border-mapu-gold/60 text-mapu-gold-text text-[11px] font-semibold"
    >
      <ShieldAlert className="w-3 h-3 shrink-0" />
      <span>Suppressed</span>
    </span>
  );
}

export function findMetric(metrics: MetricValue[], metricId: string): MetricValue | undefined {
  return metrics.find((m) => m.metric_id === metricId);
}
