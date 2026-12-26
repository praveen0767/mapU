'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { useParams, useRouter } from 'next/navigation';
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  FileCheck2,
  Loader2,
  MapPin,
  Search,
  UserCheck,
  UserX,
  XCircle,
} from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { useLocale } from '../i18n';
import { SurveyorMobileShell } from '../components/surveyor/SurveyorMobileShell';
import type {
  Assignment,
  BoothElectorList,
  BoothElectorRow,
  SurveyorBoothSummary,
} from '../types';

const PAGE_SIZE = 20;

const STATUS_FILTERS: Array<{ key: string; label: string }> = [
  { key: 'all', label: 'All' },
  { key: 'not_started', label: 'Pending' },
  { key: 'draft', label: 'Draft' },
  { key: 'visit_1_completed', label: 'V1 Done' },
  { key: 'visit_2_completed', label: 'Done' },
  { key: 'declined', label: 'Declined' },
  { key: 'not_available', label: 'Not Avail' },
];

export function SurveyorBoothDetailPage() {
  const { t } = useLocale();
  const params = useParams<{ boothId: string }>();
  const boothId = params?.boothId;
  const router = useRouter();

  const [booth, setBooth] = useState<SurveyorBoothSummary | null>(null);
  const [roster, setRoster] = useState<BoothElectorList | null>(null);
  const [loading, setLoading] = useState(true);
  const [rosterLoading, setRosterLoading] = useState(false);
  const [startingElectorId, setStartingElectorId] = useState<string | null>(null);
  const [togglingElectorId, setTogglingElectorId] = useState<string | null>(null);
  const [showManualEntry, setShowManualEntry] = useState(false);
  const [manualName, setManualName] = useState('');
  const [manualLocality, setManualLocality] = useState('');
  const [manualSubmitting, setManualSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [searchInput, setSearchInput] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [page, setPage] = useState(0);
  const startLockRef = useRef(false);

  const loadBoothMeta = useCallback(async () => {
    if (!boothId) return;
    setLoading(true);
    setError(null);
    try {
      const boothsRes = await apiRequest<SurveyorBoothSummary[]>('/me/booths');
      setBooth(boothsRes.find((b) => b.booth_id === boothId) || null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('mobileSurvey.networkError'));
    } finally {
      setLoading(false);
    }
  }, [boothId, t]);

  const loadRoster = useCallback(async () => {
    if (!boothId) return;
    setRosterLoading(true);
    try {
      const p = new URLSearchParams();
      if (searchQuery.trim()) p.set('q', searchQuery.trim());
      if (statusFilter !== 'all') p.set('status', statusFilter);
      p.set('limit', String(PAGE_SIZE));
      p.set('offset', String(page * PAGE_SIZE));
      const res = await apiRequest<BoothElectorList>(`/booths/${boothId}/electors?${p.toString()}`);
      setRoster(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('mobileSurvey.networkError'));
    } finally {
      setRosterLoading(false);
    }
  }, [boothId, searchQuery, statusFilter, page, t]);

  useEffect(() => {
    loadBoothMeta();
  }, [loadBoothMeta]);

  useEffect(() => {
    loadRoster();
  }, [loadRoster]);

  const handleElectorInterview = async (el: BoothElectorRow) => {
    if (!boothId || startLockRef.current) return;

    // If assignment already exists, route directly to the right stage
    if (el.assignment_id) {
      if (el.consent_status === 'pending') {
        router.push(`/field/assignments/${el.assignment_id}/consent`);
        return;
      }
      if (el.visit_1_status === 'not_started' || el.visit_1_status === 'draft') {
        router.push(`/field/assignments/${el.assignment_id}/visit/1`);
        return;
      }
      if (el.visit_1_status === 'submitted' && el.visit_2_status !== 'submitted') {
        router.push(`/field/assignments/${el.assignment_id}/visit/2`);
        return;
      }
      router.push('/field/submissions');
      return;
    }

    startLockRef.current = true;
    setStartingElectorId(el.elector_id);
    setError(null);
    try {
      const created = await apiRequest<Assignment>('/me/interviews', {
        method: 'POST',
        body: JSON.stringify({
          booth_id: boothId,
          elector_id: el.elector_id,
          is_synthetic: el.is_synthetic,
        }),
      });
      router.push(`/field/assignments/${created.id}/consent`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('mobileSurvey.networkError'));
      setStartingElectorId(null);
      startLockRef.current = false;
    }
  };

  const handleToggleAvailability = async (el: BoothElectorRow) => {
    if (!boothId || togglingElectorId) return;
    setTogglingElectorId(el.elector_id);
    setError(null);
    const nextStatus = el.availability_status === 'not_available' ? 'available' : 'not_available';
    try {
      await apiRequest(`/booths/${boothId}/electors/${el.elector_id}/availability`, {
        method: 'PATCH',
        body: JSON.stringify({ availability_status: nextStatus }),
      });
      await loadRoster();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('mobileSurvey.networkError'));
    } finally {
      setTogglingElectorId(null);
    }
  };

  const isSingleVisitActive = booth?.active_questionnaire?.requires_visit_2 === false;
  const visibleFilters = isSingleVisitActive
    ? [
        { key: 'all', label: 'All' },
        { key: 'not_started', label: 'Pending' },
        { key: 'draft', label: 'Draft' },
        { key: 'visit_2_completed', label: 'Done' },
        { key: 'declined', label: 'Declined' },
        { key: 'not_available', label: 'Not Avail' },
      ]
    : STATUS_FILTERS;

  const totalPages = roster ? Math.max(1, Math.ceil(roster.total / PAGE_SIZE)) : 1;
  const completedElectors = roster?.completed_count ?? booth?.completed_workflows ?? 0;
  const handleStartManualInterview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!boothId || manualSubmitting || !manualName.trim()) return;
    setManualSubmitting(true);
    setError(null);
    try {
      const created = await apiRequest<Assignment>('/me/interviews', {
        method: 'POST',
        body: JSON.stringify({ booth_id: boothId, is_synthetic: false }),
      });
      router.push(`/field/assignments/${created.id}/consent`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('mobileSurvey.networkError'));
      setManualSubmitting(false);
    }
  };

  const totalElectors = roster?.total_electors ?? booth?.total_electors ?? 0;
  const completionPct =
    totalElectors > 0 ? Math.min(100, Math.round((completedElectors / totalElectors) * 100)) : 0;

  const bottomBar =
    !loading && booth ? (
      <Link
        href="/field/booths"
        className="survey-touch-target w-full inline-flex items-center justify-center gap-1.5 rounded-xl border border-mapu-border bg-white px-4 py-2.5 text-sm font-semibold text-mapu-navy"
      >
        <ArrowLeft className="w-4 h-4" />
        <span>{t('mobileSurvey.myBoothsHeading')}</span>
      </Link>
    ) : null;

  return (
    <SurveyorMobileShell
      title={booth ? (booth.booth_short || booth.booth_code) : t('mobileSurvey.boothWorkspaceTitle')}
      subtitle={booth ? `${booth.constituency_code} · ${totalElectors} electors` : undefined}
      bottomBar={bottomBar}
    >
      <div className="space-y-4">
        {error && (
          <div
            role="alert"
            className="rounded-xl border border-mapu-red/35 bg-red-50 p-3.5 flex items-start gap-2 text-xs text-mapu-red"
          >
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <div className="flex-1 space-y-1.5">
              <div>{error}</div>
              <button
                type="button"
                onClick={() => {
                  loadBoothMeta();
                  loadRoster();
                }}
                className="font-bold underline"
              >
                {t('mobileSurvey.retry')}
              </button>
            </div>
          </div>
        )}

        {loading ? (
          <div className="bg-white rounded-xl border border-mapu-border p-8 flex flex-col items-center gap-2 text-sm text-mapu-muted">
            <Loader2 className="w-6 h-6 animate-spin text-mapu-navy" />
            <span>{t('app.loading')}</span>
          </div>
        ) : !booth ? (
          <div className="bg-white rounded-xl border border-mapu-border p-6 text-center space-y-3">
            <div className="text-sm font-semibold text-mapu-navy">
              {t('mobileSurvey.noAssignedBooths')}
            </div>
            <Link
              href="/field"
              className="survey-touch-target inline-flex items-center justify-center w-full rounded-xl bg-mapu-navy text-white text-sm font-semibold px-4"
            >
              {t('mobileSurvey.myBoothsHeading')}
            </Link>
          </div>
        ) : (
          <>
            {/* Booth Header & Progress Card */}
            <div className="bg-white rounded-xl border border-mapu-border p-4 space-y-3 shadow-xs">
              <div className="min-w-0">
                <div className="flex items-center gap-1.5 text-xs font-mono font-bold text-mapu-gold-text">
                  <MapPin className="w-3.5 h-3.5 shrink-0" />
                  <span>
                    {booth.constituency_code} · {booth.booth_code}
                  </span>
                </div>
                <h1
                  className="text-base font-bold text-mapu-navy leading-snug mt-0.5 break-words"
                  title={booth.booth_name}
                >
                  {booth.booth_short || booth.booth_name}
                </h1>
                <div className="text-xs text-mapu-muted mt-0.5 break-words">{booth.booth_name}</div>
              </div>

              {booth.active_questionnaire && (
                <div className="rounded-lg bg-mapu-canvas border border-mapu-border px-3 py-2 flex items-start gap-2 text-xs">
                  <FileCheck2 className="w-4 h-4 text-mapu-navy shrink-0 mt-0.5" />
                  <div className="min-w-0">
                    <div className="font-semibold text-mapu-navy truncate">
                      {booth.active_questionnaire.title}
                    </div>
                    <div className="font-mono text-[11px] text-mapu-muted">
                      {booth.active_questionnaire.code} v{booth.active_questionnaire.version_number}
                    </div>
                  </div>
                </div>
              )}

              {/* Elector Progress Bar */}
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-mapu-navy">Elector Progress</span>
                  <span className="font-mono font-bold text-emerald-700">
                    {completedElectors}/{totalElectors} completed ({completionPct}%)
                  </span>
                </div>
                <div className="h-2 rounded-full bg-mapu-canvas overflow-hidden border border-mapu-border">
                  <div
                    className="h-full bg-emerald-600 transition-all"
                    style={{ width: `${completionPct}%` }}
                  />
                </div>
              </div>

              <div className="grid grid-cols-5 gap-1 text-center">
                <div className="rounded-lg bg-mapu-canvas border border-mapu-border py-1.5 px-1">
                  <div className="text-[9px] font-semibold uppercase text-mapu-muted">Total</div>
                  <div className="text-sm font-extrabold text-mapu-navy tabular-nums">
                    {totalElectors}
                  </div>
                </div>
                <div className="rounded-lg bg-mapu-canvas border border-mapu-border py-1.5 px-1">
                  <div className="text-[9px] font-semibold uppercase text-mapu-muted">Done</div>
                  <div className="text-sm font-extrabold text-emerald-700 tabular-nums">
                    {roster?.completed_count ?? 0}
                  </div>
                </div>
                <div className="rounded-lg bg-mapu-canvas border border-mapu-border py-1.5 px-1">
                  <div className="text-[9px] font-semibold uppercase text-mapu-muted">V1</div>
                  <div className="text-sm font-extrabold text-mapu-navy tabular-nums">
                    {roster?.visit_1_completed_count ?? 0}
                  </div>
                </div>
                <div className="rounded-lg bg-mapu-canvas border border-mapu-border py-1.5 px-1">
                  <div className="text-[9px] font-semibold uppercase text-mapu-muted">Drafts</div>
                  <div className="text-sm font-extrabold text-mapu-gold-text tabular-nums">
                    {roster?.draft_count ?? 0}
                  </div>
                </div>
                <div className="rounded-lg bg-mapu-canvas border border-mapu-border py-1.5 px-1">
                  <div className="text-[9px] font-semibold uppercase text-mapu-muted">Declined</div>
                  <div className="text-sm font-extrabold text-mapu-muted tabular-nums">
                    {(roster?.declined_count ?? 0) + (roster?.not_available_count ?? 0)}
                  </div>
                </div>
              </div>
            </div>

            {/* Search & Filter Controls for Person-by-Person Check-In */}
            <div className="space-y-2.5">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  setPage(0);
                  setSearchQuery(searchInput.trim());
                }}
                className="flex items-center gap-1.5"
              >
                <div className="relative flex-1 min-w-0">
                  <Search className="w-4 h-4 text-mapu-muted absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    type="search"
                    value={searchInput}
                    onChange={(e) => setSearchInput(e.target.value)}
                    placeholder="Search voter name, address, or #..."
                    className="w-full min-h-[44px] rounded-xl border border-mapu-border bg-white pl-9 pr-3 text-sm text-mapu-text"
                  />
                </div>
                <button
                  type="submit"
                  className="min-h-[44px] px-3.5 rounded-xl bg-mapu-navy text-xs font-bold text-white shrink-0"
                >
                  Find
                </button>
              </form>

              <div className="flex flex-wrap gap-1.5">
                {visibleFilters.map((f) => (
                  <button
                    key={f.key}
                    type="button"
                    onClick={() => {
                      setStatusFilter(f.key);
                      setPage(0);
                    }}
                    className={`min-h-[34px] px-2.5 rounded-lg text-xs font-semibold transition-colors ${
                      statusFilter === f.key
                        ? 'bg-mapu-navy text-white'
                        : 'bg-white border border-mapu-border text-mapu-muted'
                    }`}
                  >
                    {f.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Person-by-Person Elector Roster */}
            <div className="space-y-2.5">
              <div className="flex items-center justify-between px-0.5">
                <h2 className="text-xs font-bold uppercase tracking-wider text-mapu-navy">
                  Booth Elector Roll ({roster?.total ?? 0})
                </h2>
                <Link
                  href="/field/submissions"
                  className="text-xs font-semibold text-mapu-navy underline"
                >
                  {t('mobileSurvey.viewSubmissions')}
                </Link>
              </div>

              {rosterLoading && !roster ? (
                <div className="space-y-2.5">
                  {[1, 2, 3].map((i) => (
                    <div
                      key={i}
                      className="h-32 rounded-xl bg-white border border-mapu-border animate-pulse"
                    />
                  ))}
                </div>
              ) : !roster || roster.items.length === 0 ? (
                <div className="bg-white rounded-xl border border-mapu-border p-5 space-y-3 text-center">
                  <div className="text-xs text-mapu-muted">
                    No electors match the current search or filter.
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setManualName(searchQuery.trim());
                      setShowManualEntry(true);
                    }}
                    className="survey-touch-target w-full rounded-xl border border-mapu-navy bg-mapu-tint/60 px-4 py-2.5 text-xs font-bold text-mapu-navy"
                  >
                    Voter not found? Record manually.
                  </button>
                  {showManualEntry && (
                    <form
                      onSubmit={handleStartManualInterview}
                      className="text-left space-y-2.5 pt-2 border-t border-mapu-border"
                    >
                      <div className="text-xs font-bold text-mapu-navy">
                        Manual Unverified Respondent Entry
                      </div>
                      <input
                        type="text"
                        required
                        value={manualName}
                        onChange={(e) => setManualName(e.target.value)}
                        placeholder="Respondent full name (exact spelling)"
                        className="w-full min-h-[42px] rounded-xl border border-mapu-border px-3 text-sm"
                      />
                      <input
                        type="text"
                        value={manualLocality}
                        onChange={(e) => setManualLocality(e.target.value)}
                        placeholder="Locality / House No. (optional)"
                        className="w-full min-h-[42px] rounded-xl border border-mapu-border px-3 text-sm"
                      />
                      <button
                        type="submit"
                        disabled={manualSubmitting || !manualName.trim()}
                        className="survey-touch-target w-full rounded-xl bg-mapu-navy px-4 py-2.5 text-xs font-bold text-white disabled:opacity-50"
                      >
                        {manualSubmitting ? 'Starting…' : 'Start Interview (Unverified)'}
                      </button>
                    </form>
                  )}
                </div>
              ) : (
                <div className="space-y-2.5">
                  {roster.items.map((el) => {
                    const isStarting = startingElectorId === el.elector_id;
                    const isToggling = togglingElectorId === el.elector_id;
                    const isDeclined = el.checkin_status === 'declined';
                    const isDone =
                      el.checkin_status === 'completed' || el.checkin_status === 'visit_2_completed';
                    const isNotAvail = el.checkin_status === 'not_available';

                    let ctaLabel = 'Start Interview';
                    if (el.assignment_id) {
                      if (el.consent_status === 'pending') ctaLabel = 'Continue Consent';
                      else if (el.visit_1_status === 'draft')
                        ctaLabel = isSingleVisitActive ? 'Resume Draft' : 'Resume Visit 1 Draft';
                      else if (el.visit_1_status === 'not_started')
                        ctaLabel = isSingleVisitActive ? 'Start Survey' : 'Start Visit 1';
                      else if (el.visit_2_status === 'draft') ctaLabel = 'Resume Visit 2 Draft';
                      else if (
                        !isSingleVisitActive &&
                        el.visit_1_status === 'submitted' &&
                        el.visit_2_status === 'not_started'
                      )
                        ctaLabel = 'Start Visit 2';
                    }

                    return (
                      <div
                        key={el.elector_id}
                        className="bg-white rounded-xl border border-mapu-border p-3.5 space-y-2.5 shadow-xs"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0 flex-1">
                            <div className="text-[11px] font-mono text-mapu-muted">
                              #{el.serial_number} · {el.booth_short}
                            </div>
                            <div className="text-[15px] font-bold text-mapu-navy leading-snug break-words mt-0.5">
                              {el.full_name}
                            </div>
                            <div
                              className="text-xs text-mapu-text leading-snug mt-0.5 break-words"
                              title={el.address}
                            >
                              {el.short_address}
                            </div>
                            <div className="text-[11px] text-mapu-muted mt-1 flex flex-wrap gap-x-2 gap-y-0.5">
                              {el.relative_name && (
                                <span>
                                  {el.relative_type || 'Rel'}: {el.relative_name}
                                </span>
                              )}
                              {el.age && <span>Age {el.age}</span>}
                              {el.gender && <span>{el.gender}</span>}
                              {el.epic_no && <span className="font-mono">{el.epic_no}</span>}
                            </div>
                          </div>
                          <span
                            className={`px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase shrink-0 ${
                              isDone
                                ? 'bg-emerald-50 text-emerald-700'
                                : el.checkin_status === 'visit_1_completed'
                                  ? 'bg-mapu-tint text-mapu-navy'
                                  : el.checkin_status === 'draft'
                                    ? 'bg-amber-50 text-mapu-gold-text'
                                    : isDeclined || isNotAvail
                                      ? 'bg-slate-100 text-mapu-muted'
                                      : 'bg-slate-50 text-mapu-muted border border-mapu-border'
                            }`}
                          >
                            {el.checkin_status.replace(/_/g, ' ')}
                          </span>
                        </div>

                        {el.reference_code && (
                          <div className="text-[11px] font-mono text-mapu-muted bg-mapu-canvas/70 rounded-lg px-2.5 py-1.5">
                            Ref: <strong className="text-mapu-navy">{el.reference_code}</strong> ·{' '}
                            {isSingleVisitActive ? (
                              <>
                                Survey: <strong>{el.visit_1_status}</strong>
                              </>
                            ) : (
                              <>
                                V1: <strong>{el.visit_1_status}</strong> · V2:{' '}
                                <strong>{el.visit_2_status}</strong>
                              </>
                            )}
                          </div>
                        )}

                        {isDone ? (
                          <Link
                            href="/field/submissions"
                            className="survey-touch-target w-full inline-flex items-center justify-center gap-1.5 rounded-xl bg-emerald-50 border border-emerald-200 px-3 py-2 text-xs font-semibold text-emerald-700"
                          >
                            <CheckCircle2 className="w-4 h-4" />
                            <span>Completed · View Receipt</span>
                          </Link>
                        ) : isDeclined ? (
                          <div className="min-h-[38px] rounded-xl bg-slate-50 border border-mapu-border flex items-center justify-center gap-1.5 text-xs font-semibold text-mapu-muted">
                            <XCircle className="w-4 h-4" />
                            <span>Consent Declined</span>
                          </div>
                        ) : (
                          <div className="flex items-center gap-2">
                            <button
                              type="button"
                              onClick={() => handleElectorInterview(el)}
                              disabled={isStarting || !booth.active_questionnaire}
                              className="survey-touch-target flex-1 inline-flex items-center justify-center gap-1.5 rounded-xl bg-mapu-navy px-3 py-2.5 text-sm font-semibold text-white active:bg-mapu-secondary disabled:opacity-50"
                            >
                              {isStarting ? (
                                <Loader2 className="w-4 h-4 animate-spin" />
                              ) : (
                                <>
                                  <span>{ctaLabel}</span>
                                  <ArrowRight className="w-4 h-4" />
                                </>
                              )}
                            </button>
                            {!el.assignment_id && (
                              <button
                                type="button"
                                onClick={() => handleToggleAvailability(el)}
                                disabled={isToggling}
                                title={isNotAvail ? 'Mark Available' : 'Mark Not Available'}
                                className="survey-touch-target px-3 rounded-xl border border-mapu-border bg-white text-xs font-semibold text-mapu-muted active:bg-mapu-canvas shrink-0 inline-flex items-center gap-1"
                              >
                                {isToggling ? (
                                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                                ) : isNotAvail ? (
                                  <>
                                    <UserCheck className="w-3.5 h-3.5 text-emerald-700" />
                                    <span>Avail</span>
                                  </>
                                ) : (
                                  <>
                                    <UserX className="w-3.5 h-3.5" />
                                    <span>N/A</span>
                                  </>
                                )}
                              </button>
                            )}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}

              {/* Mobile Pagination */}
              {roster && roster.total > PAGE_SIZE && (
                <div className="flex items-center justify-between pt-1 text-xs text-mapu-muted">
                  <span>
                    Page {page + 1} / {totalPages}
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={page === 0}
                      onClick={() => {
                        setPage((p) => Math.max(0, p - 1));
                        window.scrollTo({ top: 0, behavior: 'smooth' });
                      }}
                      className="min-h-[40px] px-3 inline-flex items-center gap-1 rounded-xl border border-mapu-border bg-white font-semibold text-mapu-navy disabled:opacity-40"
                    >
                      <ChevronLeft className="w-4 h-4" />
                      <span>Prev</span>
                    </button>
                    <button
                      type="button"
                      disabled={page + 1 >= totalPages}
                      onClick={() => {
                        setPage((p) => p + 1);
                        window.scrollTo({ top: 0, behavior: 'smooth' });
                      }}
                      className="min-h-[40px] px-3 inline-flex items-center gap-1 rounded-xl border border-mapu-border bg-white font-semibold text-mapu-navy disabled:opacity-40"
                    >
                      <span>Next</span>
                      <ChevronRight className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </SurveyorMobileShell>
  );
}
