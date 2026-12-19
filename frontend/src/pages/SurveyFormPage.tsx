import { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { AlertCircle, ArrowLeft, CheckCircle2, Save, Send } from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import type { SurveyQuestion, SurveyVersion, VisitRecord } from '../types';

interface AnswerDraft {
  selectedOptionIds: number[];
  answerText: string;
}

export function SurveyFormPage() {
  const { id, visitNumber } = useParams();
  const householdId = Number(id);
  const visitNum = Number(visitNumber) === 2 ? 2 : 1;
  const navigate = useNavigate();

  const [householdName, setHouseholdName] = useState('');
  const [householdCode, setHouseholdCode] = useState('');
  const [surveyTitle, setSurveyTitle] = useState('');
  const [questions, setQuestions] = useState<SurveyQuestion[]>([]);
  const [visitId, setVisitId] = useState<number | null>(null);
  const [answers, setAnswers] = useState<Record<number, AnswerDraft>>({});
  const [notes, setNotes] = useState('');

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');
  const [missingIds, setMissingIds] = useState<number[]>([]);
  const [savingDraft, setSavingDraft] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [isLockedSubmitted, setIsLockedSubmitted] = useState(false);
  const [submittedVisit, setSubmittedVisit] = useState<VisitRecord | null>(null);

  useEffect(() => {
    async function init() {
      try {
        const hhRes = await apiRequest<{
          household: { household_name: string; household_code: string };
          visits: VisitRecord[];
        }>(`/households/${householdId}`);

        setHouseholdName(hhRes.household.household_name);
        setHouseholdCode(hhRes.household.household_code);

        const existingVisit1 = hhRes.visits.find((v) => v.visit_number === 1);
        if (visitNum === 2 && existingVisit1?.status !== 'submitted') {
          setError('Visit 2 is locked until Visit 1 is submitted.');
          setLoading(false);
          return;
        }

        const targetVisit = hhRes.visits.find((v) => v.visit_number === visitNum);

        if (targetVisit) {
          if (targetVisit.status === 'submitted') {
            setIsLockedSubmitted(true);
            setLoading(false);
            return;
          }

          const visitRes = await apiRequest<{ visit: VisitRecord }>(`/visits/${targetVisit.id}`);
          setVisitId(visitRes.visit.id);
          setSurveyTitle(visitRes.visit.survey_title || 'Survey');
          setNotes(visitRes.visit.notes || '');
          const qs = visitRes.visit.questions || [];
          setQuestions(qs);

          const initialAnswers: Record<number, AnswerDraft> = {};
          for (const q of qs) {
            initialAnswers[q.id] = {
              selectedOptionIds: q.response?.selectedOptions.map((o) => o.optionId) || [],
              answerText: q.response?.answerText || '',
            };
          }
          setAnswers(initialAnswers);
        } else {
          const activeRes = await apiRequest<{ survey: SurveyVersion }>('/surveys/active');
          setSurveyTitle(activeRes.survey.title);
          const qs = activeRes.survey.questions || [];
          setQuestions(qs);
          const initialAnswers: Record<number, AnswerDraft> = {};
          for (const q of qs) {
            initialAnswers[q.id] = { selectedOptionIds: [], answerText: '' };
          }
          setAnswers(initialAnswers);
        }
      } catch (err) {
        setError(err instanceof ApiError ? err.message : 'Failed to load survey form.');
      } finally {
        setLoading(false);
      }
    }

    init();
  }, [householdId, visitNum]);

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
      [questionId]: {
        answerText: '',
        selectedOptionIds: [optionId],
      },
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
        [questionId]: {
          answerText: '',
          selectedOptionIds: next,
        },
      };
    });
  };

  const updateTextAnswer = (questionId: number, text: string) => {
    setMissingIds((prev) => prev.filter((id) => id !== questionId));
    setAnswers((prev) => ({
      ...prev,
      [questionId]: {
        selectedOptionIds: [],
        answerText: text,
      },
    }));
  };

  const buildAnswerPayload = () => {
    return questions.map((q) => {
      const a = answers[q.id] || { selectedOptionIds: [], answerText: '' };
      return {
        questionId: q.id,
        selectedOptionIds: a.selectedOptionIds,
        answerText: a.answerText,
      };
    });
  };

  const handleSaveDraft = async () => {
    setError('');
    setSuccessMsg('');
    setSavingDraft(true);
    try {
      const res = await apiRequest<{ visit: VisitRecord }>('/visits/draft', {
        method: 'POST',
        body: JSON.stringify({
          householdId,
          visitNumber: visitNum,
          notes,
          answers: buildAnswerPayload(),
        }),
      });
      setVisitId(res.visit.id);
      setSuccessMsg('Draft saved to database.');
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
    setSuccessMsg('');
    setMissingIds([]);

    // Client-side required check before network call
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
      return;
    }

    setSubmitting(true);
    try {
      let targetVisitId = visitId;
      const payloadAnswers = buildAnswerPayload();

      if (!targetVisitId) {
        const draftRes = await apiRequest<{ visit: VisitRecord }>('/visits/draft', {
          method: 'POST',
          body: JSON.stringify({
            householdId,
            visitNumber: visitNum,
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

      setSubmittedVisit(submitRes.visit);
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
        const details = err.details as { missingQuestionIds?: number[] } | undefined;
        if (details?.missingQuestionIds) {
          setMissingIds(details.missingQuestionIds);
        }
      } else {
        setError('Failed to submit survey.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return <div className="py-12 text-center text-sm text-slate-500">Loading survey questions...</div>;
  }

  if (submittedVisit) {
    return (
      <div className="max-w-xl mx-auto py-8">
        <div className="bg-white border border-emerald-200 rounded-xl p-6 sm:p-8 text-center shadow-sm space-y-4">
          <div className="w-12 h-12 rounded-full bg-emerald-50 border border-emerald-200 flex items-center justify-center mx-auto">
            <CheckCircle2 className="w-6 h-6 text-emerald-600" />
          </div>
          <div>
            <h1 className="text-xl font-semibold text-slate-900">
              Visit {submittedVisit.visit_number} Submitted!
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Survey responses for <strong>{householdName}</strong> ({householdCode}) have been saved to the database.
            </p>
            {submittedVisit.submitted_at && (
              <p className="mt-1 text-xs text-slate-500">
                Recorded at {submittedVisit.submitted_at}
              </p>
            )}
          </div>
          <div className="pt-2 flex flex-col sm:flex-row items-center justify-center gap-3">
            <button
              type="button"
              onClick={() => navigate(`/households/${householdId}`)}
              className="w-full sm:w-auto px-5 py-2.5 text-sm font-medium rounded-lg border border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
            >
              View Household Profile
            </button>
            <button
              type="button"
              onClick={() => navigate('/coordinator')}
              className="w-full sm:w-auto px-5 py-2.5 text-sm font-medium rounded-lg bg-blue-600 text-white hover:bg-blue-700"
            >
              Back to Households
            </button>
          </div>
        </div>
      </div>
    );
  }

  if (isLockedSubmitted) {
    return (
      <div className="max-w-2xl mx-auto space-y-4">
        <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-5 text-emerald-900">
          <div className="flex items-center gap-2 font-semibold">
            <CheckCircle2 className="w-5 h-5 text-emerald-600" />
            Visit {visitNum} is already submitted and locked.
          </div>
          <p className="mt-1 text-sm text-emerald-800">
            Submitted surveys cannot be edited to preserve historical data integrity.
          </p>
          <Link
            to={`/households/${householdId}`}
            className="mt-4 inline-block px-4 py-2 text-xs font-medium bg-white border border-emerald-300 rounded-lg text-emerald-800 hover:bg-emerald-100"
          >
            Return to Household Profile
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-3xl mx-auto space-y-5">
      <div className="flex items-center justify-between">
        <Link
          to={`/households/${householdId}`}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
        >
          <ArrowLeft className="w-4 h-4" /> Back to {householdCode || 'Household'}
        </Link>
        <span className="text-xs font-medium px-2.5 py-1 rounded-full bg-blue-50 text-blue-700">
          Visit {visitNum}
        </span>
      </div>

      {/* Header + Progress */}
      <div className="bg-white border border-slate-200 rounded-xl p-4 sm:p-5 sticky top-14 md:top-0 z-10 shadow-sm">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h1 className="text-lg font-semibold text-slate-900">
              {householdName} ({householdCode})
            </h1>
            <p className="text-xs text-slate-500">{surveyTitle}</p>
          </div>
          <div className="text-xs font-medium text-slate-700">
            {answeredCount} of {questions.length} answered ({progressPct}%)
          </div>
        </div>
        <div className="mt-3 w-full h-2 bg-slate-100 rounded-full overflow-hidden">
          <div
            className="h-full bg-blue-600 transition-all duration-200"
            style={{ width: `${progressPct}%` }}
          />
        </div>
      </div>

      {error && (
        <div className="flex items-start gap-2.5 rounded-lg bg-red-50 border border-red-200 p-3.5 text-sm text-red-700">
          <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {successMsg && (
        <div className="flex items-center gap-2 rounded-lg bg-emerald-50 border border-emerald-200 p-3 text-sm text-emerald-700">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-4">
        {questions.map((q, index) => {
          const isMissing = missingIds.includes(q.id);
          const current = answers[q.id] || { selectedOptionIds: [], answerText: '' };

          return (
            <div
              key={q.id}
              className={`bg-white rounded-xl p-4 sm:p-5 border transition-colors ${
                isMissing ? 'border-red-400 ring-2 ring-red-100' : 'border-slate-200'
              }`}
            >
              <div className="flex items-center justify-between gap-2 mb-1.5">
                <span className="text-xs font-medium text-slate-500 uppercase tracking-wide">
                  Q{index + 1} • {q.category}
                </span>
                {q.is_required ? (
                  <span className="text-[11px] font-medium text-red-600">Required</span>
                ) : (
                  <span className="text-[11px] text-slate-400">Optional</span>
                )}
              </div>

              <p className="text-sm sm:text-base font-medium text-slate-900 mb-3">{q.question_text}</p>

              {(q.question_type === 'yes_no' || q.question_type === 'single_choice') && (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  {q.options.map((opt) => {
                    const selected = current.selectedOptionIds.includes(opt.id);
                    return (
                      <button
                        key={opt.id}
                        type="button"
                        onClick={() => toggleSingleOption(q.id, opt.id)}
                        className={`w-full text-left px-4 py-3 rounded-lg border text-sm font-medium transition-colors ${
                          selected
                            ? 'bg-blue-50 border-blue-600 text-blue-800'
                            : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
                        }`}
                      >
                        {opt.option_label}
                      </button>
                    );
                  })}
                </div>
              )}

              {q.question_type === 'multiple_choice' && (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  {q.options.map((opt) => {
                    const selected = current.selectedOptionIds.includes(opt.id);
                    return (
                      <button
                        key={opt.id}
                        type="button"
                        onClick={() => toggleMultiOption(q.id, opt.id)}
                        className={`w-full text-left px-4 py-3 rounded-lg border text-sm font-medium flex items-center gap-2.5 transition-colors ${
                          selected
                            ? 'bg-blue-50 border-blue-600 text-blue-800'
                            : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
                        }`}
                      >
                        <span
                          className={`w-4 h-4 rounded border flex items-center justify-center text-[10px] shrink-0 ${
                            selected ? 'bg-blue-600 border-blue-600 text-white' : 'border-slate-300'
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
                  placeholder="Type household response..."
                  className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                />
              )}
            </div>
          );
        })}

        {/* Optional Visit Notes */}
        <div className="bg-white border border-slate-200 rounded-xl p-4 sm:p-5">
          <label className="block text-sm font-medium text-slate-900 mb-1.5">
            Coordinator Visit Notes (Optional)
          </label>
          <textarea
            rows={2}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Any observations, follow-up reminders, or context from this visit..."
            className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
          />
        </div>

        {/* Action Bar */}
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-end gap-3 pt-2">
          <button
            type="button"
            onClick={handleSaveDraft}
            disabled={savingDraft || submitting}
            className="inline-flex items-center justify-center gap-2 px-5 py-2.5 text-sm font-medium rounded-lg border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 disabled:opacity-60"
          >
            <Save className="w-4 h-4" />
            <span>{savingDraft ? 'Saving...' : 'Save Draft'}</span>
          </button>

          <button
            type="submit"
            disabled={submitting || savingDraft}
            className="inline-flex items-center justify-center gap-2 px-6 py-2.5 text-sm font-medium rounded-lg bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-60"
          >
            <Send className="w-4 h-4" />
            <span>{submitting ? 'Submitting...' : `Submit Visit ${visitNum}`}</span>
          </button>
        </div>
      </form>
    </div>
  );
}
