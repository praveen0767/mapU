import type { HouseholdSummary } from '../types';

export function VisitStatusBadge({ status }: { status: 'draft' | 'submitted' | null | undefined }) {
  if (status === 'submitted') {
    return (
      <span className="inline-flex items-center rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700 border border-emerald-200">
        Submitted
      </span>
    );
  }
  if (status === 'draft') {
    return (
      <span className="inline-flex items-center rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-700 border border-amber-200">
        Draft
      </span>
    );
  }
  return (
    <span className="inline-flex items-center rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600 border border-slate-200">
      Pending
    </span>
  );
}

export function getHouseholdStageLabel(h: HouseholdSummary): string {
  if (h.visit1_status === 'submitted' && h.visit2_status === 'submitted') {
    return 'Completed';
  }
  if (h.visit2_status === 'draft') {
    return 'Visit 2 Draft';
  }
  if (h.visit1_status === 'submitted') {
    return 'Awaiting Visit 2';
  }
  if (h.visit1_status === 'draft') {
    return 'Visit 1 Draft';
  }
  return 'Pending Visit 1';
}
