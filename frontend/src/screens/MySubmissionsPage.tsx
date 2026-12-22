'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  FileCheck2,
  Lock,
  MapPin,
  RefreshCw,
  XCircle,
} from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { useLocale } from '../i18n';
import { SurveyorMobileShell } from '../components/surveyor/SurveyorMobileShell';
import type { Assignment, SubmissionSummary } from '../types';

type SubFilter = 'all' | 'draft' | 'in_progress' | 'submitted' | 'completed' | 'declined';

export function MySubmissionsPage() {
  const { t } = useLocale();
  const [submissions, setSubmissions] = useState<SubmissionSummary[]>([]);
  const [assignments, setAssignments] = useState<Assignment[]>([]);
  const [filter, setFilter] = useState<SubFilter>('all');
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [subsRes, asgsRes] = await Promise.all([
        apiRequest<SubmissionSummary[]>('/me/submissions?limit=50'),
        apiRequest<Assignment[]>('/me/assignments'),
      ]);
      setSubmissions(subsRes);
      setAssignments(asgsRes);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('mobileSurvey.networkError'));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const subsByAssignment = useMemo(() => {
    const map = new Map<string, SubmissionSummary[]>();
    for (const s of submissions) {
      const list = map.get(s.assignment_id) || [];
      list.push(s);
      map.set(s.assignment_id, list);
    }
    return map;
  }, [submissions]);

  const visibleAssignments = useMemo(() => {
    return assignments.filter((a) => {
      if (filter === 'all') return true;
      if (filter === 'draft') {
        return a.visit1_status === 'draft' || a.visit2_status === 'draft';
      }
      if (filter === 'in_progress') {
        return a.status === 'in_progress' || a.status === 'assigned' || a.status === 'pending';
      }
      if (filter === 'submitted') {
        return a.visit1_status === 'submitted' || a.visit2_status === 'submitted';
      }
      if (filter === 'completed') return a.status === 'completed';
      if (filter === 'declined') return a.status === 'declined';
      return true;
    });
  }, [assignments, filter]);

  return (
    <SurveyorMobileShell title={t('mobileSurvey.interviewRegisterHeading')} showTabNav>
      <div className="space-y-4">
        <div className="flex items-center justify-between gap-2">
          <p className="text-xs text-mapu-muted">{t('mobileSurvey.submissionsSubtitle')}</p>
          <button
            type="button"
            onClick={loadAll}
            disabled={loading}
            aria-label={t('common.refresh')}
            className="w-9 h-9 inline-flex items-center justify-center rounded-lg border border-mapu-border bg-white text-mapu-navy shrink-0"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>

        {/* Filter Chips */}
        <div className="flex flex-wrap gap-1.5" role="tablist">
          {(
            [
              ['all', `${t('mobileSurvey.filterAll')} (${assignments.length})`],
              ['draft', t('mobileSurvey.navDrafts')],
              ['in_progress', t('mobileSurvey.filterActive')],
              ['submitted', t('mobileSurvey.submittedVisits')],
              ['completed', t('mobileSurvey.completedInterviews')],
              ['declined', t('mobileSurvey.statusDeclined')],
            ] as const
          ).map(([key, lbl]) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={filter === key}
              onClick={() => setFilter(key)}
              className={`min-h-[38px] px-3 rounded-lg text-xs font-semibold transition-colors ${
                filter === key
                  ? 'bg-mapu-navy text-white'
                  : 'bg-white border border-mapu-border text-mapu-muted'
              }`}
            >
              {lbl}
            </button>
          ))}
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-xl border border-mapu-red/35 bg-red-50 p-3.5 flex items-start gap-2 text-xs text-mapu-red"
          >
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <div className="flex-1 space-y-1.5">
              <div>{error}</div>
              <button type="button" onClick={loadAll} className="font-bold underline">
                {t('mobileSurvey.retry')}
              </button>
            </div>
          </div>
        )}

        {loading ? (
          <div className="space-y-3">
            {[1, 2].map((i) => (
              <div key={i} className="h-32 rounded-xl bg-white border border-mapu-border animate-pulse" />
            ))}
          </div>
        ) : visibleAssignments.length === 0 ? (
          <div className="bg-white rounded-xl border border-mapu-border p-8 text-center text-sm text-mapu-muted">
            {t('mobileSurvey.noSubmissions')}
          </div>
        ) : (
          <div className="space-y-3">
            {visibleAssignments.map((a) => {
              const visitRows = subsByAssignment.get(a.id) || [];
              const latestSubmitted = visitRows.find((v) => v.status === 'submitted') || null;
              const expanded = expandedId === a.id;

              return (
                <div
                  key={a.id}
                  className="bg-white rounded-xl border border-mapu-border p-4 space-y-3 shadow-xs"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="font-mono text-base font-bold text-mapu-navy truncate">
                        {a.reference_code}
                      </div>
                      <div className="text-xs text-mapu-muted mt-0.5 flex items-center gap-1">
                        <MapPin className="w-3.5 h-3.5 text-mapu-gold-text shrink-0" />
                        <span>
                          {t('mobileSurvey.boothLabel')} {a.booth_code}
                        </span>
                      </div>
                    </div>
                    <span
                      className={`px-2.5 py-1 rounded-full text-[11px] font-semibold uppercase shrink-0 ${
                        a.status === 'completed'
                          ? 'bg-emerald-50 text-emerald-700'
                          : a.status === 'in_progress'
                            ? 'bg-amber-50 text-mapu-gold-text'
                            : a.status === 'declined'
                              ? 'bg-slate-100 text-mapu-muted'
                              : 'bg-mapu-tint text-mapu-navy'
                      }`}
                    >
                      {a.status}
                    </span>
                  </div>

                  {/* Visit Lifecycle Strip */}
                  <div
                    className={`grid gap-1.5 text-center text-[10px] ${
                      latestSubmitted?.requires_visit_2 === false || a.status === 'completed' && !a.visit2_status
                        ? 'grid-cols-2'
                        : 'grid-cols-3'
                    }`}
                  >
                    <div className="rounded-lg bg-mapu-canvas border border-mapu-border py-1.5 px-1">
                      <div className="text-mapu-muted uppercase font-semibold">
                        {t('mobileSurvey.consentShort')}
                      </div>
                      <div className="font-bold text-mapu-navy mt-0.5">
                        {a.consent_outcome || 'pending'}
                      </div>
                    </div>
                    <div className="rounded-lg bg-mapu-canvas border border-mapu-border py-1.5 px-1">
                      <div className="text-mapu-muted uppercase font-semibold">
                        {latestSubmitted?.requires_visit_2 === false || (a.status === 'completed' && !a.visit2_status)
                          ? 'Single Visit'
                          : `${t('mobileSurvey.visitLabel')} 1`}
                      </div>
                      <div className="font-bold text-mapu-navy mt-0.5">
                        {a.visit1_status || 'pending'}
                      </div>
                    </div>
                    {!(latestSubmitted?.requires_visit_2 === false || (a.status === 'completed' && !a.visit2_status)) && (
                      <div className="rounded-lg bg-mapu-canvas border border-mapu-border py-1.5 px-1">
                        <div className="text-mapu-muted uppercase font-semibold">
                          {t('mobileSurvey.visitLabel')} 2
                        </div>
                        <div className="font-bold text-mapu-navy mt-0.5">
                          {a.visit2_status || 'pending'}
                        </div>
                      </div>
                    )}
                  </div>

                  {latestSubmitted && (
                    <div className="text-xs text-mapu-muted">
                      <span className="font-medium text-mapu-text">
                        {latestSubmitted.survey_title} v{latestSubmitted.survey_version_number}
                      </span>{' '}
                      · {new Date(latestSubmitted.submitted_at || latestSubmitted.last_saved_at).toLocaleString()}
                    </div>
                  )}

                  {expanded && latestSubmitted && (
                    <div className="rounded-xl bg-mapu-canvas border border-mapu-border p-3 space-y-1.5 text-xs">
                      <div className="flex items-center gap-1.5 text-emerald-700 font-semibold">
                        <FileCheck2 className="w-3.5 h-3.5 shrink-0" />
                        <span>{t('mobileSurvey.validationComplete')}</span>
                      </div>
                      <div className="font-mono text-[11px] text-mapu-muted break-all">
                        ID: {latestSubmitted.visit_id}
                      </div>
                      <div className="flex items-start gap-1.5 text-[11px] text-mapu-muted pt-1 border-t border-mapu-border">
                        <Lock className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                        <span>{t('mobileSurvey.immutableNotice')}</span>
                      </div>
                    </div>
                  )}

                  <div className="space-y-2">
                    {a.status === 'declined' ? (
                      <div className="min-h-[38px] rounded-xl bg-slate-50 border border-mapu-border flex items-center justify-center gap-1.5 text-xs font-semibold text-mapu-muted">
                        <XCircle className="w-4 h-4" />
                        <span>{t('mobileSurvey.statusDeclined')}</span>
                      </div>
                    ) : a.status === 'completed' ? (
                      <div className="min-h-[38px] rounded-xl bg-emerald-50 border border-emerald-200 flex items-center justify-center gap-1.5 text-xs font-semibold text-emerald-700">
                        <CheckCircle2 className="w-4 h-4" />
                        <span>{t('mobileSurvey.statusCompleted')}</span>
                      </div>
                    ) : !a.consent_outcome ? (
                      <Link
                        href={`/field/assignments/${a.id}/consent`}
                        className="survey-touch-target w-full inline-flex items-center justify-center gap-2 rounded-xl bg-mapu-navy px-4 py-3 text-sm font-semibold text-white"
                      >
                        <span>{t('mobileSurvey.recordConsent')}</span>
                        <ArrowRight className="w-4 h-4" />
                      </Link>
                    ) : !a.visit1_status || a.visit1_status === 'draft' ? (
                      <Link
                        href={`/field/assignments/${a.id}/visit/1`}
                        className="survey-touch-target w-full inline-flex items-center justify-center gap-2 rounded-xl bg-mapu-navy px-4 py-3 text-sm font-semibold text-white"
                      >
                        <span>
                          {a.visit1_status === 'draft'
                            ? t('mobileSurvey.resumeVisit1')
                            : t('mobileSurvey.startVisit1')}
                        </span>
                        <ArrowRight className="w-4 h-4" />
                      </Link>
                    ) : (
                      <Link
                        href={`/field/assignments/${a.id}/visit/2`}
                        className="survey-touch-target w-full inline-flex items-center justify-center gap-2 rounded-xl bg-mapu-navy px-4 py-3 text-sm font-semibold text-white"
                      >
                        <span>
                          {a.visit2_status === 'draft'
                            ? t('mobileSurvey.resumeVisit2')
                            : t('mobileSurvey.startVisit2')}
                        </span>
                        <ArrowRight className="w-4 h-4" />
                      </Link>
                    )}

                    {latestSubmitted && (
                      <button
                        type="button"
                        onClick={() => setExpandedId(expanded ? null : a.id)}
                        className="survey-touch-target w-full inline-flex items-center justify-center rounded-xl border border-mapu-border bg-white px-4 py-2.5 text-xs font-semibold text-mapu-navy"
                      >
                        {expanded ? t('mobileSurvey.hideReceipt') : t('mobileSurvey.viewReceipt')}
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </SurveyorMobileShell>
  );
}
