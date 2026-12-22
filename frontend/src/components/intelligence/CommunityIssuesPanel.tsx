'use client';

import { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useLocale } from '../../i18n';
import type { CommunityIssuesResponse } from '../../types';
import { formatCount, formatPeriodLabel, formatReason, SuppressionBadge } from './MetricFormat';

interface CommunityIssuesPanelProps {
  data: CommunityIssuesResponse | null;
}

export function CommunityIssuesPanel({ data }: CommunityIssuesPanelProps) {
  const { t } = useLocale();
  const [selectedQuestionId, setSelectedQuestionId] = useState<string>('');

  useEffect(() => {
    if (!data || data.items.length === 0) {
      setSelectedQuestionId('');
      return;
    }
    if (!data.items.some((q) => q.question_id === selectedQuestionId)) {
      setSelectedQuestionId(data.items[0].question_id);
    }
  }, [data, selectedQuestionId]);

  if (!data || data.items.length === 0) {
    return (
      <section className="bg-white rounded-xl border border-mapu-border p-6 space-y-2">
        <h2 className="text-base font-semibold text-mapu-navy">Community Issues</h2>
        <p className="text-sm text-mapu-muted">
          No aggregate structured community-issue responses are available for the selected scope
          and observation period.
        </p>
      </section>
    );
  }

  const activeQ =
    data.items.find((q) => q.question_id === selectedQuestionId) || data.items[0];

  const chartData = activeQ.categories
    .filter((c) => !c.suppressed && c.count !== null)
    .map((c) => ({
      name: c.category_label,
      count: c.count as number,
    }));

  return (
    <section
      aria-labelledby="community-issues-heading"
      className="bg-white rounded-xl border border-mapu-border p-5 space-y-4"
    >
      <div className="flex flex-col md:flex-row md:items-start md:justify-between gap-3">
        <div>
          <h2 id="community-issues-heading" className="text-base font-semibold text-mapu-navy">
            Community Issues (Aggregate Structured Responses)
          </h2>
          <p className="text-xs text-mapu-muted">
            Period: {formatPeriodLabel(data.period_start, data.period_end)} · {data.limitations}
          </p>
        </div>

        <select
          value={activeQ.question_id}
          onChange={(e) => setSelectedQuestionId(e.target.value)}
          aria-label="Select structured question"
          className="rounded-lg border border-mapu-border bg-white px-3 py-2 text-xs font-medium max-w-sm"
        >
          {data.items.map((q) => (
            <option key={q.question_id} value={q.question_id}>
              {q.survey_code} v{q.survey_version_number} — {q.question_key}
            </option>
          ))}
        </select>
      </div>

      <div className="rounded-lg bg-mapu-canvas border border-mapu-border px-4 py-3 flex flex-wrap items-center justify-between gap-2">
        <div className="space-y-0.5">
          <div className="text-sm font-semibold text-mapu-text">{activeQ.prompt_text}</div>
          <div className="text-[11px] text-mapu-muted">
            {t('issues.questionnaireVersion')}: {activeQ.survey_title} ({activeQ.survey_code} v
            {activeQ.survey_version_number}) · Type: {activeQ.question_type} · Stage:{' '}
            {activeQ.visit_stage}
          </div>
          {activeQ.source_reference && (
            <div className="text-[10px] font-mono text-mapu-muted">
              {t('issues.sourceReference')}: {activeQ.source_reference}
            </div>
          )}
        </div>
        <div className="text-xs font-semibold text-mapu-navy">
          {activeQ.total_suppressed ? (
            <SuppressionBadge reason={activeQ.suppression_reason} />
          ) : (
            <>Sample N = {formatCount(activeQ.total_responses)}</>
          )}
        </div>
      </div>

      {activeQ.total_suppressed ? (
        <div className="rounded-lg border border-mapu-gold/60 bg-amber-50 p-4 text-xs text-mapu-gold-text">
          All category counts for this question are withheld:{' '}
          {formatReason(activeQ.suppression_reason)}.
        </div>
      ) : chartData.length > 0 ? (
        <div className="h-56" role="img" aria-label={`Bar chart for ${activeQ.question_key}`}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={chartData}
              layout="vertical"
              margin={{ top: 4, right: 20, bottom: 4, left: 24 }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E7EF" />
              <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
              <YAxis type="category" dataKey="name" width={120} tick={{ fontSize: 12 }} />
              <Tooltip />
              <Bar dataKey="count" fill="#102A5C" radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <div className="rounded-lg bg-mapu-canvas border border-mapu-border p-4 text-xs text-mapu-muted">
          No unsuppressed category counts available to chart.
        </div>
      )}

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="bg-mapu-canvas uppercase text-mapu-muted">
            <tr>
              <th className="px-4 py-2.5">Category</th>
              <th className="px-4 py-2.5">Frequency</th>
              <th className="px-4 py-2.5">Share</th>
              <th className="px-4 py-2.5">Status / Note</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-mapu-border">
            {activeQ.categories.map((cat) => (
              <tr key={cat.category_code}>
                <td className="px-4 py-2.5 font-medium text-mapu-text">{cat.category_label}</td>
                <td className="px-4 py-2.5 font-mono">
                  {cat.suppressed ? '—' : formatCount(cat.count)}
                </td>
                <td className="px-4 py-2.5 font-mono">
                  {cat.suppressed || cat.share === null
                    ? '—'
                    : `${(cat.share * 100).toFixed(1)}%`}
                </td>
                <td className="px-4 py-2.5">
                  {cat.suppressed ? (
                    <SuppressionBadge reason={cat.suppression_reason} />
                  ) : cat.period_delta_pp !== null ? (
                    <span className="text-mapu-muted">
                      Delta: {cat.period_delta_pp > 0 ? '+' : ''}
                      {cat.period_delta_pp.toFixed(1)} pp
                    </span>
                  ) : (
                    <span className="text-emerald-700 font-medium">Visible</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
