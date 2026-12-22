'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import {
  AlertTriangle,
  CheckCircle2,
  Database,
  FileSpreadsheet,
  MapPin,
  RefreshCw,
  ShieldAlert,
  Users,
  X,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiRequest, ApiError } from '../api/client';
import { useGappa } from '../components/gappa/GappaContext';
import { useLocale } from '../i18n';
import { CommunityIssuesPanel } from '../components/intelligence/CommunityIssuesPanel';
import { CoverageAndProgressPanel } from '../components/intelligence/CoverageAndProgressPanel';
import { InsightsAndHistoryPanel } from '../components/intelligence/InsightsAndHistoryPanel';
import { OverviewKpiGrid } from '../components/intelligence/OverviewKpiGrid';
import { PageHeader, StatusPill, TableSkeleton } from '../components/ui/EnterprisePrimitives';
import type {
  Booth,
  CommunityIssuesResponse,
  Constituency,
  DataSourceStatusResponse,
  ElectorSummaryResponse,
  HistoricalContextResponse,
  InsightsResponse,
  MetricDefinition,
  OperationalCoverageResponse,
  SurveyVersionSummary,
} from '../types';

type DashboardTab =
  | 'all'
  | 'overview'
  | 'elector'
  | 'coverage'
  | 'assignments'
  | 'completion'
  | 'issues'
  | 'insights'
  | 'historical'
  | 'quality';

const TABS: Array<[DashboardTab, string]> = [
  ['all', 'All Sections'],
  ['overview', 'Overview'],
  ['elector', 'Elector Summary'],
  ['coverage', 'Booth Coverage'],
  ['assignments', 'Assignments'],
  ['completion', 'Completion'],
  ['issues', 'Community Issues'],
  ['insights', 'Insights'],
  ['historical', 'Historical Context'],
  ['quality', 'Data Quality'],
];

export function IntelligenceDashboardPage() {
  const { t } = useLocale();
  const { updatePageContext } = useGappa();
  const [activeTab, setActiveTab] = useState<DashboardTab>('all');

  // Filter options from server-authorised endpoints
  const [constituencies, setConstituencies] = useState<Constituency[]>([]);
  const [booths, setBooths] = useState<Booth[]>([]);
  const [surveys, setSurveys] = useState<SurveyVersionSummary[]>([]);
  const [definitions, setDefinitions] = useState<Record<string, MetricDefinition>>({});

  // Active filters
  const [constituencyId, setConstituencyId] = useState('');
  const [boothId, setBoothId] = useState('');
  const [surveyVersionId, setSurveyVersionId] = useState('');
  const [periodStart, setPeriodStart] = useState('');
  const [periodEnd, setPeriodEnd] = useState('');

  // API payloads
  const [overview, setOverview] = useState<OperationalCoverageResponse | null>(null);
  const [issues, setIssues] = useState<CommunityIssuesResponse | null>(null);
  const [insights, setInsights] = useState<InsightsResponse | null>(null);
  const [historical, setHistorical] = useState<HistoricalContextResponse | null>(null);
  const [electorSummary, setElectorSummary] = useState<ElectorSummaryResponse | null>(null);
  const [dataSources, setDataSources] = useState<DataSourceStatusResponse | null>(null);

  const [metaLoaded, setMetaLoaded] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Load metadata once on mount
  useEffect(() => {
    Promise.all([
      apiRequest<Constituency[]>('/constituencies'),
      apiRequest<Booth[]>('/booths'),
      apiRequest<SurveyVersionSummary[]>('/questionnaires'),
      apiRequest<MetricDefinition[]>('/intelligence/metrics/definitions'),
    ])
      .then(([cRes, bRes, sRes, dRes]) => {
        setConstituencies(cRes);
        setBooths(bRes);
        setSurveys(sRes.filter((s) => s.status === 'published' || s.status === 'retired'));
        const map: Record<string, MetricDefinition> = {};
        for (const d of dRes) map[d.metric_id] = d;
        setDefinitions(map);
      })
      .catch((err) => {
        setError(err instanceof ApiError ? err.message : 'Failed to load scope metadata.');
      })
      .finally(() => setMetaLoaded(true));
  }, []);

  const filteredBoothOptions = useMemo(() => {
    if (!constituencyId) return booths;
    return booths.filter((b) => b.constituency_id === constituencyId);
  }, [booths, constituencyId]);

  const fetchIntelligence = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const common = new URLSearchParams();
      if (constituencyId) common.set('constituency_id', constituencyId);
      if (periodStart) common.set('period_start', periodStart);
      if (periodEnd) common.set('period_end', periodEnd);

      const scoped = new URLSearchParams(common);
      if (boothId) scoped.set('booth_id', boothId);

      const issuesParams = new URLSearchParams(scoped);
      if (surveyVersionId) issuesParams.set('survey_version_id', surveyVersionId);

      const histParams = new URLSearchParams();
      if (constituencyId) histParams.set('constituency_id', constituencyId);
      if (boothId) histParams.set('booth_id', boothId);

      const electorParams = new URLSearchParams();
      if (constituencyId) electorParams.set('constituency_id', constituencyId);

      const [ovRes, isRes, inRes, hiRes, elRes, dsRes] = await Promise.all([
        apiRequest<OperationalCoverageResponse>(
          `/intelligence/${boothId ? 'coverage' : 'overview'}?${scoped.toString()}`
        ),
        apiRequest<CommunityIssuesResponse>(
          `/intelligence/community-issues?${issuesParams.toString()}`
        ),
        apiRequest<InsightsResponse>(`/intelligence/insights?${issuesParams.toString()}`),
        apiRequest<HistoricalContextResponse>(
          `/intelligence/historical-context?${histParams.toString()}`
        ),
        apiRequest<ElectorSummaryResponse>(
          `/intelligence/elector-summary?${electorParams.toString()}`
        ).catch(() => null),
        apiRequest<DataSourceStatusResponse>('/governance/data-sources').catch(() => null),
      ]);

      setOverview(ovRes);
      setIssues(isRes);
      setInsights(inRes);
      setHistorical(hiRes);
      setElectorSummary(elRes);
      setDataSources(dsRes);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Failed to load aggregate intelligence data from the server.'
      );
      setOverview(null);
      setIssues(null);
      setInsights(null);
      setHistorical(null);
      setElectorSummary(null);
      setDataSources(null);
    } finally {
      setLoading(false);
    }
  }, [constituencyId, boothId, surveyVersionId, periodStart, periodEnd]);

  useEffect(() => {
    const cObj = constituencies.find((c) => c.id === constituencyId);
    const bObj = booths.find((b) => b.id === boothId);
    const scopeLabel = bObj
      ? `${cObj?.code || ''} / ${bObj.code}`.trim()
      : cObj
        ? cObj.code
        : null;
    updatePageContext({
      constituency_id: constituencyId || null,
      booth_id: boothId || null,
      survey_version_id: surveyVersionId || null,
      period_start: periodStart || null,
      period_end: periodEnd || null,
      scope_label: scopeLabel,
    });
  }, [constituencyId, boothId, surveyVersionId, periodStart, periodEnd, constituencies, booths, updatePageContext]);

  useEffect(() => {
    if (metaLoaded) {
      fetchIntelligence();
    }
  }, [metaLoaded, fetchIntelligence]);

  const showOverview = activeTab === 'all' || activeTab === 'overview';
  const showElector = activeTab === 'all' || activeTab === 'elector';
  const showCoverageBlock =
    activeTab === 'all' ||
    activeTab === 'coverage' ||
    activeTab === 'assignments' ||
    activeTab === 'completion';
  const showIssues = activeTab === 'all' || activeTab === 'issues';
  const showInsightsOrHistory =
    activeTab === 'all' || activeTab === 'insights' || activeTab === 'historical';
  const showQuality = activeTab === 'all' || activeTab === 'quality';

  const electorChartData = useMemo(() => {
    const latest = electorSummary?.latest;
    if (!latest) return [];
    return [
      {
        label: 'Female Electors',
        count: latest.female_electors,
        share: latest.female_share !== null ? `${(latest.female_share * 100).toFixed(2)}%` : '—',
        color: '#0B1F49',
      },
      {
        label: 'Male Electors',
        count: latest.male_electors,
        share: latest.male_share !== null ? `${(latest.male_share * 100).toFixed(2)}%` : '—',
        color: '#1D4ED8',
      },
      {
        label: 'Third Gender',
        count: latest.third_gender_electors,
        share:
          latest.third_gender_share !== null
            ? `${(latest.third_gender_share * 100).toFixed(2)}%`
            : '0.00%',
        color: '#D4B875',
      },
    ];
  }, [electorSummary]);

  return (
    <div className="space-y-6">
      {/* Enterprise Page Header */}
      <PageHeader
        eyebrow="Deterministic Operational & Community Analytics"
        title={t('intelligence.heading')}
        subtitle={t('intelligence.subheading')}
        actions={
          <>
            <Link
              href="/geospatial"
              className="h-9 inline-flex items-center gap-1.5 px-3 rounded-md border border-mapu-border bg-white text-xs font-semibold text-mapu-navy hover:bg-mapu-canvas"
            >
              <MapPin className="w-3.5 h-3.5" />
              <span>{t('intelligence.openGeospatial')}</span>
            </Link>
            <Link
              href="/reports"
              className="h-9 inline-flex items-center gap-1.5 px-3 rounded-md border border-mapu-border bg-white text-xs font-semibold text-mapu-navy hover:bg-mapu-canvas"
            >
              <FileSpreadsheet className="w-3.5 h-3.5" />
              <span>{t('intelligence.openReports')}</span>
            </Link>
            <button
              onClick={fetchIntelligence}
              disabled={loading}
              className="h-9 inline-flex items-center justify-center gap-2 px-3.5 rounded-md bg-mapu-navy text-xs font-semibold text-white hover:bg-mapu-secondary disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              <span>{t('common.refresh')}</span>
            </button>
          </>
        }
      />

      {boothId && (
        <div className="flex items-center gap-2 text-xs">
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-mapu-tint border border-mapu-navy/20 text-mapu-navy font-semibold">
            <span>
              Cross-filtered Booth:{' '}
              {booths.find((b) => b.id === boothId)?.code || boothId}
            </span>
            <button
              type="button"
              onClick={() => setBoothId('')}
              aria-label="Clear booth filter"
              className="hover:text-mapu-red"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </span>
        </div>
      )}

      {/* Provisional privacy / synthetic dev notice */}
      <div className="rounded-lg border border-mapu-gold/70 bg-amber-50/80 px-4 py-2.5 flex items-start gap-2.5 text-xs text-mapu-gold-text">
        <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5" />
        <span>
          <strong>Provisional Privacy Threshold:</strong> Minimum cell size{' '}
          <code>N={overview?.suppression?.min_cell_size ?? 10}</code> with complementary &amp;
          differencing suppression is provisional pending formal Privacy Owner approval. Local
          synthetic development build — not approved for production or live data collection.
        </span>
      </div>

      {/* Server-authorised filters */}
      <div className="bg-white rounded-xl border border-mapu-border p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        <div>
          <label htmlFor="int-constituency" className="block text-[11px] font-semibold text-mapu-muted uppercase">
            Constituency
          </label>
          <select
            id="int-constituency"
            value={constituencyId}
            onChange={(e) => {
              setConstituencyId(e.target.value);
              setBoothId('');
            }}
            className="mt-1 w-full rounded-lg border border-mapu-border bg-white px-2.5 py-2 text-xs"
          >
            <option value="">All authorised</option>
            {constituencies.map((c) => (
              <option key={c.id} value={c.id}>
                {c.code} — {c.name}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="int-booth" className="block text-[11px] font-semibold text-mapu-muted uppercase">
            Booth
          </label>
          <select
            id="int-booth"
            value={boothId}
            onChange={(e) => setBoothId(e.target.value)}
            className="mt-1 w-full rounded-lg border border-mapu-border bg-white px-2.5 py-2 text-xs"
          >
            <option value="">All authorised booths</option>
            {filteredBoothOptions.map((b) => (
              <option key={b.id} value={b.id}>
                {b.code} — {b.display_name}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="int-survey" className="block text-[11px] font-semibold text-mapu-muted uppercase">
            Questionnaire Version
          </label>
          <select
            id="int-survey"
            value={surveyVersionId}
            onChange={(e) => setSurveyVersionId(e.target.value)}
            className="mt-1 w-full rounded-lg border border-mapu-border bg-white px-2.5 py-2 text-xs"
          >
            <option value="">All published versions</option>
            {surveys.map((s) => (
              <option key={s.id} value={s.id}>
                {s.code} v{s.version_number}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="int-start" className="block text-[11px] font-semibold text-mapu-muted uppercase">
            Period Start
          </label>
          <input
            id="int-start"
            type="date"
            value={periodStart}
            onChange={(e) => setPeriodStart(e.target.value)}
            className="mt-1 w-full rounded-lg border border-mapu-border px-2.5 py-2 text-xs"
          />
        </div>

        <div>
          <label htmlFor="int-end" className="block text-[11px] font-semibold text-mapu-muted uppercase">
            Period End
          </label>
          <input
            id="int-end"
            type="date"
            value={periodEnd}
            onChange={(e) => setPeriodEnd(e.target.value)}
            className="mt-1 w-full rounded-lg border border-mapu-border px-2.5 py-2 text-xs"
          />
        </div>
      </div>

      {/* Section tabs */}
      <div className="flex flex-wrap gap-1.5 border-b border-mapu-border pb-2" role="tablist">
        {TABS.map(([key, label]) => (
          <button
            key={key}
            role="tab"
            aria-selected={activeTab === key}
            onClick={() => setActiveTab(key)}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
              activeTab === key
                ? 'bg-mapu-navy text-white'
                : 'bg-white text-mapu-muted border border-mapu-border hover:text-mapu-navy'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-mapu-red/30 bg-red-50 px-4 py-3 text-sm text-mapu-red"
        >
          {error}
        </div>
      )}

      {loading ? (
        <TableSkeleton rows={6} cols={5} />
      ) : !error ? (
        <div className="space-y-6">
          {showOverview && overview && (
            <OverviewKpiGrid metrics={overview.summary_metrics} definitions={definitions} />
          )}

          {showElector && (
            <section className="bg-white rounded-xl border border-mapu-border p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <Users className="w-4 h-4 text-mapu-navy" />
                    <h2 className="text-sm font-bold text-mapu-navy">
                      Verified Aggregate Elector Summary
                    </h2>
                    {electorSummary?.latest ? (
                      <StatusPill
                        tone={
                          electorSummary.latest.verification_status === 'verified'
                            ? 'emerald'
                            : 'gold'
                        }
                        label={`${electorSummary.latest.roll_type.toUpperCase()} ROLL ${electorSummary.latest.roll_year}`}
                      />
                    ) : (
                      <StatusPill tone="slate" label="Unavailable" />
                    )}
                  </div>
                  <p className="text-xs text-mapu-muted mt-1">
                    Constituency-level aggregate roll statistics from verified official publications.
                    No individual voter records, names, EPIC numbers, or addresses are stored.
                  </p>
                </div>
                {electorSummary?.latest && (
                  <div className="text-right text-[11px] text-mapu-muted">
                    <div>
                      Publisher: <strong className="text-mapu-text">{electorSummary.latest.publisher}</strong>
                    </div>
                    <div className="font-mono">
                      SHA-256: {electorSummary.latest.source_sha256.slice(0, 14)}…
                    </div>
                  </div>
                )}
              </div>

              {electorSummary?.latest ? (
                <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-center">
                  <div className="lg:col-span-5 grid grid-cols-2 gap-3">
                    <div className="rounded-lg border border-mapu-border bg-mapu-canvas/60 p-3.5">
                      <div className="text-[11px] font-semibold uppercase tracking-wide text-mapu-muted">
                        Total Electors
                      </div>
                      <div className="text-2xl font-extrabold text-mapu-navy tabular-nums mt-1">
                        {electorSummary.latest.total_electors.toLocaleString()}
                      </div>
                      <div className="text-[11px] text-mapu-muted mt-0.5">
                        {electorSummary.latest.constituency_code}
                      </div>
                    </div>
                    <div className="rounded-lg border border-mapu-border bg-mapu-canvas/60 p-3.5">
                      <div className="text-[11px] font-semibold uppercase tracking-wide text-mapu-muted">
                        Female Share
                      </div>
                      <div className="text-2xl font-extrabold text-mapu-navy tabular-nums mt-1">
                        {electorSummary.latest.female_share !== null
                          ? `${(electorSummary.latest.female_share * 100).toFixed(2)}%`
                          : '—'}
                      </div>
                      <div className="text-[11px] text-mapu-muted mt-0.5 tabular-nums">
                        {electorSummary.latest.female_electors.toLocaleString()} electors
                      </div>
                    </div>
                    <div className="rounded-lg border border-mapu-border bg-mapu-canvas/60 p-3.5">
                      <div className="text-[11px] font-semibold uppercase tracking-wide text-mapu-muted">
                        Male Share
                      </div>
                      <div className="text-2xl font-extrabold text-mapu-navy tabular-nums mt-1">
                        {electorSummary.latest.male_share !== null
                          ? `${(electorSummary.latest.male_share * 100).toFixed(2)}%`
                          : '—'}
                      </div>
                      <div className="text-[11px] text-mapu-muted mt-0.5 tabular-nums">
                        {electorSummary.latest.male_electors.toLocaleString()} electors
                      </div>
                    </div>
                    <div className="rounded-lg border border-mapu-border bg-mapu-canvas/60 p-3.5">
                      <div className="text-[11px] font-semibold uppercase tracking-wide text-mapu-muted">
                        Third Gender
                      </div>
                      <div className="text-2xl font-extrabold text-mapu-navy tabular-nums mt-1">
                        {electorSummary.latest.third_gender_electors.toLocaleString()}
                      </div>
                      <div className="text-[11px] text-mapu-muted mt-0.5">
                        Retrieved {electorSummary.latest.retrieval_date}
                      </div>
                    </div>
                  </div>

                  <div className="lg:col-span-7 h-52">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={electorChartData}
                        layout="vertical"
                        margin={{ top: 8, right: 24, left: 20, bottom: 8 }}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E7EF" horizontal={false} />
                        <XAxis
                          type="number"
                          tick={{ fontSize: 11, fill: '#667085' }}
                          tickFormatter={(v) => Number(v).toLocaleString()}
                        />
                        <YAxis
                          type="category"
                          dataKey="label"
                          width={110}
                          tick={{ fontSize: 11, fill: '#172033', fontWeight: 600 }}
                        />
                        <Tooltip
                          formatter={(value) => [Number(value ?? 0).toLocaleString(), 'Electors']}
                          contentStyle={{
                            borderRadius: '8px',
                            border: '1px solid #E2E7EF',
                            fontSize: '12px',
                          }}
                        />
                        <Bar dataKey="count" radius={[0, 6, 6, 0]} barSize={24}>
                          {electorChartData.map((entry) => (
                            <Cell key={entry.label} fill={entry.color} />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              ) : (
                <div className="rounded-lg border border-dashed border-mapu-border p-4 text-xs text-mapu-muted">
                  No verified aggregate elector summary is available for the selected scope.
                </div>
              )}

              {electorSummary?.limitations && (
                <p className="text-[11px] text-mapu-muted border-t border-mapu-border pt-2.5">
                  {electorSummary.limitations}
                </p>
              )}
            </section>
          )}

          {showCoverageBlock && overview && (
            <CoverageAndProgressPanel
              summaryMetrics={overview.summary_metrics}
              boothItems={overview.items}
              boothRegistry={booths}
              totalBooths={overview.total_booths}
              selectedBoothId={boothId}
              onSelectBooth={setBoothId}
              showSection={
                activeTab === 'coverage' || activeTab === 'assignments' || activeTab === 'completion'
                  ? activeTab
                  : 'all'
              }
            />
          )}

          {showIssues && <CommunityIssuesPanel data={issues} />}

          {showInsightsOrHistory && (
            <InsightsAndHistoryPanel
              insights={insights}
              historical={historical}
              showSection={
                activeTab === 'insights' || activeTab === 'historical' ? activeTab : 'all'
              }
            />
          )}

          {showQuality && dataSources && (
            <section className="bg-white rounded-xl border border-mapu-border p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <Database className="w-4 h-4 text-mapu-navy" />
                  <h2 className="text-sm font-bold text-mapu-navy">
                    Data Quality, Completeness &amp; Availability
                  </h2>
                  <StatusPill
                    tone={dataSources.warning_count > 0 ? 'gold' : 'emerald'}
                    label={`${dataSources.warning_count} Active Warnings`}
                  />
                </div>
                <Link
                  href="/data-hub"
                  className="text-xs font-semibold text-mapu-navy hover:underline"
                >
                  Open Data Hub →
                </Link>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-mapu-border text-[11px] uppercase tracking-wide text-mapu-muted">
                      <th className="py-2 pr-3 font-semibold">Dataset</th>
                      <th className="py-2 px-3 font-semibold">Scope</th>
                      <th className="py-2 px-3 font-semibold text-right">Records</th>
                      <th className="py-2 px-3 font-semibold">Status</th>
                      <th className="py-2 pl-3 font-semibold">Quality Notes</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-mapu-border/70 text-xs">
                    {dataSources.datasets.map((ds) => (
                      <tr key={ds.dataset_id} className="hover:bg-mapu-canvas/50">
                        <td className="py-2.5 pr-3 font-semibold text-mapu-text">{ds.name}</td>
                        <td className="py-2.5 px-3 text-mapu-muted capitalize">
                          {ds.geographic_level.replace('_', ' ')}
                        </td>
                        <td className="py-2.5 px-3 text-right font-mono tabular-nums text-mapu-text">
                          {ds.record_count.toLocaleString()}
                        </td>
                        <td className="py-2.5 px-3">
                          <StatusPill
                            tone={
                              ds.status === 'available'
                                ? 'emerald'
                                : ds.status === 'partial'
                                  ? 'gold'
                                  : 'slate'
                            }
                            label={ds.status.replace('_', ' ')}
                          />
                        </td>
                        <td className="py-2.5 pl-3 text-mapu-muted">
                          {ds.warnings.length > 0 ? (
                            <span className="inline-flex items-start gap-1 text-amber-800">
                              <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                              <span>{ds.warnings[0]}</span>
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1 text-emerald-700">
                              <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
                              <span>Verified in PostgreSQL</span>
                            </span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="text-[11px] text-mapu-muted">
                {dataSources.freshness_policy} · {dataSources.import_pipeline}
              </p>
            </section>
          )}

          {overview?.limitations && (
            <footer className="text-[11px] text-mapu-muted border-t border-mapu-border pt-3">
              {overview.limitations}
            </footer>
          )}
        </div>
      ) : null}
    </div>
  );
}
