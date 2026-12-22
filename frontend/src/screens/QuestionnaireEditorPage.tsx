'use client';

import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { useParams, useRouter } from 'next/navigation';
import { ArrowLeft, CheckCircle2, Eye, Plus, Save, Trash2 } from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { useLocale } from '../i18n';
import type {
  Question,
  QuestionnaireValidation,
  QuestionType,
  SurveyVersionDetail,
  VisitStage,
} from '../types';

export function QuestionnaireEditorPage() {
  const { t } = useLocale();
  const params = useParams<{ id: string }>();
  const id = params?.id;
  const router = useRouter();

  const [sv, setSv] = useState<SurveyVersionDetail | null>(null);
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [questions, setQuestions] = useState<Question[]>([]);
  const [validation, setValidation] = useState<QuestionnaireValidation | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    setError(null);
    try {
      const data = await apiRequest<SurveyVersionDetail>(`/questionnaires/${id}`);
      setSv(data);
      setTitle(data.title);
      setDescription(data.description || '');
      setQuestions(data.questions);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load questionnaire.');
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  const addQuestion = () => {
    const nextOrder = questions.length + 1;
    setQuestions((prev) => [
      ...prev,
      {
        question_key: `q_${nextOrder}`,
        prompt_text: '',
        question_type: 'single_choice',
        visit_stage: 'visit_1',
        display_order: nextOrder,
        is_required: true,
        validation_rules: null,
        options: [
          { option_code: 'opt_1', option_label: 'Option 1', display_order: 1 },
          { option_code: 'opt_2', option_label: 'Option 2', display_order: 2 },
        ],
      },
    ]);
  };

  const removeQuestion = (idx: number) => {
    setQuestions((prev) =>
      prev
        .filter((_, i) => i !== idx)
        .map((q, i) => ({ ...q, display_order: i + 1 }))
    );
  };

  const updateQuestion = (idx: number, patch: Partial<Question>) => {
    setQuestions((prev) =>
      prev.map((q, i) => {
        if (i !== idx) return q;
        const updated = { ...q, ...patch };
        if (
          patch.question_type &&
          !['single_choice', 'multiple_choice'].includes(patch.question_type)
        ) {
          updated.options = [];
        } else if (
          patch.question_type &&
          ['single_choice', 'multiple_choice'].includes(patch.question_type) &&
          updated.options.length === 0
        ) {
          updated.options = [
            { option_code: 'opt_1', option_label: 'Option 1', display_order: 1 },
            { option_code: 'opt_2', option_label: 'Option 2', display_order: 2 },
          ];
        }
        return updated;
      })
    );
  };

  const handleSave = async () => {
    if (!id) return;
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      const updated = await apiRequest<SurveyVersionDetail>(`/questionnaires/${id}`, {
        method: 'PUT',
        body: JSON.stringify({
          title,
          description: description || null,
          questions,
        }),
      });
      setSv(updated);
      setQuestions(updated.questions);
      setMessage('Draft saved to PostgreSQL.');
      const val = await apiRequest<QuestionnaireValidation>(`/questionnaires/${id}/validate`, {
        method: 'POST',
      });
      setValidation(val);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to save draft.');
    } finally {
      setSaving(false);
    }
  };

  const handlePublish = async () => {
    if (!id) return;
    setError(null);
    try {
      await handleSave();
      await apiRequest(`/questionnaires/${id}/publish`, { method: 'POST' });
      router.push('/researcher/questionnaires');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Publish failed.');
    }
  };

  if (loading) {
    return <div className="p-8 text-center text-sm text-mapu-muted">Loading editor...</div>;
  }

  if (!sv) {
    return (
      <div className="p-8 text-center text-sm text-mapu-red">
        {error || 'Questionnaire not found.'}
      </div>
    );
  }

  const isReadOnly = sv.status !== 'draft';

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <Link
            href="/researcher/questionnaires"
            className="inline-flex items-center gap-1 text-xs font-semibold text-mapu-navy hover:underline mb-1"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            Back to Questionnaires
          </Link>
          <h1 className="text-xl font-bold text-mapu-navy">
            {sv.code} v{sv.version_number} ({sv.status})
          </h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            href={`/researcher/questionnaires/${sv.id}/preview`}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-mapu-border bg-white text-xs font-semibold text-mapu-text hover:bg-mapu-canvas"
          >
            <Eye className="w-4 h-4" />
            Preview
          </Link>
          {!isReadOnly && (
            <>
              <button
                onClick={handleSave}
                disabled={saving}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-mapu-tint text-mapu-navy text-xs font-semibold hover:bg-mapu-navy hover:text-white disabled:opacity-50"
              >
                <Save className="w-4 h-4" />
                {saving ? 'Saving...' : 'Save & Validate'}
              </button>
              <button
                onClick={handlePublish}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary"
              >
                <CheckCircle2 className="w-4 h-4" />
                Publish Version
              </button>
            </>
          )}
        </div>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-mapu-red/30 bg-red-50 p-3 text-sm text-mapu-red">
          {error}
        </div>
      )}
      {message && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
          {message}
        </div>
      )}
      {validation && !validation.valid && (
        <div className="rounded-lg border border-mapu-red/30 bg-red-50 p-3 text-xs text-mapu-red space-y-1">
          <div className="font-semibold">Validation Errors:</div>
          {validation.errors.map((e, i) => (
            <div key={i}>• {e}</div>
          ))}
        </div>
      )}
      {validation && validation.warnings.length > 0 && (
        <div className="rounded-lg border border-mapu-gold bg-amber-50 p-3 text-xs text-mapu-gold-text space-y-1">
          {validation.warnings.map((w, i) => (
            <div key={i}>• {w}</div>
          ))}
        </div>
      )}

      <div className="bg-white rounded-xl border border-mapu-border p-5 space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-mapu-text">Title</label>
            <input
              type="text"
              disabled={isReadOnly}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="mt-1 w-full rounded-lg border border-mapu-border px-3 py-2 text-sm disabled:bg-slate-50"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-mapu-text">Description</label>
            <input
              type="text"
              disabled={isReadOnly}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="mt-1 w-full rounded-lg border border-mapu-border px-3 py-2 text-sm disabled:bg-slate-50"
            />
          </div>
        </div>
      </div>

      <div className="space-y-4">
        {questions.map((q, qIdx) => (
          <div key={qIdx} className="bg-white rounded-xl border border-mapu-border p-5 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wide text-mapu-navy">
                Question #{q.display_order}
              </span>
              {!isReadOnly && (
                <button
                  onClick={() => removeQuestion(qIdx)}
                  className="text-xs text-mapu-red hover:underline inline-flex items-center gap-1"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  Remove
                </button>
              )}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
              <div>
                <label className="block text-xs font-medium text-mapu-text">Key</label>
                <input
                  type="text"
                  disabled={isReadOnly}
                  value={q.question_key}
                  onChange={(e) => updateQuestion(qIdx, { question_key: e.target.value })}
                  className="mt-1 w-full rounded-lg border border-mapu-border px-2.5 py-1.5 text-sm font-mono"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-mapu-text">Type</label>
                <select
                  disabled={isReadOnly}
                  value={q.question_type}
                  onChange={(e) =>
                    updateQuestion(qIdx, { question_type: e.target.value as QuestionType })
                  }
                  className="mt-1 w-full rounded-lg border border-mapu-border px-2.5 py-1.5 text-sm"
                >
                  <option value="single_choice">Single Choice</option>
                  <option value="multiple_choice">Multiple Choice</option>
                  <option value="yes_no">Yes / No</option>
                  <option value="numeric">Numeric</option>
                  <option value="short_structured">Short Structured</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-mapu-text">Visit Stage</label>
                <select
                  disabled={isReadOnly}
                  value={q.visit_stage}
                  onChange={(e) =>
                    updateQuestion(qIdx, { visit_stage: e.target.value as VisitStage })
                  }
                  className="mt-1 w-full rounded-lg border border-mapu-border px-2.5 py-1.5 text-sm"
                >
                  <option value="visit_1">Visit 1</option>
                  <option value="visit_2">Visit 2</option>
                  <option value="both">Both Visits</option>
                </select>
              </div>
              <div className="flex items-end pb-1.5">
                <label className="inline-flex items-center gap-2 text-sm text-mapu-text">
                  <input
                    type="checkbox"
                    disabled={isReadOnly}
                    checked={q.is_required}
                    onChange={(e) => updateQuestion(qIdx, { is_required: e.target.checked })}
                    className="rounded border-mapu-border"
                  />
                  Required
                </label>
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-mapu-text">Prompt Text</label>
              <input
                type="text"
                disabled={isReadOnly}
                value={q.prompt_text}
                onChange={(e) => updateQuestion(qIdx, { prompt_text: e.target.value })}
                className="mt-1 w-full rounded-lg border border-mapu-border px-3 py-2 text-sm"
                placeholder="Enter structured question wording..."
              />
            </div>

            {q.validation_rules && typeof q.validation_rules.must_differ_from === 'string' && (
              <div className="rounded-md bg-mapu-gold-container border border-mapu-gold px-3 py-1.5 text-xs text-mapu-gold-text font-medium">
                {t('researcher.mustDifferRule')}:{' '}
                <code className="font-mono font-semibold">{q.validation_rules.must_differ_from}</code>
              </div>
            )}

            {(q.question_type === 'single_choice' || q.question_type === 'multiple_choice') && (
              <div className="pl-4 border-l-2 border-mapu-tint space-y-2">
                <div className="text-xs font-semibold text-mapu-muted">Options</div>
                {q.options.map((opt, oIdx) => (
                  <div key={oIdx} className="flex gap-2 items-center">
                    <input
                      type="text"
                      disabled={isReadOnly}
                      placeholder="code"
                      value={opt.option_code}
                      onChange={(e) => {
                        const opts = [...q.options];
                        opts[oIdx] = { ...opt, option_code: e.target.value };
                        updateQuestion(qIdx, { options: opts });
                      }}
                      className="w-32 rounded border border-mapu-border px-2 py-1 text-xs font-mono"
                    />
                    <input
                      type="text"
                      disabled={isReadOnly}
                      placeholder="Label"
                      value={opt.option_label}
                      onChange={(e) => {
                        const opts = [...q.options];
                        opts[oIdx] = { ...opt, option_label: e.target.value };
                        updateQuestion(qIdx, { options: opts });
                      }}
                      className="flex-1 rounded border border-mapu-border px-2 py-1 text-xs"
                    />
                    {!isReadOnly && (
                      <button
                        onClick={() => {
                          const opts = q.options
                            .filter((_, i) => i !== oIdx)
                            .map((o, i) => ({ ...o, display_order: i + 1 }));
                          updateQuestion(qIdx, { options: opts });
                        }}
                        className="text-xs text-mapu-red hover:underline"
                      >
                        ×
                      </button>
                    )}
                  </div>
                ))}
                {!isReadOnly && (
                  <button
                    onClick={() =>
                      updateQuestion(qIdx, {
                        options: [
                          ...q.options,
                          {
                            option_code: `opt_${q.options.length + 1}`,
                            option_label: `Option ${q.options.length + 1}`,
                            display_order: q.options.length + 1,
                          },
                        ],
                      })
                    }
                    className="text-xs font-semibold text-mapu-navy hover:underline"
                  >
                    + Add Option
                  </button>
                )}
              </div>
            )}
          </div>
        ))}

        {!isReadOnly && (
          <button
            onClick={addQuestion}
            className="w-full min-h-[44px] rounded-xl border-2 border-dashed border-mapu-border text-sm font-semibold text-mapu-navy hover:border-mapu-navy hover:bg-mapu-tint/50 inline-flex items-center justify-center gap-2"
          >
            <Plus className="w-4 h-4" />
            Add Structured Question
          </button>
        )}
      </div>
    </div>
  );
}
