'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { useParams, useRouter } from 'next/navigation';
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  FileText,
  Loader2,
  MapPin,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { useLocale } from '../i18n';
import { SurveyorMobileShell } from '../components/surveyor/SurveyorMobileShell';
import { SurveyProgress } from '../components/surveyor/MobileQuestionComponents';
import type { Assignment, ConsentVersion, SurveyVersionDetail } from '../types';

export function ConsentScreenPage() {
  const { t } = useLocale();
  const params = useParams<{ assignmentId: string }>();
  const assignmentId = params?.assignmentId;
  const router = useRouter();

  const [step, setStep] = useState<'start' | 'consent' | 'declined'>('start');
  const [assignment, setAssignment] = useState<Assignment | null>(null);
  const [survey, setSurvey] = useState<SurveyVersionDetail | null>(null);
  const [consent, setConsent] = useState<ConsentVersion | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const tRef = useRef(t);
  tRef.current = t;

  const loadContext = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [consentRes, surveyRes, asgList] = await Promise.all([
        apiRequest<ConsentVersion>('/consent/active'),
        apiRequest<SurveyVersionDetail>('/questionnaires/active').catch(() => null),
        apiRequest<Assignment[]>('/me/assignments').catch(() => []),
      ]);
      setConsent(consentRes);
      setSurvey(surveyRes);
      const found = asgList.find((a) => a.id === assignmentId) || null;
      setAssignment(found);
      if (found?.consent_outcome === 'granted') {
        router.replace(`/field/assignments/${assignmentId}/visit/1`);
      } else if (found?.consent_outcome === 'declined') {
        setStep('declined');
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : tRef.current('mobileSurvey.networkError'));
    } finally {
      setLoading(false);
    }
  }, [assignmentId, router]);

  useEffect(() => {
    loadContext();
  }, [loadContext]);

  const handleDecision = async (outcome: 'granted' | 'declined') => {
    if (!assignmentId || !consent || submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      await apiRequest('/consent/record', {
        method: 'POST',
        body: JSON.stringify({
          assignment_id: assignmentId,
          consent_version_id: consent.id,
          outcome,
        }),
      });
      if (outcome === 'granted') {
        router.replace(`/field/assignments/${assignmentId}/visit/1`);
      } else {
        setStep('declined');
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('mobileSurvey.networkError'));
    } finally {
      setSubmitting(false);
    }
  };

  const bottomBar =
    loading || !consent ? null : step === 'start' ? (
      <div className="space-y-2">
        <button
          type="button"
          onClick={() => setStep('consent')}
          disabled={!survey}
          className="survey-touch-target w-full inline-flex items-center justify-center gap-2 rounded-xl bg-mapu-navy px-4 py-3 text-base font-semibold text-white active:bg-mapu-secondary disabled:opacity-50"
        >
          <span>{t('mobileSurvey.startSurvey')}</span>
          <ArrowRight className="w-5 h-5" />
        </button>
        <Link
          href="/field"
          className="survey-touch-target w-full inline-flex items-center justify-center gap-1.5 rounded-xl border border-mapu-border bg-white px-4 py-2.5 text-sm font-semibold text-mapu-muted"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>{t('mobileSurvey.backToAssignments')}</span>
        </Link>
      </div>
    ) : step === 'consent' ? (
      <div className="space-y-2.5">
        <button
          type="button"
          onClick={() => handleDecision('granted')}
          disabled={submitting}
          className="survey-touch-target w-full inline-flex items-center justify-center gap-2 rounded-xl bg-mapu-navy px-4 py-3 text-base font-semibold text-white active:bg-mapu-secondary disabled:opacity-50"
        >
          {submitting ? (
            <Loader2 className="w-5 h-5 animate-spin" />
          ) : (
            <CheckCircle2 className="w-5 h-5" />
          )}
          <span>{t('mobileSurvey.acceptConsent')}</span>
        </button>
        <div className="grid grid-cols-2 gap-2">
          <button
            type="button"
            onClick={() => setStep('start')}
            disabled={submitting}
            className="survey-touch-target inline-flex items-center justify-center gap-1.5 rounded-xl border border-mapu-border bg-white px-3 py-2.5 text-sm font-semibold text-mapu-navy disabled:opacity-50"
          >
            <ArrowLeft className="w-4 h-4" />
            <span>{t('mobileSurvey.back')}</span>
          </button>
          <button
            type="button"
            onClick={() => handleDecision('declined')}
            disabled={submitting}
            className="survey-touch-target inline-flex items-center justify-center gap-1.5 rounded-xl border-2 border-mapu-red/40 bg-white px-3 py-2.5 text-sm font-semibold text-mapu-red active:bg-red-50 disabled:opacity-50"
          >
            <XCircle className="w-4 h-4" />
            <span>{t('mobileSurvey.declineConsent')}</span>
          </button>
        </div>
      </div>
    ) : (
      <Link
        href="/field"
        className="survey-touch-target w-full inline-flex items-center justify-center gap-2 rounded-xl bg-mapu-navy px-4 py-3 text-base font-semibold text-white active:bg-mapu-secondary"
      >
        <ArrowLeft className="w-4 h-4" />
        <span>{t('mobileSurvey.backToAssignments')}</span>
      </Link>
    );

  return (
    <SurveyorMobileShell
      title={assignment?.elector_name || survey?.title || t('mobileSurvey.appTitle')}
      subtitle={
        assignment
          ? `${assignment.booth_short || assignment.booth_code || ''} · ${assignment.reference_code}`
          : undefined
      }
      bottomBar={bottomBar}
    >
      <div className="space-y-4">
        {step !== 'declined' && (
          <SurveyProgress
            currentStep={step === 'start' ? 1 : 2}
            totalSteps={2}
            sectionLabel={
              step === 'start'
                ? t('mobileSurvey.stepStartLabel')
                : t('mobileSurvey.stepConsentLabel')
            }
            showPercentage={false}
          />
        )}

        {error && (
          <div
            role="alert"
            className="rounded-xl border border-mapu-red/35 bg-red-50 p-4 flex items-start gap-2 text-sm text-mapu-red"
          >
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <div className="flex-1 space-y-1.5">
              <div>{error}</div>
              <button type="button" onClick={loadContext} className="font-bold underline">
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
        ) : step === 'start' ? (
          /* Screen 1 — Survey Start */
          <div className="bg-white rounded-xl border border-mapu-border p-5 space-y-4 shadow-xs">
            <div className="flex items-start gap-3">
              <div className="w-10 h-10 rounded-xl bg-mapu-tint text-mapu-navy flex items-center justify-center shrink-0">
                <FileText className="w-5 h-5" />
              </div>
              <div className="min-w-0">
                <div className="text-[11px] font-mono font-bold uppercase tracking-wider text-mapu-gold-text">
                  {survey
                    ? `${survey.code} v${survey.version_number}`
                    : t('mobileSurvey.noActiveSurvey')}
                </div>
                <h1 className="text-xl font-bold text-mapu-navy leading-snug mt-0.5">
                  {survey?.title || t('mobileSurvey.appTitle')}
                </h1>
              </div>
            </div>

            {survey?.description && (
              <p className="text-sm text-mapu-text leading-relaxed bg-mapu-canvas rounded-xl p-3.5 border border-mapu-border">
                {survey.description}
              </p>
            )}

            <div className="rounded-xl border border-mapu-border divide-y divide-mapu-border text-sm">
              {assignment?.elector_name && (
                <div className="px-3.5 py-2.5 bg-mapu-tint/35 space-y-0.5">
                  <div className="text-[10px] font-bold uppercase tracking-wide text-mapu-gold-text">
                    Selected Elector
                  </div>
                  <div className="text-base font-bold text-mapu-navy leading-snug break-words">
                    {assignment.elector_name}
                  </div>
                  {assignment.short_address && (
                    <div
                      className="text-xs text-mapu-text break-words"
                      title={assignment.elector_address || assignment.short_address}
                    >
                      {assignment.short_address}
                    </div>
                  )}
                </div>
              )}
              {assignment && (
                <div className="px-3.5 py-2.5 space-y-0.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-mapu-muted">
                      Interview Reference
                    </span>
                    <span className="font-mono font-bold text-mapu-navy">
                      {assignment.reference_code}
                    </span>
                  </div>
                </div>
              )}
              {assignment && (
                <div className="px-3.5 py-2.5 flex items-center justify-between gap-2">
                  <span className="text-xs text-mapu-muted flex items-center gap-1 shrink-0">
                    <MapPin className="w-3.5 h-3.5 text-mapu-gold-text" />
                    Booth
                  </span>
                  <span
                    className="font-semibold text-mapu-text text-right truncate"
                    title={assignment.booth_code || undefined}
                  >
                    {assignment.booth_short || assignment.booth_code}
                  </span>
                </div>
              )}
            {survey && (
                <div className="px-3.5 py-2.5 flex items-center justify-between gap-2">
                  <span className="text-xs text-mapu-muted">
                    Questionnaire Version
                  </span>
                  <span className="font-mono font-semibold text-mapu-text text-right">
                    {survey.code} v{survey.version_number} · {survey.questions.length}{' '}
                    {t('mobileSurvey.questionsCount')}
                    {survey.workflow?.requires_visit_2 === false ? ' (Single-Visit)' : ''}
                  </span>
                </div>
              )}
              {consent && (
                <div className="px-3.5 py-2.5 flex items-center justify-between gap-2">
                  <span className="text-xs text-mapu-muted">Consent Introduction</span>
                  <span className="text-xs font-semibold text-emerald-700">
                    Voluntary · {consent.version}
                  </span>
                </div>
              )}
            </div>

            <div className="rounded-xl bg-amber-50/70 border border-mapu-gold/50 px-3.5 py-2.5 text-xs text-mapu-gold-text leading-relaxed">
              {t('mobileSurvey.privacyBrief')}
            </div>
          </div>
        ) : step === 'consent' && consent ? (
          /* Screen 2 — Mandatory Voluntary Consent */
          <div className="bg-white rounded-xl border border-mapu-border p-5 space-y-4 shadow-xs">
            <div className="flex items-start gap-3">
              <div className="w-10 h-10 rounded-xl bg-mapu-tint text-mapu-navy flex items-center justify-center shrink-0">
                <ShieldCheck className="w-5 h-5" />
              </div>
              <div className="min-w-0">
                <div className="text-[11px] font-mono font-bold uppercase tracking-wider text-mapu-gold-text">
                  {t('mobileSurvey.consentGateLabel')} · {consent.version}
                </div>
                <h1 className="text-lg font-bold text-mapu-navy leading-snug mt-0.5">
                  {consent.title}
                </h1>
              </div>
            </div>

            <div className="rounded-xl bg-mapu-canvas border border-mapu-border p-4 text-[15px] text-mapu-text leading-relaxed">
              {consent.notice_text}
            </div>

            <div className="space-y-2 text-xs text-mapu-muted leading-relaxed">
              <p>{t('mobileSurvey.consentVoluntaryNote')}</p>
              <p>{t('mobileSurvey.consentDeclineNote')}</p>
            </div>
          </div>
        ) : (
          /* Consent Declined Completion Screen */
          <div className="bg-white rounded-xl border border-mapu-border p-6 text-center space-y-3 shadow-xs">
            <div className="w-12 h-12 rounded-full bg-slate-100 text-mapu-muted flex items-center justify-center mx-auto">
              <XCircle className="w-6 h-6" />
            </div>
            <h1 className="text-lg font-bold text-mapu-navy">
              {t('mobileSurvey.consentDeclinedTitle')}
            </h1>
            <p className="text-sm text-mapu-muted leading-relaxed">
              {t('consent.declinedConfirmed')}
            </p>
          </div>
        )}
      </div>
    </SurveyorMobileShell>
  );
}
