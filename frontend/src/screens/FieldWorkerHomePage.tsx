'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  Calendar,
  CheckCircle2,
  ClipboardList,
  Clock,
  FileEdit,
  Loader2,
  MapPin,
  Plus,
  RefreshCw,
} from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useLocale } from '../i18n';
import { SurveyorMobileShell } from '../components/surveyor/SurveyorMobileShell';
import type { Assignment, DailyAssignment, SurveyorDashboard } from '../types';

export function FieldWorkerHomePage() {
  const { user } = useAuth();
  const { t } = useLocale();
  const router = useRouter();

  const [dashboard, setDashboard] = useState<SurveyorDashboard | null>(null);
  const [dailyAssignments, setDailyAssignments] = useState<DailyAssignment[]>([]);
  const [dailyBusyId, setDailyBusyId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const startLockRef = useRef(false);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [res, daily] = await Promise.all([
        apiRequest<SurveyorDashboard>('/me/dashboard'),
        apiRequest<DailyAssignment[]>('/me/daily-assignments').catch(() => []),
      ]);
      setDashboard(res);
      setDailyAssignments(daily);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('mobileSurvey.networkError'));
    } finally {
      setLoading(false);
    }
  }, [t]);

  const handleAcceptDaily = async (dailyId: string) => {
    setDailyBusyId(dailyId);
    setError(null);
    try {
      const updated = await apiRequest<DailyAssignment>(`/me/daily-assignments/${dailyId}/accept`, {
        method: 'POST',
      });
      setDailyAssignments((prev) => prev.map((d) => (d.id === dailyId ? updated : d)));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('mobileSurvey.networkError'));
    } finally {
      setDailyBusyId(null);
    }
  };

  const handleStartDaily = async (dailyId: string, boothId: string) => {
    setDailyBusyId(dailyId);
    setError(null);
    try {
      await apiRequest<Assignment>(`/me/daily-assignments/${dailyId}/start`, {
        method: 'POST',
      });
      router.push(`/field/booths/${boothId}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('mobileSurvey.networkError'));
      setDailyBusyId(null);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const handleQuickStartInterview = async () => {
    if (!dashboard || dashboard.booths.length === 0) return;
    if (dashboard.booths.length > 1) {
      router.push('/field/booths');
      return;
    }
    // Single-booth surveyor: open their assigned booth voter roll directly when electors exist
    const primaryBooth = dashboard.booths[0];
    if ((primaryBooth.total_electors ?? 0) > 0) {
      router.push(`/field/booths/${primaryBooth.booth_id}`);
      return;
    }
    if (startLockRef.current) return;
    startLockRef.current = true;
    setStarting(true);
    try {
      const created = await apiRequest<Assignment>('/me/interviews', {
        method: 'POST',
        body: JSON.stringify({
          booth_id: primaryBooth.booth_id,
          is_synthetic: true,
        }),
      });
      router.push(`/field/assignments/${created.id}/consent`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('mobileSurvey.networkError'));
      setStarting(false);
      startLockRef.current = false;
    }
  };

  const todayLabel = new Date().toLocaleDateString(undefined, {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  });

  const isSingleVisitActive = dashboard?.active_questionnaire?.requires_visit_2 === false;
  const alertCount =
    (dashboard?.draft_interviews || 0) +
    (dashboard?.failed_submissions_count || 0) +
    (isSingleVisitActive ? 0 : dashboard?.visit_2_pending || 0);

  const constituencyLabel =
    dashboard && dashboard.constituencies.length > 0
      ? dashboard.constituencies.map((c) => `${c.code} — ${c.name}`).join(', ')
      : t('mobileSurvey.appTitle');

  const startBtnLabel = t('mobileSurvey.startNewInterview').replace(/^\+\s*/, '');

  return (
    <SurveyorMobileShell
      title={t('mobileSurvey.myDayHeading')}
      subtitle={constituencyLabel}
      alertCount={alertCount}
      showTabNav
    >
      <div className="space-y-4">
        {/* Compact Operational Greeting & Active Questionnaire Banner */}
        <section className="bg-white rounded-xl border border-mapu-border p-4 space-y-3 shadow-xs">
          <div className="flex items-start justify-between gap-2">
            <div className="min-w-0">
              <div className="flex items-center gap-1.5 text-[11px] font-mono font-semibold text-mapu-gold-text uppercase">
                <Calendar className="w-3.5 h-3.5 shrink-0" />
                <span>{todayLabel}</span>
              </div>
              <h1 className="text-[18px] font-bold text-mapu-navy leading-snug mt-0.5 truncate">
                {t('mobileSurvey.greeting')}, {user?.display_name || 'Surveyor'}
              </h1>
              <div className="text-xs text-mapu-muted truncate">{constituencyLabel}</div>
            </div>
            <button
              type="button"
              onClick={loadDashboard}
              disabled={loading}
              aria-label={t('common.refresh')}
              className="w-10 h-10 inline-flex items-center justify-center rounded-lg border border-mapu-border bg-mapu-canvas text-mapu-navy shrink-0 active:bg-mapu-surface"
            >
              <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            </button>
          </div>

          <div className="pt-2.5 border-t border-mapu-border flex flex-wrap items-center justify-between gap-2 text-[11px]">
            <div className="inline-flex items-center gap-1.5 min-w-0">
              <span className="font-mono font-semibold text-mapu-navy truncate">
                {dashboard?.active_questionnaire
                  ? `${dashboard.active_questionnaire.code} v${dashboard.active_questionnaire.version_number}`
                  : t('mobileSurvey.noActiveSurvey')}
              </span>
              {isSingleVisitActive && (
                <span className="px-2 py-0.5 rounded-md bg-mapu-success-container text-mapu-success border border-mapu-success/20 text-[10px] font-semibold whitespace-nowrap">
                  Single-Visit
                </span>
              )}
            </div>
            <span className="inline-flex items-center gap-1 font-mono text-mapu-muted shrink-0">
              <Clock className="w-3 h-3" />
              {dashboard?.last_sync_at
                ? new Date(dashboard.last_sync_at).toLocaleTimeString([], {
                    hour: '2-digit',
                    minute: '2-digit',
                  })
                : t('mobileSurvey.noActivityYet')}
            </span>
          </div>
        </section>

        {error && (
          <div
            role="alert"
            className="rounded-xl border border-mapu-red/35 bg-red-50 p-3.5 flex items-start gap-2 text-xs text-mapu-red"
          >
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <div className="flex-1 space-y-1.5">
              <div>{error}</div>
              <button type="button" onClick={loadDashboard} className="font-bold underline">
                {t('mobileSurvey.retry')}
              </button>
            </div>
          </div>
        )}

        {/* Primary Field Action */}
        <div className="grid grid-cols-2 gap-2.5">
          <Link
            href="/field/family"
            className="survey-touch-target col-span-2 w-full inline-flex items-center justify-center gap-2 rounded-xl bg-mapu-navy px-4 py-3.5 text-[15px] font-bold text-white shadow-sm active:bg-mapu-deep transition-colors"
          >
            <Plus className="w-4 h-4 shrink-0" />
            <span>START NEW FAMILY INTERVIEW</span>
          </Link>

          <button
            type="button"
            onClick={handleQuickStartInterview}
            disabled={
              loading || starting || !dashboard?.active_questionnaire || !dashboard?.booths.length
            }
            className="survey-touch-target col-span-2 w-full inline-flex items-center justify-center gap-2 rounded-xl border border-mapu-navy/25 bg-white px-4 py-2.5 text-xs font-semibold text-mapu-navy shadow-xs active:bg-mapu-canvas disabled:opacity-50 transition-colors"
          >
            {starting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Plus className="w-4 h-4" />}
            <span>
              {starting ? t('mobileSurvey.startingInterview') : startBtnLabel}
            </span>
          </button>

          <Link
            href="/field/drafts"
            className="survey-touch-target rounded-xl border border-mapu-border bg-white px-3 py-2.5 flex items-center justify-center gap-2 text-xs font-semibold text-mapu-navy active:bg-mapu-canvas shadow-xs"
          >
            <FileEdit className="w-4 h-4 text-mapu-warning shrink-0" />
            <span className="truncate">
              {t('mobileSurvey.continueDraft')} ({dashboard?.draft_interviews ?? 0})
            </span>
          </Link>

          <Link
            href="/field/booths"
            className="survey-touch-target rounded-xl border border-mapu-border bg-white px-3 py-2.5 flex items-center justify-center gap-2 text-xs font-semibold text-mapu-navy active:bg-mapu-canvas shadow-xs"
          >
            <MapPin className="w-4 h-4 text-mapu-navy shrink-0" />
            <span className="truncate">{t('mobileSurvey.navBooths')}</span>
          </Link>
        </div>

        {/* Clean Hairline-Divided 4-Metric Strip (Real PostgreSQL Counters, Single-Visit Aware) */}
        {loading && !dashboard ? (
          <div className="h-20 rounded-xl bg-white border border-mapu-border animate-pulse" />
        ) : dashboard ? (
          <>
            <div className="bg-white rounded-xl border border-mapu-border shadow-xs grid grid-cols-4 divide-x divide-mapu-border text-center overflow-hidden">
              <div className="py-3 px-1.5">
                <div className="text-[10px] font-semibold uppercase tracking-wide text-mapu-muted truncate">
                  Booths
                </div>
                <div className="font-mono text-lg font-bold text-mapu-navy tabular-nums mt-0.5">
                  {dashboard.assigned_booths_count}
                </div>
              </div>
              <div className="py-3 px-1.5">
                <div className="text-[10px] font-semibold uppercase tracking-wide text-mapu-muted truncate">
                  Started
                </div>
                <div className="font-mono text-lg font-bold text-mapu-text tabular-nums mt-0.5">
                  {dashboard.interviews_started}
                </div>
              </div>
              <div className="py-3 px-1.5">
                <div className="text-[10px] font-semibold uppercase tracking-wide text-mapu-muted truncate">
                  Done
                </div>
                <div className="font-mono text-lg font-bold text-mapu-success tabular-nums mt-0.5">
                  {dashboard.interviews_completed}
                </div>
              </div>
              <div className="py-3 px-1.5">
                <div className="text-[10px] font-semibold uppercase tracking-wide text-mapu-muted truncate">
                  Drafts
                </div>
                <div className="font-mono text-lg font-bold text-mapu-warning tabular-nums mt-0.5">
                  {dashboard.draft_interviews}
                </div>
              </div>
            </div>

            {/* Actionable Operational Alerts (no legacy Visit 2 alert when single-visit v3 is active) */}
            {(dashboard.draft_interviews > 0 ||
              (!isSingleVisitActive && dashboard.visit_2_pending > 0) ||
              dashboard.failed_submissions_count > 0) && (
              <section className="space-y-2">
                <h2 className="text-[11px] font-bold uppercase tracking-[0.08em] text-mapu-muted px-0.5">
                  {t('mobileSurvey.alertsHeading')}
                </h2>
                {dashboard.draft_interviews > 0 && (
                  <Link
                    href="/field/drafts"
                    className="survey-touch-target flex items-center justify-between gap-2 rounded-xl border border-mapu-gold/70 bg-mapu-gold-container px-3.5 py-3 text-xs font-semibold text-mapu-gold-text"
                  >
                    <span className="inline-flex items-center gap-2 min-w-0">
                      <FileEdit className="w-4 h-4 shrink-0" />
                      <span className="truncate">
                        {dashboard.draft_interviews} {t('mobileSurvey.alertDraftsPending')}
                      </span>
                    </span>
                    <ArrowRight className="w-4 h-4 shrink-0" />
                  </Link>
                )}
                {!isSingleVisitActive && dashboard.visit_2_followups.length > 0 && (
                  <Link
                    href={`/field/assignments/${dashboard.visit_2_followups[0].assignment_id}/visit/2`}
                    className="survey-touch-target flex items-center justify-between gap-2 rounded-xl border border-mapu-navy/20 bg-mapu-tint px-3.5 py-3 text-xs font-semibold text-mapu-navy"
                  >
                    <span className="inline-flex items-center gap-2 min-w-0">
                      <ClipboardList className="w-4 h-4 shrink-0" />
                      <span className="truncate">
                        {dashboard.visit_2_pending} {t('mobileSurvey.alertVisit2Pending')}
                      </span>
                    </span>
                    <ArrowRight className="w-4 h-4 shrink-0" />
                  </Link>
                )}
                {dashboard.failed_submissions_count > 0 && (
                  <Link
                    href="/field/submissions"
                    className="survey-touch-target flex items-center justify-between gap-2 rounded-xl border border-mapu-red/35 bg-red-50 px-3.5 py-3 text-xs font-semibold text-mapu-red"
                  >
                    <span className="inline-flex items-center gap-2 min-w-0">
                      <AlertTriangle className="w-4 h-4 shrink-0" />
                      <span className="truncate">
                        {dashboard.failed_submissions_count} {t('mobileSurvey.alertFailedRetry')}
                      </span>
                    </span>
                    <ArrowRight className="w-4 h-4 shrink-0" />
                  </Link>
                )}
              </section>
            )}

            {/* Scheduled Next-Day / Daily Booth Assignments */}
            {dailyAssignments.length > 0 && (
              <section className="space-y-2.5">
                <h2 className="text-[11px] font-bold uppercase tracking-[0.08em] text-mapu-muted px-0.5">
                  Scheduled Booth Assignments ({dailyAssignments.length})
                </h2>
                {dailyAssignments.map((d) => (
                  <div
                    key={d.id}
                    className="bg-white rounded-xl border border-mapu-navy/25 p-4 space-y-2.5 shadow-xs"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5">
                          <Calendar className="w-3.5 h-3.5 text-mapu-gold-text shrink-0" />
                          <span className="font-mono text-xs font-bold text-mapu-navy">
                            {d.assignment_date} · {d.booth_code}
                          </span>
                        </div>
                        <div className="text-[14px] font-bold text-mapu-navy mt-0.5 break-words">
                          {d.booth_short || d.booth_name}
                        </div>
                        {d.instruction && (
                          <div className="text-xs text-mapu-muted mt-1">{d.instruction}</div>
                        )}
                      </div>
                      <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold bg-slate-100 text-mapu-navy capitalize shrink-0">
                        {d.status.replace('_', ' ')}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      {d.status === 'assigned' && (
                        <button
                          type="button"
                          onClick={() => handleAcceptDaily(d.id)}
                          disabled={dailyBusyId === d.id}
                          className="survey-touch-target flex-1 rounded-xl border border-mapu-navy bg-white px-3 py-2 text-xs font-bold text-mapu-navy disabled:opacity-50"
                        >
                          {dailyBusyId === d.id ? 'Updating…' : 'Accept Assignment'}
                        </button>
                      )}
                      {d.status !== 'completed' && d.status !== 'cancelled' && (
                        <button
                          type="button"
                          onClick={() => handleStartDaily(d.id, d.booth_id)}
                          disabled={dailyBusyId === d.id}
                          className="survey-touch-target flex-1 rounded-xl bg-mapu-navy px-3 py-2 text-xs font-bold text-white disabled:opacity-50"
                        >
                          {dailyBusyId === d.id ? 'Starting…' : 'Start Survey'}
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </section>
            )}

            {/* Assigned Booths */}
            <section className="space-y-2.5">
              <div className="flex items-center justify-between px-0.5">
                <h2 className="text-[11px] font-bold uppercase tracking-[0.08em] text-mapu-muted">
                  {t('mobileSurvey.todaysWork')} ({dashboard.booths.length})
                </h2>
                <Link
                  href="/field/submissions"
                  className="text-xs font-semibold text-mapu-navy hover:underline"
                >
                  {t('mobileSurvey.viewSubmissions')}
                </Link>
              </div>

              {dashboard.booths.length === 0 ? (
                <div className="bg-white rounded-xl border border-mapu-border p-6 text-center text-xs text-mapu-muted">
                  {t('mobileSurvey.noAssignedBooths')}
                </div>
              ) : (
                dashboard.booths.map((b) => {
                  const totalEl = b.total_electors ?? 0;
                  const doneEl = b.completed_electors ?? b.completed_workflows;
                  const pct = totalEl > 0 ? Math.min(100, Math.round((doneEl / totalEl) * 100)) : 0;
                  return (
                    <div
                      key={b.booth_id}
                      className="bg-white rounded-xl border border-mapu-border p-4 space-y-3 shadow-xs"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <div className="flex items-center gap-1.5">
                            <MapPin className="w-3.5 h-3.5 text-mapu-gold-text shrink-0" />
                            <span className="font-mono text-xs font-bold text-mapu-navy">
                              {b.booth_code}
                            </span>
                          </div>
                          <div
                            className="text-[14px] font-bold text-mapu-navy leading-snug mt-0.5 break-words"
                            title={b.booth_name}
                          >
                            {b.booth_short || b.booth_name}
                          </div>
                          <div className="text-xs text-mapu-muted mt-0.5">
                            {b.constituency_code} · {b.submitted_visits} submitted ·{' '}
                            {b.draft_visits} drafts
                          </div>
                        </div>
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-mapu-tint text-mapu-navy text-[10px] font-semibold uppercase shrink-0">
                          <CheckCircle2 className="w-3 h-3 text-mapu-success" />
                          {b.assignment_status.replace(/_/g, ' ')}
                        </span>
                      </div>

                      {totalEl > 0 && (
                        <div className="space-y-1">
                          <div className="flex items-center justify-between text-[11px]">
                            <span className="text-mapu-muted font-medium">Booth Elector Roll</span>
                            <span className="font-mono font-semibold text-mapu-navy tabular-nums">
                              {doneEl} / {totalEl} ({pct}%)
                            </span>
                          </div>
                          <div className="h-1.5 w-full rounded-full bg-mapu-surface overflow-hidden">
                            <div
                              className="h-full rounded-full bg-mapu-navy transition-all duration-300"
                              style={{ width: `${pct}%` }}
                            />
                          </div>
                        </div>
                      )}

                      <Link
                        href={`/field/booths/${b.booth_id}`}
                        className="survey-touch-target w-full inline-flex items-center justify-center gap-2 rounded-xl border border-mapu-navy bg-mapu-tint/40 px-4 py-2.5 text-sm font-semibold text-mapu-navy active:bg-mapu-tint"
                      >
                        <span>{t('mobileSurvey.openBoothWorkspace')}</span>
                        <ArrowRight className="w-4 h-4" />
                      </Link>
                    </div>
                  );
                })
              )}
            </section>
          </>
        ) : null}
      </div>
    </SurveyorMobileShell>
  );
}
