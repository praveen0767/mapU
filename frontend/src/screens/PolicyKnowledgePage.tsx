'use client';

import { useCallback, useDeferredValue, useEffect, useState } from 'react';
import { BookOpen, Database, FileText, RefreshCw, Search, Sparkles } from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { useGappa } from '../components/gappa/GappaContext';
import { useLocale } from '../i18n';
import { KpiTile, PageHeader, StatusPill, TableSkeleton } from '../components/ui/EnterprisePrimitives';
import type { GappaStatus, KnowledgeDocumentsResponse, MetricDefinition } from '../types';

export function PolicyKnowledgePage() {
  const { t } = useLocale();
  const { updatePageContext, setOpen: setGappaOpen } = useGappa();

  const [definitions, setDefinitions] = useState<MetricDefinition[]>([]);
  const [gappaStatus, setGappaStatus] = useState<GappaStatus | null>(null);
  const [knowledgeDocs, setKnowledgeDocs] = useState<KnowledgeDocumentsResponse | null>(null);
  const [query, setQuery] = useState('');
  const deferredQuery = useDeferredValue(query);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadKnowledge = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [defs, gs, kd] = await Promise.all([
        apiRequest<MetricDefinition[]>('/intelligence/metrics/definitions'),
        apiRequest<GappaStatus>('/gappa/status'),
        apiRequest<KnowledgeDocumentsResponse>('/gappa/knowledge-documents'),
      ]);
      setDefinitions(defs);
      setGappaStatus(gs);
      setKnowledgeDocs(kd);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to load Policy & Knowledge catalogue.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadKnowledge();
  }, [loadKnowledge]);

  useEffect(() => {
    updatePageContext({ route: '/knowledge', module: 'knowledge' });
  }, [updatePageContext]);

  const filtered = definitions.filter((d) => {
    const q = deferredQuery.trim().toLowerCase();
    if (!q) return true;
    return (
      d.metric_id.toLowerCase().includes(q) ||
      d.label.toLowerCase().includes(q) ||
      d.definition.toLowerCase().includes(q) ||
      d.domain.toLowerCase().includes(q)
    );
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title={t('nav.knowledge')}
        subtitle="Approved methodology definitions, Qdrant vector knowledge-index health, and institutional documentation — kept strictly separate from structured operational and election metrics."
        actions={
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setGappaOpen(true)}
              className="h-9 inline-flex items-center gap-1.5 px-3 rounded-md border border-mapu-border bg-white text-xs font-semibold text-mapu-navy hover:bg-mapu-tint"
            >
              <Sparkles className="w-3.5 h-3.5 text-mapu-gold-text" />
              <span>Ask GAPPA</span>
            </button>
            <button
              type="button"
              onClick={loadKnowledge}
              disabled={loading}
              className="h-9 inline-flex items-center gap-1.5 px-3.5 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              <span>{t('common.refresh')}</span>
            </button>
          </div>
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

      {loading && !gappaStatus ? (
        <TableSkeleton rows={4} />
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <KpiTile
              label="Metric Definitions"
              value={String(definitions.length)}
              subtext="Authoritative Python registry"
              accent="navy"
            />
            <KpiTile
              label="Qdrant Index Vectors"
              value={String(gappaStatus?.qdrant_points_count ?? 0)}
              subtext={gappaStatus?.qdrant_collection || 'mapu_approved_docs'}
              accent="emerald"
            />
            <KpiTile
              label="RAG Status"
              value={gappaStatus?.rag_operational ? 'Operational' : gappaStatus?.rag_status || 'Unavailable'}
              subtext={gappaStatus?.embedding_model || 'embeddinggemma-2'}
              accent={gappaStatus?.rag_operational ? 'emerald' : 'gold'}
            />
            <KpiTile
              label="Policy & Manifesto Records"
              value={t('common.unavailable')}
              subtext="No sourced table configured"
              accent="gold"
            />
          </div>

          {/* Approved Source & Methodology Library (Qdrant-Indexed) */}
          {knowledgeDocs && (
            <section className="mapu-panel overflow-hidden">
              <div className="px-4 py-3 border-b border-mapu-border bg-mapu-canvas/50 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-sm font-bold text-mapu-navy">
                  <FileText className="w-4 h-4" />
                  <span>{t('knowledge.approvedDocs')}</span>
                </div>
                <StatusPill
                  label={`${knowledgeDocs.collection} · ${knowledgeDocs.points_count} vectors`}
                  tone={knowledgeDocs.rag_operational ? 'emerald' : 'gold'}
                />
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="bg-mapu-canvas/40 border-b border-mapu-border">
                      <th className="mapu-table-th">Document</th>
                      <th className="mapu-table-th">Category</th>
                      <th className="mapu-table-th">File Presence</th>
                      <th className="mapu-table-th">Qdrant Retrieval</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-mapu-border">
                    {knowledgeDocs.documents.map((doc) => (
                      <tr key={doc.path} className="hover:bg-mapu-canvas/30">
                        <td className="mapu-table-td">
                          <div className="text-xs font-semibold text-mapu-navy">{doc.title}</div>
                          <code className="text-[10px] text-mapu-muted">{doc.path}</code>
                        </td>
                        <td className="mapu-table-td">
                          <StatusPill label={doc.category.replace(/_/g, ' ')} tone="navy" />
                        </td>
                        <td className="mapu-table-td">
                          <StatusPill
                            label={
                              doc.file_present
                                ? `Present (${Math.round(doc.size_bytes / 1024)} KB)`
                                : doc.qdrant_indexed
                                  ? 'Vector Store Only'
                                  : 'Not Mounted'
                            }
                            tone={doc.file_present ? 'emerald' : doc.qdrant_indexed ? 'navy' : 'slate'}
                          />
                        </td>
                        <td className="mapu-table-td">
                          <StatusPill
                            label={doc.qdrant_indexed ? 'Indexed & Retrievable' : 'Not Indexed'}
                            tone={doc.qdrant_indexed ? 'emerald' : 'gold'}
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          <section className="mapu-panel overflow-hidden">
            <div className="px-4 py-3 border-b border-mapu-border bg-mapu-canvas/50 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-sm font-bold text-mapu-navy">
                <BookOpen className="w-4 h-4" />
                <span>Approved Metric & Methodology Dictionary</span>
              </div>
              <div className="relative w-full sm:w-72">
                <Search className="w-3.5 h-3.5 text-mapu-muted absolute left-2.5 top-1/2 -translate-y-1/2" />
                <input
                  type="search"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search metric ID, domain, definition..."
                  className="w-full h-8 pl-8 pr-3 rounded-md border border-mapu-border bg-white text-xs"
                />
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="bg-mapu-canvas/40 border-b border-mapu-border">
                    <th className="mapu-table-th">Metric ID</th>
                    <th className="mapu-table-th">Domain</th>
                    <th className="mapu-table-th">Label & Definition</th>
                    <th className="mapu-table-th">Numerator / Denominator</th>
                    <th className="mapu-table-th">Unit</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-mapu-border">
                  {filtered.map((m) => (
                    <tr key={m.metric_id} className="hover:bg-mapu-canvas/30 align-top">
                      <td className="mapu-table-td font-mono text-xs font-bold text-mapu-navy">
                        {m.metric_id}
                      </td>
                      <td className="mapu-table-td">
                        <StatusPill label={m.domain} tone="navy" />
                      </td>
                      <td className="mapu-table-td text-xs">
                        <div className="font-semibold text-mapu-text">{m.label}</div>
                        <div className="text-mapu-muted mt-0.5 leading-relaxed">{m.definition}</div>
                      </td>
                      <td className="mapu-table-td text-[11px] text-mapu-muted">
                        <div>N: {m.numerator_label}</div>
                        <div>D: {m.denominator_label}</div>
                      </td>
                      <td className="mapu-table-td font-mono text-[11px]">{m.unit}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="mapu-panel p-4 space-y-2">
            <div className="flex items-center gap-2 text-sm font-bold text-mapu-navy">
              <Database className="w-4 h-4" />
              <span>Public Schemes, Manifesto & Policy-Promise Library</span>
            </div>
            <p className="text-xs text-mapu-muted leading-relaxed">
              This module is reserved for sourced public-policy references and manifesto tracking.
              No sourced database table is configured yet; no sample promises or unverified
              research notes are fabricated here.
            </p>
          </section>
        </>
      )}
    </div>
  );
}
