'use client';

import type { HoveredFeatureInfo } from './types';
import { operationalStateLabel } from './mapLayers';

interface BoothHoverTooltipProps {
  hover: HoveredFeatureInfo | null;
}

function formatPctOrUnavailable(val: number | null | undefined, num: number, den: number): string {
  if (den <= 0 || val === null || val === undefined) return 'No data';
  return `${val}% (${num}/${den})`;
}

export function BoothHoverTooltip({ hover }: BoothHoverTooltipProps) {
  if (!hover) return null;

  const boxW = hover.kind === 'constituency' ? 280 : hover.kind === 'cadre' ? 304 : 344;
  const boxH = hover.kind === 'constituency' ? 120 : hover.kind === 'cadre' ? 260 : 320;
  const cw = hover.containerWidth || 720;
  const ch = hover.containerHeight || 560;

  let left = hover.x + 14;
  if (left + boxW > cw - 10) {
    left = Math.max(10, hover.x - boxW - 14);
  }
  let top = hover.y + 14;
  if (top + boxH > ch - 10) {
    top = Math.max(10, ch - boxH - 10);
  }

  const style: React.CSSProperties = { left, top };

  if (hover.kind === 'constituency' && hover.constituency) {
    const c = hover.constituency;
    return (
      <div
        style={style}
        className="absolute z-20 pointer-events-none w-[280px] rounded-lg border border-mapu-border bg-white/95 backdrop-blur-xs shadow-lg p-3 text-xs space-y-1.5"
      >
        <div className="flex items-center justify-between gap-2">
          <span className="font-mono font-bold text-mapu-navy">{c.constituency_code}</span>
          <span className="px-1.5 py-0.5 rounded bg-amber-50 border border-amber-200 text-amber-800 text-[10px] font-semibold uppercase">
            {c.verification_status}
          </span>
        </div>
        <div className="font-semibold text-mapu-text">{c.constituency_name}</div>
        <div className="text-[11px] text-mapu-muted">
          Feature: <span className="font-mono">{c.feature_id || 'Unavailable'}</span> · SRID{' '}
          {c.srid}
        </div>
        <div className="pt-1 border-t border-mapu-border text-[10px] text-mapu-muted">
          Hover any numbered booth pin (1–48) to inspect Male &amp; Female voters.
        </div>
      </div>
    );
  }

  if (hover.kind === 'cadre' && hover.cadre) {
    const c = hover.cadre;
    const mapped = c.longitude !== null && c.latitude !== null;
    return (
      <div
        style={style}
        className="absolute z-30 pointer-events-none w-[304px] rounded-lg border border-violet-300 bg-white/97 backdrop-blur-xs shadow-2xl p-3 text-xs space-y-2"
      >
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="font-mono font-bold text-violet-900">{c.booth_code}</div>
            <div className="font-semibold text-mapu-text leading-snug line-clamp-2">
              {c.polling_station_name}
            </div>
          </div>
          <span className="shrink-0 px-1.5 py-0.5 rounded bg-violet-100 border border-violet-200 text-violet-900 font-mono text-[10px] font-bold">
            {c.cadre_count} {c.cadre_count === 1 ? 'cadre' : 'cadres'}
          </span>
        </div>

        <div className="text-[10px] text-mapu-muted">
          {mapped
            ? 'Plotted at this polling station’s verified coordinate.'
            : 'Unmapped booth — no verified coordinate for map placement.'}
        </div>

        <div className="pt-1.5 border-t border-mapu-border space-y-1">
          <div className="text-[10px] font-bold uppercase tracking-wider text-violet-900">
            Party Cadre Members
          </div>
          {c.cadres.length > 0 ? (
            <ul className="space-y-0.5 text-[10px] text-slate-800 leading-tight">
              {c.cadres.slice(0, 5).map((m) => (
                <li key={m.id} className="truncate">
                  • {m.full_name}{' '}
                  <span className="text-mapu-muted">({m.village})</span>
                </li>
              ))}
              {c.cadres.length > 5 && (
                <li className="text-[9px] font-semibold text-violet-800 pt-0.5">
                  +{c.cadres.length - 5} more (click badge)
                </li>
              )}
            </ul>
          ) : (
            <div className="text-[10px] text-mapu-muted italic">No cadre names available.</div>
          )}
        </div>

        <div className="pt-1 border-t border-mapu-border text-[10px] text-mapu-muted">
          Click the purple badge to open this booth&rsquo;s cadre list and booth analysis.
        </div>
      </div>
    );
  }

  if ((hover.kind === 'booth' || hover.kind === 'candidate') && hover.booth) {
    const b = hover.booth;
    const op = hover.operational;
    const vs = b.voter_summary;
    const maleNames = vs?.male_voter_names || [];
    const femaleNames = vs?.female_voter_names || [];
    const maleCount = vs?.male_count ?? 0;
    const femaleCount = vs?.female_count ?? 0;
    const totalVoters = vs?.total_voters ?? 0;

    return (
      <div
        style={style}
        className="absolute z-30 pointer-events-none w-[344px] rounded-lg border border-mapu-navy/25 bg-white/97 backdrop-blur-xs shadow-2xl p-3 text-xs space-y-2"
      >
        {/* Booth Header */}
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="font-mono font-bold text-mapu-navy">{b.booth_code}</div>
            <div className="font-semibold text-mapu-text leading-snug line-clamp-2">
              {b.polling_station_name}
            </div>
          </div>
          <span className="shrink-0 px-1.5 py-0.5 rounded bg-mapu-tint text-mapu-navy font-mono text-[10px] font-bold">
            {totalVoters.toLocaleString()} voters
          </span>
        </div>

        {/* Male & Female Voter Counts + Names */}
        <div className="grid grid-cols-2 gap-2 pt-1.5 border-t border-mapu-border">
          <div className="rounded-md border border-blue-200 bg-blue-50/60 p-2 space-y-1">
            <div className="flex items-center justify-between">
              <span className="text-[10px] font-bold uppercase tracking-wider text-blue-900">
                Male Voters
              </span>
              <span className="font-mono text-[11px] font-bold text-blue-900">
                {maleCount.toLocaleString()}
              </span>
            </div>
            {maleNames.length > 0 ? (
              <ul className="space-y-0.5 text-[10px] text-slate-800 leading-tight">
                {maleNames.slice(0, 5).map((name, idx) => (
                  <li key={idx} className="truncate">
                    • {name}
                  </li>
                ))}
                {maleCount > 5 && (
                  <li className="text-[9px] font-semibold text-blue-800 pt-0.5">
                    +{(maleCount - 5).toLocaleString()} more (click pin)
                  </li>
                )}
              </ul>
            ) : (
              <div className="text-[10px] text-mapu-muted italic">Unavailable</div>
            )}
          </div>

          <div className="rounded-md border border-rose-200 bg-rose-50/60 p-2 space-y-1">
            <div className="flex items-center justify-between">
              <span className="text-[10px] font-bold uppercase tracking-wider text-rose-900">
                Female Voters
              </span>
              <span className="font-mono text-[11px] font-bold text-rose-900">
                {femaleCount.toLocaleString()}
              </span>
            </div>
            {femaleNames.length > 0 ? (
              <ul className="space-y-0.5 text-[10px] text-slate-800 leading-tight">
                {femaleNames.slice(0, 5).map((name, idx) => (
                  <li key={idx} className="truncate">
                    • {name}
                  </li>
                ))}
                {femaleCount > 5 && (
                  <li className="text-[9px] font-semibold text-rose-800 pt-0.5">
                    +{(femaleCount - 5).toLocaleString()} more (click pin)
                  </li>
                )}
              </ul>
            ) : (
              <div className="text-[10px] text-mapu-muted italic">Unavailable</div>
            )}
          </div>
        </div>

        {/* Operational Snapshot */}
        <div className="grid grid-cols-2 gap-x-3 gap-y-0.5 pt-1.5 border-t border-mapu-border text-[10px]">
          <span className="text-mapu-muted">Survey Status</span>
          <span className="font-semibold text-mapu-navy text-right">
            {op ? operationalStateLabel(op.operational_state) : 'Unavailable'}
          </span>
          <span className="text-mapu-muted">Visit 1 / Visit 2</span>
          <span className="font-mono text-mapu-text text-right">
            {op
              ? `${formatPctOrUnavailable(op.visit_1_pct, op.submitted_v1, op.assigned_references)} · V2 ${op.submitted_v2}`
              : 'Unavailable'}
          </span>
          {hover.cadre && hover.cadre.cadre_count > 0 && (
            <>
              <span className="text-mapu-muted">Party Cadres</span>
              <span className="font-semibold text-violet-900 text-right">
                {hover.cadre.cadre_count}{' '}
                {hover.cadre.cadre_count === 1 ? 'cadre' : 'cadres'}
                {hover.cadre.villages.length > 0
                  ? ` · ${hover.cadre.villages.slice(0, 2).join(', ')}`
                  : ''}
              </span>
            </>
          )}
        </div>
      </div>
    );
  }

  return null;
}
