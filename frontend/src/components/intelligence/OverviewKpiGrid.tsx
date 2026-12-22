'use client';

import type { MetricDefinition, MetricValue } from '../../types';
import {
  formatCount,
  formatPeriodLabel,
  formatRatioPct,
  formatReason,
  SuppressionBadge,
} from './MetricFormat';
import { CircularRing } from '../ui/EnterprisePrimitives';

interface OverviewKpiGridProps {
  metrics: MetricValue[];
  definitions: Record<string, MetricDefinition>;
}

const KPI_ORDER = [
  'booth_active_coverage',
  'references_assigned_share',
  'unassigned_references',
  'visit_1_progress',
  'visit_2_progress',
  'completed_submissions',
  'pending_assignments',
  'declined_consent_share',
];

export function OverviewKpiGrid({ metrics, definitions }: OverviewKpiGridProps) {
  const byId = new Map(metrics.map((m) => [m.metric_id, m]));
  const ordered = KPI_ORDER.map((id) => byId.get(id)).filter(
    (m): m is MetricValue => m !== undefined
  );

  if (ordered.length === 0) {
    return (
      <div className="mapu-panel p-6 text-xs text-mapu-muted text-center">
        No operational summary metrics returned for this scope.
      </div>
    );
  }

  return (
    <section aria-labelledby="kpi-heading" className="space-y-3">
      <div className="flex items-center justify-between">
        <h2 id="kpi-heading" className="text-sm font-bold uppercase tracking-wider text-mapu-navy">
          Operational Overview KPIs
        </h2>
        <span className="text-[11px] font-mono text-mapu-muted">
          Period: {formatPeriodLabel(ordered[0].period_start, ordered[0].period_end)}
        </span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {ordered.map((metric) => {
          const def = definitions[metric.metric_id];
          const label = def?.label || metric.metric_id;
          const pct =
            !metric.suppressed && metric.ratio !== null && metric.denominator
              ? metric.ratio * 100
              : null;

          return (
            <article
              key={metric.metric_id}
              className="mapu-panel border-t-2 border-t-mapu-navy p-4 flex flex-col justify-between gap-2.5"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0 space-y-1">
                  <h3 className="text-[11px] font-semibold uppercase tracking-wider text-mapu-muted">
                    {label}
                  </h3>
                  {metric.suppressed ? (
                    <div className="space-y-1 pt-1">
                      <SuppressionBadge reason={metric.suppression_reason} />
                      <p className="text-[11px] text-mapu-muted">
                        {formatReason(metric.suppression_reason)}
                      </p>
                    </div>
                  ) : (
                    <div>
                      <div className="text-xl font-bold font-mono text-mapu-navy tabular-nums">
                        {formatRatioPct(metric.ratio, metric.denominator)}
                      </div>
                      <div className="text-[11px] font-mono text-mapu-muted tabular-nums">
                        {formatCount(metric.numerator)} / {formatCount(metric.denominator)}
                        {metric.denominator === 0 && (
                          <span className="ml-1 font-sans">(0 denom)</span>
                        )}
                      </div>
                    </div>
                  )}
                </div>
                {!metric.suppressed && (
                  <CircularRing percentage={pct} size={44} strokeWidth={4} />
                )}
              </div>

              <p className="text-[11px] text-mapu-muted leading-snug border-t border-mapu-border/80 pt-2">
                {metric.definition}
              </p>
            </article>
          );
        })}
      </div>
    </section>
  );
}
