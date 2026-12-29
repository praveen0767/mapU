'use client';

import type { ActiveMarkerMode, BoundaryVerificationStatus } from './types';

interface GeospatialLegendProps {
  markerMode: ActiveMarkerMode;
  boundaryStatus: BoundaryVerificationStatus;
  verifiedBoothCount: number;
  candidateCount: number;
  cadreTotal?: number;
  cadreBoothCount?: number;
  cadreLayerVisible?: boolean;
}

export function GeospatialLegend({
  markerMode,
  boundaryStatus,
  verifiedBoothCount,
  candidateCount,
  cadreTotal = 0,
  cadreBoothCount = 0,
  cadreLayerVisible = false,
}: GeospatialLegendProps) {
  const modeItems =
    markerMode === 'operational'
      ? [
          { label: 'Completed', color: '#059669' },
          { label: 'Work in Progress', color: '#2563EB' },
          { label: 'Assigned (Pending)', color: '#D97706' },
          { label: 'Unassigned', color: '#64748B' },
          { label: 'No Operational Data', color: '#94A3B8' },
        ]
      : markerMode === 'quality'
        ? [
            { label: 'Verified (Inside Boundary)', color: '#059669' },
            { label: 'Outside Boundary Warning', color: '#DC2626' },
          ]
        : [
            { label: '≥ 75% Complete', color: '#059669' },
            { label: '25% – 74%', color: '#2563EB' },
            { label: '1% – 24%', color: '#D97706' },
            { label: '0% / Unavailable Denom.', color: '#94A3B8' },
          ];

  return (
    <div className="px-3.5 py-2.5 border-t border-mapu-border bg-white flex flex-wrap items-center justify-between gap-3 text-[11px] text-mapu-muted">
      <div className="flex flex-wrap items-center gap-3">
        <span className="inline-flex items-center gap-1.5 font-semibold text-mapu-navy">
          <span className="w-3 h-3 rounded-xs border-2 border-mapu-navy bg-[#DCE6F5] inline-block" />
          <span>Boundary ({boundaryStatus})</span>
        </span>
        {modeItems.map((it) => (
          <span key={it.label} className="inline-flex items-center gap-1.5">
            <span
              className="w-2.5 h-2.5 rounded-full inline-block border border-white shadow-xs"
              style={{ backgroundColor: it.color }}
            />
            <span>{it.label}</span>
          </span>
        ))}
        {candidateCount > 0 && (
          <span className="inline-flex items-center gap-1.5 text-amber-800 font-medium">
            <span className="w-2.5 h-2.5 rounded-full border-2 border-amber-600 bg-amber-100 inline-block" />
            <span>Candidate Preview ({candidateCount})</span>
          </span>
        )}
        {cadreLayerVisible && cadreTotal > 0 && (
          <span className="inline-flex items-center gap-1.5 text-violet-900 font-medium">
            <span className="inline-flex items-center justify-center w-4 h-4 rounded-full border-2 border-violet-600 bg-violet-100 text-[8px] font-bold text-violet-900">
              #
            </span>
            <span>
              Party Cadre ({cadreTotal.toLocaleString()}) · {cadreBoothCount} booths
            </span>
          </span>
        )}
      </div>

      <div className="flex items-center gap-2 font-mono text-[10px]">
        <span className="px-2 py-0.5 rounded bg-mapu-canvas border border-mapu-border text-mapu-navy">
          Verified Pins: {verifiedBoothCount}
        </span>
        <span className="px-2 py-0.5 rounded bg-amber-50 border border-amber-200 text-amber-800 uppercase">
          SRID 4326 · {boundaryStatus}
        </span>
      </div>
    </div>
  );
}
