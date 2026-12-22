'use client';

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import {
  Activity,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  RefreshCw,
  Search,
  ShieldCheck,
  Users,
} from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import {
  MetricStrip,
  PageHeader,
  SkeletonBlock,
  StatusPill,
  TableSkeleton,
} from '../components/ui/EnterprisePrimitives';
import type {
  BoothOperationRow,
  BoothOperationsRegistry,
  CompletionState,
  Constituency,
} from '../types';

const PAGE_SIZE = 50;

const COMPLETION_STATES: Array<{ value: string; label: string }> = [
  { value: 'ALL', label: 'All Completion States' },
  { value: 'NOT_STARTED', label: 'NOT_STARTED' },
  { value: 'CONSENT_DECLINED', label: 'CONSENT_DECLINED' },
  { value: 'CONSENT_GRANTED', label: 'CONSENT_GRANTED' },
  { value: 'IN_PROGRESS', label: 'IN_PROGRESS' },
  { value: 'DRAFT', label: 'DRAFT' },
  { value: 'VISIT_1_SUBMITTED', label: 'VISIT_1_SUBMITTED' },
  { value: 'VISIT_2_PENDING', label: 'VISIT_2_PENDING' },
  { value: 'COMPLETED', label: 'COMPLETED' },
  { value: 'VALIDATION_FAILED', label: 'VALIDATION_FAILED' },
];

export function completionStateTone(
  state: CompletionState
): 'emerald' | 'gold' | 'red' | 'navy' | 'slate' {
  switch (state) {
    case 'COMPLETED':
      return 'emerald';
    case 'VISIT_1_SUBMITTED':
    case 'VISIT_2_PENDING':
    case 'CONSENT_GRANTED':
      return 'navy';
    case 'DRAFT':
    case 'IN_PROGRESS':
      return 'gold';
    case 'VALIDATION_FAILED':
    case 'CONSENT_DECLINED':
      return 'red';
    default:
      return 'slate';
  }
}

function formatPct(pct: number | null): string {
  return pct === null ? 'N/A (0 denom)' : `${pct.toFixed(1)}%`;
}

function formatDateTime(iso: string | null): string {
  if (!iso) return '—';
  return new Date(iso).toLocaleString();
}

export function AdminBoothOperationsPage() {
  const [constituencies, setConstituencies] = useState<Constituency[]>([]);
  const [stateFilter, setStateFilter] = useState<string>('all');
  const [constituencyId, setConstituencyId] = useState<string>('');
  const [assignedFilter, setAssignedFilter] = useState<'all' | 'assigned' | 'unassigned'>('all');
  const [completionState, setCompletionState] = useState<string>('ALL');
  const [sortBy, setSortBy] = useState<
    'booth_code' | 'booth_name' | 'interviews' | 'visit_1' | 'visit_2' | 'completion_state' | 'last_activity'
  >('booth_code');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc');
  const [searchInput, setSearchInput] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [page, setPage] = useState(0);

  const [registry, setRegistry] = useState<BoothOperationsRegistry | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [bootstrapped, setBootstrapped] = useState(false);

  // Load authorised constituencies and default to AC-01-MANDREM when present
  useEffect(() => {
    apiRequest<Constituency[]>('/constituencies')
      .then((res) => {
        setConstituencies(res);
        const mandrem = res.find((c) => c.code === 'AC-01-MANDREM');
        if (mandrem) {
          setConstituencyId(mandrem.id);
          setStateFilter('Goa');
        }
      })
      .catch(() => {
        // Handled by main fetch
      })
      .finally(() => setBootstrapped(true));
  }, []);

  const visibleConstituencies = useMemo(() => {
    if (stateFilter === 'all') return constituencies;
    return constituencies.filter((c) => {
      const isGoa = c.code.toUpperCase().startsWith('AC-');
      if (stateFilter === 'Goa') return isGoa;
      if (stateFilter === 'Synthetic / Local') return !isGoa;
      return true;
    });
  }, [constituencies, stateFilter]);

  const loadRegistry = useCallback(async () => {
    if (!bootstrapped) return;
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (constituencyId) params.set('constituency_id', constituencyId);
      if (stateFilter && stateFilter !== 'all') params.set('state', stateFilter);
      if (searchQuery.trim()) params.set('q', searchQuery.trim());
      if (completionState && completionState !== 'ALL') {
        params.set('completion_state', completionState);
      }
      if (assignedFilter !== 'all') params.set('assigned', assignedFilter);
      params.set('sort_by', sortBy);
      params.set('sort_dir', sortDir);
      params.set('limit', String(PAGE_SIZE));
      params.set('offset', String(page * PAGE_SIZE));

      const data = await apiRequest<BoothOperationsRegistry>(
        `/operations/booths?${params.toString()}`
      );
      setRegistry(data);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Failed to load PostgreSQL booth operations register.'
      );
    } finally {
      setLoading(false);
    }
  }, [
    bootstrapped,
    constituencyId,
    stateFilter,
    searchQuery,
    completionState,
    assignedFilter,
    sortBy,
    sortDir,
    page,
  ]);

  useEffect(() => {
    loadRegistry();
  }, [loadRegistry]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(0);
    setSearchQuery(searchInput);
  };

  const toggleSort = (
    col: 'booth_code' | 'booth_name' | 'interviews' | 'visit_1' | 'visit_2' | 'completion_state' | 'last_activity'
  ) => {
    setPage(0);
    if (sortBy === col) {
      setSortDir((prev) => (prev === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(col);
      setSortDir(col === 'interviews' || col === 'visit_1' || col === 'visit_2' ? 'desc' : 'asc');
    }
  };

  const totalPages = registry ? Math.max(1, Math.ceil(registry.total / PAGE_SIZE)) : 1;
  const ov = registry?.overview;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Survey Operations · Booth Register"
        title="Booth-Wise Operations Register"
        subtitle="Authoritative PostgreSQL constituency-to-booth registry tracking single-visit survey completion, voluntary consent dispositions, and booth coverage."
        actions={
          <>
            <Link
              href="/reports"
              className="h-9 inline-flex items-center gap-1.5 px-3 rounded-md border border-mapu-border bg-white text-xs font-semibold text-mapu-navy hover:bg-mapu-canvas"
            >
              <span>Reports &amp; Export</span>
            </Link>
            <Link
              href="/admin/operations"
              className="h-9 inline-flex items-center gap-1.5 px-3 rounded-md border border-mapu-border bg-white text-xs font-semibold text-mapu-navy hover:bg-mapu-canvas"
            >
              <Activity className="w-3.5 h-3.5" />
              <span>Submission Stream</span>
            </Link>
            <button
              type="button"
              onClick={loadRegistry}
              disabled={loading}
              className="h-9 inline-flex items-center gap-1.5 px-3.5 rounded-md bg-mapu-navy text-xs font-semibold text-white hover:bg-mapu-secondary disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              <span>Refresh</span>
            </button>
          </>
        }
      />

      {/* State & Constituency Selector Bar */}
      <div className="mapu-panel p-4 flex flex-wrap items-end gap-3">
        <div className="min-w-[160px]">
          <label
            htmlFor="bops-state"
            className="block text-[11px] font-semibold uppercase tracking-wide text-mapu-muted mb-1"
          >
            State / Scope
          </label>
          <select
            id="bops-state"
            value={stateFilter}
            onChange={(e) => {
              const nextState = e.target.value;
              setStateFilter(nextState);
              setConstituencyId('');
              setPage(0);
            }}
            className="h-9 w-full rounded-md border border-mapu-border bg-white px-2.5 text-xs font-medium text-mapu-text"
          >
            <option value="all">All Authorised States</option>
            <option value="Goa">Goa</option>
            <option value="Synthetic / Local">Synthetic / Local</option>
          </select>
        </div>

        <div className="min-w-[240px] flex-1 max-w-sm">
          <label
            htmlFor="bops-constituency"
            className="block text-[11px] font-semibold uppercase tracking-wide text-mapu-muted mb-1"
          >
            Constituency
          </label>
          <select
            id="bops-constituency"
            value={constituencyId}
            onChange={(e) => {
              setConstituencyId(e.target.value);
              setPage(0);
            }}
            className="h-9 w-full rounded-md border border-mapu-border bg-white px-2.5 text-xs font-medium text-mapu-text"
          >
            <option value="">All Authorised Constituencies</option>
            {visibleConstituencies.map((c) => (
              <option key={c.id} value={c.id}>
                {c.code} — {c.name}
              </option>
            ))}
          </select>
        </div>

        <div className="ml-auto flex items-center gap-2 text-[11px] text-mapu-muted">
          <ShieldCheck className="w-4 h-4 text-emerald-700" />
          <span>Anonymous interview references only · Zero electoral-roll PII</span>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-mapu-red/30 bg-red-50 px-4 py-3 text-xs text-mapu-red"
        >
          {error}
        </div>
      )}

      {/* Constituency Overview KPI Strip */}
      {loading && !ov ? (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
          {Array.from({ length: 10 }).map((_, i) => (
            <SkeletonBlock key={i} className="h-24 w-full" />
          ))}
        </div>
      ) : ov ? (
        <section aria-label="Constituency Overview" className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-mapu-navy">
                Constituency Overview — {ov.constituency_code ? `${ov.constituency_code} (${ov.constituency_name})` : ov.constituency_name}
              </h2>
              <p className="text-[11px] text-mapu-muted">
                State: {ov.state_name} · Freshness: {ov.data_freshness_at ? formatDateTime(ov.data_freshness_at) : 'No operational activity recorded'}
              </p>
            </div>
            <StatusPill
              label={`${ov.registered_booths} Registered Booths`}
              tone="navy"
            />
          </div>

          <MetricStrip
            items={[
              {
                label: 'Registered Booths',
                value: String(ov.registered_booths),
                subtext: `${ov.assigned_booths} assigned · ${ov.unassigned_booths} unassigned`,
                tone: 'navy',
              },
              {
                label: 'Operational Coverage',
                value: formatPct(ov.overall_operational_coverage_pct),
                subtext: `${ov.booths_with_activity} booth(s) with activity`,
                tone: 'navy',
              },
              {
                label: 'Interviews Started',
                value: String(ov.interviews_started),
                subtext: `${ov.completed_interviews} fully completed`,
                tone: 'navy',
              },
              {
                label: 'Submitted Surveys',
                value: String(ov.submitted_interviews),
                subtext: `Single-visit rate: ${formatPct(ov.visit_1_completion_pct)}`,
                tone: 'emerald',
              },
              {
                label: 'Drafts & Declined',
                value: `${ov.draft_interviews} / ${ov.consent_declined_sessions}`,
                subtext: 'Drafts unsubmitted · refusals excluded',
                tone: ov.draft_interviews > 0 ? 'gold' : 'slate',
              },
            ]}
          />

          {ov.verified_elector_summary && (
            <div className="mapu-panel p-4 flex flex-wrap items-center justify-between gap-3 bg-white">
              <div>
                <div className="text-[11px] font-bold uppercase tracking-wide text-mapu-navy">
                  Verified Aggregate Elector Summary · {ov.verified_elector_summary.publisher} ({ov.verified_elector_summary.roll_type.toUpperCase()} Roll {ov.verified_elector_summary.roll_year})
                </div>
                <p className="text-[11px] text-mapu-muted mt-0.5">
                  Aggregate constituency totals only — individual electoral-roll voter names and residential addresses are strictly excluded from mapU.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-3 text-xs font-mono">
                <span className="px-2.5 py-1 rounded bg-mapu-canvas border border-mapu-border font-bold text-mapu-navy">
                  Total: {ov.verified_elector_summary.total_electors.toLocaleString()}
                </span>
                <span className="px-2.5 py-1 rounded bg-mapu-canvas border border-mapu-border text-mapu-text">
                  Male: {ov.verified_elector_summary.male_electors.toLocaleString()}
                </span>
                <span className="px-2.5 py-1 rounded bg-mapu-canvas border border-mapu-border text-mapu-text">
                  Female: {ov.verified_elector_summary.female_electors.toLocaleString()}
                </span>
                <span className="px-2.5 py-1 rounded bg-mapu-canvas border border-mapu-border text-mapu-text">
                  Third Gender: {ov.verified_elector_summary.third_gender_electors.toLocaleString()}
                </span>
              </div>
            </div>
          )}
        </section>
      ) : null}

      {/* Searchable, Sortable, Filterable Booth Registry */}
      <section className="mapu-panel overflow-hidden">
        <div className="p-4 border-b border-mapu-border space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-mapu-navy">
                Polling-Station Operations Registry
              </h2>
              <p className="text-[11px] text-mapu-muted">
                Showing {registry?.items.length ?? 0} of {registry?.total ?? 0} matching booths · Server-side search, sorting, filtering &amp; pagination
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <form onSubmit={handleSearchSubmit} className="flex items-center gap-1.5 flex-1 min-w-[220px] max-w-md">
              <div className="relative flex-1">
                <Search className="w-3.5 h-3.5 text-mapu-muted absolute left-2.5 top-1/2 -translate-y-1/2" />
                <input
                  type="search"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="Search booth ID, polling-station name, or surveyor..."
                  className="h-9 w-full rounded-md border border-mapu-border bg-white pl-8 pr-3 text-xs text-mapu-text"
                />
              </div>
              <button
                type="submit"
                className="h-9 px-3 rounded-md bg-mapu-navy text-xs font-semibold text-white hover:bg-mapu-secondary"
              >
                Search
              </button>
            </form>

            <select
              aria-label="Filter by assignment status"
              value={assignedFilter}
              onChange={(e) => {
                setAssignedFilter(e.target.value as 'all' | 'assigned' | 'unassigned');
                setPage(0);
              }}
              className="h-9 rounded-md border border-mapu-border bg-white px-2.5 text-xs text-mapu-text"
            >
              <option value="all">All Booths</option>
              <option value="assigned">Assigned / Active Only</option>
              <option value="unassigned">Unassigned Only</option>
            </select>

            <select
              aria-label="Filter by completion state"
              value={completionState}
              onChange={(e) => {
                setCompletionState(e.target.value);
                setPage(0);
              }}
              className="h-9 rounded-md border border-mapu-border bg-white px-2.5 text-xs text-mapu-text"
            >
              {COMPLETION_STATES.map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </select>

            {(searchQuery || assignedFilter !== 'all' || completionState !== 'ALL') && (
              <button
                type="button"
                onClick={() => {
                  setSearchInput('');
                  setSearchQuery('');
                  setAssignedFilter('all');
                  setCompletionState('ALL');
                  setPage(0);
                }}
                className="h-9 px-2.5 rounded-md border border-mapu-border text-xs font-medium text-mapu-muted hover:text-mapu-navy"
              >
                Reset
              </button>
            )}
          </div>
        </div>

        {loading && !registry ? (
          <div className="p-4">
            <TableSkeleton rows={8} cols={10} />
          </div>
        ) : registry && registry.items.length === 0 ? (
          <div className="p-10 text-center text-xs text-mapu-muted">
            No polling stations match the current filters in your authorised scope.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-mapu-canvas/80 border-b border-mapu-border text-[11px] font-semibold uppercase tracking-wide text-mapu-muted">
                  <th className="py-2.5 px-3 whitespace-nowrap">
                    <button
                      type="button"
                      onClick={() => toggleSort('booth_code')}
                      className="inline-flex items-center gap-1 hover:text-mapu-navy"
                    >
                      <span>Booth ID</span>
                      <ArrowUpDown className="w-3 h-3" />
                    </button>
                  </th>
                  <th className="py-2.5 px-3">
                    <button
                      type="button"
                      onClick={() => toggleSort('booth_name')}
                      className="inline-flex items-center gap-1 hover:text-mapu-navy"
                    >
                      <span>Short Booth Address</span>
                      <ArrowUpDown className="w-3 h-3" />
                    </button>
                  </th>
                  <th className="py-2.5 px-3 whitespace-nowrap text-right">Electors</th>
                  <th className="py-2.5 px-3 whitespace-nowrap">Assigned Surveyors</th>
                  <th className="py-2.5 px-3 whitespace-nowrap text-right">
                    <button
                      type="button"
                      onClick={() => toggleSort('interviews')}
                      className="inline-flex items-center gap-1 hover:text-mapu-navy"
                    >
                      <span>Interviews</span>
                      <ArrowUpDown className="w-3 h-3" />
                    </button>
                  </th>
                  <th className="py-2.5 px-3 whitespace-nowrap">
                    <button
                      type="button"
                      onClick={() => toggleSort('visit_1')}
                      className="inline-flex items-center gap-1 hover:text-mapu-navy"
                    >
                      <span>Visit 1</span>
                      <ArrowUpDown className="w-3 h-3" />
                    </button>
                  </th>
                  <th className="py-2.5 px-3 whitespace-nowrap">
                    <button
                      type="button"
                      onClick={() => toggleSort('visit_2')}
                      className="inline-flex items-center gap-1 hover:text-mapu-navy"
                    >
                      <span>Visit 2</span>
                      <ArrowUpDown className="w-3 h-3" />
                    </button>
                  </th>
                  <th className="py-2.5 px-3 whitespace-nowrap">
                    <button
                      type="button"
                      onClick={() => toggleSort('completion_state')}
                      className="inline-flex items-center gap-1 hover:text-mapu-navy"
                    >
                      <span>Completion State</span>
                      <ArrowUpDown className="w-3 h-3" />
                    </button>
                  </th>
                  <th className="py-2.5 px-3 whitespace-nowrap">Metadata</th>
                  <th className="py-2.5 px-3 whitespace-nowrap">Coordinates</th>
                  <th className="py-2.5 px-3 text-right whitespace-nowrap">Workspace</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-mapu-border">
                {(registry?.items ?? []).map((row: BoothOperationRow) => (
                  <tr
                    key={row.booth_id}
                    className="hover:bg-mapu-canvas/50 transition-colors"
                  >
                    <td className="py-2.5 px-3 font-mono font-semibold text-mapu-navy whitespace-nowrap">
                      <Link
                        href={`/admin/operations/booths/${row.booth_id}`}
                        className="hover:underline"
                      >
                        {row.booth_code}
                      </Link>
                    </td>
                    <td className="py-2.5 px-3 text-mapu-text max-w-[260px]">
                      <div
                        className="font-medium truncate"
                        title={`${row.booth_code} — ${row.booth_name} (${row.constituency_code})`}
                      >
                        {row.booth_short || row.booth_name}
                      </div>
                    </td>
                    <td className="py-2.5 px-3 text-right whitespace-nowrap font-mono tabular-nums">
                      <span className="font-bold text-mapu-navy">
                        {(row.total_electors ?? 0).toLocaleString()}
                      </span>
                      {(row.pending_electors ?? 0) > 0 && (
                        <span className="block text-[10px] text-mapu-muted">
                          {(row.pending_electors ?? 0).toLocaleString()} pending
                        </span>
                      )}
                    </td>
                    <td className="py-2.5 px-3 whitespace-nowrap">
                      {row.assigned_surveyors.length > 0 ? (
                        <div className="inline-flex items-center gap-1 text-mapu-text">
                          <Users className="w-3.5 h-3.5 text-mapu-navy shrink-0" />
                          <span className="truncate max-w-[160px]" title={row.assigned_surveyors.join(', ')}>
                            {row.assigned_surveyors.join(', ')}
                          </span>
                        </div>
                      ) : row.assigned_surveyor_count > 0 ? (
                        <span className="text-mapu-muted">
                          {row.assigned_surveyor_count} assigned (restricted)
                        </span>
                      ) : (
                        <span className="text-mapu-muted">Unassigned</span>
                      )}
                    </td>
                    <td className="py-2.5 px-3 text-right font-mono font-bold tabular-nums text-mapu-navy">
                      {row.interview_count}
                    </td>
                    <td className="py-2.5 px-3 whitespace-nowrap text-mapu-text">
                      {row.visit_1_status}
                    </td>
                    <td className="py-2.5 px-3 whitespace-nowrap text-mapu-text">
                      {row.visit_2_status}
                    </td>
                    <td className="py-2.5 px-3 whitespace-nowrap">
                      <StatusPill
                        label={row.completion_state}
                        tone={completionStateTone(row.completion_state)}
                      />
                    </td>
                    <td className="py-2.5 px-3 whitespace-nowrap">
                      <StatusPill
                        label={row.metadata_verification}
                        tone={
                          row.metadata_verification === 'VERIFIED'
                            ? 'emerald'
                            : row.metadata_verification === 'SYNTHETIC'
                            ? 'gold'
                            : 'slate'
                        }
                      />
                    </td>
                    <td className="py-2.5 px-3 whitespace-nowrap">
                      <StatusPill
                        label={row.coordinate_availability}
                        tone={row.coordinate_availability === 'AVAILABLE' ? 'emerald' : 'slate'}
                      />
                    </td>
                    <td className="py-2.5 px-3 text-right whitespace-nowrap">
                      <Link
                        href={`/admin/operations/booths/${row.booth_id}`}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-mapu-border bg-white text-[11px] font-semibold text-mapu-navy hover:bg-mapu-navy hover:text-white transition-colors"
                      >
                        <span>Open</span>
                        <ExternalLink className="w-3 h-3" />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination Footer */}
        {registry && registry.total > 0 && (
          <div className="px-4 py-3 border-t border-mapu-border bg-mapu-canvas/40 flex items-center justify-between text-xs text-mapu-muted">
            <span>
              Page {page + 1} of {totalPages} ({registry.total} booths)
            </span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                disabled={page === 0}
                onClick={() => setPage((p) => Math.max(0, p - 1))}
                className="h-8 px-2.5 inline-flex items-center gap-1 rounded border border-mapu-border bg-white text-mapu-navy disabled:opacity-40"
              >
                <ChevronLeft className="w-3.5 h-3.5" />
                <span>Prev</span>
              </button>
              <button
                type="button"
                disabled={page + 1 >= totalPages}
                onClick={() => setPage((p) => p + 1)}
                className="h-8 px-2.5 inline-flex items-center gap-1 rounded border border-mapu-border bg-white text-mapu-navy disabled:opacity-40"
              >
                <span>Next</span>
                <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
