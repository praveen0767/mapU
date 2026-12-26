'use client';

import React, { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import {
  ArrowLeft,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  Clock,
  Download,
  Eye,
  FileCheck2,
  MapPin,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
  Users,
} from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import {
  KpiTile,
  PageHeader,
  SkeletonBlock,
  SlideOverDrawer,
  StatusPill,
} from '../components/ui/EnterprisePrimitives';
import { completionStateTone } from './AdminBoothOperationsPage';
import type {
  BoothElectorList,
  BoothElectorRow,
  BoothInterviewItem,
  BoothOperationDetail,
  InterviewOperationDetail,
} from '../types';

function formatPct(pct: number | null): string {
  return pct === null ? 'N/A (0 denom)' : `${pct.toFixed(1)}%`;
}

function formatDateTime(iso: string | null): string {
  if (!iso) return '—';
  return new Date(iso).toLocaleString();
}

export function AdminBoothOperationDetailPage({ boothId }: { boothId: string }) {
  const [booth, setBooth] = useState<BoothOperationDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Booth Elector Roster (Name + Short Address)
  const [roster, setRoster] = useState<BoothElectorList | null>(null);
  const [rosterLoading, setRosterLoading] = useState(true);
  const [rosterSearchInput, setRosterSearchInput] = useState('');
  const [rosterSearch, setRosterSearch] = useState('');
  const [rosterStatus, setRosterStatus] = useState('all');
  const [rosterPage, setRosterPage] = useState(0);
  const ROSTER_PAGE_SIZE = 25;

  // Interview Detail Drawer
  const [selectedAssignmentId, setSelectedAssignmentId] = useState<string | null>(null);
  const [interviewDetail, setInterviewDetail] = useState<InterviewOperationDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);

  const loadBooth = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest<BoothOperationDetail>(`/operations/booths/${boothId}`);
      setBooth(res);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : 'Unable to load booth operational detail.'
      );
    } finally {
      setLoading(false);
    }
  }, [boothId]);

  useEffect(() => {
    loadBooth();
  }, [loadBooth]);

  const loadRoster = useCallback(async () => {
    setRosterLoading(true);
    try {
      const params = new URLSearchParams();
      if (rosterSearch.trim()) params.set('q', rosterSearch.trim());
      if (rosterStatus !== 'all') params.set('status', rosterStatus);
      params.set('limit', String(ROSTER_PAGE_SIZE));
      params.set('offset', String(rosterPage * ROSTER_PAGE_SIZE));
      const res = await apiRequest<BoothElectorList>(
        `/booths/${boothId}/electors?${params.toString()}`
      );
      setRoster(res);
    } catch {
      // Non-blocking if booth has no electors yet
    } finally {
      setRosterLoading(false);
    }
  }, [boothId, rosterSearch, rosterStatus, rosterPage]);

  useEffect(() => {
    loadRoster();
  }, [loadRoster]);

  const openInterviewDetail = useCallback(async (assignmentId: string) => {
    setSelectedAssignmentId(assignmentId);
    setInterviewDetail(null);
    setDetailError(null);
    setDetailLoading(true);
    try {
      const res = await apiRequest<InterviewOperationDetail>(
        `/operations/interviews/${assignmentId}`
      );
      setInterviewDetail(res);
    } catch (err) {
      setDetailError(
        err instanceof ApiError ? err.message : 'Unable to load anonymous interview details.'
      );
    } finally {
      setDetailLoading(false);
    }
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2 text-xs text-mapu-muted">
        <Link
          href="/admin/operations/booths"
          className="inline-flex items-center gap-1 font-semibold text-mapu-navy hover:underline"
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          <span>Booth Operations</span>
        </Link>
        <span>/</span>
        <span className="font-mono font-semibold text-mapu-text">
          {booth?.booth_code ?? boothId}
        </span>
      </div>

      <PageHeader
        eyebrow="Admin → Survey Operations → Booth Operations → Booth Workspace"
        title={booth ? (booth.booth_short || `${booth.booth_code} — ${booth.booth_name}`) : 'Booth Detail Workspace'}
        subtitle={
          booth
            ? `${booth.booth_name} · ${booth.constituency_code} (${booth.constituency_name}) · ${booth.state_name}`
            : 'Loading booth metadata and elector check-in register...'
        }
        actions={
          <>
            <a
              href={`/api/v1/operations/booths/${boothId}/export.csv`}
              className="h-9 inline-flex items-center gap-1.5 px-3 rounded-md border border-mapu-border bg-white text-xs font-semibold text-mapu-navy hover:bg-mapu-canvas"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Export CSV (Name + Address)</span>
            </a>
            <button
              type="button"
              onClick={() => {
                loadBooth();
                loadRoster();
              }}
              disabled={loading}
              className="h-9 inline-flex items-center gap-1.5 px-3.5 rounded-md bg-mapu-navy text-xs font-semibold text-white hover:bg-mapu-secondary disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              <span>Refresh</span>
            </button>
          </>
        }
      />

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-mapu-red/30 bg-red-50 px-4 py-3 text-xs text-mapu-red"
        >
          {error}
        </div>
      )}

      {loading && !booth ? (
        <div className="space-y-4">
          <SkeletonBlock className="h-36 w-full" />
          <SkeletonBlock className="h-28 w-full" />
          <SkeletonBlock className="h-64 w-full" />
        </div>
      ) : booth ? (
        <>
          {/* 1. Booth Overview & Provenance */}
          <section className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            <div className="lg:col-span-7 mapu-panel p-4 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-mapu-navy">
                  <MapPin className="w-3.5 h-3.5" />
                  <span>Booth Metadata &amp; Geography Provenance</span>
                </div>
                <StatusPill
                  label={booth.completion_state}
                  tone={completionStateTone(booth.completion_state)}
                />
              </div>

              <dl className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                <div className="rounded-md bg-mapu-canvas/60 border border-mapu-border p-2.5">
                  <dt className="text-[10px] font-semibold uppercase text-mapu-muted">Booth Identifier</dt>
                  <dd className="font-mono font-bold text-mapu-navy mt-0.5">{booth.booth_code}</dd>
                </div>
                <div className="rounded-md bg-mapu-canvas/60 border border-mapu-border p-2.5">
                  <dt className="text-[10px] font-semibold uppercase text-mapu-muted">Constituency &amp; State</dt>
                  <dd className="font-semibold text-mapu-text mt-0.5">
                    {booth.constituency_code} · {booth.constituency_name} ({booth.state_name})
                  </dd>
                </div>
                <div className="rounded-md bg-mapu-canvas/60 border border-mapu-border p-2.5">
                  <dt className="text-[10px] font-semibold uppercase text-mapu-muted">Geography Verification</dt>
                  <dd className="mt-1 flex items-center gap-2">
                    <StatusPill
                      label={booth.metadata_verification}
                      tone={booth.metadata_verification === 'VERIFIED' ? 'emerald' : 'gold'}
                    />
                    <span className="text-[11px] font-mono text-mapu-muted">
                      {booth.geography_verification}
                    </span>
                  </dd>
                </div>
                <div className="rounded-md bg-mapu-canvas/60 border border-mapu-border p-2.5">
                  <dt className="text-[10px] font-semibold uppercase text-mapu-muted">Coordinate Status</dt>
                  <dd className="mt-1 flex items-center gap-2">
                    <StatusPill
                      label={booth.coordinate_availability}
                      tone={booth.coordinate_availability === 'AVAILABLE' ? 'emerald' : 'slate'}
                    />
                    <span className="text-[11px] text-mapu-muted">
                      {booth.coordinate_availability === 'UNAVAILABLE'
                        ? 'No verified GPS pin stored'
                        : 'Verified coordinates'}
                    </span>
                  </dd>
                </div>
                <div className="sm:col-span-2 rounded-md bg-mapu-canvas/60 border border-mapu-border p-2.5">
                  <dt className="text-[10px] font-semibold uppercase text-mapu-muted">Official Source Provenance</dt>
                  <dd className="font-mono text-[11px] text-mapu-text break-all mt-0.5">
                    {booth.source_reference || 'No source provenance recorded'}
                  </dd>
                </div>
              </dl>
            </div>

            <div className="lg:col-span-5 mapu-panel p-4 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-mapu-navy">
                  <Users className="w-3.5 h-3.5" />
                  <span>Assigned Surveyors &amp; Activity</span>
                </div>
                <span className="text-[11px] font-mono text-mapu-muted">
                  {booth.assigned_surveyor_count} surveyor(s)
                </span>
              </div>

              <div className="rounded-md bg-mapu-canvas/60 border border-mapu-border p-3 text-xs space-y-2">
                {booth.assigned_surveyors.length > 0 ? (
                  <ul className="space-y-1">
                    {booth.assigned_surveyors.map((name) => (
                      <li key={name} className="flex items-center gap-2 font-medium text-mapu-text">
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                        <span>{name}</span>
                      </li>
                    ))}
                  </ul>
                ) : booth.assigned_surveyor_count > 0 ? (
                  <p className="text-mapu-muted">
                    {booth.assigned_surveyor_count} authorised surveyor(s) assigned (names hidden for read-only audit role).
                  </p>
                ) : (
                  <p className="text-mapu-muted">
                    No field surveyors are currently scoped or assigned to this polling station.
                  </p>
                )}
              </div>

              <div className="rounded-md bg-emerald-50/60 border border-emerald-200 p-3 text-[11px] text-emerald-900 flex items-start gap-2">
                <ShieldCheck className="w-4 h-4 text-emerald-700 shrink-0 mt-0.5" />
                <div>
                  <div className="font-semibold">Strict Non-Personal Data Boundary</div>
                  <p className="mt-0.5 text-emerald-800">
                    This register tracks anonymous session references only. No voter names, EPIC numbers, residential addresses, or phone numbers are stored or displayed.
                  </p>
                </div>
              </div>

              <div className="text-[11px] text-mapu-muted flex items-center gap-1.5">
                <Clock className="w-3.5 h-3.5" />
                <span>Last activity: {formatDateTime(booth.last_activity_at)}</span>
              </div>
            </div>
          </section>

          {/* 2. Booth Operational Analytics */}
          <section aria-label="Booth Analytics" className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            <KpiTile label="Started" value={booth.analytics.started} subtext="Total anonymous sessions" accent="navy" />
            <KpiTile label="Submitted" value={booth.analytics.submitted} subtext=">= 1 submitted visit" accent="emerald" />
            <KpiTile label="Pending" value={booth.analytics.pending} subtext="Awaiting next visit" accent="navy" />
            <KpiTile label="Declined" value={booth.analytics.declined} subtext="Consent refused" accent="slate" />
            <KpiTile label="Draft" value={booth.analytics.draft} subtext="Unsubmitted drafts" accent="gold" />
            <KpiTile
              label="Completed"
              value={booth.analytics.completed}
              subtext={`V1: ${formatPct(booth.analytics.visit_1_completion_pct)} · V2: ${formatPct(booth.analytics.visit_2_completion_pct)}`}
              accent="emerald"
            />
          </section>

          {/* 2B. Booth Elector Check-In Roster (Voter Name + Short Address) */}
          <section className="mapu-panel overflow-hidden">
            <div className="p-4 border-b border-mapu-border space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Users className="w-4 h-4 text-mapu-navy" />
                  <div>
                    <h2 className="text-sm font-bold text-mapu-navy">
                      Elector Check-In Roster ({roster?.total_electors?.toLocaleString() ?? 0} Electors)
                    </h2>
                    <p className="text-[11px] text-mapu-muted">
                      {booth.booth_short || booth.booth_name} · Showing {roster?.items.length ?? 0} of {roster?.total ?? 0} matching electors
                    </p>
                  </div>
                </div>
                {roster && (
                  <div className="flex flex-wrap items-center gap-1.5 text-[11px] font-mono">
                    <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 font-semibold">
                      Done: {roster.completed_count}
                    </span>
                    <span className="px-2 py-0.5 rounded bg-blue-50 text-mapu-navy font-semibold">
                      V1: {roster.visit_1_completed_count}
                    </span>
                    <span className="px-2 py-0.5 rounded bg-amber-50 text-amber-800 font-semibold">
                      Pending: {roster.pending_count}
                    </span>
                    <span className="px-2 py-0.5 rounded bg-slate-100 text-mapu-muted font-semibold">
                      Not Avail: {roster.not_available_count}
                    </span>
                  </div>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    setRosterPage(0);
                    setRosterSearch(rosterSearchInput.trim());
                  }}
                  className="flex items-center gap-1.5 flex-1 min-w-[220px] max-w-md"
                >
                  <div className="relative flex-1">
                    <Search className="w-3.5 h-3.5 text-mapu-muted absolute left-2.5 top-1/2 -translate-y-1/2" />
                    <input
                      type="search"
                      value={rosterSearchInput}
                      onChange={(e) => setRosterSearchInput(e.target.value)}
                      placeholder="Search voter name, address, EPIC, or serial #..."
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
                  aria-label="Filter electors by check-in status"
                  value={rosterStatus}
                  onChange={(e) => {
                    setRosterStatus(e.target.value);
                    setRosterPage(0);
                  }}
                  className="h-9 rounded-md border border-mapu-border bg-white px-2.5 text-xs text-mapu-text"
                >
                  <option value="all">All Statuses</option>
                  <option value="not_started">Not Started</option>
                  <option value="draft">Draft</option>
                  <option value="visit_1_completed">Visit 1 Completed</option>
                  <option value="visit_2_completed">Visit 2 Completed</option>
                  <option value="declined">Declined</option>
                  <option value="not_available">Not Available</option>
                </select>
              </div>
            </div>

            {rosterLoading && !roster ? (
              <div className="p-4">
                <SkeletonBlock className="h-48 w-full" />
              </div>
            ) : !roster || roster.items.length === 0 ? (
              <div className="p-8 text-center text-xs text-mapu-muted">
                No elector records match the current filter for {booth.booth_code}.
              </div>
            ) : (
              <>
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse text-xs">
                    <thead>
                      <tr className="bg-mapu-canvas/80 border-b border-mapu-border text-[11px] font-semibold uppercase tracking-wide text-mapu-muted">
                        <th className="py-2.5 px-3 whitespace-nowrap">#</th>
                        <th className="py-2.5 px-3 whitespace-nowrap">Voter Name</th>
                        <th className="py-2.5 px-3">Short Address</th>
                        <th className="py-2.5 px-3 whitespace-nowrap">Age / Gender</th>
                        <th className="py-2.5 px-3 whitespace-nowrap">EPIC</th>
                        <th className="py-2.5 px-3 whitespace-nowrap">Visit 1</th>
                        <th className="py-2.5 px-3 whitespace-nowrap">Visit 2</th>
                        <th className="py-2.5 px-3 whitespace-nowrap">Status</th>
                        <th className="py-2.5 px-3 text-right whitespace-nowrap">Interview</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-mapu-border">
                      {roster.items.map((el: BoothElectorRow) => (
                        <tr key={el.elector_id} className="hover:bg-mapu-canvas/50">
                          <td className="py-2 px-3 font-mono text-mapu-muted whitespace-nowrap">
                            {el.serial_number}
                          </td>
                          <td className="py-2 px-3 font-semibold text-mapu-navy whitespace-nowrap">
                            <div>{el.full_name}</div>
                            {el.relative_name && (
                              <div className="text-[10px] font-normal text-mapu-muted">
                                {el.relative_type || 'Rel'}: {el.relative_name}
                              </div>
                            )}
                          </td>
                          <td className="py-2 px-3 max-w-[240px]">
                            <div
                              className="truncate text-mapu-text"
                              title={`${el.address} · ${booth.booth_name}`}
                            >
                              {el.short_address}
                            </div>
                          </td>
                          <td className="py-2 px-3 whitespace-nowrap text-mapu-muted">
                            {el.age ?? '—'} · {el.gender ?? '—'}
                          </td>
                          <td className="py-2 px-3 font-mono text-[11px] text-mapu-muted whitespace-nowrap">
                            {el.epic_no || '—'}
                          </td>
                          <td className="py-2 px-3 whitespace-nowrap">
                            <StatusPill
                              label={el.visit_1_status.toUpperCase()}
                              tone={
                                el.visit_1_status === 'submitted'
                                  ? 'emerald'
                                  : el.visit_1_status === 'draft'
                                  ? 'gold'
                                  : 'slate'
                              }
                            />
                          </td>
                          <td className="py-2 px-3 whitespace-nowrap">
                            <StatusPill
                              label={el.visit_2_status.toUpperCase()}
                              tone={
                                el.visit_2_status === 'submitted'
                                  ? 'emerald'
                                  : el.visit_2_status === 'draft'
                                  ? 'gold'
                                  : 'slate'
                              }
                            />
                          </td>
                          <td className="py-2 px-3 whitespace-nowrap">
                            <StatusPill
                              label={el.checkin_status.toUpperCase()}
                              tone={
                                el.checkin_status === 'completed' ||
                                el.checkin_status === 'visit_2_completed'
                                  ? 'emerald'
                                  : el.checkin_status === 'visit_1_completed'
                                  ? 'navy'
                                  : el.checkin_status === 'draft'
                                  ? 'gold'
                                  : el.checkin_status === 'declined' ||
                                    el.checkin_status === 'not_available'
                                  ? 'red'
                                  : 'slate'
                              }
                            />
                          </td>
                          <td className="py-2 px-3 text-right whitespace-nowrap">
                            {el.assignment_id ? (
                              <button
                                type="button"
                                onClick={() => openInterviewDetail(el.assignment_id!)}
                                className="inline-flex items-center gap-1 px-2 py-1 rounded border border-mapu-border bg-white text-[11px] font-semibold text-mapu-navy hover:bg-mapu-navy hover:text-white"
                              >
                                <Eye className="w-3 h-3" />
                                <span>{el.reference_code || 'Detail'}</span>
                              </button>
                            ) : (
                              <span className="text-[11px] text-mapu-muted">—</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div className="px-4 py-2.5 border-t border-mapu-border bg-mapu-canvas/40 flex items-center justify-between text-xs text-mapu-muted">
                  <span>
                    Page {rosterPage + 1} of {Math.max(1, Math.ceil(roster.total / ROSTER_PAGE_SIZE))} ({roster.total} electors)
                  </span>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      disabled={rosterPage === 0}
                      onClick={() => setRosterPage((p) => Math.max(0, p - 1))}
                      className="h-8 px-2.5 inline-flex items-center gap-1 rounded border border-mapu-border bg-white text-mapu-navy disabled:opacity-40"
                    >
                      <ChevronLeft className="w-3.5 h-3.5" />
                      <span>Prev</span>
                    </button>
                    <button
                      type="button"
                      disabled={(rosterPage + 1) * ROSTER_PAGE_SIZE >= roster.total}
                      onClick={() => setRosterPage((p) => p + 1)}
                      className="h-8 px-2.5 inline-flex items-center gap-1 rounded border border-mapu-border bg-white text-mapu-navy disabled:opacity-40"
                    >
                      <span>Next</span>
                      <ChevronRight className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              </>
            )}
          </section>

          {/* 3. Interview Register */}
          <section className="mapu-panel overflow-hidden">
            <div className="p-4 border-b border-mapu-border flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <ClipboardList className="w-4 h-4 text-mapu-navy" />
                <div>
                  <h2 className="text-sm font-bold text-mapu-navy">
                    Anonymous Interview Register ({booth.interviews.length})
                  </h2>
                  <p className="text-[11px] text-mapu-muted">
                    Select any anonymous interview reference to inspect questionnaire version, permitted issue responses, consent disposition, and audit trail.
                  </p>
                </div>
              </div>
            </div>

            {booth.interviews.length === 0 ? (
              <div className="p-10 text-center text-xs text-mapu-muted">
                No anonymous interview sessions have been started at {booth.booth_code} yet (Status: NOT_STARTED).
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-xs">
                  <thead>
                    <tr className="bg-mapu-canvas/80 border-b border-mapu-border text-[11px] font-semibold uppercase tracking-wide text-mapu-muted">
                      <th className="py-2.5 px-3 whitespace-nowrap">Reference &amp; Voter</th>
                      <th className="py-2.5 px-3">Questionnaire &amp; Version</th>
                      <th className="py-2.5 px-3 whitespace-nowrap">Consent</th>
                      <th className="py-2.5 px-3 whitespace-nowrap">Visit 1</th>
                      <th className="py-2.5 px-3 whitespace-nowrap">Visit 2</th>
                      <th className="py-2.5 px-3 whitespace-nowrap">Submission Status</th>
                      <th className="py-2.5 px-3 whitespace-nowrap">Classification</th>
                      <th className="py-2.5 px-3 whitespace-nowrap">Submitted At</th>
                      <th className="py-2.5 px-3 text-right whitespace-nowrap">Inspect</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-mapu-border">
                    {booth.interviews.map((item: BoothInterviewItem) => (
                      <tr key={item.assignment_id} className="hover:bg-mapu-canvas/50">
                        <td className="py-2.5 px-3 whitespace-nowrap">
                          <div className="font-semibold text-mapu-navy">
                            {item.elector_name || item.reference_code}
                          </div>
                          <div className="flex items-center gap-1.5 text-[11px] font-mono text-mapu-muted">
                            <span>{item.reference_code}</span>
                            {item.short_address && (
                              <span
                                className="truncate max-w-[160px] font-sans"
                                title={item.elector_address || item.short_address}
                              >
                                · {item.short_address}
                              </span>
                            )}
                            {item.is_synthetic && (
                              <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 text-[10px] font-semibold">
                                SYN
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="py-2.5 px-3 text-mapu-text">
                          {item.questionnaire_code ? (
                            <div>
                              <span className="font-medium">{item.questionnaire_title}</span>
                              <span className="ml-1.5 font-mono text-[11px] text-mapu-muted">
                                {item.questionnaire_code} v{item.questionnaire_version}
                              </span>
                            </div>
                          ) : (
                            <span className="text-mapu-muted">No visit started</span>
                          )}
                        </td>
                        <td className="py-2.5 px-3 whitespace-nowrap">
                          <StatusPill
                            label={item.consent_status.toUpperCase()}
                            tone={
                              item.consent_status === 'granted'
                                ? 'emerald'
                                : item.consent_status === 'declined'
                                ? 'red'
                                : 'slate'
                            }
                          />
                        </td>
                        <td className="py-2.5 px-3 whitespace-nowrap">
                          <StatusPill
                            label={item.visit_1_state}
                            tone={
                              item.visit_1_state === 'SUBMITTED'
                                ? 'emerald'
                                : item.visit_1_state === 'DRAFT'
                                ? 'gold'
                                : 'slate'
                            }
                          />
                        </td>
                        <td className="py-2.5 px-3 whitespace-nowrap">
                          <StatusPill
                            label={item.visit_2_state}
                            tone={
                              item.visit_2_state === 'SUBMITTED'
                                ? 'emerald'
                                : item.visit_2_state === 'DRAFT'
                                ? 'gold'
                                : 'slate'
                            }
                          />
                        </td>
                        <td className="py-2.5 px-3 whitespace-nowrap text-mapu-text">
                          {item.submission_status}
                        </td>
                        <td className="py-2.5 px-3 whitespace-nowrap">
                          <StatusPill
                            label={item.completion_state}
                            tone={completionStateTone(item.completion_state)}
                          />
                        </td>
                        <td className="py-2.5 px-3 whitespace-nowrap font-mono text-[11px] text-mapu-muted">
                          {formatDateTime(item.submitted_at)}
                        </td>
                        <td className="py-2.5 px-3 text-right whitespace-nowrap">
                          <button
                            type="button"
                            onClick={() => openInterviewDetail(item.assignment_id)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-mapu-border bg-white text-[11px] font-semibold text-mapu-navy hover:bg-mapu-navy hover:text-white transition-colors"
                          >
                            <Eye className="w-3 h-3" />
                            <span>Detail</span>
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      ) : null}

      {/* 4. Interview Detail Slide-Over Drawer */}
      <SlideOverDrawer
        open={selectedAssignmentId !== null}
        onClose={() => setSelectedAssignmentId(null)}
        title={
          interviewDetail
            ? interviewDetail.elector_name
              ? `${interviewDetail.elector_name} (${interviewDetail.reference_code})`
              : `Interview: ${interviewDetail.reference_code}`
            : 'Interview Detail'
        }
        subtitle={
          interviewDetail
            ? `${interviewDetail.booth_short || interviewDetail.booth_code}${interviewDetail.short_address ? ` · ${interviewDetail.short_address}` : ''}`
            : undefined
        }
      >
        {detailLoading ? (
          <div className="space-y-3">
            <SkeletonBlock className="h-20 w-full" />
            <SkeletonBlock className="h-40 w-full" />
            <SkeletonBlock className="h-32 w-full" />
          </div>
        ) : detailError ? (
          <div className="rounded-md border border-mapu-red/30 bg-red-50 p-3 text-xs text-mapu-red">
            {detailError}
          </div>
        ) : interviewDetail ? (
          <div className="space-y-5 text-xs">
            {/* Classification & Consent */}
            <div className="rounded-lg border border-mapu-border bg-mapu-canvas/50 p-3.5 space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-mono font-bold text-mapu-navy">
                  {interviewDetail.reference_code}
                </span>
                <StatusPill
                  label={interviewDetail.completion_state}
                  tone={completionStateTone(interviewDetail.completion_state)}
                />
              </div>
              <div className="grid grid-cols-2 gap-2 text-[11px]">
                <div>
                  <span className="text-mapu-muted block">Consent Disposition</span>
                  <span className="font-semibold text-mapu-text uppercase">
                    {interviewDetail.consent_status}
                  </span>
                </div>
                <div>
                  <span className="text-mapu-muted block">Consent Version</span>
                  <span className="font-mono text-mapu-text">
                    {interviewDetail.consent_version ?? '—'}
                  </span>
                </div>
                <div>
                  <span className="text-mapu-muted block">Consent Timestamp</span>
                  <span className="font-mono text-mapu-text">
                    {formatDateTime(interviewDetail.consent_recorded_at)}
                  </span>
                </div>
                <div>
                  <span className="text-mapu-muted block">Latest Submitted</span>
                  <span className="font-mono text-mapu-text">
                    {formatDateTime(interviewDetail.latest_submitted_at)}
                  </span>
                </div>
              </div>
            </div>

            {/* Visit History & Permitted Issue Answers */}
            <div className="space-y-3">
              <div className="flex items-center gap-1.5 font-bold uppercase tracking-wide text-mapu-navy text-[11px]">
                <FileCheck2 className="w-3.5 h-3.5" />
                <span>Visit History &amp; Permitted Issue Responses ({interviewDetail.visits.length})</span>
              </div>

              {interviewDetail.visits.length === 0 ? (
                <div className="rounded-md border border-mapu-border p-3.5 text-mapu-muted flex items-start gap-2">
                  <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5 text-amber-600" />
                  <span>
                    {interviewDetail.consent_status === 'declined'
                      ? 'Consent was declined. No visits or survey responses were recorded.'
                      : 'No visits have been initiated for this anonymous reference yet.'}
                  </span>
                </div>
              ) : (
                interviewDetail.visits.map((visit) => (
                  <div
                    key={visit.visit_id}
                    className="rounded-lg border border-mapu-border bg-white p-3.5 space-y-3"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-mapu-border pb-2">
                      <div>
                        <div className="font-bold text-mapu-navy">
                          Visit {visit.visit_number} · {visit.survey_title}
                        </div>
                        <div className="font-mono text-[11px] text-mapu-muted">
                          {visit.survey_code} v{visit.survey_version_number} · Validation:{' '}
                          {visit.validation_status} ({visit.answered_count}/{visit.required_count} required)
                        </div>
                      </div>
                      <StatusPill
                        label={visit.status.toUpperCase()}
                        tone={visit.status === 'submitted' ? 'emerald' : 'gold'}
                      />
                    </div>

                    <div className="grid grid-cols-2 gap-2 text-[11px] text-mapu-muted">
                      <div>Started: {formatDateTime(visit.started_at)}</div>
                      <div>Submitted: {formatDateTime(visit.submitted_at)}</div>
                    </div>

                    <div className="space-y-2">
                      {visit.answers.map((ans) => (
                        <div
                          key={ans.question_id}
                          className="rounded-md bg-mapu-canvas/60 border border-mapu-border p-2.5"
                        >
                          <div className="font-medium text-mapu-text">{ans.prompt_text}</div>
                          <div className="mt-1 text-mapu-navy font-semibold">
                            {ans.selected_option_labels.length > 0
                              ? ans.selected_option_labels.join(', ')
                              : ans.yes_no_value !== null
                              ? ans.yes_no_value
                                ? 'Yes'
                                : 'No'
                              : ans.numeric_value !== null
                              ? String(ans.numeric_value)
                              : ans.text_value
                              ? ans.text_value
                              : '— (No answer)'}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                ))
              )}
            </div>

            {/* Audit Trail */}
            <div className="space-y-2">
              <div className="flex items-center gap-1.5 font-bold uppercase tracking-wide text-mapu-navy text-[11px]">
                <ShieldCheck className="w-3.5 h-3.5" />
                <span>Audit Trail ({interviewDetail.audit_history.length})</span>
              </div>
              {interviewDetail.audit_history.length === 0 ? (
                <p className="text-mapu-muted">No audit events recorded for this session.</p>
              ) : (
                <div className="rounded-lg border border-mapu-border divide-y divide-mapu-border">
                  {interviewDetail.audit_history.map((ev) => (
                    <div key={ev.id} className="p-2.5 flex items-center justify-between gap-2">
                      <div>
                        <div className="font-mono font-semibold text-mapu-navy">{ev.action}</div>
                        <div className="text-[11px] text-mapu-muted">
                          {ev.target_type} · {formatDateTime(ev.created_at)}
                        </div>
                      </div>
                      <StatusPill
                        label={ev.outcome.toUpperCase()}
                        tone={ev.outcome === 'success' ? 'emerald' : 'red'}
                      />
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        ) : null}
      </SlideOverDrawer>
    </div>
  );
}
