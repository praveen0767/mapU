import { Database, FileText, Info } from 'lucide-react';
import type { HistoricalContextResponse, InsightsResponse } from '../../types';
import { formatPeriodLabel } from './MetricFormat';

interface InsightsAndHistoryPanelProps {
  insights: InsightsResponse | null;
  historical: HistoricalContextResponse | null;
  showSection: 'all' | 'insights' | 'historical';
}

export function InsightsAndHistoryPanel({
  insights,
  historical,
  showSection,
}: InsightsAndHistoryPanelProps) {
  const showInsights = showSection === 'all' || showSection === 'insights';
  const showHistory = showSection === 'all' || showSection === 'historical';

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      {showInsights && (
        <section
          aria-labelledby="insights-heading"
          className={`${showHistory ? 'lg:col-span-2' : 'lg:col-span-3'} bg-white rounded-xl border border-mapu-border p-5 space-y-4`}
        >
          <div className="flex items-center justify-between">
            <div>
              <h2 id="insights-heading" className="text-base font-semibold text-mapu-navy">
                Evidence-Backed Insights
              </h2>
              <p className="text-xs text-mapu-muted">
                Deterministic backend rules only. No AI-generated conclusions or political
                interpretations.
              </p>
            </div>
            <span className="text-xs font-semibold text-mapu-navy bg-mapu-tint px-2.5 py-1 rounded-full">
              {insights?.items.length ?? 0} insight(s)
            </span>
          </div>

          {!insights || insights.items.length === 0 ? (
            <div className="rounded-lg bg-mapu-canvas border border-mapu-border p-6 text-center text-sm text-mapu-muted">
              No evidence-backed insights meet the minimum data-quality and suppression thresholds
              for this selection.
            </div>
          ) : (
            <div className="space-y-3">
              {insights.items.map((item) => (
                <article
                  key={item.insight_id}
                  className="rounded-lg border border-mapu-border bg-mapu-canvas/60 p-4 space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-mapu-navy">
                      <FileText className="w-3.5 h-3.5" />
                      <span>{item.category.replace(/_/g, ' ')}</span>
                    </div>
                    <span className="font-mono text-[11px] text-mapu-muted">
                      {item.numerator} / {item.denominator}
                    </span>
                  </div>

                  <p className="text-sm text-mapu-text">{item.description}</p>

                  <div className="flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-mapu-muted">
                    <span>
                      Period: {formatPeriodLabel(item.period_start, item.period_end)}
                    </span>
                    <span>Metrics: {item.metric_ids.join(', ')}</span>
                  </div>

                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {item.evidence_refs.map((ref) => (
                      <code
                        key={ref}
                        className="px-2 py-0.5 rounded bg-white border border-mapu-border text-[10px] text-mapu-navy"
                      >
                        {ref}
                      </code>
                    ))}
                  </div>

                  <p className="text-[11px] text-mapu-muted italic">{item.data_quality_note}</p>
                </article>
              ))}
            </div>
          )}
        </section>
      )}

      {showHistory && (
        <section
          aria-labelledby="historical-context-heading"
          className={`${showInsights ? '' : 'lg:col-span-3'} bg-white rounded-xl border border-mapu-border p-5 space-y-3 h-fit`}
        >
          <div className="flex items-center gap-2">
            <Database className="w-4 h-4 text-mapu-navy" />
            <h2 id="historical-context-heading" className="text-base font-semibold text-mapu-navy">
              Historical Context
            </h2>
          </div>

          {!historical || historical.status === 'unavailable' ? (
            <div className="space-y-3">
              <div className="rounded-lg border border-mapu-border bg-mapu-canvas p-4 space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-slate-200 text-mapu-text text-xs font-semibold">
                    <Info className="w-3.5 h-3.5" />
                    <span>Booth-Level: Unavailable</span>
                  </span>
                  {historical?.constituency_aggregate_status === 'available' && (
                    <span className="inline-flex items-center px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-800 text-xs font-semibold">
                      Constituency Aggregates: Available
                    </span>
                  )}
                </div>
                <p className="text-xs text-mapu-muted leading-relaxed">
                  {historical?.reason ||
                    'No verified booth-level historical aggregate dataset is available for this scope. Missing values are never displayed as zero.'}
                </p>
              </div>
              {historical?.historical_events && historical.historical_events.length > 0 && (
                <div className="space-y-2">
                  {historical.historical_events.map((ev) => (
                    <div
                      key={`${ev.election_year}-${ev.election_type}`}
                      className="rounded-lg border border-mapu-border bg-white p-3 text-xs space-y-1"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-mapu-navy">{ev.election_year} — {ev.election_type.replace(/_/g, ' ')}</span>
                        <span className="font-mono text-[11px] text-mapu-muted">
                          {ev.turnout_pct !== null ? `${ev.turnout_pct}% turnout` : 'Votes polled unavailable'}
                        </span>
                      </div>
                      <div className="flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-mapu-text">
                        <span>Electors: <strong>{ev.total_electors !== null ? ev.total_electors.toLocaleString() : 'Unavailable'}</strong></span>
                        <span>Votes Polled: <strong>{ev.total_votes_polled !== null ? ev.total_votes_polled.toLocaleString() : 'Unavailable'}</strong></span>
                      </div>
                      <p className="text-[11px] text-mapu-muted">{ev.booth_level_reason}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-4 space-y-2 text-xs">
              <div className="font-semibold text-emerald-800">Verified Dataset Available</div>
              <div>
                <strong>Election:</strong> {historical.election_type} {historical.election_year}
              </div>
              <div>
                <strong>Period:</strong> {historical.observation_period}
              </div>
              {historical.source_reference && (
                <div className="break-all">
                  <strong>Source:</strong> {historical.source_reference}
                </div>
              )}
              {historical.source_sha256 && (
                <div className="font-mono text-[10px] break-all text-mapu-muted">
                  SHA-256: {historical.source_sha256}
                </div>
              )}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
