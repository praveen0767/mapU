'use client';

import { useCallback, useDeferredValue, useEffect, useState } from 'react';
import {
  CheckCircle2,
  Database,
  GitBranch,
  History,
  RefreshCw,
  RotateCcw,
  Search,
  ShieldAlert,
  Upload,
} from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useGappa } from '../components/gappa/GappaContext';
import { useLocale } from '../i18n';
import {
  DataQualityBadge,
  KpiTile,
  PageHeader,
  SlideOverDrawer,
  SourceProvenanceBar,
  StatusPill,
  TableSkeleton,
} from '../components/ui/EnterprisePrimitives';
import type {
  BoothRegistryResponse,
  Constituency,
  DatasetStatus,
  DataSourceStatusResponse,
  ImportBatchListOut,
  ImportBatchOut,
  ImportDatasetType,
  ImportQualitySummaryOut,
} from '../types';

type HubTab = 'catalogue' | 'booths' | 'import_centre' | 'history';

export function DataHubPage() {
  const { user } = useAuth();
  const { t } = useLocale();
  const { updatePageContext } = useGappa();
  const isAdmin = Boolean(user?.roles.includes('ADMIN'));

  const [tab, setTab] = useState<HubTab>('catalogue');
  const [sources, setSources] = useState<DataSourceStatusResponse | null>(null);
  const [selectedDataset, setSelectedDataset] = useState<DatasetStatus | null>(null);
  const [registry, setRegistry] = useState<BoothRegistryResponse | null>(null);
  const [constituencies, setConstituencies] = useState<Constituency[]>([]);
  const [importsList, setImportsList] = useState<ImportBatchListOut | null>(null);
  const [importQuality, setImportQuality] = useState<ImportQualitySummaryOut | null>(null);
  const [selectedBatch, setSelectedBatch] = useState<ImportBatchOut | null>(null);

  const [search, setSearch] = useState('');
  const deferredSearch = useDeferredValue(search);
  const [verificationFilter, setVerificationFilter] = useState('');
  const [offset, setOffset] = useState(0);

  // Import Centre state (wired to real /api/v1/imports/validate & /approve-and-commit)
  const [impDataset, setImpDataset] = useState<ImportDatasetType>('elector_summary');
  const [impConstId, setImpConstId] = useState('');
  const [impAuthority, setImpAuthority] = useState('Chief Electoral Officer, Goa');
  const [impRevision, setImpRevision] = useState('Draft Roll 2027');
  const [impSourceUrl, setImpSourceUrl] = useState('https://ceo.goa.gov.in/');
  const [impFilename, setImpFilename] = useState('aggregate_upload.csv');
  const [impFormat, setImpFormat] = useState<'csv' | 'json'>('csv');
  const [impContent, setImpContent] = useState('');
  const [stagedBatch, setStagedBatch] = useState<ImportBatchOut | null>(null);
  const [importBusy, setImportBusy] = useState(false);
  const [importMsg, setImportMsg] = useState<string | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadCore = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ds, cRes, impRes, iqRes] = await Promise.all([
        apiRequest<DataSourceStatusResponse>('/governance/data-sources'),
        apiRequest<Constituency[]>('/constituencies'),
        apiRequest<ImportBatchListOut>('/imports?limit=25'),
        apiRequest<ImportQualitySummaryOut>('/imports/quality'),
      ]);
      setSources(ds);
      setConstituencies(cRes);
      if (!impConstId && cRes.length > 0) {
        const m = cRes.find((c) => c.code.toUpperCase().startsWith('AC-01'));
        setImpConstId(m ? m.id : cRes[0].id);
      }
      setImportsList(impRes);
      setImportQuality(iqRes);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to load Data Hub.');
    } finally {
      setLoading(false);
    }
  }, [impConstId]);

  const loadBooths = useCallback(async () => {
    try {
      const params = new URLSearchParams({ limit: '25', offset: String(offset) });
      if (deferredSearch.trim()) params.set('q', deferredSearch.trim());
      if (verificationFilter) params.set('verification', verificationFilter);
      const res = await apiRequest<BoothRegistryResponse>(
        `/intelligence/booth-registry?${params.toString()}`
      );
      setRegistry(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to load booth registry.');
    }
  }, [deferredSearch, verificationFilter, offset]);

  useEffect(() => {
    loadCore();
  }, [loadCore]);

  useEffect(() => {
    loadBooths();
  }, [loadBooths]);

  useEffect(() => {
    updatePageContext({ route: '/data-hub', module: 'data_hub' });
  }, [updatePageContext]);

  const handleValidateImport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!impConstId || !impContent.trim()) return;
    setImportBusy(true);
    setError(null);
    setImportMsg(null);
    try {
      const batch = await apiRequest<ImportBatchOut>('/imports/validate', {
        method: 'POST',
        body: JSON.stringify({
          dataset_type: impDataset,
          constituency_id: impConstId,
          source_authority: impAuthority,
          source_revision: impRevision,
          source_url: impSourceUrl || null,
          filename: impFilename,
          file_format: impFormat,
          content: impContent,
        }),
      });
      setStagedBatch(batch);
      await loadCore();
      setImportMsg(
        batch.status === 'READY_FOR_APPROVAL'
          ? `Batch validated (${batch.rows_accepted} accepted). Ready for administrator approval & commit.`
          : `Validation failed (${batch.validation_errors.length} issue(s)); zero records staged.`
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Validation request failed.');
    } finally {
      setImportBusy(false);
    }
  };

  const handleCommitBatch = async (batchId: string) => {
    setImportBusy(true);
    setError(null);
    setImportMsg(null);
    try {
      const done = await apiRequest<ImportBatchOut>(`/imports/${batchId}/approve-and-commit`, {
        method: 'POST',
      });
      setStagedBatch(done);
      await Promise.all([loadCore(), loadBooths()]);
      setImportMsg(done.reconciliation_note || 'Import committed cleanly.');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Commit failed.');
    } finally {
      setImportBusy(false);
    }
  };

  const handleRollbackBatch = async (batchId: string) => {
    setImportBusy(true);
    setError(null);
    try {
      const rolled = await apiRequest<ImportBatchOut>(`/imports/${batchId}/rollback`, {
        method: 'POST',
      });
      if (selectedBatch?.id === batchId) setSelectedBatch(rolled);
      if (stagedBatch?.id === batchId) setStagedBatch(rolled);
      await loadCore();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Rollback failed.');
    } finally {
      setImportBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="CONTROLLED DATA PLATFORM"
        title={t('nav.dataHub')}
        subtitle="Authoritative PostgreSQL source catalogue, SHA-256 provenance, polling-station explorer, and zero-PII transactional import pipeline."
        actions={
          <button
            type="button"
            onClick={() => {
              loadCore();
              loadBooths();
            }}
            className="h-9 inline-flex items-center gap-1.5 px-3.5 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>{t('common.refresh')}</span>
          </button>
        }
      />

      {error && (
        <div
          role="alert"
          className="rounded-md border border-mapu-red/30 bg-red-50 px-4 py-3 text-xs text-mapu-red"
        >
          {error}
        </div>
      )}

      {importMsg && (
        <div className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-900">
          {importMsg}
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiTile
          label="Catalogued Datasets"
          value={String(sources?.datasets.length ?? 0)}
          subtext="PostgreSQL tables"
          accent="navy"
        />
        <KpiTile
          label="Registered Booths"
          value={String(registry?.summary.total ?? 0)}
          subtext={`${registry?.summary.with_source_reference ?? 0} source-referenced`}
          accent="navy"
        />
        <KpiTile
          label="Completed Imports"
          value={String(importQuality?.completed_batches ?? 0)}
          subtext={`${importQuality?.total_batches ?? 0} total batches · ${importQuality?.failed_batches ?? 0} failed`}
          accent="emerald"
        />
        <KpiTile
          label="Active Warnings"
          value={String(sources?.warning_count ?? 0)}
          subtext="Source & completeness checks"
          accent="gold"
        />
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-1 border-b border-mapu-border">
        {[
          { id: 'catalogue' as HubTab, label: 'Source Catalogue' },
          { id: 'booths' as HubTab, label: 'Booth Registry Explorer' },
          { id: 'import_centre' as HubTab, label: t('dataHub.importCentre') },
          {
            id: 'history' as HubTab,
            label: `${t('dataHub.importHistory')} (${importQuality?.total_batches ?? 0})`,
          },
        ].map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setTab(item.id)}
            className={`px-4 py-2 text-xs font-semibold border-b-2 transition-colors ${
              tab === item.id
                ? 'border-mapu-navy text-mapu-navy'
                : 'border-transparent text-mapu-muted hover:text-mapu-navy'
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {loading && !sources ? (
        <TableSkeleton rows={5} />
      ) : tab === 'catalogue' ? (
        <section className="mapu-panel overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-mapu-canvas/50 border-b border-mapu-border">
                  <th className="mapu-table-th">Dataset</th>
                  <th className="mapu-table-th">Level</th>
                  <th className="mapu-table-th">Records</th>
                  <th className="mapu-table-th">Status</th>
                  <th className="mapu-table-th">Verification</th>
                  <th className="mapu-table-th">Authority / SHA-256</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-mapu-border">
                {sources?.datasets.map((d) => (
                  <tr
                    key={d.dataset_id}
                    onClick={() => setSelectedDataset(d)}
                    className="hover:bg-mapu-tint/40 cursor-pointer align-top transition-colors"
                  >
                    <td className="mapu-table-td">
                      <div className="font-semibold text-xs text-mapu-navy flex items-center gap-1.5">
                        <Database className="w-3.5 h-3.5 shrink-0" />
                        <span>{d.name}</span>
                      </div>
                      <div className="font-mono text-[10px] text-mapu-muted mt-0.5">{d.table}</div>
                      {d.warnings.length > 0 && (
                        <ul className="mt-1.5 space-y-0.5 text-[11px] text-mapu-gold-text">
                          {d.warnings.map((w, i) => (
                            <li key={i}>• {w}</li>
                          ))}
                        </ul>
                      )}
                    </td>
                    <td className="mapu-table-td text-xs capitalize">{d.geographic_level}</td>
                    <td className="mapu-table-td font-mono text-xs">{d.record_count.toLocaleString()}</td>
                    <td className="mapu-table-td">
                      <StatusPill
                        label={d.status.replace(/_/g, ' ')}
                        tone={
                          d.status === 'available'
                            ? 'emerald'
                            : d.status === 'partial'
                              ? 'gold'
                              : 'slate'
                        }
                      />
                    </td>
                    <td className="mapu-table-td">
                      <StatusPill
                        label={d.verification_status.replace(/_/g, ' ')}
                        tone={d.verification_status === 'verified' ? 'emerald' : 'navy'}
                      />
                    </td>
                    <td className="mapu-table-td text-[11px]">
                      <div>{d.provenance.authority || '—'}</div>
                      {d.provenance.revision && (
                        <div className="text-mapu-muted">{d.provenance.revision}</div>
                      )}
                      {d.provenance.source_sha256[0] && (
                        <code className="text-[10px] text-mapu-muted">
                          sha256:{d.provenance.source_sha256[0].slice(0, 12)}
                        </code>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {sources && (
            <div className="px-4 py-2.5 border-t border-mapu-border bg-mapu-canvas/40 text-[11px] text-mapu-muted">
              Click any dataset row to inspect schema and lineage · {sources.freshness_policy}
            </div>
          )}
        </section>
      ) : tab === 'booths' ? (
        <section className="mapu-panel overflow-hidden">
          <div className="px-4 py-3 border-b border-mapu-border bg-mapu-canvas/50 flex flex-wrap items-center justify-between gap-2">
            <div className="relative w-full sm:w-72">
              <Search className="w-3.5 h-3.5 text-mapu-muted absolute left-2.5 top-1/2 -translate-y-1/2" />
              <input
                type="search"
                value={search}
                onChange={(e) => {
                  setOffset(0);
                  setSearch(e.target.value);
                }}
                placeholder="Search booth code or station name..."
                className="w-full h-8 pl-8 pr-3 rounded-md border border-mapu-border bg-white text-xs"
              />
            </div>
            <select
              value={verificationFilter}
              onChange={(e) => {
                setOffset(0);
                setVerificationFilter(e.target.value);
              }}
              className="h-8 rounded-md border border-mapu-border bg-white px-2.5 text-xs"
            >
              <option value="">All verification states</option>
              <option value="source_referenced">Source referenced</option>
              <option value="unreferenced">Unreferenced</option>
            </select>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-mapu-canvas/40 border-b border-mapu-border">
                  <th className="mapu-table-th">Booth Code</th>
                  <th className="mapu-table-th">Official Polling Station Name</th>
                  <th className="mapu-table-th">Constituency</th>
                  <th className="mapu-table-th">Verification</th>
                  <th className="mapu-table-th">Coordinates</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-mapu-border">
                {registry?.items.map((b) => (
                  <tr key={b.booth_id} className="hover:bg-mapu-canvas/30">
                    <td className="mapu-table-td font-mono text-xs font-bold text-mapu-navy">
                      {b.code}
                    </td>
                    <td className="mapu-table-td text-xs">{b.display_name}</td>
                    <td className="mapu-table-td font-mono text-[11px] text-mapu-muted">
                      {b.constituency_code}
                    </td>
                    <td className="mapu-table-td">
                      <StatusPill
                        label={b.verification_status === 'source_referenced' ? 'Sourced' : 'Unreferenced'}
                        tone={b.verification_status === 'source_referenced' ? 'emerald' : 'gold'}
                      />
                    </td>
                    <td className="mapu-table-td">
                      <StatusPill label={b.coordinate_status} tone="slate" />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {registry && (
            <div className="px-4 py-2.5 border-t border-mapu-border flex items-center justify-between text-xs text-mapu-muted">
              <span>
                Showing {registry.items.length} of {registry.total}
              </span>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={offset === 0}
                  onClick={() => setOffset(Math.max(0, offset - 25))}
                  className="px-2.5 py-1 rounded border border-mapu-border bg-white disabled:opacity-40"
                >
                  Previous
                </button>
                <button
                  type="button"
                  disabled={offset + 25 >= registry.total}
                  onClick={() => setOffset(offset + 25)}
                  className="px-2.5 py-1 rounded border border-mapu-border bg-white disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </section>
      ) : tab === 'import_centre' ? (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <form onSubmit={handleValidateImport} className="mapu-panel p-5 space-y-4">
            <div className="flex items-center justify-between gap-2">
              <div className="text-sm font-bold text-mapu-navy inline-flex items-center gap-1.5">
                <Upload className="w-4 h-4" />
                <span>Stage & Validate Non-Identifying Dataset</span>
              </div>
              <StatusPill label="Zero-PII Enforced" tone="emerald" />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <label className="space-y-1">
                <span className="font-semibold text-mapu-navy">Dataset Type</span>
                <select
                  value={impDataset}
                  onChange={(e) => setImpDataset(e.target.value as ImportDatasetType)}
                  className="w-full h-9 rounded-md border border-mapu-border bg-white px-2.5"
                >
                  <option value="elector_summary">Aggregate Elector Summary</option>
                  <option value="booth_registry">Polling-Station Booth Registry</option>
                </select>
              </label>

              <label className="space-y-1">
                <span className="font-semibold text-mapu-navy">Target Constituency</span>
                <select
                  value={impConstId}
                  onChange={(e) => setImpConstId(e.target.value)}
                  className="w-full h-9 rounded-md border border-mapu-border bg-white px-2.5"
                >
                  {constituencies.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.code} — {c.name}
                    </option>
                  ))}
                </select>
              </label>

              <label className="space-y-1">
                <span className="font-semibold text-mapu-navy">Source Authority</span>
                <input
                  required
                  value={impAuthority}
                  onChange={(e) => setImpAuthority(e.target.value)}
                  className="w-full h-9 rounded-md border border-mapu-border px-2.5"
                />
              </label>

              <label className="space-y-1">
                <span className="font-semibold text-mapu-navy">Source Revision</span>
                <input
                  required
                  value={impRevision}
                  onChange={(e) => setImpRevision(e.target.value)}
                  className="w-full h-9 rounded-md border border-mapu-border px-2.5"
                />
              </label>

              <label className="space-y-1">
                <span className="font-semibold text-mapu-navy">Source URL</span>
                <input
                  value={impSourceUrl}
                  onChange={(e) => setImpSourceUrl(e.target.value)}
                  className="w-full h-9 rounded-md border border-mapu-border px-2.5"
                />
              </label>

              <label className="space-y-1">
                <span className="font-semibold text-mapu-navy">Format</span>
                <select
                  value={impFormat}
                  onChange={(e) => setImpFormat(e.target.value as 'csv' | 'json')}
                  className="w-full h-9 rounded-md border border-mapu-border bg-white px-2.5"
                >
                  <option value="csv">CSV</option>
                  <option value="json">JSON</option>
                </select>
              </label>
            </div>

            <div className="space-y-1.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-mapu-navy">Upload File or Paste Payload</span>
                <input
                  type="file"
                  accept=".csv,.json,text/csv,application/json"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (!f) return;
                    setImpFilename(f.name);
                    setImpFormat(f.name.toLowerCase().endsWith('.json') ? 'json' : 'csv');
                    const r = new FileReader();
                    r.onload = () => setImpContent(String(r.result || ''));
                    r.readAsText(f);
                  }}
                  className="text-[11px] text-mapu-muted"
                />
              </div>
              <textarea
                rows={5}
                value={impContent}
                onChange={(e) => setImpContent(e.target.value)}
                placeholder={
                  impDataset === 'elector_summary'
                    ? 'roll_year,roll_type,male_electors,female_electors,third_gender_electors,total_electors\n2027,draft,16256,16666,0,32922'
                    : 'booth_code,polling_station_name\nAC01-001,Government Primary School, Tiracol'
                }
                className="w-full rounded-md border border-mapu-border p-2.5 font-mono text-[11px]"
              />
            </div>

            <button
              type="submit"
              disabled={importBusy || !impContent.trim()}
              className="h-9 px-4 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary disabled:opacity-50"
            >
              {importBusy ? 'Validating...' : 'Validate & Stage Batch'}
            </button>
          </form>

          {/* Live Validation & Approval Card */}
          <section className="mapu-panel p-5 space-y-4">
            <div className="text-sm font-bold text-mapu-navy">
              Validation Report & Transactional Approval
            </div>
            {!stagedBatch ? (
              <p className="text-xs text-mapu-muted leading-relaxed">
                Submit a non-identifying CSV or JSON dataset on the left. The FastAPI backend will
                verify schema integrity, arithmetic (`male + female + third_gender = total`),
                duplicate keys, and enforce the zero-PII boundary before staging the batch for
                administrator approval.
              </p>
            ) : (
              <div className="space-y-3 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono font-bold text-mapu-navy">{stagedBatch.filename}</span>
                  <StatusPill
                    label={stagedBatch.status.replace(/_/g, ' ')}
                    tone={
                      stagedBatch.status === 'COMPLETED'
                        ? 'emerald'
                        : stagedBatch.status === 'READY_FOR_APPROVAL'
                          ? 'gold'
                          : 'red'
                    }
                  />
                </div>
                <div className="grid grid-cols-3 gap-2">
                  <div className="rounded border border-mapu-border bg-mapu-canvas/50 p-2.5">
                    <div className="text-[10px] text-mapu-muted">Received</div>
                    <div className="font-mono text-base font-bold text-mapu-navy">
                      {stagedBatch.rows_received}
                    </div>
                  </div>
                  <div className="rounded border border-mapu-border bg-mapu-canvas/50 p-2.5">
                    <div className="text-[10px] text-mapu-muted">Accepted</div>
                    <div className="font-mono text-base font-bold text-emerald-700">
                      {stagedBatch.rows_accepted}
                    </div>
                  </div>
                  <div className="rounded border border-mapu-border bg-mapu-canvas/50 p-2.5">
                    <div className="text-[10px] text-mapu-muted">Rejected</div>
                    <div className="font-mono text-base font-bold text-mapu-red">
                      {stagedBatch.rows_rejected}
                    </div>
                  </div>
                </div>
                {stagedBatch.validation_errors.length > 0 && (
                  <div className="rounded border border-mapu-red/30 bg-red-50 p-3 space-y-1 text-[11px] text-mapu-red">
                    <div className="font-bold inline-flex items-center gap-1">
                      <ShieldAlert className="w-3.5 h-3.5" />
                      <span>Validation Errors</span>
                    </div>
                    {stagedBatch.validation_errors.map((e, idx) => (
                      <div key={idx}>• {e}</div>
                    ))}
                  </div>
                )}
                {stagedBatch.reconciliation_note && (
                  <p className="text-[11px] text-mapu-muted">{stagedBatch.reconciliation_note}</p>
                )}
                {stagedBatch.status === 'READY_FOR_APPROVAL' && isAdmin && (
                  <div className="flex gap-2 pt-2">
                    <button
                      type="button"
                      disabled={importBusy}
                      onClick={() => handleCommitBatch(stagedBatch.id)}
                      className="h-9 inline-flex items-center gap-1.5 px-4 rounded-md bg-emerald-700 text-white text-xs font-semibold hover:bg-emerald-800 disabled:opacity-50"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      <span>Approve & Commit Transaction</span>
                    </button>
                    <button
                      type="button"
                      disabled={importBusy}
                      onClick={() => handleRollbackBatch(stagedBatch.id)}
                      className="h-9 inline-flex items-center gap-1.5 px-3 rounded-md border border-mapu-border bg-white text-xs font-semibold text-mapu-text hover:bg-mapu-canvas"
                    >
                      <RotateCcw className="w-3.5 h-3.5" />
                      <span>Discard</span>
                    </button>
                  </div>
                )}
              </div>
            )}
          </section>
        </div>
      ) : (
        <section className="mapu-panel overflow-hidden">
          <div className="px-4 py-3 border-b border-mapu-border bg-mapu-canvas/50 flex items-center justify-between">
            <div className="text-sm font-bold text-mapu-navy inline-flex items-center gap-1.5">
              <History className="w-4 h-4" />
              <span>PostgreSQL Import Batch Ledger</span>
            </div>
            <span className="font-mono text-[11px] text-mapu-muted">
              {importsList?.total ?? 0} batch(es)
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-mapu-canvas/40 border-b border-mapu-border">
                  <th className="mapu-table-th">Dataset / File</th>
                  <th className="mapu-table-th">Revision & Authority</th>
                  <th className="mapu-table-th">Accepted / Received</th>
                  <th className="mapu-table-th">Status</th>
                  <th className="mapu-table-th">Timestamp</th>
                  <th className="mapu-table-th">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-mapu-border">
                {importsList?.items.map((b) => (
                  <tr
                    key={b.id}
                    onClick={() => setSelectedBatch(b)}
                    className="hover:bg-mapu-tint/40 cursor-pointer"
                  >
                    <td className="mapu-table-td text-xs">
                      <div className="font-semibold text-mapu-navy">{b.dataset_type}</div>
                      <div className="font-mono text-[10px] text-mapu-muted">{b.filename}</div>
                    </td>
                    <td className="mapu-table-td text-xs">
                      <div>{b.source_revision}</div>
                      <div className="text-[11px] text-mapu-muted">{b.source_authority}</div>
                    </td>
                    <td className="mapu-table-td font-mono text-xs">
                      {b.rows_accepted} / {b.rows_received}
                    </td>
                    <td className="mapu-table-td">
                      <StatusPill
                        label={b.status.replace(/_/g, ' ')}
                        tone={
                          b.status === 'COMPLETED'
                            ? 'emerald'
                            : b.status === 'READY_FOR_APPROVAL'
                              ? 'gold'
                              : b.status === 'ROLLED_BACK'
                                ? 'slate'
                                : 'red'
                        }
                      />
                    </td>
                    <td className="mapu-table-td font-mono text-[11px] text-mapu-muted">
                      {new Date(b.created_at).toLocaleString()}
                    </td>
                    <td className="mapu-table-td" onClick={(e) => e.stopPropagation()}>
                      {isAdmin && b.status === 'READY_FOR_APPROVAL' && (
                        <button
                          type="button"
                          onClick={() => handleCommitBatch(b.id)}
                          className="text-xs font-semibold text-emerald-700 hover:underline mr-2"
                        >
                          Commit
                        </button>
                      )}
                      {isAdmin && b.status !== 'ROLLED_BACK' && (
                        <button
                          type="button"
                          onClick={() => handleRollbackBatch(b.id)}
                          className="text-xs font-semibold text-mapu-red hover:underline"
                        >
                          Rollback
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* Dataset Detail & Provenance Lineage Drawer */}
      <SlideOverDrawer
        open={Boolean(selectedDataset)}
        onClose={() => setSelectedDataset(null)}
        title={selectedDataset?.name || ''}
        subtitle={selectedDataset ? `Table: ${selectedDataset.table}` : undefined}
        widthClass="max-w-xl"
      >
        {selectedDataset && (
          <div className="space-y-4">
            <SourceProvenanceBar
              authority={selectedDataset.provenance.authority}
              revision={selectedDataset.provenance.revision}
              sha256={selectedDataset.provenance.source_sha256[0]}
              verificationState={
                selectedDataset.verification_status === 'verified'
                  ? 'verified'
                  : selectedDataset.verification_status === 'source_referenced'
                    ? 'source_referenced'
                    : 'provisional'
              }
            />
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded border border-mapu-border bg-mapu-canvas/50 p-3">
                <div className="text-[10px] uppercase text-mapu-muted">Record Count</div>
                <div className="font-mono text-lg font-bold text-mapu-navy">
                  {selectedDataset.record_count.toLocaleString()}
                </div>
              </div>
              <div className="rounded border border-mapu-border bg-mapu-canvas/50 p-3">
                <div className="text-[10px] uppercase text-mapu-muted">Geographic Level</div>
                <div className="text-sm font-bold text-mapu-navy capitalize mt-0.5">
                  {selectedDataset.geographic_level}
                </div>
              </div>
            </div>
            <div className="space-y-2">
              <div className="text-xs font-bold text-mapu-navy inline-flex items-center gap-1.5">
                <GitBranch className="w-3.5 h-3.5" />
                <span>Data Lineage</span>
              </div>
              <div className="rounded-md border border-mapu-border bg-mapu-canvas/50 p-3 text-xs space-y-1.5">
                <div className="flex items-center gap-2">
                  <DataQualityBadge state="source_referenced" label="1. Source" />
                  <span className="truncate text-mapu-text">
                    {selectedDataset.provenance.source_urls[0] || 'Internal platform'}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <DataQualityBadge state="available" label="2. Pipeline" />
                  <span className="font-mono text-[11px] text-mapu-text">
                    import_batches (zero-PII validated, idempotent)
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <DataQualityBadge state="available" label="3. PostgreSQL" />
                  <span className="font-mono text-[11px] text-mapu-text">
                    public.{selectedDataset.table}
                  </span>
                </div>
              </div>
            </div>
          </div>
        )}
      </SlideOverDrawer>

      {/* Import Batch Reconciliation Drawer */}
      <SlideOverDrawer
        open={Boolean(selectedBatch)}
        onClose={() => setSelectedBatch(null)}
        title={selectedBatch ? `Import Batch · ${selectedBatch.dataset_type}` : ''}
        subtitle={selectedBatch?.filename}
      >
        {selectedBatch && (
          <div className="space-y-3 text-xs">
            <SourceProvenanceBar
              authority={selectedBatch.source_authority}
              revision={selectedBatch.source_revision}
              sha256={selectedBatch.source_sha256}
              verificationState={
                selectedBatch.status === 'COMPLETED'
                  ? 'completed'
                  : selectedBatch.status === 'READY_FOR_APPROVAL'
                    ? 'pending'
                    : 'failed'
              }
            />
            <div className="rounded border border-mapu-border bg-mapu-canvas/50 p-3 space-y-1">
              <div className="font-semibold text-mapu-navy">Reconciliation Note</div>
              <p className="text-mapu-text">{selectedBatch.reconciliation_note || '—'}</p>
            </div>
            <div className="font-mono text-[10px] text-mapu-muted break-all">
              Batch ID: {selectedBatch.id}
            </div>
          </div>
        )}
      </SlideOverDrawer>
    </div>
  );
}
