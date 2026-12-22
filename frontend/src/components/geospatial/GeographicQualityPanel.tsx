'use client';

import { AlertTriangle, CheckCircle2, Database, ShieldAlert } from 'lucide-react';
import { StatusPill } from '../ui/EnterprisePrimitives';
import type { GeographicQualityOut } from './types';

interface GeographicQualityPanelProps {
  quality: GeographicQualityOut | null;
}

export function GeographicQualityPanel({ quality }: GeographicQualityPanelProps) {
  if (!quality) {
    return (
      <div className="text-xs text-mapu-muted py-4 text-center">
        Geographic quality diagnostics unavailable.
      </div>
    );
  }

  return (
    <div className="space-y-3 text-xs">
      <div className="rounded-lg border border-mapu-border bg-mapu-canvas/50 p-3 space-y-2">
        <div className="flex items-center justify-between gap-2">
          <span className="font-bold text-mapu-navy uppercase tracking-wider text-[10px]">
            Boundary Verification
          </span>
          <StatusPill
            label={quality.boundary_verification_status}
            tone={quality.boundary_verification_status === 'verified' ? 'emerald' : 'gold'}
          />
        </div>
        <div className="text-[11px] text-mapu-text">
          {quality.boundary_source || 'Boundary source unavailable'}
        </div>
        <div className="flex items-center justify-between text-[11px] text-mapu-muted pt-1 border-t border-mapu-border">
          <span className="inline-flex items-center gap-1">
            <Database className="w-3 h-3" />
            <span>Storage</span>
          </span>
          <span className="font-mono text-mapu-navy">{quality.storage_mode}</span>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <div className="rounded-md border border-mapu-border bg-white p-2.5">
          <div className="text-[10px] uppercase text-mapu-muted">Verified Coords</div>
          <div className="font-mono text-sm font-bold text-emerald-700">
            {quality.verified_coordinates} / {quality.total_booths}
          </div>
        </div>
        <div className="rounded-md border border-mapu-border bg-white p-2.5">
          <div className="text-[10px] uppercase text-mapu-muted">Pending / Missing</div>
          <div className="font-mono text-sm font-bold text-amber-700">
            {quality.candidate_coordinates} cand · {quality.unavailable_coordinates} missing
          </div>
        </div>
      </div>

      {quality.outside_boundary_booths.length > 0 && (
        <div className="rounded-md border border-red-200 bg-red-50 p-2.5 text-[11px] text-red-800 space-y-1">
          <div className="font-bold flex items-center gap-1.5">
            <ShieldAlert className="w-3.5 h-3.5" />
            <span>Outside Constituency Boundary ({quality.outside_boundary_booths.length})</span>
          </div>
          <div className="font-mono">{quality.outside_boundary_booths.join(', ')}</div>
        </div>
      )}

      {quality.duplicate_coordinate_groups.length > 0 && (
        <div className="rounded-md border border-amber-200 bg-amber-50 p-2.5 text-[11px] text-amber-900 space-y-1">
          <div className="font-bold flex items-center gap-1.5">
            <AlertTriangle className="w-3.5 h-3.5" />
            <span>
              Shared-Building / Duplicate Coordinates ({quality.duplicate_coordinate_groups.length})
            </span>
          </div>
          {quality.duplicate_coordinate_groups.map((g, idx) => (
            <div key={idx} className="font-mono text-[10px]">
              {g.booth_codes.join(', ')} @ ({g.longitude}, {g.latitude})
            </div>
          ))}
        </div>
      )}

      <div className="space-y-1.5">
        <div className="text-[10px] font-bold uppercase tracking-wider text-mapu-muted">
          Data Governance & Limitations
        </div>
        <ul className="space-y-1.5">
          {quality.limitations.map((lim, i) => (
            <li
              key={i}
              className="flex items-start gap-1.5 text-[11px] text-mapu-muted leading-snug"
            >
              <CheckCircle2 className="w-3.5 h-3.5 text-mapu-navy shrink-0 mt-0.5" />
              <span>{lim}</span>
            </li>
          ))}
        </ul>
      </div>

      {quality.source_freshness_at && (
        <div className="text-[10px] text-mapu-muted font-mono pt-1 border-t border-mapu-border">
          Last verified/updated: {new Date(quality.source_freshness_at).toLocaleString()}
        </div>
      )}
    </div>
  );
}
