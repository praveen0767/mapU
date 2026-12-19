import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  Lock,
  MapPin,
  RotateCcw,
  Save,
  Search,
  Send,
} from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import type { HouseholdSummary, SurveyQuestion, SurveyVersion, VisitRecord } from '../types';
import { VisitStatusBadge } from '../components/StatusBadge';

interface AnswerDraft {
  selectedOptionIds: number[];
  answerText: string;
}

export function SurveyPage() {
  const [searchParams, setSearchParams] = useSearchParams();

  const [households, setHouseholds] = useState<HouseholdSummary[]>([]);
  const [householdSearch, setHouseholdSearch] = useState('');
  const [selectedHouseholdId, setSelectedHouseholdId] = useState<number | ''>('');
  const [visitNumber, setVisitNumber] = useState<1 | 2>(1);

  const [activeSurvey, setActiveSurvey] = useState<SurveyVersion | null>(null);
  const [questions, setQuestions] = useState<SurveyQuestion[]>([]);
  const [visitId, setVisitId] = useState<number | null>(null);
  const [answers, setAnswers] = useState<Record<number, AnswerDraft>>({});
  const [notes, setNotes] = useState('');

  const [loadingInit, setLoadingInit] = useState(true);
  const [loadingVisit, setLoadingVisit] = useState(false);
  const [error, setError] = useState('');
  const [draftSavedMsg, setDraftSavedMsg] = useState('');
  const [missingIds, setMissingIds] = useState<number[]>([]);
  const [savingDraft, setSavingDraft] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submittedResult, setSubmittedResult] = useState<{
    householdCode: string;
    householdName: string;
    visitNumber: number;
    submittedAt: string | null;
  } | null>(null);

  const questionRefs = useRef<Record<number, HTMLDivElement | null>>({});
  const householdCardRef = useRef<HTMLDivElement | null>(null);

  const loadInitialData = async (preferredHouseholdId?: number, preferredVisit?: 1 | 2) => {
    setLoadingInit(true);
    setError('');
    try {
      const [hRes, sRes] = await Promise.all([
        apiRequest<{ households: HouseholdSummary[] }>('/households?limit=100'),
        apiRequest<{ survey: SurveyVersion }>('/surveys/active'),
      ]);

      const list = hRes.households;
      setHouseholds(list);
      setActiveSurvey(sRes.survey);

      // Determine which household to auto-select
      const eligible = list.filter(
        (h) => !(h.visit1_status === 'submitted' && h.visit2_status === 'submitted')
      );

      let chosen: HouseholdSummary | undefined;
      if (preferredHouseholdId) {
        chosen = list.find((h) => h.id === preferredHouseholdId);
      } else if (eligible.length === 1) {
        chosen = eligible[0];
      } else if (list.length === 1) {
        chosen = list[0];
      }

      if (chosen) {
        setSelectedHouseholdId(chosen.id);
        const autoVisit: 1 | 2 =
          preferredVisit === 2 && chosen.visit1_status === 'submitted'
            ? 2
            : chosen.visit1_status === 'submitted' && chosen.visit2_status !== 'submitted'
            ? 2
            : 1;
        setVisitNumber(autoVisit);
      } else {
        setSelectedHouseholdId('');
        setVisitNumber(1);
        setQuestions(sRes.survey.questions || []);
        setAnswers({});
        setVisitId(null);
        setNotes('');
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load survey data.');
    } finally {
      setLoadingInit(false);
    }
  };

  useEffect(() => {
    const qHh = Number(searchParams.get('householdId')) || undefined;
    const qVisit = Number(searchParams.get('visit')) === 2 ? 2 : Number(searchParams.get('visit')) === 1 ? 1 : undefined;
    loadInitialData(qHh, qVisit);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const selectedHousehold = useMemo(
    () => households.find((h) => h.id === selectedHouseholdId) || null,
    [households, selectedHouseholdId]
  );

  // Whenever selectedHouseholdId or visitNumber changes, load draft if present or reset to active survey
  useEffect(() => {
    if (!selectedHousehold || !activeSurvey) return;

    const existingDraftId =
      visitNumber === 1
        ? selectedHousehold.visit1_status === 'draft'
          ? selectedHousehold.visit1_id
          : null
        : selectedHousehold.visit2_status === 'draft'
        ? selectedHousehold.visit2_id
        : null;

    setMissingIds([]);
    setDraftSavedMsg('');
    setError('');

    if (existingDraftId) {
      setLoadingVisit(true);
      apiRequest<{ visit: VisitRecord }>(`/visits/${existingDraftId}`)
        .then((res) => {
          setVisitId(res.visit.id);
          setNotes(res.visit.notes || '');
          const qs = res.visit.questions || [];
          setQuestions(qs);
          const initAns: Record<number, AnswerDraft> = {};
          for (const q of qs) {
            initAns[q.id] = {
              selectedOptionIds: q.response?.selectedOptions.map((o) => o.optionId) || [],
              answerText: q.response?.answerText || '',
            };
          }
          setAnswers(initAns);
        })
        .catch((err) => {
          setError(err instanceof ApiError ? err.message : 'Failed to load draft responses.');
        })
        .finally(() => setLoadingVisit(false));
    } else {
      setVisitId(null);
      setNotes('');
      const qs = activeSurvey.questions || [];
      setQuestions(qs);
      const initAns: Record<number, AnswerDraft> = {};
      for (const q of qs) {
        initAns[q.id] = { selectedOptionIds: [], answerText: '' };
      }
      setAnswers(initAns);
    }
  }, [selectedHousehold, visitNumber, activeSurvey]);

  const filteredHouseholds = useMemo(() => {
    const q = householdSearch.trim().toLowerCase();
    if (!q) return households;
    return households.filter(
      (h) =>
        h.household_code.toLowerCase().includes(q) ||
        h.household_name.toLowerCase().includes(q) ||
        h.area_name.toLowerCase().includes(q)
    );
  }, [households, householdSearch]);

  const handleSelectHousehold = (idValue: string) => {
    if (!idValue) {
      setSelectedHouseholdId('');
      return;
    }
    const idNum = Number(idValue);
    setSelectedHouseholdId(idNum);
    const hh = households.find((h) => h.id === idNum);
    if (hh) {
      if (hh.visit1_status === 'submitted' && hh.visit2_status !== 'submitted') {
        setVisitNumber(2);
      } else {
        setVisitNumber(1);
      }
    }
  };

  const isSelectedVisitAlreadySubmitted = useMemo(() => {
    if (!selectedHousehold) return false;
    if (visitNumber === 1) return selectedHousehold.visit1_status === 'submitted';
    return selectedHousehold.visit2_status === 'submitted';
  }, [selectedHousehold, visitNumber]);

  const isVisit2Locked = useMemo(() => {
    if (!selectedHousehold) return true;
    return selectedHousehold.visit1_status !== 'submitted';
  }, [selectedHousehold]);

  const answeredCount = useMemo(() => {
    return questions.filter((q) => {
      const a = answers[q.id];
      if (!a) return false;
      if (q.question_type === 'short_text' || q.question_type === 'number') {
        return a.answerText.trim().length > 0;
      }
      return a.selectedOptionIds.length > 0;
    }).length;
  }, [questions, answers]);

  const progressPct = questions.length > 0 ? Math.round((answeredCount / questions.length) * 100) : 0;

  const toggleSingleOption = (questionId: number, optionId: number) => {
    setMissingIds((prev) => prev.filter((id) => id !== questionId));
    setAnswers((prev) => ({
      ...prev,
      [questionId]: { answerText: '', selectedOptionIds: [optionId] },
    }));
  };

  const toggleMultiOption = (questionId: number, optionId: number) => {
    setMissingIds((prev) => prev.filter((id) => id !== questionId));
    setAnswers((prev) => {
      const current = prev[questionId]?.selectedOptionIds || [];
      const exists = current.includes(optionId);
      const next = exists ? current.filter((id) => id !== optionId) : [...current, optionId];
      return {
        ...prev,
        [questionId]: { answerText: '', selectedOptionIds: next },
      };
    });
  };

  const updateTextAnswer = (questionId: number, text: string) => {
    setMissingIds((prev) => prev.filter((id) => id !== questionId));
    setAnswers((prev) => ({
      ...prev,
      [questionId]: { selectedOptionIds: [], answerText: text },
    }));
  };

  const buildAnswerPayload = () =>
    questions.map((q) => {
      const a = answers[q.id] || { selectedOptionIds: [], answerText: '' };
      return {
        questionId: q.id,
        selectedOptionIds: a.selectedOptionIds,
        answerText: a.answerText,
      };
    });

  const handleSaveDraft = async () => {
    if (!selectedHousehold) {
      setError('Please select a household before saving a draft.');
      householdCardRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      return;
    }
    if (isSelectedVisitAlreadySubmitted) return;

    setError('');
    setDraftSavedMsg('');
    setSavingDraft(true);
    try {
      const res = await apiRequest<{ visit: VisitRecord }>('/visits/draft', {
        method: 'POST',
        body: JSON.stringify({
          householdId: selectedHousehold.id,
          visitNumber,
          notes,
          answers: buildAnswerPayload(),
        }),
      });
      setVisitId(res.visit.id);
      setDraftSavedMsg('Draft saved to database.');
      // Refresh household summary status
      const hRes = await apiRequest<{ households: HouseholdSummary[] }>('/households?limit=100');
      setHouseholds(hRes.households);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to save draft.');
    } finally {
      setSavingDraft(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting) return;

    setError('');
    setDraftSavedMsg('');
    setMissingIds([]);

    if (!selectedHousehold) {
      setError('Please select an assigned household first.');
      householdCardRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      return;
    }

    if (visitNumber === 2 && isVisit2Locked) {
      setError('Visit 2 is locked until Visit 1 is submitted.');
      householdCardRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      return;
    }

    if (isSelectedVisitAlreadySubmitted) {
      setError(`Visit ${visitNumber} has already been submitted for this household.`);
      return;
    }

    // Validate required questions and scroll to first invalid question
    const missing: number[] = [];
    for (const q of questions) {
      if (!q.is_required) continue;
      const a = answers[q.id];
      if (!a) {
        missing.push(q.id);
        continue;
      }
      if (q.question_type === 'short_text') {
        if (!a.answerText.trim()) missing.push(q.id);
      } else if (q.question_type === 'number') {
        if (!a.answerText.trim() || Number.isNaN(Number(a.answerText.trim()))) {
          missing.push(q.id);
        }
      } else {
        if (a.selectedOptionIds.length === 0) missing.push(q.id);
      }
    }

    if (missing.length > 0) {
      setMissingIds(missing);
      setError(`Please answer all required questions (${missing.length} remaining).`);
      const firstEl = questionRefs.current[missing[0]];
      if (firstEl) {
        firstEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
      return;
    }

    setSubmitting(true);
    try {
      const payloadAnswers = buildAnswerPayload();
      let targetVisitId = visitId;

      if (!targetVisitId) {
        const draftRes = await apiRequest<{ visit: VisitRecord }>('/visits/draft', {
          method: 'POST',
          body: JSON.stringify({
            householdId: selectedHousehold.id,
            visitNumber,
            notes,
            answers: payloadAnswers,
          }),
        });
        targetVisitId = draftRes.visit.id;
        setVisitId(targetVisitId);
      }

      const submitRes = await apiRequest<{ visit: VisitRecord }>(`/visits/${targetVisitId}/submit`, {
        method: 'POST',
        body: JSON.stringify({
          notes,
          answers: payloadAnswers,
        }),
      });

      setSubmittedResult({
        householdCode: selectedHousehold.household_code,
        householdName: selectedHousehold.household_name,
        visitNumber: submitRes.visit.visit_number,
        submittedAt: submitRes.visit.submitted_at,
      });
      setSearchParams({});
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
        const details = err.details as { missingQuestionIds?: number[] } | undefined;
        if (details?.missingQuestionIds && details.missingQuestionIds.length > 0) {
          setMissingIds(details.missingQuestionIds);
          questionRefs.current[details.missingQuestionIds[0]]?.scrollIntoView({
            behavior: 'smooth',
            block: 'center',
          });
        }
      } else {
        setError('Failed to submit survey.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleStartAnother = () => {
    setSubmittedResult(null);
    loadInitialData();
  };

  if (loadingInit) {
    return (
      <div className="max-w-2xl mx-auto py-16 text-center text-sm text-slate-500">
        Loading Household Survey...
      </div>
    );
  }

  if (submittedResult) {
    return (
      <div className="max-w-2xl mx-auto py-6">
        <div className="bg-white border border-slate-200 border-t-4 border-t-emerald-600 rounded-xl shadow-sm p-6 sm:p-8 text-center space-y-5">
          <div className="w-12 h-12 rounded-full bg-emerald-50 border border-emerald-200 flex items-center justify-center mx-auto">
            <CheckCircle2 className="w-6 h-6 text-emerald-600" />
          </div>
          <div>
            <h1 className="text-xl font-semibold text-slate-900">Survey Submitted!</h1>
            <p className="mt-1.5 text-sm text-slate-600">
              Your response has been saved to the database.
            </p>
          </div>

          <div className="bg-slate-50 border border-slate-200 rounded-lg p-4 text-sm text-slate-700 inline-block text-left space-y-1">
            <div>
              <span className="text-slate-500">Household ID:</span>{' '}
              <span className="font-mono font-semibold text-slate-900">
                {submittedResult.householdCode}
              </span>{' '}
              ({submittedResult.householdName})
            </div>
            <div>
              <span className="text-slate-500">Visit Number:</span>{' '}
              <span className="font-semibold text-slate-900">Visit {submittedResult.visitNumber}</span>
            </div>
            {submittedResult.submittedAt && (
              <div>
                <span className="text-slate-500">Submitted At:</span>{' '}
                <span>{submittedResult.submittedAt}</span>
              </div>
            )}
          </div>

          <div className="pt-2 flex flex-col sm:flex-row items-center justify-center gap-3">
            <button
              type="button"
              onClick={handleStartAnother}
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 text-sm font-medium rounded-lg bg-blue-600 text-white hover:bg-blue-700"
            >
              <RotateCcw className="w-4 h-4" />
              <span>Start Another Household Survey</span>
            </button>
            <Link
              to="/submissions"
              className="w-full sm:w-auto px-5 py-2.5 text-sm font-medium rounded-lg border border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
            >
              View My Submissions
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-2xl mx-auto space-y-4 pb-12">
      {/* Top Form Header Card */}
      <div className="bg-white border border-slate-200 border-t-4 border-t-blue-600 rounded-xl shadow-sm p-5 sm:p-6">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-blue-700 bg-blue-50 px-2.5 py-0.5 rounded-full">
            mapU Field Survey
          </span>
          <span className="inline-flex items-center gap-1 text-xs text-slate-500">
            <Clock className="w-3.5 h-3.5" /> ~2 minutes
          </span>
        </div>

        <h1 className="mt-2.5 text-2xl font-semibold text-slate-900">Household Survey</h1>
        <p className="mt-1 text-sm text-slate-600">
          Select an assigned household, choose the visit number, and record customer feedback below.
        </p>

        {/* Compact Progress Indicator */}
        <div className="mt-4 pt-3 border-t border-slate-100">
          <div className="flex items-center justify-between text-xs font-medium text-slate-600 mb-1.5">
            <span>Progress</span>
            <span>
              {answeredCount} of {questions.length} answered ({progressPct}%)
            </span>
          </div>
          <div className="w-full h-2 bg-slate-100 rounded-full overflow-hidden">
            <div
              className="h-full bg-blue-600 transition-all duration-200"
              style={{ width: `${progressPct}%` }}
            />
          </div>
        </div>
      </div>

      {/* Household & Visit Selection Card */}
      <div
        ref={householdCardRef}
        className="bg-white border border-slate-200 rounded-xl shadow-sm p-5 space-y-4"
      >
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-900">1. Household & Visit Selection</h2>
          {selectedHousehold && (
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <span>V1:</span> <VisitStatusBadge status={selectedHousehold.visit1_status} />
              <span>V2:</span> <VisitStatusBadge status={selectedHousehold.visit2_status} />
            </div>
          )}
        </div>

        {households.length === 0 ? (
          <div className="rounded-lg bg-amber-50 border border-amber-200 p-3 text-sm text-amber-800">
            No households are currently assigned to your account. Contact an administrator.
          </div>
        ) : (
          <>
            {households.length > 1 && (
              <div className="relative">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={householdSearch}
                  onChange={(e) => setHouseholdSearch(e.target.value)}
                  placeholder="Search assigned households by ID, name, or area..."
                  className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500"
                />
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Assigned Household <span className="text-red-600">*</span>
              </label>
              <select
                value={selectedHouseholdId}
                onChange={(e) => handleSelectHousehold(e.target.value)}
                className="w-full px-3 py-2.5 text-sm border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500"
              >
                <option value="">Select a household...</option>
                {filteredHouseholds.map((h) => {
                  const statusText =
                    h.visit1_status === 'submitted' && h.visit2_status === 'submitted'
                      ? 'Completed'
                      : h.visit1_status === 'submitted'
                      ? 'Visit 1 Done (Visit 2 Ready)'
                      : h.visit1_status === 'draft'
                      ? 'Visit 1 Draft'
                      : 'Pending Visit 1';

                  return (
                    <option key={h.id} value={h.id}>
                      {h.household_code} — {h.household_name} ({h.area_name}) [{statusText}]
                    </option>
                  );
                })}
              </select>
            </div>

            {selectedHousehold && (
              <div className="bg-slate-50 border border-slate-200 rounded-lg p-3.5 grid grid-cols-1 sm:grid-cols-3 gap-2 text-xs">
                <div>
                  <span className="text-slate-500 block">Household ID</span>
                  <span className="font-mono font-semibold text-slate-900">
                    {selectedHousehold.household_code}
                  </span>
                </div>
                <div>
                  <span className="text-slate-500 block">Household Name</span>
                  <span className="font-medium text-slate-900">{selectedHousehold.household_name}</span>
                </div>
                <div>
                  <span className="text-slate-500 block">Area / Locality</span>
                  <span className="inline-flex items-center gap-1 font-medium text-slate-900">
                    <MapPin className="w-3 h-3 text-slate-400" />
                    {selectedHousehold.area_name}
                  </span>
                </div>
              </div>
            )}

            {/* Visit Number Selector */}
            {selectedHousehold && (
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1.5">
                  Visit Number <span className="text-red-600">*</span>
                </label>
                <div className="grid grid-cols-2 gap-2.5">
                  <button
                    type="button"
                    onClick={() => setVisitNumber(1)}
                    className={`px-4 py-2.5 rounded-lg border text-sm font-medium text-left transition-colors ${
                      visitNumber === 1
                        ? 'bg-blue-50 border-blue-600 text-blue-800'
                        : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
                    }`}
                  >
                    <div>Visit 1</div>
                    <div className="text-[11px] font-normal text-slate-500">
                      {selectedHousehold.visit1_status === 'submitted'
                        ? 'Submitted ✓'
                        : selectedHousehold.visit1_status === 'draft'
                        ? 'Draft saved'
                        : 'Initial survey'}
                    </div>
                  </button>

                  <button
                    type="button"
                    disabled={isVisit2Locked}
                    onClick={() => setVisitNumber(2)}
                    className={`px-4 py-2.5 rounded-lg border text-sm font-medium text-left transition-colors ${
                      isVisit2Locked
                        ? 'bg-slate-100 border-slate-200 text-slate-400 cursor-not-allowed'
                        : visitNumber === 2
                        ? 'bg-blue-50 border-blue-600 text-blue-800'
                        : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
                    }`}
                  >
                    <div className="flex items-center gap-1.5">
                      <span>Visit 2</span>
                      {isVisit2Locked && <Lock className="w-3.5 h-3.5" />}
                    </div>
                    <div className="text-[11px] font-normal text-slate-500">
                      {isVisit2Locked
                        ? 'Submit Visit 1 first'
                        : selectedHousehold.visit2_status === 'submitted'
                        ? 'Submitted ✓'
                        : selectedHousehold.visit2_status === 'draft'
                        ? 'Draft saved'
                        : 'Follow-up survey'}
                    </div>
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </div>

      {error && (
        <div className="flex items-start gap-2.5 rounded-xl bg-red-50 border border-red-200 p-3.5 text-sm text-red-700">
          <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {draftSavedMsg && (
        <div className="flex items-center gap-2 rounded-xl bg-emerald-50 border border-emerald-200 p-3.5 text-sm text-emerald-700">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{draftSavedMsg}</span>
        </div>
      )}

      {isSelectedVisitAlreadySubmitted ? (
        <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-5 text-sm text-emerald-900">
          <div className="font-semibold flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-600" />
            Visit {visitNumber} has already been submitted for {selectedHousehold?.household_code}.
          </div>
          <p className="mt-1 text-emerald-800 text-xs">
            Submitted visits are locked to preserve historical data.
            {visitNumber === 1 && selectedHousehold?.visit2_status !== 'submitted'
              ? ' Select Visit 2 above to record the follow-up survey.'
              : ' Select another household above to continue.'}
          </p>
        </div>
      ) : loadingVisit ? (
        <div className="bg-white border border-slate-200 rounded-xl p-8 text-center text-sm text-slate-500">
          Loading saved draft...
        </div>
      ) : (
        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          {questions.map((q, idx) => {
            const isMissing = missingIds.includes(q.id);
            const current = answers[q.id] || { selectedOptionIds: [], answerText: '' };

            return (
              <div
                key={q.id}
                ref={(el) => {
                  questionRefs.current[q.id] = el;
                }}
                className={`bg-white rounded-xl shadow-sm p-5 border transition-colors ${
                  isMissing ? 'border-red-400 ring-2 ring-red-100' : 'border-slate-200'
                }`}
              >
                <div className="flex items-start justify-between gap-2 mb-3">
                  <label className="text-sm sm:text-base font-medium text-slate-900 leading-snug">
                    <span className="text-slate-500 font-semibold mr-1.5">{idx + 1}.</span>
                    {q.question_text}
                    {q.is_required && <span className="text-red-600 ml-1">*</span>}
                  </label>
                </div>

                {(q.question_type === 'yes_no' || q.question_type === 'single_choice') && (
                  <div className="space-y-2">
                    {q.options.map((opt) => {
                      const selected = current.selectedOptionIds.includes(opt.id);
                      return (
                        <button
                          key={opt.id}
                          type="button"
                          onClick={() => toggleSingleOption(q.id, opt.id)}
                          className={`w-full text-left px-4 py-3 rounded-lg border text-sm flex items-center gap-3 transition-colors ${
                            selected
                              ? 'bg-blue-50 border-blue-600 text-blue-900 font-medium'
                              : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
                          }`}
                        >
                          <span
                            className={`w-4 h-4 rounded-full border flex items-center justify-center shrink-0 ${
                              selected ? 'border-blue-600' : 'border-slate-400'
                            }`}
                          >
                            {selected && <span className="w-2 h-2 rounded-full bg-blue-600" />}
                          </span>
                          <span>{opt.option_label}</span>
                        </button>
                      );
                    })}
                  </div>
                )}

                {q.question_type === 'multiple_choice' && (
                  <div className="space-y-2">
                    {q.options.map((opt) => {
                      const selected = current.selectedOptionIds.includes(opt.id);
                      return (
                        <button
                          key={opt.id}
                          type="button"
                          onClick={() => toggleMultiOption(q.id, opt.id)}
                          className={`w-full text-left px-4 py-3 rounded-lg border text-sm flex items-center gap-3 transition-colors ${
                            selected
                              ? 'bg-blue-50 border-blue-600 text-blue-900 font-medium'
                              : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
                          }`}
                        >
                          <span
                            className={`w-4 h-4 rounded border flex items-center justify-center text-[11px] shrink-0 ${
                              selected
                                ? 'bg-blue-600 border-blue-600 text-white'
                                : 'border-slate-400'
                            }`}
                          >
                            {selected ? '✓' : ''}
                          </span>
                          <span>{opt.option_label}</span>
                        </button>
                      );
                    })}
                  </div>
                )}

                {q.question_type === 'number' && (
                  <input
                    type="number"
                    step="any"
                    value={current.answerText}
                    onChange={(e) => updateTextAnswer(q.id, e.target.value)}
                    placeholder="Enter a number..."
                    className="w-full sm:w-56 rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                  />
                )}

                {q.question_type === 'short_text' && (
                  <textarea
                    rows={3}
                    value={current.answerText}
                    onChange={(e) => updateTextAnswer(q.id, e.target.value)}
                    placeholder="Your answer..."
                    className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                  />
                )}

                {isMissing && (
                  <p className="mt-2 text-xs font-medium text-red-600 flex items-center gap-1">
                    <AlertCircle className="w-3.5 h-3.5" /> This question is required.
                  </p>
                )}
              </div>
            );
          })}

          {/* Optional Comments */}
          <div className="bg-white border border-slate-200 rounded-xl shadow-sm p-5">
            <label className="block text-sm font-medium text-slate-900 mb-1.5">
              Optional Comments
            </label>
            <textarea
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Add any extra observations or comments from this visit..."
              className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
            />
          </div>

          {/* Bottom Actions */}
          <div className="flex flex-col-reverse sm:flex-row items-stretch sm:items-center justify-between gap-3 pt-2">
            <button
              type="button"
              onClick={handleSaveDraft}
              disabled={savingDraft || submitting || !selectedHousehold}
              className="inline-flex items-center justify-center gap-2 px-5 py-2.5 text-sm font-medium rounded-lg border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 disabled:opacity-60"
            >
              <Save className="w-4 h-4" />
              <span>{savingDraft ? 'Saving Draft...' : 'Save Draft'}</span>
            </button>

            <button
              type="submit"
              disabled={submitting || savingDraft || !selectedHousehold}
              className="inline-flex items-center justify-center gap-2 px-6 py-2.5 text-sm font-medium rounded-lg bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-60 shadow-sm"
            >
              <Send className="w-4 h-4" />
              <span>{submitting ? 'Submitting...' : 'Submit Survey'}</span>
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
