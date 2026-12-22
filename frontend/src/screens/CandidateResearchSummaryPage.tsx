'use client';

import { useCallback, useEffect, useState } from 'react';
import { BookOpen, Calendar, FileText, MapPin, RefreshCw } from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import {
  Button,
  EmptyStatePanel,
  ErrorStatePanel,
  PageHeader,
  SearchField,
  SectionCard,
  SlideOverDrawer,
  StatusPill,
  TableSkeleton,
} from '../components/ui/EnterprisePrimitives';
import type { PublishedResearchSummary } from '../types';

export function CandidateResearchSummaryPage() {
  const [items, setItems] = useState<PublishedResearchSummary[]>([]);
  const [selected, setSelected] = useState<PublishedResearchSummary | null>(null);
  const [scopeFilter, setScopeFilter] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadSummaries = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const p = new URLSearchParams();
      if (scopeFilter.trim()) p.set('scope', scopeFilter.trim());
      if (dateFrom) p.set('date_from', dateFrom);
      if (dateTo) p.set('date_to', dateTo);
      const qs = p.toString() ? `?${p.toString()}` : '';
      const res = await apiRequest<PublishedResearchSummary[]>(
        `/research-summaries/published${qs}`
      );
      setItems(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to load published summaries.');
    } finally {
      setLoading(false);
    }
  }, [scopeFilter, dateFrom, dateTo]);

  useEffect(() => {
    loadSummaries();
  }, [loadSummaries]);

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Approved Research Briefings"
        title="Published Research Summaries"
        subtitle="Evidence-backed summaries approved for executive review, documenting local infrastructure, public-service delivery, and community issues."
        actions={
          <Button
            variant="primary"
            loading={loading}
            onClick={loadSummaries}
            leftIcon={<RefreshCw className="w-3.5 h-3.5" />}
          >
            Refresh
          </Button>
        }
      />

      <SectionCard>
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
          <div className="sm:col-span-2">
            <label className="block text-[11px] font-semibold uppercase tracking-wide text-mapu-muted mb-1">
              Geographic Scope
            </label>
            <SearchField
              value={scopeFilter}
              onChange={setScopeFilter}
              placeholder="Filter by constituency or ward (e.g. Mandrem)"
              ariaLabel="Filter by geographic scope"
            />
          </div>
          <div>
            <label
              htmlFor="cand-date-from"
              className="block text-[11px] font-semibold uppercase tracking-wide text-mapu-muted mb-1"
            >
              From Date
            </label>
            <input
              id="cand-date-from"
              type="date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
              className="mapu-input"
            />
          </div>
          <div>
            <label
              htmlFor="cand-date-to"
              className="block text-[11px] font-semibold uppercase tracking-wide text-mapu-muted mb-1"
            >
              To Date
            </label>
            <input
              id="cand-date-to"
              type="date"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
              className="mapu-input"
            />
          </div>
        </div>
      </SectionCard>

      {error && <ErrorStatePanel message={error} onRetry={loadSummaries} />}

      {loading ? (
        <TableSkeleton rows={4} cols={3} />
      ) : items.length === 0 ? (
        <EmptyStatePanel
          icon={<BookOpen className="w-7 h-7 text-mapu-muted" />}
          title="No published research summaries available"
          description="Only summaries approved and published by Company Admin appear in the Candidate Portal."
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {items.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setSelected(item)}
              className="mapu-panel-interactive p-5 text-left flex flex-col justify-between gap-3"
            >
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1 font-mono text-[11px] font-semibold text-mapu-navy bg-mapu-tint px-2 py-0.5 rounded">
                    <MapPin className="w-3 h-3 text-mapu-gold-text" />
                    {item.geographic_scope}
                  </span>
                  <StatusPill label="Published" tone="emerald" />
                </div>
                <h2 className="text-base font-bold text-mapu-navy leading-snug">{item.title}</h2>
                <p className="text-xs text-mapu-muted line-clamp-3 leading-relaxed">
                  {item.findings}
                </p>
              </div>
              <div className="pt-3 border-t border-mapu-border flex items-center justify-between text-[11px] text-mapu-muted font-mono">
                <span className="inline-flex items-center gap-1">
                  <Calendar className="w-3 h-3" />
                  Prepared {item.preparation_date}
                </span>
                <span className="text-mapu-navy font-semibold">Read Briefing →</span>
              </div>
            </button>
          ))}
        </div>
      )}

      <SlideOverDrawer
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected?.title || ''}
        subtitle={
          selected ? `${selected.geographic_scope} · ${selected.reporting_period}` : undefined
        }
        widthClass="max-w-2xl"
      >
        {selected && (
          <div className="space-y-5 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <StatusPill label="Published" tone="emerald" />
              <span className="font-mono text-mapu-muted">
                Prepared: {selected.preparation_date}
              </span>
              {selected.published_at && (
                <span className="font-mono text-mapu-muted">
                  Published: {new Date(selected.published_at).toLocaleDateString()}
                </span>
              )}
            </div>

            <div className="space-y-1.5">
              <div className="text-[11px] font-bold uppercase tracking-wider text-mapu-navy">
                Key Findings
              </div>
              <div className="rounded-lg border border-mapu-border bg-mapu-canvas/50 p-4 text-[13px] text-mapu-text whitespace-pre-wrap leading-relaxed">
                {selected.findings}
              </div>
            </div>

            <div className="space-y-1.5">
              <div className="text-[11px] font-bold uppercase tracking-wider text-mapu-navy">
                Methodology
              </div>
              <div className="rounded-lg border border-mapu-border bg-white p-4 text-[13px] text-mapu-text whitespace-pre-wrap leading-relaxed">
                {selected.methodology}
              </div>
            </div>

            <div className="space-y-1.5">
              <div className="text-[11px] font-bold uppercase tracking-wider text-mapu-navy inline-flex items-center gap-1.5">
                <FileText className="w-3.5 h-3.5" />
                <span>Source References</span>
              </div>
              <div className="rounded-lg border border-mapu-border bg-mapu-tint/40 p-4 font-mono text-xs text-mapu-navy whitespace-pre-wrap">
                {selected.source_references}
              </div>
            </div>
          </div>
        )}
      </SlideOverDrawer>
    </div>
  );
}
