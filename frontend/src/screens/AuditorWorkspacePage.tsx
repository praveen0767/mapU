'use client';

import { useCallback, useEffect, useState } from 'react';
import { apiRequest, ApiError } from '../api/client';
import { useLocale } from '../i18n';
import { KpiTile, PageHeader, StatusPill, TableSkeleton } from '../components/ui/EnterprisePrimitives';
import type { AuditEventList, OpsMetricsOut, SubmissionSummary } from '../types';

export function AuditorWorkspacePage() {
  const { t } = useLocale();
  const [events, setEvents] = useState<AuditEventList | null>(null);
  const [submissions, setSubmissions] = useState<SubmissionSummary[]>([]);
  const [opsMetrics, setOpsMetrics] = useState<OpsMetricsOut | null>(null);
  const [actionFilter, setActionFilter] = useState('');
  const [outcomeFilter, setOutcomeFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({ limit: '50' });
      if (actionFilter.trim()) params.set('action', actionFilter.trim());
      if (outcomeFilter) params.set('outcome', outcomeFilter);

      const [evRes, subRes, opsRes] = await Promise.all([
        apiRequest<AuditEventList>(`/audit-events?${params.toString()}`),
        apiRequest<SubmissionSummary[]>('/submissions?limit=50'),
        apiRequest<OpsMetricsOut>('/ops/metrics').catch(() => null),
      ]);
      setEvents(evRes);
      setSubmissions(subRes);
      setOpsMetrics(opsRes);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load audit records.');
    } finally {
      setLoading(false);
    }
  }, [actionFilter, outcomeFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Immutable Governance & Metadata Trail"
        title={t('auditor.heading')}
        subtitle="Append-only metadata audit trail and scoped operational lifecycle records. Survey answers and credentials are never exposed here."
        actions={<StatusPill label={t('common.readOnly')} tone="navy" />}
      />

      {opsMetrics && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <KpiTile
            label="API Requests / Errors"
            value={`${opsMetrics.metrics.http.count} / ${opsMetrics.metrics.http.errors}`}
            subtext={`Avg latency: ${opsMetrics.metrics.http.avg_latency_ms} ms`}
            accent="navy"
          />
          <KpiTile
            label="XLSX Exports Recorded"
            value={opsMetrics.metrics.xlsx_export.count}
            subtext="Audited workbook generations"
            accent="emerald"
          />
          <KpiTile
            label="GAPPA Monthly Spend"
            value={`₹${opsMetrics.gappa_budget.spent_inr}`}
            subtext={`Limit: ₹${opsMetrics.gappa_budget.limit_inr} pre-tax`}
            accent="gold"
          />
        </div>
      )}

      {error && (
        <div role="alert" className="rounded-lg border border-mapu-red/30 bg-red-50 p-3 text-sm text-mapu-red">
          {error}
        </div>
      )}

      <div className="bg-white rounded-xl border border-mapu-border p-4 flex flex-wrap gap-3 items-end">
        <div>
          <label className="block text-xs font-medium text-mapu-text">Action</label>
          <input
            type="text"
            placeholder="e.g. auth.login"
            value={actionFilter}
            onChange={(e) => setActionFilter(e.target.value)}
            className="mt-1 rounded-lg border border-mapu-border px-3 py-1.5 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-mapu-text">Outcome</label>
          <select
            value={outcomeFilter}
            onChange={(e) => setOutcomeFilter(e.target.value)}
            className="mt-1 rounded-lg border border-mapu-border px-3 py-1.5 text-sm"
          >
            <option value="">All</option>
            <option value="success">success</option>
            <option value="failure">failure</option>
          </select>
        </div>
        <button
          onClick={loadData}
          className="px-4 py-1.5 rounded-lg bg-mapu-navy text-white text-sm font-semibold hover:bg-mapu-secondary"
        >
          Filter
        </button>
      </div>

      {loading ? (
        <TableSkeleton rows={6} cols={5} />
      ) : (
        <div className="space-y-6">
          <div className="bg-white rounded-xl border border-mapu-border overflow-hidden">
            <div className="px-5 py-3 border-b border-mapu-border">
              <h2 className="text-sm font-semibold text-mapu-navy">
                Audit Events ({events?.total ?? 0})
              </h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-mapu-canvas uppercase text-mapu-muted">
                  <tr>
                    <th className="px-4 py-2.5">Occurred At</th>
                    <th className="px-4 py-2.5">Action</th>
                    <th className="px-4 py-2.5">Target</th>
                    <th className="px-4 py-2.5">Outcome</th>
                    <th className="px-4 py-2.5">Actor ID</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-mapu-border">
                  {(events?.items || []).map((ev) => (
                    <tr key={ev.id}>
                      <td className="px-4 py-2.5 whitespace-nowrap">
                        {new Date(ev.occurred_at).toLocaleString()}
                      </td>
                      <td className="px-4 py-2.5 font-mono text-mapu-navy">{ev.action}</td>
                      <td className="px-4 py-2.5">
                        {ev.target_type}
                        {ev.target_id ? ` (${ev.target_id.slice(0, 8)}…)` : ''}
                      </td>
                      <td className="px-4 py-2.5">
                        <span
                          className={`px-2 py-0.5 rounded font-medium ${
                            ev.outcome === 'success'
                              ? 'bg-emerald-50 text-emerald-700'
                              : 'bg-red-50 text-mapu-red'
                          }`}
                        >
                          {ev.outcome}
                        </span>
                      </td>
                      <td className="px-4 py-2.5 font-mono text-mapu-muted">
                        {ev.actor_user_id ? `${ev.actor_user_id.slice(0, 8)}…` : 'anonymous'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="bg-white rounded-xl border border-mapu-border overflow-hidden">
            <div className="px-5 py-3 border-b border-mapu-border">
              <h2 className="text-sm font-semibold text-mapu-navy">
                Scoped Operational Submissions Metadata ({submissions.length})
              </h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-mapu-canvas uppercase text-mapu-muted">
                  <tr>
                    <th className="px-4 py-2.5">Reference</th>
                    <th className="px-4 py-2.5">Booth</th>
                    <th className="px-4 py-2.5">Visit</th>
                    <th className="px-4 py-2.5">Status</th>
                    <th className="px-4 py-2.5">Last Saved</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-mapu-border">
                  {submissions.map((s) => (
                    <tr key={s.visit_id}>
                      <td className="px-4 py-2.5 font-mono font-semibold text-mapu-navy">
                        {s.reference_code}
                      </td>
                      <td className="px-4 py-2.5">{s.booth_code}</td>
                      <td className="px-4 py-2.5">Visit {s.visit_number}</td>
                      <td className="px-4 py-2.5">{s.status}</td>
                      <td className="px-4 py-2.5">
                        {new Date(s.last_saved_at).toLocaleString()}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
