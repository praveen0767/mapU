'use client';

import { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import {
  CheckCircle2,
  CloudOff,
  Download,
  FileSpreadsheet,
  History,
  Info,
  ShieldAlert,
} from 'lucide-react';
import { apiDownloadFile, apiRequest, ApiError } from '../api/client';
import { useGappa } from '../components/gappa/GappaContext';
import { useLocale } from '../i18n';
import {
  formatCount,
  formatPeriodLabel,
  formatRatioPct,
  SuppressionBadge,
} from '../components/intelligence/MetricFormat';
import { KpiTile, PageHeader, StatusPill } from '../components/ui/EnterprisePrimitives';
import type {
  Booth,
  Constituency,
  DriveIntegrationStatus,
  ElectorSummaryResponse,
  ReportPreview,
  SurveyVersionSummary,
} from '../types';

type ReportTab = 'configure' | 'preview' | 'export' | 'history';

export function ReportingWorkspacePage() {
  const { t } = useLocale();
  const { updatePageContext } = useGappa();

  const [activeTab, setActiveTab] = useState<ReportTab>('configure');
  const [constituencies, setConstituencies] = useState<Constituency[]>([]);
  const [booths, setBooths] = useState<Booth[]>([]);
  const [surveys, setSurveys] = useState<SurveyVersionSummary[]>([]);
  const [driveStatus, setDriveStatus] = useState<DriveIntegrationStatus | null>(null);

  const [constituencyId, setConstituencyId] = useState('');
  const [dailyDate, setDailyDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [dailyExporting, setDailyExporting] = useState(false);
  const [masterStatus, setMasterStatus] = useState<'all' | 'draft' | 'submitted'>('all');
  const [boothId, setBoothId] = useState('');
  const [surveyVersionId, setSurveyVersionId] = useState('');
  const [periodStart, setPeriodStart] = useState('');
  const [periodEnd, setPeriodEnd] = useState('');

  const [preview, setPreview] = useState<ReportPreview | null>(null);
  const [electorSummary, setElectorSummary] = useState<ElectorSummaryResponse | null>(null);
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastExport, setLastExport] = useState<{ filename: string; exportedAt: string } | null>(
    null
  );

  useEffect(() => {
    Promise.all([
      apiRequest<Constituency[]>('/constituencies'),
      apiRequest<Booth[]>('/booths'),
      apiRequest<SurveyVersionSummary[]>('/questionnaires'),
      apiRequest<DriveIntegrationStatus>('/reports/drive-status'),
    ])
      .then(([cRes, bRes, sRes, dRes]) => {
        setConstituencies(cRes);
        setBooths(bRes);
        setSurveys(sRes.filter((s) => s.status === 'published' || s.status === 'retired'));
        setDriveStatus(dRes);
        if (cRes.length > 0) {
          setConstituencyId(cRes[0].id);
        }
      })
      .catch((err) => {
        setError(err instanceof ApiError ? err.message : 'Failed to load reporting options.');
      });
  }, []);

  const filteredBooths = useMemo(() => {
    if (!constituencyId) return booths;
    return booths.filter((b) => b.constituency_id === constituencyId);
  }, [booths, constituencyId]);

  useEffect(() => {
    const cObj = constituencies.find((c) => c.id === constituencyId);
    updatePageContext({
      route: '/reports',
      module: 'reports',
      constituency_id: constituencyId || null,
      booth_id: boothId || null,
      survey_version_id: surveyVersionId || null,
      period_start: periodStart || null,
      period_end: periodEnd || null,
      scope_label: cObj ? cObj.code : null,
    });
  }, [
    constituencyId,
    boothId,
    surveyVersionId,
    periodStart,
    periodEnd,
    constituencies,
    updatePageContext,
  ]);

  const handleGeneratePreview = async () => {
    setLoadingPreview(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (constituencyId) params.set('constituency_id', constituencyId);
      if (boothId) params.set('booth_id', boothId);
      if (surveyVersionId) params.set('survey_version_id', surveyVersionId);
      if (periodStart) params.set('period_start', periodStart);
      if (periodEnd) params.set('period_end', periodEnd);

      const [res, elecRes] = await Promise.all([
        apiRequest<ReportPreview>(`/reports/preview?${params.toString()}`),
        apiRequest<ElectorSummaryResponse>(
          `/intelligence/elector-summary${constituencyId ? `?constituency_id=${constituencyId}` : ''}`
        ),
      ]);
      setPreview(res);
      setElectorSummary(elecRes);
      setActiveTab('preview');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to generate report preview.');
      setPreview(null);
    } finally {
      setLoadingPreview(false);
    }
  };

  const handleDownloadXlsx = async () => {
    setDownloading(true);
    setError(null);
    try {
      const filename = await apiDownloadFile('/reports/export.xlsx', {
        method: 'POST',
        body: JSON.stringify({
          constituency_id: constituencyId || null,
          booth_id: boothId || null,
          survey_version_id: surveyVersionId || null,
          period_start: periodStart || null,
          period_end: periodEnd || null,
        }),
      });
      setLastExport({ filename, exportedAt: new Date().toISOString() });
      setActiveTab('export');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to download Excel workbook.');
    } finally {
      setDownloading(false);
    }
  };

  const tabs: Array<{ id: ReportTab; label: string }> = [
    { id: 'configure', label: t('reports.tabConfigure') },
    { id: 'preview', label: t('reports.tabPreview') },
    { id: 'export', label: t('reports.tabExport') },
    { id: 'history', label: t('reports.tabHistory') },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Audited Institutional Workbooks & Previews"
        title={t('reports.heading')}
        subtitle={t('reports.subheading')}
        actions={
          <>
            <input
              type="date"
              aria-label="Daily Survey Export Date (IST)"
              value={dailyDate}
              onChange={(e) => setDailyDate(e.target.value)}
              className="h-9 rounded-md border border-mapu-border bg-white px-2.5 text-xs text-mapu-navy"
            />
            <button
              type="button"
              disabled={dailyExporting}
              onClick={async () => {
                setDailyExporting(true);
                try {
                  const params = new URLSearchParams();
                  params.set('survey_date', dailyDate);
                  if (boothId) params.set('booth_id', boothId);
                  params.set('status', 'submitted');
                  await apiDownloadFile(
                    `/reports/family-surveys/export?${params.toString()}`,
                    { method: 'GET' },
                    `mapU_Daily_Family_Survey_${dailyDate}.xlsx`
                  );
                } catch (err) {
                  setError(
                    err instanceof ApiError
                      ? err.message
                      : 'Failed to download the daily family survey Excel.'
                  );
                } finally {
                  setDailyExporting(false);
                }
              }}
              className="h-9 inline-flex items-center gap-1.5 px-3.5 rounded-md bg-emerald-700 text-white text-xs font-semibold hover:bg-emerald-800 disabled:opacity-50"
            >
              <Download className="w-3.5 h-3.5" />
              <span>{dailyExporting ? 'Exporting…' : 'Download Daily Family Excel'}</span>
            </button>
            <button
              type="button"
              disabled={dailyExporting}
              onClick={async () => {
                setDailyExporting(true);
                try {
                  const params = new URLSearchParams();
                  if (periodStart) params.set('period_start', periodStart);
                  if (periodEnd) params.set('period_end', periodEnd);
                  if (!periodStart && !periodEnd) params.set('target_date', dailyDate);
                  if (boothId) params.set('booth_id', boothId);
                  params.set('status', masterStatus);
                  await apiDownloadFile(
                    `/reports/daily-survey-export?${params.toString()}`,
                    { method: 'GET' },
                    `mapU_Master_Survey_Responses_${periodStart || periodEnd || dailyDate}.xlsx`
                  );
                } catch (err) {
                  setError(err instanceof ApiError ? err.message : 'Failed to download the master survey workbook.');
                } finally {
                  setDailyExporting(false);
                }
              }}
              className="h-9 inline-flex items-center gap-1.5 px-3.5 rounded-md border border-mapu-navy bg-mapu-tint text-mapu-navy text-xs font-semibold hover:bg-mapu-navy hover:text-white disabled:opacity-50"
            >
              <Download className="w-3.5 h-3.5" />
              <span>{dailyExporting ? 'Exporting…' : 'Download Master Survey Excel'}</span>
            </button>
            <button
              type="button"
              onClick={handleGeneratePreview}
              disabled={loadingPreview}
              className="h-9 inline-flex items-center gap-1.5 px-3.5 rounded-md border border-mapu-navy bg-white text-mapu-navy text-xs font-semibold hover:bg-mapu-tint disabled:opacity-50"
            >
              <FileSpreadsheet className="w-3.5 h-3.5" />
              <span>{loadingPreview ? t('reports.generating') : t('reports.generate')}</span>
            </button>
            <button
              type="button"
              onClick={handleDownloadXlsx}
              disabled={downloading}
              className="h-9 inline-flex items-center gap-1.5 px-4 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary disabled:opacity-50 shadow-xs"
            >
              <Download className="w-3.5 h-3.5" />
              <span>{downloading ? t('reports.downloading') : t('reports.download')}</span>
            </button>
          </>
        }
      />

      <div className="flex items-center gap-3 text-xs text-mapu-navy">
        <label htmlFor="master-export-status" className="font-semibold">Master export status</label>
        <select
          id="master-export-status"
          value={masterStatus}
          onChange={(event) => setMasterStatus(event.target.value as 'all' | 'draft' | 'submitted')}
          className="h-9 rounded-md border border-mapu-border bg-white px-2.5"
        >
          <option value="all">All visits</option>
          <option value="submitted">Submitted only</option>
          <option value="draft">Draft only</option>
        </select>
      </div>

      {/* Stitch 4-Tab Navigation */}
      <div className="border-b border-mapu-border flex flex-wrap gap-1">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setActiveTab(tab.id)}
            className={`px-4 py-2.5 text-xs font-semibold border-b-2 transition-colors ${
              activeTab === tab.id
                ? 'border-mapu-navy text-mapu-navy'
                : 'border-transparent text-mapu-muted hover:text-mapu-navy'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-mapu-red/30 bg-red-50 p-3 text-xs text-mapu-red flex items-center gap-2"
        >
          <ShieldAlert className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* TAB 1: Configure & Overview */}
      {activeTab === 'configure' && (
        <div className="space-y-4">
          <div className="bg-white rounded-lg border border-mapu-border p-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            <div>
              <label className="block text-[11px] font-semibold uppercase text-mapu-muted">
                {t('common.constituency')}
              </label>
              <select
                value={constituencyId}
                onChange={(e) => {
                  setConstituencyId(e.target.value);
                  setBoothId('');
                }}
                className="mt-1 w-full rounded-md border border-mapu-border px-2.5 py-2 text-xs"
              >
                <option value="">{t('common.allAuthorised')}</option>
                {constituencies.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.code} — {c.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-semibold uppercase text-mapu-muted">
                {t('common.booth')}
              </label>
              <select
                value={boothId}
                onChange={(e) => setBoothId(e.target.value)}
                className="mt-1 w-full rounded-md border border-mapu-border px-2.5 py-2 text-xs"
              >
                <option value="">{t('common.allAuthorised')}</option>
                {filteredBooths.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.code} — {b.display_name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-semibold uppercase text-mapu-muted">
                {t('common.questionnaire')}
              </label>
              <select
                value={surveyVersionId}
                onChange={(e) => setSurveyVersionId(e.target.value)}
                className="mt-1 w-full rounded-md border border-mapu-border px-2.5 py-2 text-xs"
              >
                <option value="">{t('common.allAuthorised')}</option>
                {surveys.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.code} v{s.version_number}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-semibold uppercase text-mapu-muted">
                {t('common.periodStart')}
              </label>
              <input
                type="date"
                value={periodStart}
                onChange={(e) => setPeriodStart(e.target.value)}
                className="mt-1 w-full rounded-md border border-mapu-border px-2.5 py-1.5 text-xs"
              />
            </div>

            <div>
              <label className="block text-[11px] font-semibold uppercase text-mapu-muted">
                {t('common.periodEnd')}
              </label>
              <input
                type="date"
                value={periodEnd}
                onChange={(e) => setPeriodEnd(e.target.value)}
                className="mt-1 w-full rounded-md border border-mapu-border px-2.5 py-1.5 text-xs"
              />
            </div>
          </div>

          {driveStatus && (
            <div className="rounded-lg bg-white border border-mapu-border p-4 flex items-center justify-between gap-3">
              <div className="flex items-center gap-2.5 text-xs text-mapu-muted">
                <CloudOff className="w-4 h-4 text-mapu-gold-text shrink-0" />
                <span>{driveStatus.message}</span>
              </div>
              <span className="px-2 py-0.5 rounded bg-mapu-gold-container text-mapu-gold-text text-[11px] font-semibold shrink-0">
                {driveStatus.configured ? t('common.active') : t('common.unavailable')}
              </span>
            </div>
          )}

          <div className="rounded-lg bg-mapu-tint border border-mapu-navy/15 p-4 flex items-start gap-2.5 text-xs text-mapu-navy">
            <Info className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{t('reports.exportReadyHint')}</span>
          </div>
        </div>
      )}

      {/* TAB 2: Report Preview */}
      {activeTab === 'preview' && (
        <div className="space-y-4">
          {!preview ? (
            <div className="bg-white rounded-lg border border-mapu-border p-8 text-center space-y-3">
              <p className="text-xs text-mapu-muted">{t('reports.exportReadyHint')}</p>
              <button
                type="button"
                onClick={handleGeneratePreview}
                disabled={loadingPreview}
                className="px-4 py-2 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary"
              >
                {loadingPreview ? t('reports.generating') : t('reports.generate')}
              </button>
            </div>
          ) : (
            <div className="space-y-5">
              <div className="bg-white rounded-lg border border-mapu-border p-5 flex flex-wrap items-center justify-between gap-4">
                <div>
                  <div className="font-mono text-xs font-bold text-mapu-gold-text">
                    {preview.constituency_code}
                  </div>
                  <h2 className="text-lg font-bold text-mapu-navy">{preview.constituency_name}</h2>
                  <p className="text-xs text-mapu-muted">
                    {formatPeriodLabel(preview.period_start, preview.period_end)} · Generated{' '}
                    {new Date(preview.generated_at).toLocaleString()}
                  </p>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {preview.worksheet_names.map((sheet) => (
                    <span
                      key={sheet}
                      className="px-2 py-0.5 rounded bg-mapu-canvas border border-mapu-border text-[11px] font-medium text-mapu-navy"
                    >
                      {sheet}
                    </span>
                  ))}
                </div>
              </div>

              {/* Operational Summary KPIs with Circular Rings */}
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                {preview.operational.summary_metrics.map((m) => (
                  <KpiTile
                    key={m.metric_id}
                    label={m.metric_id.replace(/_/g, ' ')}
                    value={
                      m.suppressed
                        ? t('common.suppressed')
                        : m.ratio !== null
                          ? formatRatioPct(m.ratio, m.denominator)
                          : formatCount(m.numerator)
                    }
                    subtext={
                      m.suppressed ? (
                        <SuppressionBadge reason={m.suppression_reason} />
                      ) : (
                        `${formatCount(m.numerator)} / ${formatCount(m.denominator)}`
                      )
                    }
                    ringPct={
                      !m.suppressed && m.ratio !== null && m.denominator ? m.ratio * 100 : null
                    }
                    accent={m.suppressed ? 'gold' : 'navy'}
                  />
                ))}
              </div>

              {/* Booth Coverage Preview Snapshot */}
              {preview.operational.items.length > 0 && (
                <div className="mapu-panel overflow-hidden">
                  <div className="px-4 py-3 border-b border-mapu-border bg-mapu-canvas/50 flex items-center justify-between">
                    <h3 className="text-xs font-bold uppercase tracking-wider text-mapu-navy">
                      Booth Coverage Preview ({preview.operational.total_booths} authorised)
                    </h3>
                    <StatusPill
                      label={`${preview.insights.items.length} deterministic insights`}
                      tone="navy"
                      showDot={false}
                    />
                  </div>
                  <div className="overflow-x-auto max-h-64 overflow-y-auto">
                    <table className="w-full text-left border-collapse">
                      <thead>
                        <tr>
                          <th className="mapu-table-th">Booth</th>
                          <th className="mapu-table-th">Assigned</th>
                          <th className="mapu-table-th">Visit 1</th>
                          <th className="mapu-table-th">Visit 2</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-mapu-border">
                        {preview.operational.items.slice(0, 15).map((item) => {
                          const byId = Object.fromEntries(item.metrics.map((m) => [m.metric_id, m]));
                          const fmt = (k: string) => {
                            const m = byId[k];
                            if (!m) return '—';
                            if (m.suppressed) return t('common.suppressed');
                            return `${formatCount(m.numerator)}/${formatCount(m.denominator)}`;
                          };
                          return (
                            <tr key={item.booth_id}>
                              <td className="mapu-table-td font-mono font-bold text-mapu-navy">
                                {item.booth_code}
                              </td>
                              <td className="mapu-table-td font-mono text-xs">{fmt('references_assigned_share')}</td>
                              <td className="mapu-table-td font-mono text-xs">{fmt('visit_1_progress')}</td>
                              <td className="mapu-table-td font-mono text-xs">{fmt('visit_2_progress')}</td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {/* Official Elector Summary */}
              {electorSummary?.latest && (
                <div className="bg-white rounded-lg border border-mapu-border p-5 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-semibold text-mapu-navy">
                      Official Elector Summary ({electorSummary.latest.roll_type.toUpperCase()} Roll {electorSummary.latest.roll_year})
                    </h3>
                    <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 text-xs font-semibold">
                      {electorSummary.latest.verification_status}
                    </span>
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs pt-1">
                    <div>
                      <span className="text-mapu-muted">Total Electors:</span>{' '}
                      <strong className="font-mono">{electorSummary.latest.total_electors.toLocaleString()}</strong>
                    </div>
                    <div>
                      <span className="text-mapu-muted">Male:</span>{' '}
                      <strong className="font-mono">{electorSummary.latest.male_electors.toLocaleString()}</strong>
                    </div>
                    <div>
                      <span className="text-mapu-muted">Female:</span>{' '}
                      <strong className="font-mono">{electorSummary.latest.female_electors.toLocaleString()}</strong>
                    </div>
                    <div>
                      <span className="text-mapu-muted">Third Gender:</span>{' '}
                      <strong className="font-mono">{electorSummary.latest.third_gender_electors.toLocaleString()}</strong>
                    </div>
                  </div>
                  <p className="text-[11px] text-mapu-muted">
                    Source: {electorSummary.latest.publisher} · Registered electorate is distinct from operational survey coverage.
                  </p>
                </div>
              )}

              {/* Historical Context */}
              <div className="bg-white rounded-lg border border-mapu-border p-5 space-y-2">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-mapu-navy">
                    {t('intelligence.historical')}
                  </h3>
                  <span className="px-2 py-0.5 rounded bg-mapu-surface text-mapu-muted text-xs font-semibold">
                    {preview.historical_context.status === 'available'
                      ? t('common.active')
                      : `Booth-Level: ${t('common.unavailable')}`}
                  </span>
                </div>
                <p className="text-xs text-mapu-muted">{preview.historical_context.reason}</p>
                {preview.historical_context.historical_events && preview.historical_context.historical_events.length > 0 && (
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-2">
                    {preview.historical_context.historical_events.map((ev) => (
                      <div key={ev.election_year} className="rounded border border-mapu-border bg-mapu-canvas/60 px-3 py-2 text-xs">
                        <div className="font-mono font-semibold text-mapu-navy">{ev.election_year}</div>
                        <div className="text-[11px] text-mapu-muted">
                          Electors: {ev.total_electors !== null ? ev.total_electors.toLocaleString() : 'Unavailable'} · Polled:{' '}
                          {ev.total_votes_polled !== null ? ev.total_votes_polled.toLocaleString() : 'Unavailable'}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 3: Export Results */}
      {activeTab === 'export' && (
        <div className="bg-white rounded-lg border border-mapu-border p-6 space-y-4">
          <h2 className="text-sm font-semibold text-mapu-navy">{t('reports.lastExportTitle')}</h2>
          {!lastExport ? (
            <div className="space-y-3">
              <p className="text-xs text-mapu-muted">{t('reports.exportReadyHint')}</p>
              <button
                type="button"
                onClick={handleDownloadXlsx}
                disabled={downloading}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary"
              >
                <Download className="w-3.5 h-3.5" />
                <span>{downloading ? t('reports.downloading') : t('reports.download')}</span>
              </button>
            </div>
          ) : (
            <div className="rounded-md bg-emerald-50 border border-emerald-200 p-4 flex items-start gap-3">
              <CheckCircle2 className="w-5 h-5 text-emerald-700 shrink-0 mt-0.5" />
              <div className="text-xs text-emerald-900 space-y-1">
                <div className="font-semibold font-mono">{lastExport.filename}</div>
                <div>
                  Exported at {new Date(lastExport.exportedAt).toLocaleString()} · Metadata audit
                  event (`report.xlsx_exported`) recorded.
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 4: Honest Report History Unavailable State */}
      {activeTab === 'history' && (
        <div className="bg-white rounded-lg border border-mapu-border p-6 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-mapu-navy">
              <History className="w-4 h-4" />
              <h2 className="text-sm font-semibold">{t('reports.historyUnavailableTitle')}</h2>
            </div>
            <span className="px-2 py-0.5 rounded bg-mapu-gold-container text-mapu-gold-text text-[11px] font-semibold">
              {t('common.unavailable')}
            </span>
          </div>
          <p className="text-xs text-mapu-muted leading-relaxed">
            {t('reports.historyUnavailableBody')}
          </p>
          <div>
            <Link
              href="/auditor"
              className="inline-flex items-center text-xs font-semibold text-mapu-navy hover:underline"
            >
              {t('nav.audit')} →
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}
