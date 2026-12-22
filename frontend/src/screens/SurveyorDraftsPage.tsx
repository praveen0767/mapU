'use client';

import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import {
  AlertCircle,
  ArrowRight,
  Clock,
  FileEdit,
  Loader2,
  MapPin,
  RefreshCw,
  Trash2,
} from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { useLocale } from '../i18n';
import { SurveyorMobileShell } from '../components/surveyor/SurveyorMobileShell';
import type { SurveyorDashboard, SurveyorDraftItem } from '../types';

export function SurveyorDraftsPage() {
  const { t } = useLocale();
  const [drafts, setDrafts] = useState<SurveyorDraftItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadDrafts = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest<SurveyorDashboard>('/me/dashboard');
      setDrafts(res.drafts);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('mobileSurvey.networkError'));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    loadDrafts();
  }, [loadDrafts]);

  const handleDeleteDraft = async (visitId: string) => {
    setDeletingId(visitId);
    setError(null);
    try {
      await apiRequest(`/visits/${visitId}/draft`, { method: 'DELETE' });
      setConfirmDeleteId(null);
      await loadDrafts();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('mobileSurvey.networkError'));
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <SurveyorMobileShell title={t('mobileSurvey.draftManagerHeading')} showTabNav>
      <div className="space-y-4">
        <div className="flex items-center justify-between gap-2">
          <p className="text-xs text-mapu-muted">{t('mobileSurvey.draftManagerSubtitle')}</p>
          <button
            type="button"
            onClick={loadDrafts}
            disabled={loading}
            aria-label={t('common.refresh')}
            className="w-9 h-9 inline-flex items-center justify-center rounded-lg border border-mapu-border bg-white text-mapu-navy shrink-0"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-xl border border-mapu-red/35 bg-red-50 p-3.5 flex items-start gap-2 text-xs text-mapu-red"
          >
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <div className="flex-1 space-y-1">
              <div>{error}</div>
              <button type="button" onClick={loadDrafts} className="font-bold underline">
                {t('mobileSurvey.retry')}
              </button>
            </div>
          </div>
        )}

        {loading ? (
          <div className="space-y-3">
            {[1, 2].map((i) => (
              <div key={i} className="h-36 rounded-xl bg-white border border-mapu-border animate-pulse" />
            ))}
          </div>
        ) : drafts.length === 0 ? (
          <div className="bg-white rounded-xl border border-mapu-border p-8 text-center space-y-3">
            <FileEdit className="w-8 h-8 text-mapu-muted mx-auto opacity-60" />
            <div className="text-sm font-semibold text-mapu-navy">
              {t('mobileSurvey.noDrafts')}
            </div>
            <Link
              href="/field/booths"
              className="survey-touch-target inline-flex items-center justify-center w-full rounded-xl bg-mapu-navy text-white text-sm font-semibold px-4"
            >
              {t('mobileSurvey.navBooths')}
            </Link>
          </div>
        ) : (
          <div className="space-y-3">
            {drafts.map((d) => {
              const pct =
                d.total_questions > 0
                  ? Math.min(100, Math.round((d.answered_count / d.total_questions) * 100))
                  : 0;
              const isConfirming = confirmDeleteId === d.visit_id;
              const isDeleting = deletingId === d.visit_id;

              return (
                <div
                  key={d.visit_id}
                  className="bg-white rounded-xl border border-mapu-border p-4 space-y-3 shadow-xs"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="font-mono text-base font-bold text-mapu-navy truncate">
                        {d.reference_code}
                      </div>
                      <div className="text-xs text-mapu-muted flex items-center gap-1 mt-0.5">
                        <MapPin className="w-3.5 h-3.5 text-mapu-gold-text shrink-0" />
                        <span className="truncate">
                          {d.booth_code} · {t('mobileSurvey.visitLabel')} {d.visit_number}
                        </span>
                      </div>
                    </div>
                    <span className="px-2.5 py-1 rounded-full bg-amber-50 text-mapu-gold-text text-[11px] font-semibold uppercase shrink-0">
                      {t('mobileSurvey.saved')} v{d.version_lock}
                    </span>
                  </div>

                  <div className="text-xs text-mapu-text font-medium">
                    {d.survey_title} v{d.survey_version_number}
                  </div>

                  {/* Completion Progress */}
                  <div className="space-y-1">
                    <div className="flex items-center justify-between text-[11px] text-mapu-muted">
                      <span>
                        {d.answered_count}/{d.total_questions} {t('mobileSurvey.questionsCount')}
                      </span>
                      <span className="font-mono">{pct}%</span>
                    </div>
                    <div className="h-1.5 w-full rounded-full bg-mapu-border overflow-hidden">
                      <div
                        className="h-full rounded-full bg-mapu-navy"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>

                  <div className="text-[11px] font-mono text-mapu-muted flex items-center gap-1">
                    <Clock className="w-3.5 h-3.5 shrink-0" />
                    <span>{new Date(d.last_saved_at).toLocaleString()}</span>
                  </div>

                  <div className="space-y-2 pt-1">
                    <Link
                      href={`/field/assignments/${d.assignment_id}/visit/${d.visit_number}`}
                      className="survey-touch-target w-full inline-flex items-center justify-center gap-2 rounded-xl bg-mapu-navy px-4 py-3 text-sm font-semibold text-white active:bg-mapu-secondary"
                    >
                      <span>{t('mobileSurvey.resumeAndEdit')}</span>
                      <ArrowRight className="w-4 h-4" />
                    </Link>

                    {isConfirming ? (
                      <div className="rounded-xl border border-mapu-red/35 bg-red-50 p-3 space-y-2">
                        <div className="text-xs font-semibold text-mapu-red">
                          {t('mobileSurvey.confirmDeleteDraft')}
                        </div>
                        <div className="grid grid-cols-2 gap-2">
                          <button
                            type="button"
                            onClick={() => setConfirmDeleteId(null)}
                            disabled={isDeleting}
                            className="survey-touch-target rounded-lg border border-mapu-border bg-white text-xs font-semibold text-mapu-navy"
                          >
                            {t('mobileSurvey.back')}
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDeleteDraft(d.visit_id)}
                            disabled={isDeleting}
                            className="survey-touch-target inline-flex items-center justify-center gap-1.5 rounded-lg bg-mapu-red text-white text-xs font-semibold disabled:opacity-50"
                          >
                            {isDeleting ? (
                              <Loader2 className="w-3.5 h-3.5 animate-spin" />
                            ) : (
                              <Trash2 className="w-3.5 h-3.5" />
                            )}
                            <span>{t('mobileSurvey.deleteDraft')}</span>
                          </button>
                        </div>
                      </div>
                    ) : (
                      <button
                        type="button"
                        onClick={() => setConfirmDeleteId(d.visit_id)}
                        className="survey-touch-target w-full inline-flex items-center justify-center gap-1.5 rounded-xl border border-mapu-border bg-white px-4 py-2.5 text-xs font-semibold text-mapu-red active:bg-red-50"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                        <span>{t('mobileSurvey.deleteDraft')}</span>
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
