'use client';

import { Layers, Loader2, MapPin, RefreshCw, ShieldCheck } from 'lucide-react';
import type { SurveyPhaseDetail } from '../../types';

interface Props {
  phases: SurveyPhaseDetail[];
  selectedPhaseId: string | null;
  onSelectPhase: (phaseId: string) => void;
  surveyorName: string;
  effectiveBoothCodes: string[];
  effectiveScopeLoaded: boolean;
  loading: boolean;
  error: string | null;
  onRefresh: () => void;
}

export function ActivePhasePanel({
  phases,
  selectedPhaseId,
  onSelectPhase,
  surveyorName,
  effectiveBoothCodes,
  effectiveScopeLoaded,
  loading,
  error,
  onRefresh,
}: Props) {
  const activePhase = phases.find((p) => p.id === selectedPhaseId) ?? phases[0] ?? null;

  return (
    <section
      aria-label="Active Fieldwork Phase"
      className="rounded-xl border border-mapu-border bg-white p-3.5 shadow-xs space-y-2.5"
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          <Layers className="w-4 h-4 text-mapu-navy shrink-0" />
          <h2 className="text-xs font-bold uppercase tracking-wide text-mapu-navy">
            Active Fieldwork Phase
          </h2>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          disabled={loading}
          className="inline-flex items-center gap-1 rounded-lg border border-mapu-border bg-mapu-canvas px-2 py-1 text-[11px] font-semibold text-mapu-navy disabled:opacity-50"
        >
          <RefreshCw className={`w-3 h-3 ${loading ? 'animate-spin' : ''}`} />
          <span>Refresh</span>
        </button>
      </div>

      {loading && !activePhase && (
        <div className="flex items-center gap-2 text-xs text-mapu-muted py-1">
          <Loader2 className="w-3.5 h-3.5 animate-spin" />
          <span>Loading active fieldwork phase…</span>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800 flex items-center justify-between gap-2"
        >
          <span>{error}</span>
          <button type="button" onClick={onRefresh} className="font-bold underline shrink-0">
            Retry
          </button>
        </div>
      )}

      {!loading && !error && phases.length === 0 && (
        <div className="rounded-lg border border-dashed border-mapu-border bg-mapu-canvas p-3 text-xs text-mapu-muted space-y-1">
          <div className="font-semibold text-mapu-navy">No active fieldwork phase assigned</div>
          <p>
            Ask your coordinator or administrator to assign you to an active survey phase.
            {effectiveScopeLoaded && effectiveBoothCodes.length > 0
              ? ` Permanent booth scope: ${effectiveBoothCodes.join(' · ')}.`
              : ''}
          </p>
        </div>
      )}

      {activePhase && (
        <div className="space-y-2">
          {phases.length > 1 && (
            <div>
              <label
                htmlFor="active-phase-selector"
                className="block text-[11px] font-semibold text-mapu-muted mb-1"
              >
                Operational Phase ({phases.length} active)
              </label>
              <select
                id="active-phase-selector"
                value={activePhase.id}
                onChange={(e) => onSelectPhase(e.target.value)}
                className="w-full rounded-lg border border-mapu-border bg-mapu-canvas px-2.5 py-2 text-xs font-semibold text-mapu-navy"
              >
                {phases.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.code} — {p.name} ({p.booth_codes.length} booths)
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="rounded-lg border border-mapu-navy/15 bg-mapu-canvas p-3 space-y-2">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <div className="text-sm font-bold text-mapu-navy truncate">
                  {activePhase.name}
                </div>
                <div className="text-[11px] text-mapu-muted mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-0.5">
                  <span className="font-mono font-bold text-mapu-navy">{activePhase.code}</span>
                  <span>· {activePhase.constituency_code}</span>
                  <span>· Surveyor: {surveyorName}</span>
                </div>
              </div>
              <span className="shrink-0 inline-flex items-center gap-1 rounded-full bg-emerald-100 border border-emerald-200 px-2 py-0.5 text-[10px] font-bold uppercase text-emerald-800">
                <ShieldCheck className="w-3 h-3" />
                {activePhase.status}
              </span>
            </div>

            <div className="pt-1.5 border-t border-mapu-border/70 space-y-1">
              <div className="flex items-center gap-1.5 text-[11px] font-semibold text-mapu-navy">
                <MapPin className="w-3.5 h-3.5 text-mapu-muted shrink-0" />
                <span>
                  Phase Booths ({activePhase.booth_codes.length})
                </span>
              </div>
              <div className="text-xs font-mono font-semibold text-mapu-navy leading-relaxed break-words">
                {activePhase.booth_codes.length > 0
                  ? activePhase.booth_codes.join(' · ')
                  : 'No booths linked'}
              </div>

              {effectiveScopeLoaded && (
                <div className="text-[11px] text-mapu-muted pt-0.5">
                  Effective search scope ({effectiveBoothCodes.length} authorized booths):{' '}
                  <span className="font-mono text-slate-700">
                    {effectiveBoothCodes.length > 0 ? effectiveBoothCodes.join(' · ') : 'None'}
                  </span>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
