'use client';

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Eye,
  FileCheck2,
  FolderKanban,
  MapPin,
  RefreshCw,
  Search,
  ShieldCheck,
  X,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiRequest, ApiError } from '../api/client';
import { useLocale } from '../i18n';
import {
  KpiTile,
  PageHeader,
  SkeletonBlock,
  SlideOverDrawer,
  StatusPill,
  TableSkeleton,
} from '../components/ui/EnterprisePrimitives';
import type {
  Booth,
  Constituency,
  OperationsSubmissionDetail,
  OperationsSubmissionItem,
  OperationsSubmissionList,
  OperationsSummary,
  SurveyVersionSummary,
} from '../types';

const PAGE_SIZE = 20;

function formatPct(pct: number | null): string {
  return pct === null ? 'N/A (0 denom)' : `${pct.toFixed(1)}%`;
}

function formatDateTime(iso: string | null): string {
  if (!iso) return '—';
  return new Date(iso).toLocaleString();
}

export function AdminSurveyOperationsPage() {
  const { t } = useLocale();

  // Filter options from server
  const [constituencies, setConstituencies] = useState<Constituency[]>([]);
  const [booths, setBooths] = useState<Booth[]>([]);
  const [questionnaires, setQuestionnaires] = useState<SurveyVersionSummary[]>([]);

  // Active backend filters
  const [constituencyId, setConstituencyId] = useState('');
  const [boothId, setBoothId] = useState('');
  const [questionnaireCode, setQuestionnaireCode] = useState('');
  const [surveyVersionId, setSurveyVersionId] = useState('');
  const [visitStage, setVisitStage] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [searchInput, setSearchInput] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [page, setPage] = useState(0);

  // Live PostgreSQL payloads
  const [summary, setSummary] = useState<OperationsSummary | null>(null);
  const [submissions, setSubmissions] = useState<OperationsSubmissionList | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Submission Detail Drawer
  const [selectedVisitId, setSelectedVisitId] = useState<string | null>(null);
  const [detail, setDetail] = useState<OperationsSubmissionDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      apiRequest<Constituency[]>('/constituencies'),
      apiRequest<Booth[]>('/booths'),
      apiRequest<SurveyVersionSummary[]>('/questionnaires'),
    ])
      .then(([cRes, bRes, qRes]) => {
        setConstituencies(cRes);
        setBooths(bRes);
        setQuestionnaires(qRes);
      })
      .catch(() => {
        // Handled cleanly in primary fetch
      });
  }, []);

  const filteredBooths = useMemo(() => {
    if (!constituencyId) return booths;
    return booths.filter((b) => b.constituency_id === constituencyId);
  }, [booths, constituencyId]);

  const uniqueQuestionnaireCodes = useMemo(() => {
    const map = new Map<string, string>();
    for (const q of questionnaires) {
      if (!map.has(q.code)) map.set(q.code, q.title);
    }
    return Array.from(map.entries());
  }, [questionnaires]);

  const filteredVersions = useMemo(() => {
    if (!questionnaireCode) return questionnaires;
    return questionnaires.filter((q) => q.code === questionnaireCode);
  }, [questionnaires, questionnaireCode]);

  const buildFilterParams = useCallback(() => {
    const params = new URLSearchParams();
    if (constituencyId) params.set('constituency_id', constituencyId);
    if (boothId) params.set('booth_id', boothId);
    if (questionnaireCode) params.set('questionnaire_code', questionnaireCode);
    if (surveyVersionId) params.set('survey_version_id', surveyVersionId);
    if (visitStage) params.set('visit_stage', visitStage);
    if (statusFilter) params.set('status', statusFilter);
    if (dateFrom) params.set('date_from', dateFrom);
    if (dateTo) params.set('date_to', dateTo);
    return params;
  }, [constituencyId, boothId, questionnaireCode, surveyVersionId, visitStage, statusFilter, dateFrom, dateTo]);

  const loadOperations = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const baseParams = buildFilterParams();
      const listParams = new URLSearchParams(baseParams);
      if (searchQuery.trim()) listParams.set('q', searchQuery.trim());
      listParams.set('limit', String(PAGE_SIZE));
      listParams.set('offset', String(page * PAGE_SIZE));

      const [sumRes, listRes] = await Promise.all([
        apiRequest<OperationsSummary>(`/operations/summary?${baseParams.toString()}`),
        apiRequest<OperationsSubmissionList>(`/operations/submissions?${listParams.toString()}`),
      ]);
      setSummary(sumRes);
      setSubmissions(listRes);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Failed to load PostgreSQL survey operations telemetry.'
      );
    } finally {
      setLoading(false);
    }
  }, [buildFilterParams, searchQuery, page]);

  useEffect(() => {
    loadOperations();
  }, [loadOperations]);

  const openSubmissionDetail = useCallback(async (visitId: string) => {
    setSelectedVisitId(visitId);
    setDetail(null);
    setDetailError(null);
    setDetailLoading(true);
    try {
      const res = await apiRequest<OperationsSubmissionDetail>(
        `/operations/submissions/${visitId}`
      );
      setDetail(res);
    } catch (err) {
      setDetailError(
        err instanceof ApiError ? err.message : 'Unable to load submission detail.'
      );
    } finally {
      setDetailLoading(false);
    }
  }, []);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(0);
    setSearchQuery(searchInput);
  };

  const resetFilters = () => {
    setConstituencyId('');
    setBoothId('');
    setQuestionnaireCode('');
    setSurveyVersionId('');
    setVisitStage('');
    setStatusFilter('');
    setDateFrom('');
    setDateTo('');
    setSearchInput('');
    setSearchQuery('');
    setPage(0);
  };

  const hasActiveFilters = Boolean(
    constituencyId ||
      boothId ||
      questionnaireCode ||
      surveyVersionId ||
      visitStage ||
      statusFilter ||
      dateFrom ||
      dateTo ||
      searchQuery
  );

  const totalPages = submissions ? Math.max(1, Math.ceil(submissions.total / PAGE_SIZE)) : 1;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Live PostgreSQL Field-to-Admin Operations"
        title={t('nav.surveyOperations')}
        subtitle="Real-time operational visibility across published questionnaires, voluntary consent dispositions, Visit 1 / Visit 2 workflows, and committed non-identifying submissions."
        actions={
          <>
            <Link
              href="/admin/operations/booths"
              className="h-9 inline-flex items-center gap-1.5 px-3 rounded-md border border-mapu-navy/30 bg-mapu-navy/5 text-xs font-semibold text-mapu-navy hover:bg-mapu-navy/10"
            >
              <MapPin className="w-3.5 h-3.5" />
              <span>Booth Operations (48)</span>
            </Link>
            <Link
              href="/coordinator"
              className="h-9 inline-flex items-center gap-1.5 px-3 rounded-md border border-mapu-border bg-white text-xs font-semibold text-mapu-navy hover:bg-mapu-canvas"
            >
              <FolderKanban className="w-3.5 h-3.5" />
              <span>Assignments</span>
            </Link>
            <button
              type="button"
              onClick={loadOperations}
              disabled={loading}
              className="h-9 inline-flex items-center gap-1.5 px-3.5 rounded-md bg-mapu-navy text-xs font-semibold text-white hover:bg-mapu-secondary disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              <span>{t('common.refresh')}</span>
            </button>
          </>
        }
      />

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-mapu-red/30 bg-red-50 px-4 py-3 text-xs text-mapu-red"
        >
          {error}
        </div>
      )}

      {/* A. Operations Overview KPI Strip */}
      {loading && !summary ? (
        <div className="grid grid-cols-2 lg:grid-cols-6 gap-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <SkeletonBlock key={i} className="h-24 w-full" />
          ))}
        </div>
      ) : summary ? (
        <>
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
            <KpiTile
              label="Published Surveys"
              value={summary.published_questionnaires_count}
              subtext={
                summary.published_questionnaires[0]
                  ? `${summary.published_questionnaires[0].code} v${summary.published_questionnaires[0].version_number}`
                  : 'None active'
              }
              accent="navy"
            />
            <KpiTile
              label="Assigned Visits"
              value={summary.total_assigned_visits}
              subtext={`${summary.pending_visits} open · ${summary.completed_assignments} done`}
              accent="navy"
            />
            <KpiTile
              label="Submitted Visits"
              value={summary.submitted_visits}
              subtext={`${summary.draft_visits} draft visit(s)`}
              accent="emerald"
            />
            <KpiTile
              label="Visit 1 Completion"
              value={`${summary.visit_1_submitted}/${summary.total_assigned_visits}`}
              subtext={formatPct(summary.visit_1_completion_pct)}
              ringPct={summary.visit_1_completion_pct}
              ringColor="#0B1F49"
              accent="navy"
            />
            <KpiTile
              label="Visit 2 Completion"
              value={`${summary.visit_2_submitted}/${summary.total_assigned_visits}`}
              subtext={formatPct(summary.visit_2_completion_pct)}
              ringPct={summary.visit_2_completion_pct}
              ringColor="#059669"
              accent="emerald"
            />
            <KpiTile
              label="Submitted Responses"
              value={summary.submitted_responses}
              subtext={`${summary.draft_responses} draft item(s)`}
              accent="gold"
            />
          </div>

          {/* D. Operational Monitoring & Consent Aggregates */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            {/* Assignment & Visit Workflow Monitoring */}
            <div className="lg:col-span-5 mapu-panel p-4 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-xs font-bold text-mapu-navy uppercase tracking-wide">
                  <Activity className="w-3.5 h-3.5" />
                  <span>Workflow &amp; Assignment Monitoring</span>
                </div>
                <span className="text-[11px] font-mono text-mapu-muted">
                  Freshness: {summary.data_freshness_at ? formatDateTime(summary.data_freshness_at) : 'No records'}
                </span>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-center">
                <div className="rounded-md bg-mapu-canvas/70 border border-mapu-border p-2.5">
                  <div className="text-[10px] uppercase font-semibold text-mapu-muted">Pending</div>
                  <div className="text-lg font-extrabold text-mapu-navy tabular-nums">
                    {summary.pending_assignments}
                  </div>
                </div>
                <div className="rounded-md bg-mapu-canvas/70 border border-mapu-border p-2.5">
                  <div className="text-[10px] uppercase font-semibold text-mapu-muted">In Progress</div>
                  <div className="text-lg font-extrabold text-amber-700 tabular-nums">
                    {summary.in_progress_assignments}
                  </div>
                </div>
                <div className="rounded-md bg-mapu-canvas/70 border border-mapu-border p-2.5">
                  <div className="text-[10px] uppercase font-semibold text-mapu-muted">Completed</div>
                  <div className="text-lg font-extrabold text-emerald-700 tabular-nums">
                    {summary.completed_assignments}
                  </div>
                </div>
                <div className="rounded-md bg-mapu-canvas/70 border border-mapu-border p-2.5">
                  <div className="text-[10px] uppercase font-semibold text-mapu-muted">Rejected (30d)</div>
                  <div className="text-lg font-extrabold text-mapu-red tabular-nums">
                    {summary.failed_or_rejected_events_30d}
                  </div>
                </div>
              </div>
            </div>

            {/* Voluntary Consent Aggregates */}
            <div className="lg:col-span-4 mapu-panel p-4 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-xs font-bold text-mapu-navy uppercase tracking-wide">
                  <ShieldCheck className="w-3.5 h-3.5" />
                  <span>Voluntary Consent Dispositions</span>
                </div>
                <StatusPill
                  label={
                    summary.consent_total > 0
                      ? `${formatPct(summary.consent_acceptance_pct)} granted`
                      : 'No dispositions'
                  }
                  tone={summary.consent_total > 0 ? 'emerald' : 'slate'}
                />
              </div>
              <div className="grid grid-cols-3 gap-2 text-center">
                <div className="rounded-md bg-emerald-50/70 border border-emerald-200 p-2.5">
                  <div className="text-[10px] uppercase font-semibold text-emerald-800">Granted</div>
                  <div className="text-lg font-extrabold text-emerald-700 tabular-nums">
                    {summary.consent_granted}
                  </div>
                </div>
                <div className="rounded-md bg-slate-50 border border-mapu-border p-2.5">
                  <div className="text-[10px] uppercase font-semibold text-mapu-muted">Declined</div>
                  <div className="text-lg font-extrabold text-mapu-text tabular-nums">
                    {summary.consent_declined}
                  </div>
                </div>
                <div className="rounded-md bg-mapu-canvas/70 border border-mapu-border p-2.5">
                  <div className="text-[10px] uppercase font-semibold text-mapu-muted">Total</div>
                  <div className="text-lg font-extrabold text-mapu-navy tabular-nums">
                    {summary.consent_total}
                  </div>
                </div>
              </div>
            </div>

            {/* Active Published Questionnaires & Warnings */}
            <div className="lg:col-span-3 mapu-panel p-4 space-y-2.5">
              <div className="flex items-center gap-2 text-xs font-bold text-mapu-navy uppercase tracking-wide">
                <FileCheck2 className="w-3.5 h-3.5" />
                <span>Data Quality &amp; Warnings</span>
              </div>
              {summary.data_quality_warnings.length === 0 ? (
                <div className="flex items-center gap-2 text-xs text-emerald-700 py-2">
                  <CheckCircle2 className="w-4 h-4 shrink-0" />
                  <span>All operational checks healthy.</span>
                </div>
              ) : (
                <ul className="space-y-1.5 text-[11px] text-amber-900">
                  {summary.data_quality_warnings.map((w, idx) => (
                    <li
                      key={idx}
                      className="flex items-start gap-1.5 rounded bg-amber-50 border border-amber-200/80 px-2.5 py-1.5"
                    >
                      <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5 text-amber-700" />
                      <span>{w}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          {/* Booth-Level Anonymous Interview Aggregates & Chart */}
          {summary.booth_aggregates && summary.booth_aggregates.length > 0 && (
            <section className="mapu-panel p-4 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-xs font-bold text-mapu-navy uppercase tracking-wide">
                  <MapPin className="w-3.5 h-3.5" />
                  <span>Booth-Level Anonymous Interview Aggregates</span>
                </div>
                <span className="text-[11px] text-mapu-muted">
                  {summary.booth_aggregates.length} active booth(s) · zero personal voter records
                </span>
              </div>
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-center">
                <div className="lg:col-span-6 h-52">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={summary.booth_aggregates}
                      margin={{ top: 8, right: 16, left: 0, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E7EF" vertical={false} />
                      <XAxis dataKey="booth_code" tick={{ fontSize: 11, fill: '#172033' }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#667085' }} />
                      <Tooltip
                        contentStyle={{
                          borderRadius: '8px',
                          border: '1px solid #E2E7EF',
                          fontSize: '12px',
                        }}
                      />
                      <Legend wrapperStyle={{ fontSize: '11px' }} />
                      <Bar dataKey="total_assigned" name="Interviews" fill="#0B1F49" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="submitted_visits" name="Submitted" fill="#059669" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="consent_declined" name="Declined" fill="#D4B875" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
                <div className="lg:col-span-6 overflow-x-auto">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead>
                      <tr className="border-b border-mapu-border text-[10px] uppercase text-mapu-muted">
                        <th className="py-2 pr-2">Booth</th>
                        <th className="py-2 px-2 text-right">Interviews</th>
                        <th className="py-2 px-2 text-right">Submitted</th>
                        <th className="py-2 px-2 text-right">Consent (G/D)</th>
                        <th className="py-2 pl-2 text-right">Responses</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-mapu-border">
                      {summary.booth_aggregates.map((b) => (
                        <tr
                          key={b.booth_id}
                          onClick={() => {
                            setBoothId(boothId === b.booth_id ? '' : b.booth_id);
                            setPage(0);
                          }}
                          className={`cursor-pointer hover:bg-mapu-tint/40 ${
                            boothId === b.booth_id ? 'bg-mapu-tint/60' : ''
                          }`}
                        >
                          <td className="py-2 pr-2">
                            <div className="font-mono font-bold text-mapu-navy">{b.booth_code}</div>
                            <div className="text-[10px] text-mapu-muted truncate max-w-[160px]">
                              {b.booth_name}
                            </div>
                          </td>
                          <td className="py-2 px-2 text-right font-mono tabular-nums">
                            {b.total_assigned}
                          </td>
                          <td className="py-2 px-2 text-right font-mono tabular-nums text-emerald-700 font-semibold">
                            {b.submitted_visits}
                          </td>
                          <td className="py-2 px-2 text-right font-mono tabular-nums">
                            {b.consent_granted}/{b.consent_declined}
                          </td>
                          <td className="py-2 pl-2 text-right font-mono tabular-nums">
                            {b.submitted_responses}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </section>
          )}
        </>
      ) : null}

      {/* E. Backend-Driven Filter Bar */}
      <div className="mapu-panel p-4 space-y-3">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
          <div>
            <label htmlFor="ops-constituency" className="block text-[10px] font-semibold uppercase text-mapu-muted">
              Constituency
            </label>
            <select
              id="ops-constituency"
              value={constituencyId}
              onChange={(e) => {
                setConstituencyId(e.target.value);
                setBoothId('');
                setPage(0);
              }}
              className="mt-1 w-full h-9 rounded-md border border-mapu-border bg-white px-2 text-xs"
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
            <label htmlFor="ops-booth" className="block text-[10px] font-semibold uppercase text-mapu-muted">
              Booth
            </label>
            <select
              id="ops-booth"
              value={boothId}
              onChange={(e) => {
                setBoothId(e.target.value);
                setPage(0);
              }}
              className="mt-1 w-full h-9 rounded-md border border-mapu-border bg-white px-2 text-xs"
            >
              <option value="">All authorised booths</option>
              {filteredBooths.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.code} — {b.display_name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="ops-qcode" className="block text-[10px] font-semibold uppercase text-mapu-muted">
              Questionnaire
            </label>
            <select
              id="ops-qcode"
              value={questionnaireCode}
              onChange={(e) => {
                setQuestionnaireCode(e.target.value);
                setSurveyVersionId('');
                setPage(0);
              }}
              className="mt-1 w-full h-9 rounded-md border border-mapu-border bg-white px-2 text-xs"
            >
              <option value="">All questionnaires</option>
              {uniqueQuestionnaireCodes.map(([code, title]) => (
                <option key={code} value={code}>
                  {code} — {title}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="ops-version" className="block text-[10px] font-semibold uppercase text-mapu-muted">
              Survey Version
            </label>
            <select
              id="ops-version"
              value={surveyVersionId}
              onChange={(e) => {
                setSurveyVersionId(e.target.value);
                setPage(0);
              }}
              className="mt-1 w-full h-9 rounded-md border border-mapu-border bg-white px-2 text-xs"
            >
              <option value="">All versions</option>
              {filteredVersions.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.code} v{v.version_number} ({v.status})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="ops-stage" className="block text-[10px] font-semibold uppercase text-mapu-muted">
              Visit Stage
            </label>
            <select
              id="ops-stage"
              value={visitStage}
              onChange={(e) => {
                setVisitStage(e.target.value);
                setPage(0);
              }}
              className="mt-1 w-full h-9 rounded-md border border-mapu-border bg-white px-2 text-xs"
            >
              <option value="">All visits</option>
              <option value="1">Visit 1</option>
              <option value="2">Visit 2</option>
            </select>
          </div>

          <div>
            <label htmlFor="ops-status" className="block text-[10px] font-semibold uppercase text-mapu-muted">
              Submission Status
            </label>
            <select
              id="ops-status"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setPage(0);
              }}
              className="mt-1 w-full h-9 rounded-md border border-mapu-border bg-white px-2 text-xs"
            >
              <option value="">All statuses</option>
              <option value="submitted">Submitted</option>
              <option value="draft">Draft</option>
            </select>
          </div>

          <div>
            <label htmlFor="ops-from" className="block text-[10px] font-semibold uppercase text-mapu-muted">
              Date From
            </label>
            <input
              id="ops-from"
              type="date"
              value={dateFrom}
              onChange={(e) => {
                setDateFrom(e.target.value);
                setPage(0);
              }}
              className="mt-1 w-full h-9 rounded-md border border-mapu-border bg-white px-2 text-xs"
            />
          </div>

          <div>
            <label htmlFor="ops-to" className="block text-[10px] font-semibold uppercase text-mapu-muted">
              Date To
            </label>
            <input
              id="ops-to"
              type="date"
              value={dateTo}
              onChange={(e) => {
                setDateTo(e.target.value);
                setPage(0);
              }}
              className="mt-1 w-full h-9 rounded-md border border-mapu-border bg-white px-2 text-xs"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
          <form onSubmit={handleSearchSubmit} className="flex items-center gap-2 flex-1 max-w-md">
            <div className="relative flex-1">
              <Search className="w-3.5 h-3.5 text-mapu-muted absolute left-2.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search reference code, booth, or questionnaire..."
                className="w-full h-9 pl-8 pr-3 rounded-md border border-mapu-border text-xs"
              />
            </div>
            <button
              type="submit"
              className="h-9 px-3 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary"
            >
              Search
            </button>
          </form>

          {hasActiveFilters && (
            <button
              type="button"
              onClick={resetFilters}
              className="h-8 inline-flex items-center gap-1 px-2.5 rounded-md border border-mapu-border text-xs font-semibold text-mapu-muted hover:text-mapu-navy"
            >
              <X className="w-3.5 h-3.5" />
              <span>Clear Filters</span>
            </button>
          )}
        </div>
      </div>

      {/* B. Paginated Submission Registry Table */}
      <section className="mapu-panel overflow-hidden">
        <div className="px-4 py-3 border-b border-mapu-border bg-mapu-canvas/50 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-bold text-mapu-navy">
              Submission Registry ({submissions?.total ?? 0})
            </h2>
            <p className="text-[11px] text-mapu-muted">
              Authorised non-identifying operational metadata only. Click any row to inspect answers, consent status, and audit trail.
            </p>
          </div>
          <span className="text-[11px] font-mono text-mapu-muted">
            Page {page + 1} of {totalPages}
          </span>
        </div>

        {loading ? (
          <div className="p-4">
            <TableSkeleton rows={5} cols={7} />
          </div>
        ) : !submissions || submissions.items.length === 0 ? (
          <div className="p-10 text-center space-y-2">
            <Clock className="w-7 h-7 text-mapu-muted mx-auto opacity-70" />
            <div className="text-sm font-semibold text-mapu-navy">
              No survey submissions found for the selected filters
            </div>
            <p className="text-xs text-mapu-muted max-w-md mx-auto">
              Committed visits from authorised field workers appear here immediately after PostgreSQL persistence.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-mapu-canvas/40 border-b border-mapu-border">
                  <th className="mapu-table-th">Submission Reference</th>
                  <th className="mapu-table-th">Questionnaire &amp; Version</th>
                  <th className="mapu-table-th">Visit</th>
                  <th className="mapu-table-th">Geographic Scope</th>
                  <th className="mapu-table-th">Submission Time</th>
                  <th className="mapu-table-th">Workflow</th>
                  <th className="mapu-table-th">Review Status</th>
                  <th className="mapu-table-th text-right">Detail</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-mapu-border text-xs">
                {submissions.items.map((item: OperationsSubmissionItem) => (
                  <tr
                    key={item.visit_id}
                    onClick={() => openSubmissionDetail(item.visit_id)}
                    className="hover:bg-mapu-tint/35 cursor-pointer transition-colors"
                  >
                    <td className="mapu-table-td">
                      {item.respondent_name ? (
                        <div className="font-semibold text-mapu-navy">{item.respondent_name}</div>
                      ) : item.elector_name ? (
                        <div className="font-semibold text-mapu-navy">{item.elector_name}</div>
                      ) : (
                        <div className="font-semibold text-mapu-muted">Anonymous respondent</div>
                      )}
                      <div className="flex items-center gap-1.5">
                        <span className="font-mono font-bold text-mapu-navy">
                          {item.reference_code}
                        </span>
                        {item.is_synthetic && (
                          <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 text-[9px] font-bold uppercase">
                            Synthetic
                          </span>
                        )}
                      </div>
                      <div className="text-[10px] text-mapu-muted truncate max-w-[200px]" title={item.short_address || undefined}>
                        {item.short_address ? item.short_address : `ID: ${item.visit_id.slice(0, 8)}…`}
                      </div>
                    </td>
                    <td className="mapu-table-td">
                      <div className="font-semibold text-mapu-text">{item.survey_title}</div>
                      <div className="text-[11px] font-mono text-mapu-muted">
                        {item.survey_code} v{item.survey_version_number}
                      </div>
                    </td>
                    <td className="mapu-table-td">
                      <StatusPill label={`Visit ${item.visit_number}`} tone="navy" showDot={false} />
                      <div className="text-[10px] text-mapu-muted mt-0.5">
                        {item.response_count} item(s)
                      </div>
                    </td>
                    <td className="mapu-table-td">
                      <div
                        className="font-semibold text-mapu-navy truncate max-w-[210px]"
                        title={`${item.constituency_code} · ${item.booth_code} — ${item.booth_name}`}
                      >
                        {item.booth_short || item.booth_code}
                      </div>
                      <div className="text-[11px] text-mapu-muted truncate max-w-[210px]">
                        {item.constituency_code}
                      </div>
                    </td>
                    <td className="mapu-table-td font-mono text-[11px] text-mapu-text">
                      {item.submitted_at
                        ? formatDateTime(item.submitted_at)
                        : `Saved ${formatDateTime(item.last_saved_at)}`}
                    </td>
                    <td className="mapu-table-td">
                      <StatusPill
                        label={item.status}
                        tone={item.status === 'submitted' ? 'emerald' : 'gold'}
                      />
                    </td>
                    <td className="mapu-table-td">
                      <StatusPill
                        label={item.review_status.replace(/_/g, ' ')}
                        tone={
                          item.review_status === 'verified_complete'
                            ? 'emerald'
                            : item.review_status === 'draft_in_progress'
                              ? 'slate'
                              : 'navy'
                        }
                      />
                    </td>
                    <td className="mapu-table-td text-right">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          openSubmissionDetail(item.visit_id);
                        }}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-mapu-border bg-white text-[11px] font-semibold text-mapu-navy hover:bg-mapu-tint"
                      >
                        <Eye className="w-3 h-3" />
                        <span>Inspect</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination Footer */}
        {submissions && submissions.total > PAGE_SIZE && (
          <div className="px-4 py-3 border-t border-mapu-border flex items-center justify-between text-xs">
            <span className="text-mapu-muted">
              Showing {page * PAGE_SIZE + 1}–{Math.min((page + 1) * PAGE_SIZE, submissions.total)} of{' '}
              {submissions.total}
            </span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                disabled={page === 0}
                onClick={() => setPage((p) => Math.max(0, p - 1))}
                className="h-8 px-2.5 rounded border border-mapu-border bg-white disabled:opacity-40 inline-flex items-center gap-1"
              >
                <ChevronLeft className="w-3.5 h-3.5" />
                Prev
              </button>
              <button
                type="button"
                disabled={(page + 1) * PAGE_SIZE >= submissions.total}
                onClick={() => setPage((p) => p + 1)}
                className="h-8 px-2.5 rounded border border-mapu-border bg-white disabled:opacity-40 inline-flex items-center gap-1"
              >
                Next
                <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        )}
      </section>

      {/* C. Submission Detail Drawer */}
      <SlideOverDrawer
        open={Boolean(selectedVisitId)}
        onClose={() => {
          setSelectedVisitId(null);
          setDetail(null);
        }}
        title={detail ? `Submission ${detail.reference_code}` : 'Submission Inspection'}
        subtitle={
          detail
            ? `${detail.survey_code} v${detail.survey_version_number} · Visit ${detail.visit_number} · ${detail.booth_code}`
            : 'Loading committed PostgreSQL record...'
        }
        widthClass="max-w-2xl"
      >
        {detailLoading ? (
          <div className="space-y-3">
            <SkeletonBlock className="h-24 w-full" />
            <SkeletonBlock className="h-40 w-full" />
            <SkeletonBlock className="h-32 w-full" />
          </div>
        ) : detailError ? (
          <div className="rounded-lg border border-mapu-red/30 bg-red-50 p-4 text-xs text-mapu-red">
            {detailError}
          </div>
        ) : detail ? (
          <div className="space-y-5 text-xs">
            {/* Operational Metadata Card */}
            <div className="rounded-lg border border-mapu-border bg-mapu-canvas/60 p-4 grid grid-cols-2 gap-3">
              <div>
                <div className="text-[10px] font-semibold uppercase text-mapu-muted">
                  Voter Name (separate consent)
                </div>
                <div className="font-semibold text-mapu-navy mt-0.5">
                  {detail.respondent_name || 'Not provided'}
                </div>
              </div>
              <div>
                <div className="text-[10px] font-semibold uppercase text-mapu-muted">
                  Submission Visit ID
                </div>
                <div className="font-mono text-mapu-navy mt-0.5 break-all">{detail.visit_id}</div>
              </div>
              <div>
                <div className="text-[10px] font-semibold uppercase text-mapu-muted">
                  Workflow &amp; Validation
                </div>
                <div className="flex flex-wrap gap-1.5 mt-1">
                  <StatusPill
                    label={detail.status}
                    tone={detail.status === 'submitted' ? 'emerald' : 'gold'}
                  />
                  <StatusPill
                    label={`${detail.validation_status.replace(/_/g, ' ')} (${detail.answered_count}/${detail.required_count})`}
                    tone={detail.validation_status === 'valid_complete' ? 'emerald' : 'slate'}
                  />
                  {detail.is_synthetic && <StatusPill label="Synthetic Test" tone="gold" />}
                </div>
              </div>
              <div>
                <div className="text-[10px] font-semibold uppercase text-mapu-muted">
                  Geographic Scope
                </div>
                <div className="font-semibold text-mapu-text mt-0.5">
                  {detail.constituency_code} ({detail.constituency_name})
                </div>
                <div className="text-[11px] text-mapu-muted">
                  {detail.booth_code} — {detail.booth_name}
                </div>
              </div>
              <div>
                <div className="text-[10px] font-semibold uppercase text-mapu-muted">
                  Consent Disposition
                </div>
                <div className="mt-0.5 flex items-center gap-1.5">
                  <StatusPill label={detail.consent_outcome} tone="emerald" />
                  <span className="font-mono text-[11px] text-mapu-muted">
                    {detail.consent_version}
                  </span>
                </div>
                <div className="text-[10px] text-mapu-muted mt-0.5">
                  Consented: {formatDateTime(detail.consented_at)}
                </div>
              </div>
              <div>
                <div className="text-[10px] font-semibold uppercase text-mapu-muted">
                  Questionnaire Version
                </div>
                <div className="font-semibold text-mapu-navy mt-0.5">
                  {detail.survey_code} v{detail.survey_version_number}
                </div>
                <div className="text-[11px] text-mapu-muted">{detail.survey_title}</div>
              </div>
              <div>
                <div className="text-[10px] font-semibold uppercase text-mapu-muted">
                  Submitted Timestamp
                </div>
                <div className="font-mono text-mapu-text mt-0.5">
                  {formatDateTime(detail.submitted_at)}
                </div>
                <div className="text-[10px] text-mapu-muted">
                  Version lock v{detail.version_lock} · Idempotency{' '}
                  {detail.idempotency_key_present ? 'verified' : 'none'}
                </div>
              </div>
            </div>

            {/* Permitted Structured Issue-Based Answers */}
            <div className="space-y-2.5">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-bold uppercase tracking-wide text-mapu-navy">
                  Permitted Non-Identifying Structured Responses
                </h3>
                <span className="text-[10px] text-mapu-muted">Zero PII / issue categories only</span>
              </div>
              <div className="space-y-2">
                {detail.answers.map((a) => (
                  <div
                    key={a.question_id}
                    className="rounded-lg border border-mapu-border bg-white p-3 space-y-1.5"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="font-semibold text-mapu-text">
                        {a.display_order}. {a.prompt_text}
                      </div>
                      <code className="text-[10px] text-mapu-muted shrink-0">{a.question_key}</code>
                    </div>
                    <div className="flex flex-wrap gap-1.5 pt-0.5">
                      {a.selected_option_labels.length > 0 ? (
                        a.selected_option_labels.map((lbl) => (
                          <span
                            key={lbl}
                            className="inline-flex items-center px-2 py-0.5 rounded bg-mapu-tint text-mapu-navy font-semibold text-[11px]"
                          >
                            {lbl}
                          </span>
                        ))
                      ) : a.yes_no_value !== null ? (
                        <StatusPill label={a.yes_no_value ? 'Yes' : 'No'} tone="navy" />
                      ) : a.numeric_value !== null ? (
                        <span className="font-mono font-bold text-mapu-navy">{a.numeric_value}</span>
                      ) : a.text_value ? (
                        <span className="text-mapu-text">{a.text_value}</span>
                      ) : (
                        <span className="text-mapu-muted italic">Not answered</span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Chronological Audit Trail */}
            <div className="space-y-2">
              <h3 className="text-xs font-bold uppercase tracking-wide text-mapu-navy">
                Append-Only Audit Trail ({detail.audit_history.length})
              </h3>
              {detail.audit_history.length === 0 ? (
                <div className="text-mapu-muted italic">No audit events recorded for this visit.</div>
              ) : (
                <div className="rounded-lg border border-mapu-border divide-y divide-mapu-border bg-white">
                  {detail.audit_history.map((ev) => (
                    <div key={ev.id} className="px-3 py-2 flex items-center justify-between gap-2">
                      <div className="min-w-0">
                        <div className="font-mono font-semibold text-mapu-navy">{ev.action}</div>
                        <div className="text-[10px] text-mapu-muted">
                          {ev.target_type} · req {ev.request_id?.slice(0, 8) || '—'}
                        </div>
                      </div>
                      <div className="text-right shrink-0">
                        <StatusPill
                          label={ev.outcome}
                          tone={ev.outcome === 'success' ? 'emerald' : 'red'}
                        />
                        <div className="text-[10px] font-mono text-mapu-muted mt-0.5">
                          {formatDateTime(ev.created_at)}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        ) : null}
      </SlideOverDrawer>
    </div>
  );
}
