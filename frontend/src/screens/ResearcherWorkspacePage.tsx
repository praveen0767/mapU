'use client';

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  BarChart3,
  CheckCircle2,
  Copy,
  Eye,
  FileEdit,
  FileSpreadsheet,
  MapPin,
  Plus,
  Send,
  ShieldAlert,
} from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { useLocale } from '../i18n';
import type { SurveyVersionSummary } from '../types';
import {
  KpiTile,
  PageHeader,
  SlideOverDrawer,
  StatusPill,
  TableSkeleton,
} from '../components/ui/EnterprisePrimitives';

export function ResearcherWorkspacePage() {
  const { t } = useLocale();
  const router = useRouter();
  const [versions, setVersions] = useState<SurveyVersionSummary[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [createDrawerOpen, setCreateDrawerOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const [newCode, setNewCode] = useState('MAPU-PILOT');
  const [newTitle, setNewTitle] = useState('');
  const [newDesc, setNewDesc] = useState('');

  const loadVersions = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest<SurveyVersionSummary[]>('/questionnaires');
      setVersions(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load questionnaires.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadVersions();
  }, [loadVersions]);

  const handleCreateDraft = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setMessage(null);
    try {
      const created = await apiRequest<SurveyVersionSummary>('/questionnaires', {
        method: 'POST',
        body: JSON.stringify({
          code: newCode,
          title: newTitle,
          description: newDesc || null,
          questions: [],
        }),
      });
      setCreateDrawerOpen(false);
      router.push(`/researcher/questionnaires/${created.id}/edit`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to create draft.');
    }
  };

  const handleCreateMandremDraft = async () => {
    setError(null);
    setMessage(null);
    try {
      const tpl = await apiRequest<Record<string, unknown>>(
        '/questionnaires/templates/mandrem-revised-single-visit'
      );
      const created = await apiRequest<SurveyVersionSummary>('/questionnaires', {
        method: 'POST',
        body: JSON.stringify(tpl),
      });
      router.push(`/researcher/questionnaires/${created.id}/edit`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to create Mandrem template draft.');
    }
  };

  const handleSubmitReview = async (id: string) => {
    setError(null);
    setMessage(null);
    try {
      await apiRequest(`/questionnaires/${id}/submit-review`, { method: 'POST' });
      setMessage('Questionnaire submitted for review.');
      await loadVersions();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Review submission failed.');
    }
  };

  const handlePublish = async (id: string) => {
    setError(null);
    setMessage(null);
    try {
      await apiRequest(`/questionnaires/${id}/publish`, { method: 'POST' });
      setMessage('Questionnaire version published. It is now immutable.');
      await loadVersions();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Publish failed.');
    }
  };

  const handleClone = async (id: string) => {
    setError(null);
    try {
      const cloned = await apiRequest<SurveyVersionSummary>(`/questionnaires/${id}/clone`, {
        method: 'POST',
      });
      router.push(`/researcher/questionnaires/${cloned.id}/edit`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Clone failed.');
    }
  };

  const counts = useMemo(
    () => ({
      total: versions.length,
      published: versions.filter((v) => v.status === 'published').length,
      inReview: versions.filter((v) => v.status === 'in_review').length,
      draft: versions.filter((v) => v.status === 'draft').length,
    }),
    [versions]
  );

  const visibleVersions = useMemo(
    () =>
      statusFilter === 'ALL'
        ? versions
        : versions.filter((v) => v.status === statusFilter),
    [versions, statusFilter]
  );

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Research Instrument Lifecycle & Governance"
        title={t('researcher.heading')}
        subtitle="Author, validate, review, and publish versioned research instruments. Published versions are permanently immutable and pinned across Visits 1 and 2."
        actions={
          <>
            <Link
              href="/geospatial"
              className="h-9 inline-flex items-center gap-1.5 px-3 rounded-md border border-mapu-border bg-white text-xs font-semibold text-mapu-navy hover:bg-mapu-canvas"
            >
              <MapPin className="w-3.5 h-3.5" />
              <span>{t('nav.geospatial')}</span>
            </Link>
            <Link
              href="/intelligence"
              className="h-9 inline-flex items-center gap-1.5 px-3 rounded-md border border-mapu-border bg-white text-xs font-semibold text-mapu-navy hover:bg-mapu-canvas"
            >
              <BarChart3 className="w-3.5 h-3.5" />
              <span>{t('nav.intelligence')}</span>
            </Link>
            <Link
              href="/reports"
              className="h-9 inline-flex items-center gap-1.5 px-3 rounded-md border border-mapu-border bg-white text-xs font-semibold text-mapu-navy hover:bg-mapu-canvas"
            >
              <FileSpreadsheet className="w-3.5 h-3.5" />
              <span>{t('nav.reports')}</span>
            </Link>
            <button
              type="button"
              onClick={handleCreateMandremDraft}
              className="h-9 inline-flex items-center gap-1.5 px-3 rounded-md border border-mapu-navy bg-mapu-tint text-mapu-navy text-xs font-semibold hover:bg-mapu-navy hover:text-white transition-colors"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>{t('researcher.loadMandremTemplate')}</span>
            </button>
            <button
              type="button"
              onClick={() => setCreateDrawerOpen(true)}
              className="h-9 inline-flex items-center gap-1.5 px-3.5 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>New Blank Draft</span>
            </button>
          </>
        }
      />

      {/* Research Overview KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiTile label="Total Instruments" value={counts.total} subtext="Versioned registry" accent="navy" />
        <KpiTile
          label="Published (Active)"
          value={counts.published}
          subtext="Immutable field-ready"
          accent="emerald"
        />
        <KpiTile label="In Review" value={counts.inReview} subtext="Pending sign-off" accent="gold" />
        <KpiTile label="Drafts" value={counts.draft} subtext="Editable working copies" accent="slate" />
      </div>

      {error && (
        <div role="alert" className="rounded-md border border-mapu-red/30 bg-red-50 px-4 py-3 text-xs text-mapu-red flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      {message && (
        <div className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-800">
          {message}
        </div>
      )}

      {/* Full-Width Instrument Versions Table */}
      {loading ? (
        <TableSkeleton rows={4} cols={5} />
      ) : (
        <div className="mapu-panel overflow-hidden">
          <div className="px-4 py-3 border-b border-mapu-border bg-mapu-canvas/40 flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap gap-1">
              {(
                [
                  ['ALL', 'All Versions'],
                  ['draft', 'Draft'],
                  ['in_review', 'In Review'],
                  ['published', 'Published'],
                  ['retired', 'Retired'],
                ] as const
              ).map(([st, label]) => (
                <button
                  key={st}
                  type="button"
                  onClick={() => setStatusFilter(st)}
                  className={`px-3 py-1 rounded text-xs font-semibold transition-colors ${
                    statusFilter === st
                      ? 'bg-mapu-navy text-white'
                      : 'text-mapu-muted hover:text-mapu-navy hover:bg-white'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
            <span className="font-mono text-[11px] text-mapu-muted">
              {visibleVersions.length} version(s)
            </span>
          </div>

          {visibleVersions.length === 0 ? (
            <div className="p-10 text-center text-xs text-mapu-muted">
              No questionnaire versions match the selected lifecycle filter.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr>
                    <th className="mapu-table-th">Instrument</th>
                    <th className="mapu-table-th">Status</th>
                    <th className="mapu-table-th">Questions</th>
                    <th className="mapu-table-th">Updated</th>
                    <th className="mapu-table-th text-right">Lifecycle Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-mapu-border">
                  {visibleVersions.map((v) => (
                    <tr key={v.id} className="hover:bg-mapu-canvas/50">
                      <td className="mapu-table-td">
                        <div className="font-mono text-xs font-bold text-mapu-navy">
                          {v.code} <span className="text-mapu-gold-text">v{v.version_number}</span>
                        </div>
                        <div className="text-[13px] font-semibold text-mapu-text mt-0.5">
                          {v.title}
                        </div>
                        {v.description && (
                          <div className="text-[11px] text-mapu-muted line-clamp-1 mt-0.5 max-w-xl">
                            {v.description}
                          </div>
                        )}
                      </td>
                      <td className="mapu-table-td whitespace-nowrap">
                        <StatusPill
                          label={v.status}
                          tone={
                            v.status === 'published'
                              ? 'emerald'
                              : v.status === 'draft'
                                ? 'gold'
                                : v.status === 'in_review'
                                  ? 'navy'
                                  : 'slate'
                          }
                        />
                      </td>
                      <td className="mapu-table-td font-mono font-semibold text-mapu-navy">
                        {v.question_count}
                      </td>
                      <td className="mapu-table-td font-mono text-xs text-mapu-muted whitespace-nowrap">
                        {new Date(v.updated_at).toLocaleString()}
                      </td>
                      <td className="mapu-table-td text-right whitespace-nowrap">
                        <div className="inline-flex flex-wrap justify-end gap-1.5">
                          <Link
                            href={`/researcher/questionnaires/${v.id}/preview`}
                            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded border border-mapu-border bg-white text-xs font-semibold text-mapu-text hover:bg-mapu-canvas"
                          >
                            <Eye className="w-3.5 h-3.5" />
                            <span>Preview</span>
                          </Link>
                          {v.status === 'draft' && (
                            <>
                              <Link
                                href={`/researcher/questionnaires/${v.id}/edit`}
                                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded bg-mapu-tint text-xs font-semibold text-mapu-navy hover:bg-mapu-navy hover:text-white"
                              >
                                <FileEdit className="w-3.5 h-3.5" />
                                <span>Edit</span>
                              </Link>
                              <button
                                type="button"
                                onClick={() => handleSubmitReview(v.id)}
                                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded border border-mapu-navy/30 bg-white text-xs font-semibold text-mapu-navy hover:bg-mapu-tint"
                              >
                                <Send className="w-3.5 h-3.5" />
                                <span>Review</span>
                              </button>
                            </>
                          )}
                          {(v.status === 'draft' || v.status === 'in_review') && (
                            <button
                              type="button"
                              onClick={() => handlePublish(v.id)}
                              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded bg-mapu-navy text-xs font-semibold text-white hover:bg-mapu-secondary"
                            >
                              <CheckCircle2 className="w-3.5 h-3.5" />
                              <span>Publish</span>
                            </button>
                          )}
                          {(v.status === 'published' || v.status === 'retired') && (
                            <button
                              type="button"
                              onClick={() => handleClone(v.id)}
                              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded border border-mapu-border bg-white text-xs font-semibold text-mapu-navy hover:bg-mapu-tint"
                            >
                              <Copy className="w-3.5 h-3.5" />
                              <span>Clone Draft</span>
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Contextual New Draft Drawer */}
      <SlideOverDrawer
        open={createDrawerOpen}
        onClose={() => setCreateDrawerOpen(false)}
        title="Create Blank Questionnaire Draft"
        subtitle="Starts in Draft status; requires Researcher validation and publication"
        widthClass="max-w-md"
      >
        <form onSubmit={handleCreateDraft} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-mapu-text">Instrument Code</label>
            <input
              type="text"
              required
              value={newCode}
              onChange={(e) => setNewCode(e.target.value)}
              className="mt-1.5 w-full rounded-md border border-mapu-border px-3 py-2 text-sm font-mono"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-mapu-text">Title</label>
            <input
              type="text"
              required
              placeholder="Mandrem Community Research Wave 2"
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              className="mt-1.5 w-full rounded-md border border-mapu-border px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-mapu-text">Description</label>
            <textarea
              rows={3}
              value={newDesc}
              onChange={(e) => setNewDesc(e.target.value)}
              className="mt-1.5 w-full rounded-md border border-mapu-border px-3 py-2 text-sm"
            />
          </div>
          <button
            type="submit"
            className="w-full py-2.5 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary"
          >
            Create Draft &amp; Open Editor
          </button>
        </form>
      </SlideOverDrawer>
    </div>
  );
}
