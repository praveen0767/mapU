'use client';

import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import Link from 'next/link';
import { useParams } from 'next/navigation';
import {
  AlertCircle,
  ArrowLeft,
  Camera,
  CheckCircle2,
  Loader2,
  Save,
  Upload,
} from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import {
  getPendingSubmission,
  removePendingSubmission,
  savePendingSubmission,
} from '../lib/offlineQueue';
import { useLocale } from '../i18n';
import {
  SurveyorMobileShell,
  type SaveIndicatorState,
} from '../components/surveyor/SurveyorMobileShell';
import {
  QuestionRenderer,
  SurveyProgress,
} from '../components/surveyor/MobileQuestionComponents';
import {
  SurveySubmissionSuccess,
} from '../components/surveyor/SurveyReviewAndReceipt';
import type {
  AnswerPayload,
  Question,
  SurveyVersionDetail,
  VisitDetail,
  VisitEvidencePhoto,
  VisitSubmitReceipt,
} from '../types';

function isQuestionAnswered(q: Question, ans: AnswerPayload | undefined): boolean {
  if (!ans) return false;
  if (q.question_type === 'single_choice') return ans.option_ids.length === 1;
  if (q.question_type === 'multiple_choice') {
    const minSel =
      typeof q.validation_rules?.min_selections === 'number'
        ? q.validation_rules.min_selections
        : 1;
    return ans.option_ids.length >= Math.max(1, minSel);
  }
  if (q.question_type === 'yes_no') return ans.yes_no_value !== null;
  if (q.question_type === 'numeric') return ans.numeric_value !== null;
  if (q.question_type === 'short_structured') return Boolean(ans.text_value?.trim());
  return false;
}

export function VisitFormPage() {
  const { t } = useLocale();
  const params = useParams<{ assignmentId: string; visitNumber: string }>();
  const assignmentId = params?.assignmentId;
  const visitNumber = params?.visitNumber;
  const vNum = visitNumber === '2' ? 2 : 1;

  const [visit, setVisit] = useState<VisitDetail | null>(null);
  const [survey, setSurvey] = useState<SurveyVersionDetail | null>(null);
  const [receipt, setReceipt] = useState<VisitSubmitReceipt | null>(null);
  const [answersMap, setAnswersMap] = useState<Record<string, AnswerPayload>>({});
  const [respondentName, setRespondentName] = useState('');
  const [respondentNameConsent, setRespondentNameConsent] = useState(false);
  const [stepIdx, setStepIdx] = useState(0); // 0..N-1 = question index, N = review screen
  const [saveState, setSaveState] = useState<SaveIndicatorState>('idle');
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [evidencePhotos, setEvidencePhotos] = useState<VisitEvidencePhoto[]>([]);
  const [purposeAcknowledged, setPurposeAcknowledged] = useState(false);
  const [uploadingPhoto, setUploadingPhoto] = useState(false);
  const [photoError, setPhotoError] = useState<string | null>(null);
  const [idempotencyKey] = useState(() => crypto.randomUUID());
  const submitLockRef = useRef(false);
  const tRef = useRef(t);
  tRef.current = t;

  const loadVisit = useCallback(async () => {
    if (!assignmentId) return;
    setLoading(true);
    setError(null);
    try {
      const v = await apiRequest<VisitDetail>('/visits/start', {
        method: 'POST',
        body: JSON.stringify({
          assignment_id: assignmentId,
          visit_number: vNum,
        }),
      });
      setVisit(v);
      const pending = await getPendingSubmission(v.id);
      setRespondentName(pending?.respondentName ?? v.respondent_name ?? '');
      setRespondentNameConsent(
        pending?.respondentNameConsent ?? Boolean(v.respondent_name_consent_at)
      );
      const [sv, photos] = await Promise.all([
        apiRequest<SurveyVersionDetail>(`/questionnaires/${v.survey_version_id}`),
        apiRequest<VisitEvidencePhoto[]>(`/visits/${v.id}/evidence`).catch(() => []),
      ]);
      setSurvey(sv);
      setEvidencePhotos(photos);

      const initial: Record<string, AnswerPayload> = {};
      for (const a of v.answers) {
        initial[a.question_id] = a;
      }
      setAnswersMap(initial);
      setSaveState(v.answers.length > 0 || Boolean(v.respondent_name) ? 'saved' : 'idle');
      setStepIdx(0);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : tRef.current('mobileSurvey.networkError'));
    } finally {
      setLoading(false);
    }
  }, [assignmentId, vNum]);

  useEffect(() => {
    loadVisit();
  }, [loadVisit]);

  const stageQuestions = useMemo(() => {
    if (!survey) return [];
    const allowed = vNum === 1 ? ['visit_1', 'both'] : ['visit_2', 'both'];
    return [...survey.questions]
      .filter((q) => allowed.includes(q.visit_stage))
      .sort((a, b) => a.display_order - b.display_order);
  }, [survey, vNum]);

  const isReviewStep = false;

  const setAnswer = (q: Question, patch: Partial<AnswerPayload>) => {
    if (!q.id) return;
    const qid = q.id;
    setAnswersMap((prev) => {
      const current = prev[qid] || {
        question_id: qid,
        option_ids: [],
        yes_no_value: null,
        numeric_value: null,
        text_value: null,
      };
      return { ...prev, [qid]: { ...current, ...patch } };
    });
    setError(null);
    setSaveState('unsaved');
  };

  const buildAnswersList = (): AnswerPayload[] => {
    return Object.values(answersMap).filter(
      (a) =>
        a.option_ids.length > 0 ||
        a.yes_no_value !== null ||
        a.numeric_value !== null ||
        (a.text_value !== null && a.text_value.trim() !== '')
    );
  };

  const selectedCodeByQuestionKey = useMemo(() => {
    const map: Record<string, string | null> = {};
    for (const q of stageQuestions) {
      if (!q.id || q.question_type !== 'single_choice') continue;
      const ans = answersMap[q.id];
      const chosenOptId = ans?.option_ids[0];
      const opt = q.options.find((o) => o.id === chosenOptId);
      map[q.question_key] = opt ? opt.option_code : null;
    }
    return map;
  }, [stageQuestions, answersMap]);

  const duplicatePriorityConflicts = useMemo(() => {
    const conflicts: Record<string, string> = {};
    for (const q of stageQuestions) {
      const targetKey = q.validation_rules?.must_differ_from;
      if (typeof targetKey !== 'string') continue;
      const curCode = selectedCodeByQuestionKey[q.question_key];
      const targetCode = selectedCodeByQuestionKey[targetKey];
      if (curCode && targetCode && curCode === targetCode) {
        conflicts[q.question_key] = targetKey;
      }
    }
    return conflicts;
  }, [stageQuestions, selectedCodeByQuestionKey]);

  const missingQuestionIds = useMemo(() => {
    const missing = new Set<string>();
    for (const q of stageQuestions) {
      if (!q.is_required || !q.id) continue;
      if (!isQuestionAnswered(q, answersMap[q.id])) {
        missing.add(q.id);
      }
    }
    return missing;
  }, [stageQuestions, answersMap]);

  const handleSaveDraft = async () => {
    if (!visit || saveState === 'saving') return;
    if (Object.keys(duplicatePriorityConflicts).length > 0) {
      setError(t('visit.duplicatePriorityError'));
      return;
    }
    setSaveState('saving');
    setError(null);
    try {
      const updated = await apiRequest<VisitDetail>(`/visits/${visit.id}/draft`, {
        method: 'PUT',
        body: JSON.stringify({
          version_lock: visit.version_lock,
          answers: buildAnswersList(),
          respondent_name: respondentName,
          respondent_name_consent: respondentNameConsent,
        }),
      });
      setVisit(updated);
      setSaveState('saved');
    } catch (err) {
      setSaveState('error');
      setError(err instanceof ApiError ? err.message : t('mobileSurvey.saveFailedDetail'));
    }
  };

  const handleUploadEvidence = async (file: File | null) => {
    if (!visit || !file) return;
    if (!purposeAcknowledged) {
      setPhotoError('Please confirm this photo shows only physical/public-service issues.');
      return;
    }
    setUploadingPhoto(true);
    setPhotoError(null);
    try {
      const csrfMatch = document.cookie.match(/(?:^|;\s*)mapu_csrf=([^;]+)/);
      const csrfToken = csrfMatch ? decodeURIComponent(csrfMatch[1]) : '';
      const formData = new FormData();
      formData.append('file', file);
      formData.append('purpose_acknowledged', 'true');
      const apiBase = process.env.NEXT_PUBLIC_API_URL || '/api/v1';
      const resp = await fetch(`${apiBase}/visits/${visit.id}/evidence`, {
        method: 'POST',
        credentials: 'include',
        headers: csrfToken ? { 'X-CSRF-Token': csrfToken } : {},
        body: formData,
      });
      if (!resp.ok) {
        const body = await resp.json().catch(() => ({}));
        throw new Error(body.detail || `Upload failed (${resp.status})`);
      }
      const created: VisitEvidencePhoto = await resp.json();
      setEvidencePhotos((prev) => [...prev, created]);
    } catch (err) {
      setPhotoError(err instanceof Error ? err.message : 'Photo upload failed.');
    } finally {
      setUploadingPhoto(false);
    }
  };

  const handleSubmit = async () => {
    if (!visit || submitLockRef.current) return;
    if (missingQuestionIds.size > 0) {
      setError(t('visit.missingRequiredError'));
      return;
    }
    if (Object.keys(duplicatePriorityConflicts).length > 0) {
      setError(t('visit.duplicatePriorityError'));
      return;
    }
    submitLockRef.current = true;
    setSubmitting(true);
    setSaveState('saving');
    setError(null);
    const answersPayload = buildAnswersList();
    await savePendingSubmission({
      visitId: visit.id,
      assignmentId: visit.assignment_id,
      versionLock: visit.version_lock,
      idempotencyKey,
      answers: answersPayload,
      respondentName,
      respondentNameConsent,
      status: 'pending_sync',
      updatedAt: new Date().toISOString(),
    });
    try {
      const submittedReceipt = await apiRequest<VisitSubmitReceipt>(`/visits/${visit.id}/submit`, {
        method: 'POST',
        headers: { 'Idempotency-Key': idempotencyKey },
        body: JSON.stringify({
          version_lock: visit.version_lock,
          answers: answersPayload,
          respondent_name: respondentName,
          respondent_name_consent: respondentNameConsent,
        }),
      });
      await removePendingSubmission(visit.id);
      setReceipt(submittedReceipt);
      setSaveState('saved');
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : t('mobileSurvey.submitFailedDetail');
      await savePendingSubmission({
        visitId: visit.id,
        assignmentId: visit.assignment_id,
        versionLock: visit.version_lock,
        idempotencyKey,
        answers: answersPayload,
        respondentName,
        respondentNameConsent,
        status: 'failed',
        lastError: msg,
        updatedAt: new Date().toISOString(),
      });
      setSaveState('error');
      setError(`${msg} (Saved locally on device — tap Confirm & Submit to retry.)`);
    } finally {
      setSubmitting(false);
      submitLockRef.current = false;
    }
  };

  const totalSteps = stageQuestions.length + 1; // questions + review step
  const isSingleVisit =
    survey?.workflow?.requires_visit_2 === false || visit?.requires_visit_2 === false;

  const bottomBar =
    loading || receipt || !visit || !survey ? null : (
      <div className="space-y-2">
        <button
          type="button"
          onClick={handleSubmit}
          disabled={
            submitting ||
            missingQuestionIds.size > 0 ||
            Object.keys(duplicatePriorityConflicts).length > 0
          }
          className="survey-touch-target w-full inline-flex items-center justify-center gap-2 rounded-xl bg-mapu-navy px-4 py-3 text-base font-bold text-white active:bg-mapu-secondary disabled:opacity-50"
        >
          {submitting ? (
            <Loader2 className="w-5 h-5 animate-spin" />
          ) : (
            <CheckCircle2 className="w-5 h-5" />
          )}
          <span>
            {submitting
              ? t('mobileSurvey.submitting')
              : isSingleVisit
                ? `${t('mobileSurvey.confirmSubmit')}`
                : `${t('mobileSurvey.confirmSubmit')} (${t('mobileSurvey.visitLabel')} ${visit.visit_number})`}
          </span>
        </button>
        <div className="grid grid-cols-2 gap-2">
          <Link
            href="/field"
            className="survey-touch-target inline-flex items-center justify-center gap-1.5 rounded-xl border border-mapu-border bg-white px-3 py-2.5 text-sm font-semibold text-mapu-muted"
          >
            <ArrowLeft className="w-4 h-4" />
            <span>{t('mobileSurvey.exitToList')}</span>
          </Link>
          <button
            type="button"
            onClick={handleSaveDraft}
            disabled={submitting || saveState === 'saving'}
            className="survey-touch-target inline-flex items-center justify-center gap-1.5 rounded-xl border border-mapu-navy bg-white px-3 py-2.5 text-sm font-semibold text-mapu-navy disabled:opacity-50"
          >
            <Save className="w-4 h-4" />
            <span>{t('visit.saveDraft')}</span>
          </button>
        </div>
      </div>
    );

  return (
    <SurveyorMobileShell
      title={visit?.elector_name || survey?.title || t('mobileSurvey.appTitle')}
      subtitle={
        visit
          ? `${visit.booth_short || visit.booth_code || visit.reference_code || ''} · ${
              isSingleVisit
                ? 'Single-Visit Survey'
                : `${t('mobileSurvey.visitLabel')} ${visit.visit_number}/2`
            }`
          : undefined
      }
      saveState={receipt ? 'saved' : saveState}
      lastSavedAt={receipt?.submitted_at || visit?.last_saved_at}
      bottomBar={bottomBar}
    >
      <div className="space-y-4">
        {error && (
          <div
            role="alert"
            className="rounded-xl border border-mapu-red/35 bg-red-50 p-4 flex items-start gap-2 text-sm text-mapu-red"
          >
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <div className="flex-1 space-y-2">
              <div>{error}</div>
              {!visit && (
                <button type="button" onClick={loadVisit} className="font-bold underline">
                  {t('mobileSurvey.retry')}
                </button>
              )}
            </div>
          </div>
        )}

        {loading ? (
          <div className="bg-white rounded-xl border border-mapu-border p-8 flex flex-col items-center gap-2 text-sm text-mapu-muted">
            <Loader2 className="w-6 h-6 animate-spin text-mapu-navy" />
            <span>{t('app.loading')}</span>
          </div>
        ) : receipt && visit && survey ? (
          <SurveySubmissionSuccess
            receipt={receipt}
            visit={visit}
            survey={survey}
            assignmentId={assignmentId}
          />
        ) : visit && survey ? (
          <>
            <section className="rounded-xl border border-mapu-border bg-white p-4 space-y-3">
              <div>
                <h2 className="text-base font-bold text-mapu-navy">
                  {t('mobileSurvey.respondentName')}
                </h2>
                <p className="mt-1 text-xs leading-relaxed text-mapu-muted">
                  {t('mobileSurvey.respondentNameHelp')}
                </p>
              </div>
              <label className="flex items-start gap-2 text-sm text-mapu-text">
                <input
                  type="checkbox"
                  checked={respondentNameConsent}
                  onChange={(event) => {
                    const accepted = event.target.checked;
                    setRespondentNameConsent(accepted);
                    if (!accepted) setRespondentName('');
                    setSaveState('unsaved');
                  }}
                  className="mt-0.5 rounded border-mapu-border"
                />
                <span>{t('mobileSurvey.respondentNameConsent')}</span>
              </label>
              <label className="block space-y-1.5 text-xs font-semibold text-mapu-navy">
                <span>{t('mobileSurvey.respondentName')}</span>
                <input
                  type="text"
                  maxLength={200}
                  value={respondentName}
                  disabled={!respondentNameConsent}
                  onChange={(event) => {
                    setRespondentName(event.target.value);
                    setSaveState('unsaved');
                  }}
                  placeholder="Enter name only if the respondent agrees"
                  className="h-11 w-full rounded-lg border border-mapu-border bg-white px-3 text-base font-normal text-mapu-text disabled:bg-slate-50 disabled:text-mapu-muted"
                />
              </label>
            </section>
            {visit.elector_name && (
              <div className="bg-white rounded-xl border border-mapu-navy/20 px-3.5 py-2.5 flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="text-sm font-bold text-mapu-navy leading-snug break-words">
                    {visit.elector_name}
                  </div>
                  <div
                    className="text-xs text-mapu-muted truncate"
                    title={visit.elector_address || visit.booth_name || undefined}
                  >
                    {visit.short_address || visit.booth_short || visit.booth_code}
                  </div>
                </div>
                <span className="font-mono text-[10px] font-bold text-mapu-gold-text bg-amber-50 px-2 py-0.5 rounded shrink-0">
                  {visit.booth_code}
                </span>
              </div>
            )}
            <SurveyProgress
              currentStep={Math.min(totalSteps, stepIdx + 1)}
              totalSteps={totalSteps}
              sectionLabel={
                isReviewStep
                  ? `${t('mobileSurvey.reviewStepLabel')} (${totalSteps}/${totalSteps})`
                  : `${t('mobileSurvey.questionLabel')} ${stepIdx + 1} ${t('mobileSurvey.of')} ${stageQuestions.length}`
              }
            />

            <div className="space-y-4">
              {stageQuestions.map((q) => {
                const targetKey = q.validation_rules?.must_differ_from;
                const blockedCode =
                  typeof targetKey === 'string'
                    ? selectedCodeByQuestionKey[targetKey] ?? null
                    : null;
                return (
                  <QuestionRenderer
                    key={q.id || q.question_key}
                    question={q}
                    answer={q.id ? answersMap[q.id] : undefined}
                    blockedOptionCode={blockedCode}
                    validationError={
                      duplicatePriorityConflicts[q.question_key]
                        ? t('visit.duplicatePriorityError')
                        : null
                    }
                    onPatchAnswer={(patch) => setAnswer(q, patch)}
                  />
                );
              })}
              <div className="bg-white rounded-xl border border-mapu-border p-4 space-y-3">
                <div className="flex items-center gap-2 text-sm font-bold text-mapu-navy">
                  <Camera className="w-4 h-4 text-mapu-gold-text" />
                  <span>Optional Issue Photo Evidence</span>
                </div>
                <p className="text-xs text-mapu-muted leading-relaxed">
                  Optional: photograph physical infrastructure or public-service issues only. Do NOT
                  photograph voters, faces, IDs, or private interiors. EXIF metadata is stripped
                  automatically.
                </p>
                <label className="flex items-start gap-2 text-xs text-mapu-text cursor-pointer">
                  <input
                    type="checkbox"
                    checked={purposeAcknowledged}
                    onChange={(e) => setPurposeAcknowledged(e.target.checked)}
                    className="mt-0.5 rounded border-mapu-border"
                  />
                  <span>I confirm this photo contains no voters, faces, or personal IDs.</span>
                </label>
                <label className="survey-touch-target inline-flex items-center justify-center gap-2 w-full rounded-xl border-2 border-dashed border-mapu-border bg-slate-50 px-4 py-3 text-xs font-semibold text-mapu-navy cursor-pointer hover:bg-slate-100">
                  {uploadingPhoto ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <Upload className="w-4 h-4" />
                  )}
                  <span>
                    {uploadingPhoto
                      ? 'Uploading & stripping EXIF…'
                      : 'Attach Issue Photo (JPG/PNG/WebP, max 5 MB)'}
                  </span>
                  <input
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    disabled={uploadingPhoto}
                    onChange={(e) => {
                      const f = e.target.files?.[0] || null;
                      e.target.value = '';
                      handleUploadEvidence(f);
                    }}
                    className="hidden"
                  />
                </label>
                {photoError && (
                  <div className="text-xs font-semibold text-mapu-red">{photoError}</div>
                )}
                {evidencePhotos.length > 0 && (
                  <div className="space-y-1.5 pt-1">
                    <div className="text-[11px] font-bold uppercase tracking-wider text-mapu-muted">
                      Attached Photos ({evidencePhotos.length})
                    </div>
                    {evidencePhotos.map((p) => {
                      const apiOrigin = (process.env.NEXT_PUBLIC_API_URL || '/api/v1').replace(
                        /\/api\/v1$/,
                        ''
                      );
                      return (
                        <div
                          key={p.id}
                          className="flex items-center justify-between text-xs bg-slate-50 border border-mapu-border rounded-lg px-3 py-2"
                        >
                          <span className="font-mono text-mapu-navy truncate">
                            {p.mime_type} · {Math.round(p.file_size_bytes / 1024)} KB · EXIF stripped
                          </span>
                          {p.access_url && (
                            <a
                              href={`${apiOrigin}${p.access_url}`}
                              target="_blank"
                              rel="noreferrer"
                              className="font-semibold text-mapu-navy underline shrink-0 ml-2"
                            >
                              View
                            </a>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>
          </>
        ) : null}
      </div>
    </SurveyorMobileShell>
  );
}
