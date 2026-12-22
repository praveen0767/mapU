'use client';

import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  Database,
  FileSpreadsheet,
  MapPin,
  RefreshCw,
  ShieldCheck,
  Users,
} from 'lucide-react';
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { apiRequest, ApiError } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { GappaCharacter } from '../components/gappa/GappaCharacter';
import { useGappa } from '../components/gappa/GappaContext';
import { useLocale } from '../i18n';
import {
  Button,
  DataQualityBadge,
  EmptyStatePanel,
  ErrorStatePanel,
  MetricStrip,
  PageHeader,
  SectionCard,
  StatusPill,
  TableSkeleton,
} from '../components/ui/EnterprisePrimitives';
import type {
  AuditEventList,
  ConstituencyOverviewResponse,
  DataSourceStatusResponse,
  GovernanceSummaryResponse,
  HistoricalContextResponse,
  ImportQualitySummaryOut,
  ReadinessResponse,
} from '../types';

export function CommandCentrePage() {
  const { user } = useAuth();
  const { t } = useLocale();
  const { updatePageContext } = useGappa();

  const [overview, setOverview] = useState<ConstituencyOverviewResponse | null>(null);
  const [sources, setSources] = useState<DataSourceStatusResponse | null>(null);
  const [historical, setHistorical] = useState<HistoricalContextResponse | null>(null);
  const [importQuality, setImportQuality] = useState<ImportQualitySummaryOut | null>(null);
  const [governance, setGovernance] = useState<GovernanceSummaryResponse | null>(null);
  const [audit, setAudit] = useState<AuditEventList | null>(null);
  const [readiness, setReadiness] = useState<ReadinessResponse | null>(null);
  const [refreshedAt, setRefreshedAt] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const isAdmin = Boolean(user?.roles.includes('ADMIN'));
  const isAuditor = Boolean(user?.roles.includes('AUDITOR'));
  const isResearcher = Boolean(user?.roles.includes('RESEARCHER'));

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ov, ds, hist, iq, readyRes] = await Promise.all([
        apiRequest<ConstituencyOverviewResponse>('/intelligence/constituency-overview'),
        apiRequest<DataSourceStatusResponse>('/governance/data-sources'),
        apiRequest<HistoricalContextResponse>('/intelligence/historical-context').catch(() => null),
        apiRequest<ImportQualitySummaryOut>('/imports/quality').catch(() => null),
        fetch('/api/ready', { credentials: 'include' })
          .then((r) => (r.ok ? (r.json() as Promise<ReadinessResponse>) : null))
          .catch(() => null),
      ]);
      setOverview(ov);
      setSources(ds);
      setHistorical(hist);
      setImportQuality(iq);
      setReadiness(readyRes);
      if (isAdmin || isAuditor) {
        const [gov, aud] = await Promise.all([
          apiRequest<GovernanceSummaryResponse>('/governance/summary'),
          apiRequest<AuditEventList>('/audit-events?limit=8'),
        ]);
        setGovernance(gov);
        setAudit(aud);
      }
      setRefreshedAt(new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to load Command Centre telemetry.');
    } finally {
      setLoading(false);
    }
  }, [isAdmin, isAuditor]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    const first = overview?.items[0];
    updatePageContext({
      route: '/command-centre',
      module: 'command_centre',
      constituency_id: first?.constituency_id || null,
      scope_label: first?.code || null,
    });
  }, [overview, updatePageContext]);

  const totalBooths = overview?.items.reduce((acc, i) => acc + i.booth_count, 0) ?? 0;
  const activeAssignments =
    overview?.items.reduce((acc, i) => acc + i.operational.active_assignments, 0) ?? 0;
  const submittedVisits =
    overview?.items.reduce((acc, i) => acc + i.operational.visits_submitted, 0) ?? 0;
  const mandrem = overview?.items.find((i) => i.code.startsWith('AC-01')) || overview?.items[0];

  // Real data-quality counts from /governance/data-sources
  const qualityCounts = {
    verified:
      sources?.datasets.filter(
        (d) => d.verification_status === 'verified' || d.verification_status === 'source_referenced'
      ).length ?? 0,
    provisional:
      sources?.datasets.filter((d) => d.verification_status === 'provisional').length ?? 0,
    missing:
      sources?.datasets.filter((d) => d.status === 'no_records' || d.status === 'unavailable')
        .length ?? 0,
  };

  const alerts: Array<{ title: string; detail: string; href: string; tone: 'gold' | 'red' | 'slate' }> = [];
  if (sources) {
    for (const d of sources.datasets) {
      for (const w of d.warnings) {
        alerts.push({
          title: d.name,
          detail: w,
          href: d.dataset_id === 'booth_registry' ? '/geospatial' : '/data-hub',
          tone: d.status === 'no_records' ? 'slate' : 'gold',
        });
      }
    }
  }

  const dbOk = readiness?.database === 'ok';
  const qdrantOk = Boolean(readiness?.dependencies?.qdrant?.reachable);
  const aiConfigured = Boolean(readiness?.dependencies?.ai_provider?.llm_configured);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Operational Command Centre"
        title={t('nav.commandCentre')}
        subtitle="Authoritative operational overview grounded directly in PostgreSQL registries, field submissions, and data-governance telemetry."
        meta={
          <>
            {mandrem && (
              <span className="inline-flex items-center gap-1 font-mono text-[11px] font-semibold text-mapu-navy bg-mapu-tint px-2 py-0.5 rounded">
                <MapPin className="w-3 h-3 text-mapu-gold-text" />
                {mandrem.code} · {mandrem.name}
              </span>
            )}
            <StatusPill
              label={dbOk ? 'PostgreSQL Healthy' : 'Checking status'}
              tone={dbOk ? 'emerald' : 'slate'}
            />
            {refreshedAt && (
              <span className="inline-flex items-center gap-1 font-mono text-[11px] text-mapu-muted">
                <Clock className="w-3 h-3" />
                Updated {refreshedAt}
              </span>
            )}
          </>
        }
        actions={
          <>
            <Link href="/geospatial" className="mapu-btn-secondary">
              <MapPin className="w-3.5 h-3.5" />
              <span>Map Explorer</span>
            </Link>
            {(isAdmin || isResearcher) && (
              <Link href="/gappa" className="mapu-btn-secondary">
                <GappaCharacter size={18} state={qdrantOk ? 'idle' : 'error'} decorative />
                <span>GAPPA Workspace</span>
              </Link>
            )}
            <Button
              variant="primary"
              loading={loading}
              onClick={loadData}
              leftIcon={<RefreshCw className="w-3.5 h-3.5" />}
            >
              {t('common.refresh')}
            </Button>
          </>
        }
      />

      {error && <ErrorStatePanel message={error} onRetry={loadData} />}

      {loading && !overview ? (
        <TableSkeleton rows={5} />
      ) : (
        <>
          {/* Restrained Executive Metric Strip (real PostgreSQL numbers only) */}
          <MetricStrip
            items={[
              {
                label: 'Registered Booths',
                value: totalBooths.toLocaleString(),
                subtext: mandrem
                  ? `${mandrem.booths_with_source_reference}/${mandrem.booth_count} source-attributed`
                  : 'Scoped constituency',
                tone: 'navy',
                tooltip: 'Total authorised polling stations persisted in PostgreSQL.',
              },
              {
                label: 'Aggregate Electors',
                value: mandrem?.elector_summary
                  ? mandrem.elector_summary.total_electors.toLocaleString()
                  : t('common.unavailable'),
                subtext: mandrem?.elector_summary
                  ? `${mandrem.elector_summary.roll_type.toUpperCase()} Roll ${mandrem.elector_summary.roll_year}`
                  : 'No verified summary',
                tone: 'gold',
                tooltip: 'Verified CEO Goa constituency elector aggregate.',
              },
              {
                label: 'Active Assignments',
                value: activeAssignments.toLocaleString(),
                subtext:
                  activeAssignments > 0
                    ? `${submittedVisits} submitted survey${submittedVisits === 1 ? '' : 's'}`
                    : 'No fieldwork recorded yet',
                tone: 'emerald',
                tooltip: 'Active field survey assignments in authorised scope.',
              },
              {
                label: 'Catalogued Datasets',
                value: String(sources?.datasets.length ?? 0),
                subtext: `${qualityCounts.verified} sourced · ${qualityCounts.provisional} provisional`,
                tone: 'navy',
                tooltip: 'Datasets monitored by the Data Governance catalog.',
              },
              {
                label: 'Attention Items',
                value: String(sources?.warning_count ?? 0),
                subtext:
                  (sources?.warning_count ?? 0) > 0
                    ? 'Review data-quality notices'
                    : 'No active warnings',
                tone: (sources?.warning_count ?? 0) > 0 ? 'gold' : 'emerald',
                tooltip: 'Active warnings emitted by verified data-source audits.',
              },
            ]}
          />

          {/* Primary Operational Grid: Constituency + Data Quality (Left 2 cols) | Platform Readiness & Actions (Right 1 col) */}
          <div className="grid grid-cols-1 xl:grid-cols-3 gap-5 items-start">
            <div className="xl:col-span-2 space-y-5">
              {/* Constituency Registry Summary (compact, zero dead whitespace) */}
              <SectionCard
                title="Constituency Operational Posture"
                subtitle="Authorised constituency scope linked to PostgreSQL booth and survey tables."
                noPadding
                action={
                  <Link
                    href="/admin/operations/booths"
                    className="inline-flex items-center gap-1 text-xs font-semibold text-mapu-navy hover:underline"
                  >
                    <span>Booth Operations</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </Link>
                }
              >
                {/* Desktop table */}
                <div className="hidden md:block overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr>
                        <th className="mapu-table-th">Constituency</th>
                        <th className="mapu-table-th">Booths</th>
                        <th className="mapu-table-th">Electors</th>
                        <th className="mapu-table-th">Field Operations</th>
                        <th className="mapu-table-th text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-mapu-border">
                      {overview?.items.map((c) => (
                        <tr key={c.constituency_id} className="hover:bg-mapu-canvas/50 transition-colors">
                          <td className="mapu-table-td">
                            <div className="font-mono text-xs font-bold text-mapu-navy">{c.code}</div>
                            <div className="text-[11.5px] text-mapu-muted">{c.name}</div>
                          </td>
                          <td className="mapu-table-td font-mono text-xs tabular-nums">
                            <span className="font-bold text-mapu-navy">{c.booth_count}</span>
                            <div className="text-[10.5px] text-mapu-muted">
                              {c.booths_with_source_reference} sourced
                            </div>
                          </td>
                          <td className="mapu-table-td font-mono text-xs tabular-nums">
                            {c.elector_summary ? (
                              <>
                                <span className="font-bold text-mapu-navy">
                                  {c.elector_summary.total_electors.toLocaleString()}
                                </span>
                                <div className="text-[10.5px] text-mapu-muted">
                                  {c.elector_summary.roll_type} {c.elector_summary.roll_year}
                                </div>
                              </>
                            ) : (
                              <span className="text-mapu-muted">{t('common.unavailable')}</span>
                            )}
                          </td>
                          <td className="mapu-table-td">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <StatusPill
                                label={
                                  c.operational.activity_status === 'records_present'
                                    ? `${c.operational.active_assignments} active · ${c.operational.visits_submitted} submitted`
                                    : 'No records'
                                }
                                tone={
                                  c.operational.activity_status === 'records_present'
                                    ? 'emerald'
                                    : 'slate'
                                }
                              />
                            </div>
                          </td>
                          <td className="mapu-table-td text-right">
                            <div className="inline-flex items-center gap-1.5">
                              <Link
                                href="/geospatial"
                                className="px-2.5 py-1 rounded border border-mapu-border bg-white text-[11px] font-semibold text-mapu-navy hover:bg-mapu-tint"
                              >
                                Map
                              </Link>
                              <Link
                                href="/booths"
                                className="px-2.5 py-1 rounded border border-mapu-border bg-white text-[11px] font-semibold text-mapu-navy hover:bg-mapu-tint"
                              >
                                Registry
                              </Link>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {/* Mobile card view */}
                <div className="md:hidden divide-y divide-mapu-border">
                  {overview?.items.map((c) => (
                    <div key={c.constituency_id} className="p-4 space-y-2.5">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <div className="font-mono text-xs font-bold text-mapu-navy">{c.code}</div>
                          <div className="text-xs text-mapu-muted">{c.name}</div>
                        </div>
                        <StatusPill
                          label={
                            c.operational.activity_status === 'records_present'
                              ? `${c.operational.active_assignments} active`
                              : 'No records'
                          }
                          tone={c.operational.activity_status === 'records_present' ? 'emerald' : 'slate'}
                        />
                      </div>
                      <div className="grid grid-cols-2 gap-2 text-xs bg-mapu-canvas/60 rounded-md p-2.5 border border-mapu-border">
                        <div>
                          <div className="text-[10px] uppercase text-mapu-muted">Booths</div>
                          <div className="font-mono font-bold text-mapu-navy">{c.booth_count}</div>
                        </div>
                        <div>
                          <div className="text-[10px] uppercase text-mapu-muted">Electors</div>
                          <div className="font-mono font-bold text-mapu-navy">
                            {c.elector_summary
                              ? c.elector_summary.total_electors.toLocaleString()
                              : t('common.unavailable')}
                          </div>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </SectionCard>

              {/* Data Quality Overview (never blurs verified, provisional and missing) */}
              {sources && (
                <SectionCard
                  title="Data Quality & Provenance Summary"
                  subtitle="Explicit verification state across catalogued datasets. Provisional and unavailable records are never presented as verified."
                  action={
                    <Link
                      href="/data-hub"
                      className="inline-flex items-center gap-1 text-xs font-semibold text-mapu-navy hover:underline"
                    >
                      <span>Data Hub</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </Link>
                  }
                >
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    {sources.datasets.map((ds) => (
                      <div
                        key={ds.dataset_id}
                        className="rounded-md border border-mapu-border bg-mapu-canvas/40 px-3.5 py-2.5 flex items-start justify-between gap-3"
                      >
                        <div className="min-w-0">
                          <div className="text-xs font-semibold text-mapu-navy truncate">
                            {ds.name}
                          </div>
                          <div className="text-[11px] text-mapu-muted mt-0.5 font-mono tabular-nums">
                            {ds.record_count.toLocaleString()} records · {ds.geographic_level}
                          </div>
                        </div>
                        <DataQualityBadge
                          state={
                            ds.status === 'no_records'
                              ? 'no_records'
                              : ds.verification_status === 'not_applicable'
                                ? 'unavailable'
                                : ds.verification_status
                          }
                        />
                      </div>
                    ))}
                  </div>
                </SectionCard>
              )}
            </div>

            {/* Right Rail: Live Platform Readiness + Authorised Workspaces */}
            <div className="space-y-5">
              <SectionCard
                title="Platform Services"
                subtitle="Live backend dependency readiness."
                action={
                  <Link
                    href="/governance"
                    className="text-xs font-semibold text-mapu-navy hover:underline"
                  >
                    Health →
                  </Link>
                }
              >
                <div className="space-y-2 text-xs">
                  {[
                    {
                      label: 'PostgreSQL 17',
                      status: dbOk ? 'Healthy' : 'Unavailable',
                      tone: (dbOk ? 'emerald' : 'red') as 'emerald' | 'red',
                    },
                    {
                      label: 'Qdrant Vector Store',
                      status: qdrantOk
                        ? `Operational (${readiness?.dependencies?.qdrant?.points_count ?? 0} pts)`
                        : 'Unavailable',
                      tone: (qdrantOk ? 'emerald' : 'gold') as 'emerald' | 'gold',
                    },
                    {
                      label: 'GAPPA AI Provider',
                      status: aiConfigured
                        ? readiness?.dependencies?.ai_provider?.provider || 'Configured'
                        : 'Not configured',
                      tone: (aiConfigured ? 'emerald' : 'slate') as 'emerald' | 'slate',
                    },
                    {
                      label: 'Import Pipeline',
                      status: importQuality
                        ? `${importQuality.completed_batches} completed`
                        : 'Ready',
                      tone: 'navy' as const,
                    },
                  ].map((svc) => (
                    <div
                      key={svc.label}
                      className="flex items-center justify-between gap-2 py-1.5 border-b border-mapu-border/70 last:border-b-0"
                    >
                      <span className="text-mapu-muted font-medium">{svc.label}</span>
                      <StatusPill label={svc.status} tone={svc.tone} />
                    </div>
                  ))}
                </div>
              </SectionCard>

              <SectionCard title="Operational Workspaces">
                <div className="divide-y divide-mapu-border -mx-4 sm:-mx-5 -my-4 sm:-my-5">
                  {[
                    {
                      href: '/geospatial',
                      icon: MapPin,
                      title: t('nav.geospatial'),
                      desc: 'Interactive AC-01 Mandrem map & 48 booths',
                    },
                    {
                      href: '/admin/operations/booths',
                      icon: Activity,
                      title: 'Booth Survey Operations',
                      desc: 'Single-visit progress & voter check-ins',
                    },
                    {
                      href: '/reports',
                      icon: FileSpreadsheet,
                      title: t('nav.reports'),
                      desc: 'Deterministic 8-sheet XLSX workbooks',
                    },
                    {
                      href: '/data-hub',
                      icon: Database,
                      title: t('nav.dataHub'),
                      desc: 'Source provenance & import validation',
                    },
                    ...(isAdmin || isAuditor
                      ? [
                          {
                            href: '/governance',
                            icon: ShieldCheck,
                            title: t('nav.governance'),
                            desc: 'MFA posture, policies & append-only audit',
                          },
                        ]
                      : []),
                    ...(isAdmin
                      ? [
                          {
                            href: '/admin',
                            icon: Users,
                            title: t('nav.admin'),
                            desc: 'User accounts, 5-role RBAC & scopes',
                          },
                        ]
                      : []),
                  ].map((link) => {
                    const Icon = link.icon;
                    return (
                      <Link
                        key={link.href}
                        href={link.href}
                        className="group flex items-center justify-between gap-3 px-4 sm:px-5 py-3 hover:bg-mapu-canvas/80 transition-colors"
                      >
                        <div className="flex items-start gap-3 min-w-0">
                          <div className="w-8 h-8 rounded-md bg-mapu-tint text-mapu-navy flex items-center justify-center shrink-0 group-hover:bg-mapu-navy group-hover:text-mapu-gold transition-colors">
                            <Icon className="w-4 h-4" />
                          </div>
                          <div className="min-w-0">
                            <div className="text-xs font-semibold text-mapu-navy truncate">
                              {link.title}
                            </div>
                            <div className="text-[11px] text-mapu-muted truncate">{link.desc}</div>
                          </div>
                        </div>
                        <ArrowRight className="w-3.5 h-3.5 text-mapu-subtle group-hover:text-mapu-navy shrink-0 transition-transform group-hover:translate-x-0.5" />
                      </Link>
                    );
                  })}
                </div>
              </SectionCard>
            </div>
          </div>

          {/* Attention Required & Recent Operational Activity */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <SectionCard
              title="Attention Required"
              subtitle="Actionable notices derived directly from dataset audits."
              action={
                <span className="font-mono text-[11px] font-semibold text-mapu-muted">
                  {alerts.length} item{alerts.length === 1 ? '' : 's'}
                </span>
              }
            >
              {alerts.length === 0 ? (
                <EmptyStatePanel
                  icon={<CheckCircle2 className="w-6 h-6 text-mapu-success" />}
                  title="No active data warnings"
                  description="All monitored datasets passed current structural and provenance checks."
                />
              ) : (
                <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
                  {alerts.slice(0, 8).map((a, i) => (
                    <Link
                      key={i}
                      href={a.href}
                      className="flex items-start justify-between gap-3 p-3 rounded-md border border-mapu-border bg-mapu-canvas/40 hover:bg-mapu-tint/50 transition-colors text-xs"
                    >
                      <div className="flex items-start gap-2 min-w-0">
                        <AlertTriangle className="w-3.5 h-3.5 text-mapu-warning shrink-0 mt-0.5" />
                        <div className="min-w-0">
                          <div className="font-semibold text-mapu-navy">{a.title}</div>
                          <div className="text-mapu-muted mt-0.5 leading-snug">{a.detail}</div>
                        </div>
                      </div>
                      <StatusPill label="Inspect" tone={a.tone} showDot={false} />
                    </Link>
                  ))}
                </div>
              )}
            </SectionCard>

            <SectionCard
              title="Operational Activity Feed"
              subtitle="Append-only security and operational audit trail."
              action={
                (isAdmin || isAuditor) && (
                  <Link
                    href="/governance"
                    className="text-xs font-semibold text-mapu-navy hover:underline"
                  >
                    Audit Explorer →
                  </Link>
                )
              }
            >
              {!audit ? (
                <EmptyStatePanel
                  title="Restricted to Admin & Auditor"
                  description="Metadata-only audit activity is visible to accounts holding ADMIN or AUDITOR permissions."
                />
              ) : audit.items.length === 0 ? (
                <EmptyStatePanel
                  title="No recent activity"
                  description="Audit events will appear here as authorised users perform operations."
                />
              ) : (
                <>
                  <div className="divide-y divide-mapu-border max-h-64 overflow-y-auto pr-1">
                    {audit.items.map((ev) => (
                      <div
                        key={ev.id}
                        className="py-2.5 flex items-center justify-between gap-2 text-xs"
                      >
                        <div className="min-w-0">
                          <div className="font-mono font-semibold text-mapu-navy truncate">
                            {ev.action}
                          </div>
                          <div className="text-[11px] text-mapu-muted truncate">
                            Target: {ev.target_type}
                          </div>
                        </div>
                        <div className="flex items-center gap-2 shrink-0">
                          <StatusPill
                            label={ev.outcome}
                            tone={ev.outcome === 'success' ? 'emerald' : 'red'}
                          />
                          <span className="font-mono text-[10.5px] text-mapu-muted tabular-nums">
                            {new Date(ev.occurred_at).toLocaleTimeString([], {
                              hour: '2-digit',
                              minute: '2-digit',
                            })}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                  {governance && (
                    <div className="mt-3 pt-3 border-t border-mapu-border flex flex-wrap gap-4 text-[11px] text-mapu-muted font-mono">
                      <span>
                        Users: <strong className="text-mapu-navy">{governance.access.users_active}</strong>
                      </span>
                      <span>
                        MFA: <strong className="text-mapu-navy">{governance.access.mfa_enabled_users}</strong>
                      </span>
                      <span>
                        Total Events:{' '}
                        <strong className="text-mapu-navy">{governance.audit.events_total}</strong>
                      </span>
                    </div>
                  )}
                </>
              )}
            </SectionCard>
          </div>

          {/* Verified Electorate & Historical Turnout Comparison (PostgreSQL-backed) */}
          {historical?.historical_events && historical.historical_events.length > 0 && (
            <SectionCard
              title={t('command.historicalChart')}
              subtitle="Verified CEO Goa constituency-level aggregates. Missing 2022 votes polled remain unavailable and are never substituted with zero."
              action={
                importQuality && (
                  <StatusPill
                    label={`Imports: ${importQuality.completed_batches} completed`}
                    tone="emerald"
                  />
                )
              }
            >
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={[
                      ...[...historical.historical_events]
                        .sort((a, b) => a.election_year - b.election_year)
                        .map((ev) => ({
                          period: String(ev.election_year),
                          Electors: ev.total_electors,
                          'Votes Polled': ev.total_votes_polled,
                        })),
                      ...(mandrem?.elector_summary
                        ? [
                            {
                              period: `${mandrem.elector_summary.roll_year} (${mandrem.elector_summary.roll_type})`,
                              Electors: mandrem.elector_summary.total_electors,
                              'Votes Polled': null,
                            },
                          ]
                        : []),
                    ]}
                    margin={{ top: 8, right: 12, left: 0, bottom: 0 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E7EF" vertical={false} />
                    <XAxis
                      dataKey="period"
                      tick={{ fontSize: 11, fill: '#667085' }}
                      axisLine={{ stroke: '#E2E7EF' }}
                      tickLine={false}
                    />
                    <YAxis
                      tick={{ fontSize: 11, fill: '#667085' }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#FFFFFF',
                        borderColor: '#E2E7EF',
                        borderRadius: '8px',
                        fontSize: '12px',
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="Electors" fill="#0B1F49" radius={[4, 4, 0, 0]} maxBarSize={56} />
                    <Bar
                      dataKey="Votes Polled"
                      fill="#D4B875"
                      radius={[4, 4, 0, 0]}
                      maxBarSize={56}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </SectionCard>
          )}
        </>
      )}
    </div>
  );
}
