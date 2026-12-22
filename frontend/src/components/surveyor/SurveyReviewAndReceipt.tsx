'use client';

import React from 'react';
import Link from 'next/link';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  Edit3,
  Lock,
} from 'lucide-react';
import { useLocale } from '@/i18n';
import type {
  AnswerPayload,
  Question,
  SurveyVersionDetail,
  VisitDetail,
  VisitSubmitReceipt,
} from '@/types';

function formatAnswerPreview(q: Question, ans: AnswerPayload | undefined, yesLabel: string, noLabel: string): string | null {
  if (!ans) return null;
  if (q.question_type === 'single_choice' || q.question_type === 'multiple_choice') {
    if (!ans.option_ids.length) return null;
    const labelMap = new Map(q.options.map((o) => [o.id || '', o.option_label]));
    const labels = ans.option_ids.map((id) => labelMap.get(id)).filter(Boolean);
    return labels.length ? labels.join(', ') : null;
  }
  if (q.question_type === 'yes_no') {
    if (ans.yes_no_value === null) return null;
    return ans.yes_no_value ? yesLabel : noLabel;
  }
  if (q.question_type === 'numeric') {
    return ans.numeric_value !== null && ans.numeric_value !== undefined
      ? String(ans.numeric_value)
      : null;
  }
  if (q.question_type === 'short_structured') {
    return ans.text_value?.trim() || null;
  }
  return null;
}

export function SurveyReview({
  survey,
  visit,
  questions,
  answersMap,
  missingQuestionIds,
  conflictKeys,
  onEditQuestion,
}: {
  survey: SurveyVersionDetail;
  visit: VisitDetail;
  questions: Question[];
  answersMap: Record<string, AnswerPayload>;
  missingQuestionIds: Set<string>;
  conflictKeys: Record<string, string>;
  onEditQuestion: (index: number) => void;
}) {
  const { t } = useLocale();
  const hasProblems = missingQuestionIds.size > 0 || Object.keys(conflictKeys).length > 0;
  const isSingleVisit =
    survey.workflow?.requires_visit_2 === false || visit.requires_visit_2 === false;

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-xl border border-mapu-border p-4 space-y-2">
        <div className="text-[11px] font-mono font-bold uppercase tracking-wider text-mapu-gold-text">
          {visit.booth_short || visit.reference_code} ·{' '}
          {isSingleVisit
            ? 'Single-Visit Survey'
            : `${t('mobileSurvey.visitLabel')} ${visit.visit_number}/2`}
        </div>
        {visit.elector_name && (
          <div className="text-base font-bold text-mapu-navy break-words">
            {visit.elector_name}
            {visit.short_address && (
              <span className="block text-xs font-normal text-mapu-muted mt-0.5">
                {visit.short_address}
              </span>
            )}
          </div>
        )}
        <h2 className="text-lg font-bold text-mapu-navy">{t('mobileSurvey.reviewHeading')}</h2>
        <p className="text-xs text-mapu-muted">
          {survey.title} ({survey.code} v{survey.version_number})
        </p>
      </div>

      {hasProblems && (
        <div
          role="alert"
          className="rounded-xl border border-mapu-red/35 bg-red-50 p-4 flex items-start gap-2.5 text-sm text-mapu-red"
        >
          <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5" />
          <div className="space-y-1">
            {missingQuestionIds.size > 0 && (
              <div className="font-semibold">
                {missingQuestionIds.size} {t('mobileSurvey.missingRequiredCount')}
              </div>
            )}
            {Object.keys(conflictKeys).length > 0 && (
              <div className="font-semibold">{t('visit.duplicatePriorityError')}</div>
            )}
          </div>
        </div>
      )}

      <div className="space-y-3">
        {questions.map((q, idx) => {
          const qid = q.id || '';
          const preview = formatAnswerPreview(
            q,
            answersMap[qid],
            t('mobileSurvey.yes'),
            t('mobileSurvey.no')
          );
          const isMissing = missingQuestionIds.has(qid);
          const isConflict = Boolean(conflictKeys[q.question_key]);

          return (
            <div
              key={qid}
              className={`bg-white rounded-xl border p-4 space-y-2 ${
                isMissing || isConflict ? 'border-mapu-red/50 bg-red-50/30' : 'border-mapu-border'
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div className="text-sm font-semibold text-mapu-navy leading-snug flex-1 min-w-0">
                  {q.display_order}. {q.prompt_text}
                </div>
                <button
                  type="button"
                  onClick={() => onEditQuestion(idx)}
                  className="survey-touch-target min-h-[38px] inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-mapu-border bg-white text-xs font-semibold text-mapu-navy active:bg-mapu-canvas shrink-0"
                >
                  <Edit3 className="w-3.5 h-3.5" />
                  <span>{t('mobileSurvey.edit')}</span>
                </button>
              </div>

              {preview ? (
                <div className="text-sm font-medium text-mapu-text bg-mapu-canvas/70 rounded-lg px-3 py-2 break-words">
                  {preview}
                </div>
              ) : (
                <div className="text-xs font-semibold text-mapu-red">
                  {t('mobileSurvey.notAnswered')}
                </div>
              )}

              {isConflict && (
                <div className="text-xs font-semibold text-mapu-red">
                  {t('visit.duplicatePriorityError')}
                </div>
              )}
            </div>
          );
        })}
      </div>

      <div className="rounded-xl border border-mapu-border bg-white p-3.5 flex items-center gap-2.5 text-xs text-mapu-muted">
        <Lock className="w-4 h-4 text-mapu-navy shrink-0" />
        <span>{t('mobileSurvey.immutableNotice')}</span>
      </div>
    </div>
  );
}

export function SurveySubmissionSuccess({
  receipt,
  visit,
  survey,
  assignmentId,
}: {
  receipt: VisitSubmitReceipt;
  visit: VisitDetail;
  survey: SurveyVersionDetail;
  assignmentId?: string;
}) {
  const { t } = useLocale();
  const isSingleVisit =
    receipt.requires_visit_2 === false ||
    survey.workflow?.requires_visit_2 === false ||
    visit.requires_visit_2 === false;
  const isVisit1FollowupPending = !isSingleVisit && receipt.visit_number === 1;

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-xl border-2 border-emerald-200 p-5 space-y-4 shadow-xs">
        <div className="flex flex-col items-center text-center space-y-2.5 pt-2">
          <div className="w-14 h-14 rounded-full bg-emerald-100 text-emerald-700 flex items-center justify-center">
            <ClipboardCheck className="w-7 h-7" />
          </div>
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 text-xs font-mono font-bold uppercase">
            <CheckCircle2 className="w-3.5 h-3.5" />
            {isVisit1FollowupPending ? 'VISIT 1 SUBMITTED' : 'SURVEY COMPLETED'}
          </span>
          <h1 className="text-xl font-bold text-mapu-navy">
            {isSingleVisit
              ? 'Survey Submission Completed'
              : isVisit1FollowupPending
                ? 'Visit 1 Submission Recorded'
                : 'Interview Completed (Visit 1 & 2)'}
          </h1>
          <p className="text-xs text-mapu-muted leading-relaxed">
            {isSingleVisit
              ? 'All responses are permanently recorded and locked in PostgreSQL. No further visits are required.'
              : isVisit1FollowupPending
                ? 'Visit 1 responses are locked in PostgreSQL. Duplicate Visit 1 submissions are prevented.'
                : 'Both Visit 1 and Visit 2 are now permanently recorded and locked in PostgreSQL.'}
          </p>
        </div>

        {/* Lifecycle Status Banner */}
        <div
          className={`rounded-xl border p-3.5 text-xs space-y-1 ${
            isVisit1FollowupPending
              ? 'border-amber-200 bg-amber-50/70 text-amber-950'
              : 'border-emerald-200 bg-emerald-50/70 text-emerald-950'
          }`}
        >
          <div className="font-bold uppercase tracking-wide text-[11px]">
            {isVisit1FollowupPending
              ? 'Follow-Up Status: Visit 2 Pending'
              : 'Workflow Status: Complete'}
          </div>
          <p className="leading-relaxed">
            {isVisit1FollowupPending
              ? 'Use this same Interview Reference when conducting the permitted Visit 2 follow-up.'
              : 'This single-visit interview is complete. No Visit 2 follow-up is required.'}
          </p>
        </div>

        <div className="rounded-xl bg-mapu-canvas border border-mapu-border p-4 space-y-3 text-sm">
          {visit.elector_name && (
            <div className="pb-2.5 border-b border-mapu-border">
              <div className="text-[11px] font-semibold uppercase tracking-wide text-mapu-muted">
                Elector Name &amp; Address
              </div>
              <div className="font-bold text-base text-mapu-navy mt-0.5 break-words">
                {visit.elector_name}
              </div>
              {visit.short_address && (
                <div
                  className="text-xs text-mapu-text mt-0.5 break-words"
                  title={visit.elector_address || visit.short_address}
                >
                  {visit.short_address}
                </div>
              )}
            </div>
          )}

          <div>
            <div className="text-[11px] font-semibold uppercase tracking-wide text-mapu-muted">
              Interview Reference
            </div>
            <div className="font-mono font-bold text-base text-mapu-navy mt-0.5">
              {visit.reference_code || receipt.household_reference_id}
            </div>
          </div>

          <div className="border-t border-mapu-border pt-2.5">
            <div className="text-[11px] font-semibold uppercase tracking-wide text-mapu-muted">
              Booth
            </div>
            <div
              className="font-semibold text-mapu-navy mt-0.5 break-words"
              title={visit.booth_name || undefined}
            >
              {visit.booth_short || (visit.booth_code ? `${visit.booth_code} — ${visit.booth_name || ''}` : 'Authorised Polling Station')}
            </div>
          </div>

          <div className="border-t border-mapu-border pt-2.5">
            <div className="text-[11px] font-semibold uppercase tracking-wide text-mapu-muted">
              {t('mobileSurvey.questionnaireLabel')}
            </div>
            <div className="font-semibold text-mapu-navy mt-0.5">
              {survey.code} v{survey.version_number} — {survey.title}
            </div>
          </div>

          <div className="border-t border-mapu-border pt-2.5 grid grid-cols-2 gap-2">
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wide text-mapu-muted">
                Workflow
              </div>
              <div className="font-mono font-bold text-mapu-navy mt-0.5">
                {isSingleVisit
                  ? 'Single Visit (1 of 1)'
                  : `Visit ${receipt.visit_number} of 2`}
              </div>
            </div>
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wide text-mapu-muted">
                Consent Status
              </div>
              <div className="font-semibold text-emerald-700 mt-0.5">
                Granted ({new Date(visit.consented_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })})
              </div>
            </div>
          </div>

          <div className="border-t border-mapu-border pt-2.5 grid grid-cols-2 gap-2">
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wide text-mapu-muted">
                Submission Status
              </div>
              <div className="font-mono font-semibold text-emerald-700 uppercase mt-0.5">
                {receipt.status}
              </div>
            </div>
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wide text-mapu-muted">
                {t('mobileSurvey.submittedAtLabel')}
              </div>
              <div className="font-mono text-xs text-mapu-text mt-0.5">
                {new Date(receipt.submitted_at).toLocaleString()}
              </div>
            </div>
          </div>

          <div className="border-t border-mapu-border pt-2.5">
            <div className="text-[11px] font-semibold uppercase tracking-wide text-mapu-muted">
              {t('mobileSurvey.submissionIdLabel')}
            </div>
            <div className="font-mono text-xs text-mapu-text mt-0.5 break-all">
              {receipt.visit_id}
            </div>
          </div>
        </div>

        <div className="space-y-2.5 pt-1">
          {isVisit1FollowupPending && assignmentId && (
            <Link
              href={`/field/assignments/${assignmentId}/visit/2`}
              className="survey-touch-target w-full inline-flex items-center justify-center gap-2 rounded-xl bg-mapu-navy px-4 py-3 text-base font-semibold text-white active:bg-mapu-secondary"
            >
              <span>Start Permitted Follow-Up (Visit 2)</span>
              <ArrowRight className="w-4 h-4" />
            </Link>
          )}

          {visit.booth_id && (
            <Link
              href={`/field/booths/${visit.booth_id}`}
              className="survey-touch-target w-full inline-flex items-center justify-center rounded-xl border-2 border-mapu-navy bg-white px-4 py-3 text-base font-semibold text-mapu-navy active:bg-mapu-tint"
            >
              Return to Booth Queue ({visit.booth_code})
            </Link>
          )}

          <Link
            href="/field/submissions"
            className="survey-touch-target w-full inline-flex items-center justify-center rounded-xl border border-mapu-border bg-white px-4 py-3 text-sm font-semibold text-mapu-navy active:bg-mapu-canvas"
          >
            {t('mobileSurvey.viewSubmissions')}
          </Link>

          <Link
            href="/field"
            className="survey-touch-target w-full inline-flex items-center justify-center rounded-xl border border-mapu-border bg-white px-4 py-3 text-sm font-semibold text-mapu-muted active:bg-mapu-canvas"
          >
            {t('mobileSurvey.backToAssignments')}
          </Link>
        </div>
      </div>
    </div>
  );
}
