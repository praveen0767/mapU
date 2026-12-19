import React, { useEffect, useState } from 'react';
import { Plus, Copy, Edit2, X, Lock } from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import type { QuestionType, SurveyQuestion, SurveyVersion } from '../types';

export function AdminSurveyBuilderPage() {
  const [versions, setVersions] = useState<SurveyVersion[]>([]);
  const [selectedVersionId, setSelectedVersionId] = useState<number | null>(null);
  const [surveyDetail, setSurveyDetail] = useState<SurveyVersion | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  // New version modal
  const [showNewVersion, setShowNewVersion] = useState(false);
  const [newTitle, setNewTitle] = useState('');
  const [cloneFromId, setCloneFromId] = useState('');

  // Question modal
  const [showQModal, setShowQModal] = useState(false);
  const [editingQ, setEditingQ] = useState<SurveyQuestion | null>(null);
  const [qText, setQText] = useState('');
  const [qCategory, setQCategory] = useState('Product Usage');
  const [qType, setQType] = useState<QuestionType>('single_choice');
  const [qRequired, setQRequired] = useState(true);
  const [qActive, setQActive] = useState(true);
  const [qOrder, setQOrder] = useState(1);
  const [qOptionsText, setQOptionsText] = useState('');

  const loadVersions = async (preferId?: number) => {
    setLoading(true);
    try {
      const res = await apiRequest<{ versions: SurveyVersion[] }>('/surveys/versions');
      setVersions(res.versions);
      const targetId =
        preferId ||
        res.versions.find((v) => v.status === 'active')?.id ||
        res.versions[0]?.id ||
        null;
      setSelectedVersionId(targetId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load survey versions.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadVersions();
  }, []);

  useEffect(() => {
    if (!selectedVersionId) return;
    apiRequest<{ survey: SurveyVersion }>(`/surveys/${selectedVersionId}/questions?includeInactive=true`)
      .then((res) => setSurveyDetail(res.survey))
      .catch((err) => setError(err instanceof ApiError ? err.message : 'Failed to load questions.'));
  }, [selectedVersionId]);

  const handleCreateVersion = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    try {
      const res = await apiRequest<{ survey: SurveyVersion }>('/surveys/versions', {
        method: 'POST',
        body: JSON.stringify({
          title: newTitle,
          cloneFromVersionId: cloneFromId ? Number(cloneFromId) : null,
          activateImmediately: true,
        }),
      });
      setShowNewVersion(false);
      setNewTitle('');
      setSuccess(`Created and activated Survey v${res.survey.version_number}.`);
      await loadVersions(res.survey.id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to create survey version.');
    }
  };

  const openAddQuestion = () => {
    setEditingQ(null);
    setQText('');
    setQCategory('Product Usage');
    setQType('single_choice');
    setQRequired(true);
    setQActive(true);
    setQOrder((surveyDetail?.questions?.length || 0) + 1);
    setQOptionsText('Option 1\nOption 2');
    setShowQModal(true);
  };

  const openEditQuestion = (q: SurveyQuestion) => {
    setEditingQ(q);
    setQText(q.question_text);
    setQCategory(q.category);
    setQType(q.question_type);
    setQRequired(q.is_required);
    setQActive(q.is_active);
    setQOrder(q.display_order);
    setQOptionsText(q.options.map((o) => o.option_label).join('\n'));
    setShowQModal(true);
  };

  const handleSaveQuestion = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedVersionId) return;
    setError('');
    setSuccess('');

    const options =
      qType === 'single_choice' || qType === 'multiple_choice' || qType === 'yes_no'
        ? qOptionsText
            .split('\n')
            .map((s) => s.trim())
            .filter(Boolean)
        : [];

    try {
      if (editingQ) {
        await apiRequest(`/surveys/questions/${editingQ.id}`, {
          method: 'PUT',
          body: JSON.stringify({
            questionText: qText,
            category: qCategory,
            questionType: qType,
            isRequired: qRequired,
            isActive: qActive,
            displayOrder: Number(qOrder),
            options,
          }),
        });
        setSuccess('Question updated.');
      } else {
        await apiRequest('/surveys/questions', {
          method: 'POST',
          body: JSON.stringify({
            surveyVersionId: selectedVersionId,
            questionText: qText,
            category: qCategory,
            questionType: qType,
            isRequired: qRequired,
            isActive: qActive,
            displayOrder: Number(qOrder),
            options,
          }),
        });
        setSuccess('Question added.');
      }

      setShowQModal(false);
      const res = await apiRequest<{ survey: SurveyVersion }>(
        `/surveys/${selectedVersionId}/questions?includeInactive=true`
      );
      setSurveyDetail(res.survey);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to save question.');
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Survey Question Management</h1>
          <p className="text-sm text-slate-600">
            Configure dynamic survey questions and manage versioned templates without altering historical data.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => {
              setNewTitle(`Household Survey v${versions.length + 1}`);
              setCloneFromId(selectedVersionId ? String(selectedVersionId) : '');
              setShowNewVersion(true);
            }}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium rounded-lg border border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
          >
            <Copy className="w-4 h-4" /> New Survey Version
          </button>
          <button
            type="button"
            onClick={openAddQuestion}
            className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium rounded-lg bg-blue-600 text-white hover:bg-blue-700"
          >
            <Plus className="w-4 h-4" /> Add Question
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg bg-red-50 border border-red-200 p-3 text-sm text-red-700 flex items-center gap-2">
          <Lock className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      {success && (
        <div className="rounded-lg bg-emerald-50 border border-emerald-200 p-3 text-sm text-emerald-700">
          {success}
        </div>
      )}

      {/* Version Selector */}
      <div className="bg-white border border-slate-200 rounded-xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <label className="text-xs font-medium text-slate-600">Survey Version:</label>
          <select
            value={selectedVersionId || ''}
            onChange={(e) => {
              setError('');
              setSelectedVersionId(Number(e.target.value));
            }}
            className="px-3 py-1.5 text-sm border border-slate-300 rounded-lg bg-white"
          >
            {versions.map((v) => (
              <option key={v.id} value={v.id}>
                v{v.version_number} — {v.title} ({v.status})
              </option>
            ))}
          </select>
        </div>
        {surveyDetail && (
          <span
            className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium border ${
              surveyDetail.status === 'active'
                ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                : 'bg-slate-100 text-slate-600 border-slate-200'
            }`}
          >
            Status: {surveyDetail.status}
          </span>
        )}
      </div>

      {/* Questions List */}
      <div className="bg-white border border-slate-200 rounded-xl divide-y divide-slate-200">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading survey questions...</div>
        ) : !surveyDetail?.questions || surveyDetail.questions.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">
            No questions in this survey version yet. Click "Add Question" to create one.
          </div>
        ) : (
          surveyDetail.questions.map((q) => (
            <div key={q.id} className="p-4 flex flex-col sm:flex-row sm:items-start justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span className="font-mono font-semibold text-slate-500">#{q.display_order}</span>
                  <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-medium">
                    {q.category}
                  </span>
                  <span className="px-2 py-0.5 rounded bg-blue-50 text-blue-700 font-medium">
                    {q.question_type}
                  </span>
                  {q.is_required && <span className="text-red-600 font-medium">Required</span>}
                  {!q.is_active && (
                    <span className="px-2 py-0.5 rounded bg-slate-200 text-slate-600">Inactive</span>
                  )}
                </div>
                <p className="mt-1.5 text-sm font-medium text-slate-900">{q.question_text}</p>
                {q.options.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {q.options.map((opt) => (
                      <span
                        key={opt.id}
                        className="text-xs px-2 py-0.5 rounded border border-slate-200 bg-slate-50 text-slate-600"
                      >
                        {opt.option_label}
                      </span>
                    ))}
                  </div>
                )}
              </div>

              <button
                type="button"
                onClick={() => openEditQuestion(q)}
                className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg border border-slate-300 text-slate-700 hover:bg-slate-50 shrink-0"
              >
                <Edit2 className="w-3.5 h-3.5" /> Edit
              </button>
            </div>
          ))
        )}
      </div>

      {/* New Survey Version Modal */}
      {showNewVersion && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-md w-full p-5 shadow-lg">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-base font-semibold text-slate-900">Create New Survey Version</h2>
              <button onClick={() => setShowNewVersion(false)} className="text-slate-400 hover:text-slate-700">
                <X className="w-4 h-4" />
              </button>
            </div>
            <p className="text-xs text-slate-500 mb-3">
              Creating a new version preserves all historical responses under previous survey versions.
            </p>
            <form onSubmit={handleCreateVersion} className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Version Title *</label>
                <input
                  required
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Clone Questions From (Optional)
                </label>
                <select
                  value={cloneFromId}
                  onChange={(e) => setCloneFromId(e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
                >
                  <option value="">Start blank</option>
                  {versions.map((v) => (
                    <option key={v.id} value={v.id}>
                      v{v.version_number} — {v.title}
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowNewVersion(false)}
                  className="px-4 py-2 text-xs font-medium border border-slate-300 rounded-lg"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 text-xs font-medium bg-blue-600 text-white rounded-lg hover:bg-blue-700"
                >
                  Create & Activate
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Add/Edit Question Modal */}
      {showQModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-lg w-full p-5 shadow-lg max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-base font-semibold text-slate-900">
                {editingQ ? 'Edit Question' : 'Add Question'}
              </h2>
              <button onClick={() => setShowQModal(false)} className="text-slate-400 hover:text-slate-700">
                <X className="w-4 h-4" />
              </button>
            </div>
            <form onSubmit={handleSaveQuestion} className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Question Text *</label>
                <input
                  required
                  value={qText}
                  onChange={(e) => setQText(e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Category *</label>
                  <input
                    required
                    value={qCategory}
                    onChange={(e) => setQCategory(e.target.value)}
                    className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Question Type *</label>
                  <select
                    value={qType}
                    onChange={(e) => setQType(e.target.value as QuestionType)}
                    className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
                  >
                    <option value="single_choice">Single Choice</option>
                    <option value="multiple_choice">Multiple Choice</option>
                    <option value="yes_no">Yes / No</option>
                    <option value="short_text">Short Text</option>
                    <option value="number">Number</option>
                  </select>
                </div>
              </div>
              <div className="grid grid-cols-3 gap-3 items-center pt-1">
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Order</label>
                  <input
                    type="number"
                    min={1}
                    value={qOrder}
                    onChange={(e) => setQOrder(Number(e.target.value))}
                    className="w-full px-3 py-1.5 text-sm border border-slate-300 rounded-lg"
                  />
                </div>
                <label className="flex items-center gap-2 text-xs font-medium text-slate-700 pt-4">
                  <input
                    type="checkbox"
                    checked={qRequired}
                    onChange={(e) => setQRequired(e.target.checked)}
                  />
                  Mandatory
                </label>
                <label className="flex items-center gap-2 text-xs font-medium text-slate-700 pt-4">
                  <input
                    type="checkbox"
                    checked={qActive}
                    onChange={(e) => setQActive(e.target.checked)}
                  />
                  Active
                </label>
              </div>

              {(qType === 'single_choice' || qType === 'multiple_choice' || qType === 'yes_no') && (
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">
                    Answer Options (one per line)
                  </label>
                  <textarea
                    rows={4}
                    value={qOptionsText}
                    onChange={(e) => setQOptionsText(e.target.value)}
                    className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
                  />
                </div>
              )}

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowQModal(false)}
                  className="px-4 py-2 text-xs font-medium border border-slate-300 rounded-lg"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 text-xs font-medium bg-blue-600 text-white rounded-lg hover:bg-blue-700"
                >
                  Save Question
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
