'use client';

import { useCallback, useEffect, useState } from 'react';
import { Activity, Cpu, Database, RefreshCw, Server, ShieldAlert, ShieldCheck } from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { useGappa } from '../components/gappa/GappaContext';
import { useLocale } from '../i18n';
import {
  Button,
  ErrorStatePanel,
  MetricStrip,
  PageHeader,
  SectionCard,
  SlideOverDrawer,
  StatusPill,
  TabBar,
  TableSkeleton,
} from '../components/ui/EnterprisePrimitives';
import type {
  AuditEvent,
  AuditEventList,
  DataSourceStatusResponse,
  GovernanceSummaryResponse,
  OpsMetricsOut,
  ReadinessResponse,
} from '../types';

type GovTab = 'overview' | 'health' | 'provenance' | 'policies' | 'audit';

export function GovernancePage() {
  const { t } = useLocale();
  const { updatePageContext } = useGappa();

  const [tab, setTab] = useState<GovTab>('overview');
  const [summary, setSummary] = useState<GovernanceSummaryResponse | null>(null);
  const [sources, setSources] = useState<DataSourceStatusResponse | null>(null);
  const [audit, setAudit] = useState<AuditEventList | null>(null);
  const [readiness, setReadiness] = useState<ReadinessResponse | null>(null);
  const [opsMetrics, setOpsMetrics] = useState<OpsMetricsOut | null>(null);
  const [selectedEvent, setSelectedEvent] = useState<AuditEvent | null>(null);
  const [actionFilter, setActionFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const audParams = new URLSearchParams({ limit: '50' });
      if (actionFilter.trim()) audParams.set('action', actionFilter.trim());
      const [gov, ds, aud, readyRes, opsRes] = await Promise.all([
        apiRequest<GovernanceSummaryResponse>('/governance/summary'),
        apiRequest<DataSourceStatusResponse>('/governance/data-sources'),
        apiRequest<AuditEventList>(`/audit-events?${audParams.toString()}`),
        fetch('/api/ready', { credentials: 'include' })
          .then((r) => (r.ok ? (r.json() as Promise<ReadinessResponse>) : null))
          .catch(() => null),
        apiRequest<OpsMetricsOut>('/ops/metrics').catch(() => null),
      ]);
      setSummary(gov);
      setSources(ds);
      setAudit(aud);
      setReadiness(readyRes);
      setOpsMetrics(opsRes);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to load governance summary.');
    } finally {
      setLoading(false);
    }
  }, [actionFilter]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  useEffect(() => {
    updatePageContext({ route: '/governance', module: 'governance' });
  }, [updatePageContext]);

  const dbHealthy = readiness?.database === 'ok';
  const qdrantHealthy = Boolean(readiness?.dependencies?.qdrant?.reachable);
  const ragOperational = Boolean(readiness?.dependencies?.qdrant?.rag_operational);
  const llmConfigured = Boolean(readiness?.dependencies?.ai_provider?.llm_configured);

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Security, Compliance & Infrastructure Telemetry"
        title={t('nav.governance')}
        subtitle="Real-time service health, access-control posture, dataset provenance, privacy policies, and read-only append-only audit log."
        actions={
          <Button
            variant="primary"
            loading={loading}
            onClick={loadAll}
            leftIcon={<RefreshCw className="w-3.5 h-3.5" />}
          >
            {t('common.refresh')}
          </Button>
        }
      />

      {error && <ErrorStatePanel message={error} onRetry={loadAll} />}

      {loading && !summary ? (
        <TableSkeleton rows={5} />
      ) : (
        <>
          <MetricStrip
            items={[
              {
                label: 'Active Users',
                value: String(summary?.access.users_active ?? 0),
                subtext: `${summary?.access.users_total ?? 0} total accounts`,
                tone: 'navy',
              },
              {
                label: 'MFA Enrolled',
                value: String(summary?.access.mfa_enabled_users ?? 0),
                subtext: `${summary?.access.active_sessions ?? 0} active sessions`,
                tone: 'gold',
              },
              {
                label: 'Audit Events',
                value: String(summary?.audit.events_total ?? 0),
                subtext: `${summary?.audit.events_last_24h ?? 0} in last 24h`,
                tone: 'navy',
              },
              {
                label: 'Dataset Warnings',
                value: String(summary?.dataset_warning_count ?? 0),
                subtext: `${sources?.datasets.length ?? 0} monitored datasets`,
                tone: (summary?.dataset_warning_count ?? 0) > 0 ? 'gold' : 'emerald',
              },
              {
                label: 'System Health',
                value: dbHealthy ? 'Ready' : 'Degraded',
                subtext: qdrantHealthy ? 'DB + Qdrant reachable' : 'Check service status',
                tone: dbHealthy ? 'emerald' : 'red',
              },
            ]}
          />

          <TabBar<GovTab>
            active={tab}
            onChange={setTab}
            ariaLabel="Governance sections"
            tabs={[
              { id: 'overview', label: 'Overview & Access' },
              { id: 'health', label: 'System Health' },
              { id: 'provenance', label: 'Data Provenance', count: sources?.datasets.length },
              { id: 'policies', label: 'Policies & Approvals', count: summary?.policies.length },
              { id: 'audit', label: 'Audit Explorer', count: audit?.total },
            ]}
          />

          {tab === 'overview' && summary && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
              <SectionCard title="Open Governance Items">
                <ul className="space-y-2 text-xs">
                  {summary.open_items.map((item, i) => (
                    <li
                      key={i}
                      className="rounded-md border border-mapu-border bg-mapu-canvas/50 px-3 py-2.5 text-mapu-text flex items-start gap-2"
                    >
                      <ShieldAlert className="w-3.5 h-3.5 text-mapu-warning shrink-0 mt-0.5" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </SectionCard>

              <SectionCard title="Role Assignments (Active)">
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
                  {Object.entries(summary.access.role_assignments).map(([role, count]) => (
                    <div
                      key={role}
                      className="rounded-md border border-mapu-border bg-mapu-canvas/50 px-3 py-2.5"
                    >
                      <div className="text-[10px] font-semibold uppercase tracking-wider text-mapu-muted">
                        {role}
                      </div>
                      <div className="font-mono text-lg font-bold text-mapu-navy tabular-nums mt-0.5">
                        {count}
                      </div>
                    </div>
                  ))}
                </div>
              </SectionCard>
            </div>
          )}

          {tab === 'health' && (
            <div className="space-y-5">
              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
                {[
                  {
                    icon: Server,
                    name: 'FastAPI Application',
                    state: readiness?.status === 'ready' ? 'Healthy' : 'Degraded',
                    tone: (readiness?.status === 'ready' ? 'emerald' : 'red') as 'emerald' | 'red',
                    detail: opsMetrics
                      ? `${opsMetrics.metrics.http.count} reqs · ${opsMetrics.metrics.http.avg_latency_ms.toFixed(0)}ms avg`
                      : `Environment: ${readiness?.dependencies?.config?.environment || 'unknown'}`,
                  },
                  {
                    icon: Database,
                    name: 'PostgreSQL 17',
                    state: dbHealthy ? 'Healthy' : 'Unavailable',
                    tone: (dbHealthy ? 'emerald' : 'red') as 'emerald' | 'red',
                    detail: opsMetrics?.database_pool
                      ? `Pool size: ${opsMetrics.database_pool.pool_size ?? '—'} · checked out: ${opsMetrics.database_pool.checkedout ?? 0}`
                      : 'Primary authoritative datastore',
                  },
                  {
                    icon: Activity,
                    name: 'Qdrant Vector Store',
                    state: ragOperational
                      ? 'Healthy'
                      : qdrantHealthy
                        ? 'Degraded'
                        : 'Unavailable',
                    tone: (ragOperational ? 'emerald' : qdrantHealthy ? 'gold' : 'red') as
                      | 'emerald'
                      | 'gold'
                      | 'red',
                    detail: `${readiness?.dependencies?.qdrant?.points_count ?? 0} indexed vectors · ${readiness?.dependencies?.qdrant?.rag_status || 'unknown'}`,
                  },
                  {
                    icon: Cpu,
                    name: 'AI Provider (GAPPA)',
                    state: llmConfigured ? 'Configured' : 'Unavailable',
                    tone: (llmConfigured ? 'info' : 'slate') as 'info' | 'slate',
                    detail: llmConfigured
                      ? `${readiness?.dependencies?.ai_provider?.provider} · ${readiness?.dependencies?.ai_provider?.embedding_model}`
                      : 'No live LLM credential configured',
                  },
                ].map((svc) => {
                  const Icon = svc.icon;
                  return (
                    <div key={svc.name} className="mapu-panel p-4 space-y-2.5">
                      <div className="flex items-center justify-between gap-2">
                        <div className="inline-flex items-center gap-2 text-xs font-bold text-mapu-navy">
                          <Icon className="w-4 h-4 text-mapu-muted" />
                          <span>{svc.name}</span>
                        </div>
                        <StatusPill label={svc.state} tone={svc.tone} />
                      </div>
                      <p className="text-[11.5px] font-mono text-mapu-muted">{svc.detail}</p>
                    </div>
                  );
                })}
              </div>

              {opsMetrics && (
                <SectionCard
                  title="GAPPA Monthly Budget & API Telemetry"
                  subtitle={`Real PostgreSQL ledger for ${opsMetrics.gappa_budget.month}.`}
                >
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                    <div className="rounded-md border border-mapu-border bg-mapu-canvas/50 p-3">
                      <div className="text-[10px] uppercase text-mapu-muted">Spent (INR)</div>
                      <div className="font-mono text-base font-bold text-mapu-navy mt-0.5">
                        ₹{opsMetrics.gappa_budget.spent_inr.toFixed(2)}
                      </div>
                    </div>
                    <div className="rounded-md border border-mapu-border bg-mapu-canvas/50 p-3">
                      <div className="text-[10px] uppercase text-mapu-muted">Monthly Cap</div>
                      <div className="font-mono text-base font-bold text-mapu-navy mt-0.5">
                        ₹{opsMetrics.gappa_budget.limit_inr.toFixed(2)}
                      </div>
                    </div>
                    <div className="rounded-md border border-mapu-border bg-mapu-canvas/50 p-3">
                      <div className="text-[10px] uppercase text-mapu-muted">Utilization</div>
                      <div className="font-mono text-base font-bold text-mapu-navy mt-0.5">
                        {opsMetrics.gappa_budget.utilization_pct.toFixed(2)}%
                      </div>
                    </div>
                    <div className="rounded-md border border-mapu-border bg-mapu-canvas/50 p-3">
                      <div className="text-[10px] uppercase text-mapu-muted">RAG Latency Avg</div>
                      <div className="font-mono text-base font-bold text-mapu-navy mt-0.5">
                        {opsMetrics.metrics.rag_retrieval.avg_latency_ms.toFixed(0)} ms
                      </div>
                    </div>
                  </div>
                </SectionCard>
              )}
            </div>
          )}

          {tab === 'provenance' && (
            <SectionCard noPadding>
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr>
                      <th className="mapu-table-th">Dataset</th>
                      <th className="mapu-table-th">Authority</th>
                      <th className="mapu-table-th">Revision</th>
                      <th className="mapu-table-th">Verification</th>
                      <th className="mapu-table-th">Checksums</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-mapu-border">
                    {sources?.datasets.map((d) => (
                      <tr key={d.dataset_id} className="hover:bg-mapu-canvas/40">
                        <td className="mapu-table-td text-xs font-semibold text-mapu-navy">
                          {d.name}
                        </td>
                        <td className="mapu-table-td text-xs">{d.provenance.authority || '—'}</td>
                        <td className="mapu-table-td text-xs">{d.provenance.revision || '—'}</td>
                        <td className="mapu-table-td">
                          <StatusPill
                            label={d.verification_status.replace(/_/g, ' ')}
                            tone={d.verification_status === 'verified' ? 'emerald' : 'gold'}
                          />
                        </td>
                        <td className="mapu-table-td font-mono text-[10.5px] text-mapu-muted">
                          {d.provenance.source_sha256.length > 0
                            ? d.provenance.source_sha256.map((s) => s.slice(0, 12)).join(', ')
                            : '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </SectionCard>
          )}

          {tab === 'policies' && summary && (
            <div className="space-y-3">
              {summary.policies.map((p) => (
                <div
                  key={p.policy}
                  className="mapu-panel border-l-4 border-l-mapu-gold p-4 space-y-1.5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="text-sm font-bold text-mapu-navy">
                      {p.policy} ({p.value})
                    </div>
                    <StatusPill
                      label={p.approved ? 'Approved' : 'Provisional — Unapproved'}
                      tone={p.approved ? 'emerald' : 'gold'}
                    />
                  </div>
                  <div className="font-mono text-[11px] text-mapu-muted">Version: {p.version}</div>
                  <p className="text-xs text-mapu-text leading-relaxed">{p.note}</p>
                </div>
              ))}
            </div>
          )}

          {tab === 'audit' && (
            <SectionCard noPadding>
              <div className="px-4 py-3 border-b border-mapu-border bg-white flex flex-wrap items-center justify-between gap-2">
                <input
                  type="text"
                  value={actionFilter}
                  onChange={(e) => setActionFilter(e.target.value)}
                  placeholder="Filter by exact action (e.g. gappa.chat)"
                  className="mapu-input h-8 w-full sm:w-72 text-xs"
                />
                <span className="text-[11px] font-mono text-mapu-muted">
                  Append-only metadata log · Total: {audit?.total ?? 0}
                </span>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr>
                      <th className="mapu-table-th">Timestamp</th>
                      <th className="mapu-table-th">Action</th>
                      <th className="mapu-table-th">Target</th>
                      <th className="mapu-table-th">Outcome</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-mapu-border">
                    {audit?.items.map((ev) => (
                      <tr
                        key={ev.id}
                        onClick={() => setSelectedEvent(ev)}
                        className="hover:bg-mapu-tint/45 cursor-pointer transition-colors"
                      >
                        <td className="mapu-table-td font-mono text-[11px] text-mapu-muted whitespace-nowrap">
                          {new Date(ev.occurred_at).toLocaleString()}
                        </td>
                        <td className="mapu-table-td font-mono text-xs font-semibold text-mapu-navy">
                          {ev.action}
                        </td>
                        <td className="mapu-table-td text-xs">{ev.target_type}</td>
                        <td className="mapu-table-td">
                          <StatusPill
                            label={ev.outcome}
                            tone={ev.outcome === 'success' ? 'emerald' : 'red'}
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </SectionCard>
          )}
        </>
      )}

      <SlideOverDrawer
        open={Boolean(selectedEvent)}
        onClose={() => setSelectedEvent(null)}
        title={selectedEvent?.action || 'Audit Event'}
        subtitle={selectedEvent ? new Date(selectedEvent.occurred_at).toLocaleString() : undefined}
        widthClass="max-w-md"
      >
        {selectedEvent && (
          <div className="space-y-3 text-xs">
            <div className="flex items-center justify-between py-2 border-b border-mapu-border">
              <span className="text-mapu-muted">Outcome</span>
              <StatusPill
                label={selectedEvent.outcome}
                tone={selectedEvent.outcome === 'success' ? 'emerald' : 'red'}
              />
            </div>
            <div className="space-y-2">
              {[
                ['Event ID', selectedEvent.id],
                ['Actor User ID', selectedEvent.actor_user_id || 'System'],
                ['Action', selectedEvent.action],
                ['Resource Type', selectedEvent.target_type],
                ['Target ID', selectedEvent.target_id || '—'],
                ['Request ID', selectedEvent.request_id || '—'],
                ['Occurred At (UTC)', selectedEvent.occurred_at],
              ].map(([k, v]) => (
                <div key={k} className="rounded-md border border-mapu-border bg-mapu-canvas/50 p-2.5">
                  <div className="text-[10px] uppercase tracking-wider text-mapu-muted">{k}</div>
                  <div className="font-mono text-[11px] text-mapu-navy break-all mt-0.5">{v}</div>
                </div>
              ))}
            </div>
            <div className="rounded-md border border-mapu-success/25 bg-mapu-success-container p-3 text-[11px] text-mapu-success flex items-start gap-2">
              <ShieldCheck className="w-4 h-4 shrink-0 mt-0.5" />
              <span>
                Append-only metadata record. Audit history is immutable and exposes zero personal
                survey answers or credentials.
              </span>
            </div>
          </div>
        )}
      </SlideOverDrawer>
    </div>
  );
}
