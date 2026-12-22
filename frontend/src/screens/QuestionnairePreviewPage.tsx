'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useParams } from 'next/navigation';
import { ArrowLeft } from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { useLocale } from '../i18n';
import type { SurveyVersionDetail } from '../types';

export function QuestionnairePreviewPage() {
  const { t } = useLocale();
  const params = useParams<{ id: string }>();
  const id = params?.id;
  const [sv, setSv] = useState<SurveyVersionDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    apiRequest<SurveyVersionDetail>(`/questionnaires/${id}`)
      .then(setSv)
      .catch((err) => setError(err instanceof ApiError ? err.message : 'Failed to load preview.'));
  }, [id]);

  if (error) {
    return <div className="p-8 text-center text-sm text-mapu-red">{error}</div>;
  }
  if (!sv) {
    return <div className="p-8 text-center text-sm text-mapu-muted">Loading preview...</div>;
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div>
        <Link
          href="/researcher/questionnaires"
          className="inline-flex items-center gap-1 text-xs font-semibold text-mapu-navy hover:underline mb-2"
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          Back to Questionnaires
        </Link>
        <div className="bg-white rounded-xl border border-mapu-border p-6">
          <div className="text-xs font-mono text-mapu-gold-text font-semibold uppercase">
            Preview · {sv.code} v{sv.version_number} ({sv.status})
          </div>
          <h1 className="text-2xl font-bold text-mapu-navy mt-1">{sv.title}</h1>
          {sv.description && <p className="text-sm text-mapu-muted mt-1">{sv.description}</p>}
        </div>
      </div>

      {(['visit_1', 'visit_2', 'both'] as const).map((stage) => {
        const items = sv.questions.filter((q) => q.visit_stage === stage);
        if (items.length === 0) return null;
        return (
          <div key={stage} className="space-y-3">
            <h2 className="text-sm font-bold uppercase tracking-wide text-mapu-navy">
              {stage === 'visit_1'
                ? 'Visit 1 Questions'
                : stage === 'visit_2'
                  ? 'Visit 2 Questions'
                  : 'Both Visits'}
            </h2>
            {items.map((q) => (
              <div key={q.question_key} className="bg-white rounded-xl border border-mapu-border p-5">
                <div className="font-medium text-mapu-text">
                  {q.display_order}. {q.prompt_text}{' '}
                  {q.is_required && <span className="text-mapu-red">*</span>}
                </div>
                <div className="text-xs text-mapu-muted mt-1">
                  Type: {q.question_type} · Key: <code>{q.question_key}</code>
                </div>
                {q.validation_rules && typeof q.validation_rules.must_differ_from === 'string' && (
                  <div className="mt-2 inline-block rounded bg-mapu-gold-container border border-mapu-gold px-2.5 py-1 text-[11px] font-medium text-mapu-gold-text">
                    {t('researcher.mustDifferRule')}:{' '}
                    <code className="font-mono font-semibold">
                      {q.validation_rules.must_differ_from}
                    </code>
                  </div>
                )}
                {q.options.length > 0 && (
                  <ul className="mt-3 space-y-1.5 text-sm text-mapu-text">
                    {q.options.map((o) => (
                      <li key={o.option_code} className="flex items-center gap-2">
                        <span className="w-3.5 h-3.5 rounded-full border border-mapu-border inline-block" />
                        <span>{o.option_label}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            ))}
          </div>
        );
      })}
    </div>
  );
}
