'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import {
  AlertCircle,
  ArrowRight,
  Clock,
  MapPin,
  RefreshCw,
  Search,
  ShieldCheck,
} from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { useLocale } from '../i18n';
import { SurveyorMobileShell } from '../components/surveyor/SurveyorMobileShell';
import type { SurveyorBoothSummary } from '../types';

export function SurveyorBoothsPage() {
  const { t } = useLocale();
  const [booths, setBooths] = useState<SurveyorBoothSummary[]>([]);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<'all' | 'in_progress' | 'active' | 'ready'>('all');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadBooths = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest<SurveyorBoothSummary[]>('/me/booths');
      setBooths(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('mobileSurvey.networkError'));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    loadBooths();
  }, [loadBooths]);

  const visible = useMemo(() => {
    const q = search.trim().toLowerCase();
    return booths.filter((b) => {
      if (statusFilter !== 'all' && b.assignment_status !== statusFilter) return false;
      if (!q) return true;
      return (
        b.booth_code.toLowerCase().includes(q) ||
        b.booth_name.toLowerCase().includes(q) ||
        (b.booth_short || '').toLowerCase().includes(q) ||
        b.constituency_code.toLowerCase().includes(q) ||
        b.constituency_name.toLowerCase().includes(q)
      );
    });
  }, [booths, search, statusFilter]);

  return (
    <SurveyorMobileShell title={t('mobileSurvey.myBoothsHeading')} showTabNav>
      <div className="space-y-4">
        {/* Booth Search & Refresh */}
        <div className="flex items-center gap-2">
          <div className="relative flex-1 min-w-0">
            <Search className="w-4 h-4 text-mapu-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="search"
              aria-label={t('mobileSurvey.searchBooths')}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={t('mobileSurvey.searchBooths')}
              className="w-full min-h-[48px] pl-10 pr-3 rounded-xl border border-mapu-border bg-white text-[15px] text-mapu-text focus:border-mapu-navy focus:outline-none focus:ring-2 focus:ring-mapu-navy/10"
            />
          </div>
          <button
            type="button"
            onClick={loadBooths}
            disabled={loading}
            aria-label={t('common.refresh')}
            className="w-12 h-12 inline-flex items-center justify-center rounded-xl border border-mapu-border bg-white text-mapu-navy shrink-0 active:bg-mapu-canvas"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>

        {/* Status Filter Chips */}
        <div className="grid grid-cols-4 gap-1.5" role="tablist" aria-label="Booth status filter">
          {(
            [
              ['all', t('mobileSurvey.filterAll')],
              ['in_progress', t('mobileSurvey.filterActive')],
              ['active', t('mobileSurvey.submittedVisits')],
              ['ready', t('mobileSurvey.filterPending')],
            ] as const
          ).map(([key, lbl]) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={statusFilter === key}
              onClick={() => setStatusFilter(key)}
              className={`min-h-[40px] px-1.5 rounded-lg text-[11.5px] font-semibold transition-colors truncate ${
                statusFilter === key
                  ? 'bg-mapu-navy text-white shadow-xs'
                  : 'bg-white border border-mapu-border text-mapu-muted'
              }`}
            >
              {lbl}
            </button>
          ))}
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-xl border border-mapu-red/35 bg-red-50 p-3.5 flex items-start gap-2 text-xs text-mapu-red"
          >
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <div className="flex-1 space-y-1">
              <div>{error}</div>
              <button type="button" onClick={loadBooths} className="font-bold underline">
                {t('mobileSurvey.retry')}
              </button>
            </div>
          </div>
        )}

        {loading ? (
          <div className="space-y-3">
            {[1, 2].map((i) => (
              <div
                key={i}
                className="h-44 rounded-xl bg-white border border-mapu-border animate-pulse"
              />
            ))}
          </div>
        ) : visible.length === 0 ? (
          <div className="bg-white rounded-xl border border-mapu-border p-8 text-center text-sm text-mapu-muted">
            {t('mobileSurvey.noAssignedBooths')}
          </div>
        ) : (
          <div className="space-y-3">
            {visible.map((b) => {
              const totalEl = b.total_electors ?? 0;
              const doneEl = b.completed_electors ?? b.completed_workflows;
              const pct = totalEl > 0 ? Math.min(100, Math.round((doneEl / totalEl) * 100)) : 0;

              return (
                <div
                  key={b.booth_id}
                  className="bg-white rounded-xl border border-mapu-border p-4 space-y-3 shadow-xs"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5">
                        <MapPin className="w-3.5 h-3.5 text-mapu-gold-text shrink-0" />
                        <span className="font-mono text-xs font-bold text-mapu-navy">
                          {b.booth_code}
                        </span>
                      </div>
                      <h2
                        className="text-[15px] font-bold text-mapu-navy leading-snug mt-0.5 break-words"
                        title={b.booth_name}
                      >
                        {b.booth_short || b.booth_name}
                      </h2>
                      <div className="text-xs text-mapu-muted mt-0.5 truncate" title={b.booth_name}>
                        {b.constituency_code} · {b.constituency_name}
                      </div>
                    </div>
                    <span className="px-2 py-0.5 rounded-md bg-mapu-tint text-mapu-navy text-[10px] font-semibold uppercase shrink-0">
                      {b.assignment_status.replace(/_/g, ' ')}
                    </span>
                  </div>

                  {/* Verified Source & Progress */}
                  <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-mapu-success-container text-mapu-success font-medium">
                      <ShieldCheck className="w-3 h-3" />
                      {b.source_reference ? t('mobileSurvey.sourceVerified') : t('common.unavailable')}
                    </span>
                    {b.active_questionnaire && (
                      <span className="inline-flex items-center px-2 py-0.5 rounded-md bg-mapu-canvas border border-mapu-border text-mapu-navy font-mono text-[10.5px]">
                        {b.active_questionnaire.code} v{b.active_questionnaire.version_number}
                      </span>
                    )}
                  </div>

                  {totalEl > 0 && (
                    <div className="space-y-1">
                      <div className="flex items-center justify-between text-[11px]">
                        <span className="text-mapu-muted font-medium">Elector Progress</span>
                        <span className="font-mono font-semibold text-mapu-navy tabular-nums">
                          {doneEl} / {totalEl} ({pct}%)
                        </span>
                      </div>
                      <div className="h-1.5 w-full rounded-full bg-mapu-surface overflow-hidden">
                        <div
                          className="h-full rounded-full bg-mapu-navy"
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  )}

                  <div className="grid grid-cols-3 divide-x divide-mapu-border text-center bg-mapu-canvas/70 rounded-lg py-2 border border-mapu-border">
                    <div className="px-1">
                      <div className="text-[10px] font-semibold uppercase text-mapu-muted">
                        Submitted
                      </div>
                      <div className="font-mono text-base font-bold text-mapu-success tabular-nums">
                        {b.submitted_visits}
                      </div>
                    </div>
                    <div className="px-1">
                      <div className="text-[10px] font-semibold uppercase text-mapu-muted">
                        Pending
                      </div>
                      <div className="font-mono text-base font-bold text-mapu-navy tabular-nums">
                        {b.pending_workflows}
                      </div>
                    </div>
                    <div className="px-1">
                      <div className="text-[10px] font-semibold uppercase text-mapu-muted">
                        Drafts
                      </div>
                      <div className="font-mono text-base font-bold text-mapu-warning tabular-nums">
                        {b.draft_visits}
                      </div>
                    </div>
                  </div>

                  <div className="text-[11px] text-mapu-muted flex items-center gap-1">
                    <Clock className="w-3.5 h-3.5 shrink-0" />
                    <span className="truncate">
                      {b.last_activity_at
                        ? `${t('mobileSurvey.lastActivity')}: ${new Date(b.last_activity_at).toLocaleString()}`
                        : t('mobileSurvey.noActivityYet')}
                    </span>
                  </div>

                  <Link
                    href={`/field/booths/${b.booth_id}`}
                    className="survey-touch-target w-full inline-flex items-center justify-center gap-2 rounded-xl bg-mapu-navy px-4 py-3 text-sm font-semibold text-white active:bg-mapu-deep shadow-xs"
                  >
                    <span>{t('mobileSurvey.openBoothWorkspace')}</span>
                    <ArrowRight className="w-4 h-4" />
                  </Link>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </SurveyorMobileShell>
  );
}
