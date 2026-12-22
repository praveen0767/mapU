'use client';

import type { ConstituencyOperationalMapOut, GeographicQualityOut } from './types';

export interface DailyPlannerSummary {
  assignmentDate: string;
  totalAssignments: number;
  assignedBooths: number;
  pendingAcceptance: number;
  inProgress: number;
}

interface GeospatialMetricCardsProps {
  operational: ConstituencyOperationalMapOut | null;
  quality: GeographicQualityOut | null;
  dailySummary?: DailyPlannerSummary | null;
}

export function GeospatialMetricCards({
  operational,
  quality,
  dailySummary,
}: GeospatialMetricCardsProps) {
  const totalBooths = operational?.total_booths ?? quality?.total_booths ?? 0;
  const verifiedCoords = quality?.verified_coordinates ?? 0;
  const unavailableCoords =
    (quality?.unavailable_coordinates ?? 0) +
    (quality?.candidate_coordinates ?? 0) +
    (quality?.rejected_coordinates ?? 0);

  const showLegacyV2 = Boolean(operational && operational.submitted_v2 > 0);

  const items = [
    {
      label: 'Total Booths',
      value: String(totalBooths),
      subtext: operational?.constituency_code || 'Scoped constituency',
      dot: 'bg-mapu-navy',
    },
    {
      label: 'Verified GPS',
      value: `${verifiedCoords}/${totalBooths}`,
      subtext:
        quality?.coordinate_completeness_pct !== null &&
        quality?.coordinate_completeness_pct !== undefined
          ? `${quality.coordinate_completeness_pct}% verified`
          : 'Unavailable',
      dot: verifiedCoords > 0 ? 'bg-mapu-success' : 'bg-slate-400',
    },
    {
      label: 'Unverified Coords',
      value: String(unavailableCoords),
      subtext:
        quality && quality.candidate_coordinates > 0
          ? `${quality.candidate_coordinates} pending review`
          : 'All stations mapped',
      dot: unavailableCoords > 0 ? 'bg-mapu-warning' : 'bg-mapu-success',
    },
    {
      label: dailySummary
        ? `Next Field (${dailySummary.assignmentDate})`
        : 'Active Assignments',
      value: dailySummary
        ? String(dailySummary.totalAssignments)
        : operational
          ? String(operational.assigned_references)
          : '—',
      subtext: dailySummary
        ? `${dailySummary.assignedBooths}/${totalBooths} booths · ${dailySummary.pendingAcceptance} pending · ${dailySummary.inProgress} active`
        : operational
          ? `${operational.assigned_booths}/${operational.total_booths} booths active`
          : 'Loading',
      dot: 'bg-mapu-info',
    },
    {
      label: 'Survey Completion',
      value:
        operational?.visit_1_completion_pct !== null &&
        operational?.visit_1_completion_pct !== undefined
          ? `${operational.visit_1_completion_pct}%`
          : 'Unavailable',
      subtext: operational
        ? showLegacyV2
          ? `${operational.submitted_v1} submitted · V2: ${operational.submitted_v2}`
          : `${operational.submitted_v1} submitted (single-visit)`
        : '—',
      dot: 'bg-mapu-success',
    },
    {
      label: 'Pending / Drafts',
      value: operational ? String(operational.pending_assignments) : '—',
      subtext: operational
        ? `${operational.draft_visits} drafts · ${operational.declined_assignments} declined`
        : '—',
      dot: 'bg-mapu-gold',
    },
  ];

  return (
    <div className="bg-white rounded-lg border border-mapu-border shadow-xs grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-6 divide-y sm:divide-y-0 sm:divide-x divide-mapu-border overflow-hidden">
      {items.map((item) => (
        <div key={item.label} className="px-3.5 py-2.5 min-w-0 flex flex-col justify-between gap-0.5">
          <div className="flex items-center gap-1.5">
            <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${item.dot}`} aria-hidden="true" />
            <span className="text-[10.5px] font-semibold uppercase tracking-[0.05em] text-mapu-muted truncate">
              {item.label}
            </span>
          </div>
          <div className="font-mono text-[18px] font-bold text-mapu-navy tabular-nums leading-tight">
            {item.value}
          </div>
          <div className="text-[11px] text-mapu-muted truncate">{item.subtext}</div>
        </div>
      ))}
    </div>
  );
}
