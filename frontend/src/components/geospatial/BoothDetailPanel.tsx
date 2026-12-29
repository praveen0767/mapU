'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import {
  ArrowUpRight,
  CheckCircle2,
  MapPin,
  MapPinOff,
  Search,
  ShieldCheck,
  Sparkles,
  Users,
  X,
} from 'lucide-react';
import { apiRequest } from '../../api/client';
import { StatusPill } from '../ui/EnterprisePrimitives';
import { BoothCadreCard, CadreConstituencyCard } from './CadreGeospatialSections';
import { GeographicQualityPanel } from './GeographicQualityPanel';
import { operationalStateLabel } from './mapLayers';
import type {
  BoothGeospatialOut,
  BoothOperationalMapItemOut,
  BoothVoterListOut,
  ConstituencyCadreGeospatialOut,
  ConstituencyGeometryOut,
  ConstituencyOperationalMapOut,
  GeographicQualityOut,
} from './types';

interface BoothDetailPanelProps {
  selectedBooth: BoothGeospatialOut | null;
  selectedOperational: BoothOperationalMapItemOut | null;
  constituencyGeometry: ConstituencyGeometryOut | null;
  constituencyOperational: ConstituencyOperationalMapOut | null;
  cadreData?: ConstituencyCadreGeospatialOut | null;
  quality: GeographicQualityOut | null;
  isAdmin: boolean;
  onSelectBooth?: (boothId: string) => void;
  onClearBooth: () => void;
  onOpenVerifyForBooth: (boothId: string) => void;
  onAskGappa: () => void;
}

export function BoothDetailPanel({
  selectedBooth,
  selectedOperational,
  constituencyGeometry,
  constituencyOperational,
  cadreData = null,
  quality,
  isAdmin,
  onSelectBooth,
  onClearBooth,
  onOpenVerifyForBooth,
  onAskGappa,
}: BoothDetailPanelProps) {
  const [voterGender, setVoterGender] = useState<'all' | 'male' | 'female'>('all');
  const [voterSearch, setVoterSearch] = useState('');
  const [votersPage, setVotersPage] = useState<BoothVoterListOut | null>(null);
  const [votersLoading, setVotersLoading] = useState(false);

  useEffect(() => {
    if (!selectedBooth) {
      setVotersPage(null);
      return;
    }
    let cancelled = false;
    setVotersLoading(true);
    const params = new URLSearchParams({ limit: '60', offset: '0' });
    if (voterGender !== 'all') params.set('gender', voterGender);
    if (voterSearch.trim()) params.set('q', voterSearch.trim());

    apiRequest<BoothVoterListOut>(
      `/geospatial/booths/${selectedBooth.booth_id}/voters?${params.toString()}`
    )
      .then((res) => {
        if (!cancelled) setVotersPage(res);
      })
      .catch(() => {
        if (!cancelled) setVotersPage(null);
      })
      .finally(() => {
        if (!cancelled) setVotersLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [selectedBooth, voterGender, voterSearch]);

  if (!selectedBooth) {
    const elec = constituencyOperational?.elector_summary;
    return (
      <div className="space-y-4">
        <div className="flex items-center justify-between gap-2 pb-2 border-b border-mapu-border">
          <div>
            <div className="text-[10px] font-bold uppercase tracking-wider text-mapu-muted">
              Constituency Intelligence
            </div>
            <h2 className="text-sm font-bold text-mapu-navy">
              {constituencyGeometry?.constituency_code || 'Constituency Overview'}
            </h2>
          </div>
          {constituencyGeometry && (
            <StatusPill
              label={constituencyGeometry.verification_status}
              tone={constituencyGeometry.verification_status === 'verified' ? 'emerald' : 'gold'}
            />
          )}
        </div>

        {elec && (
          <div className="rounded-lg border border-mapu-border bg-white p-3 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[10px] font-bold uppercase tracking-wider text-mapu-navy">
                Layer E · Official Elector Aggregate
              </span>
              {elec.roll_year && (
                <StatusPill
                  label={`${(elec.roll_type || 'roll').toUpperCase()} ${elec.roll_year}`}
                  tone="navy"
                />
              )}
            </div>
            {elec.available && elec.total_electors !== null ? (
              <>
                <div className="grid grid-cols-2 gap-2">
                  <div className="rounded bg-mapu-canvas px-2.5 py-1.5">
                    <div className="text-[10px] text-mapu-muted">Total Electors</div>
                    <div className="font-mono text-base font-bold text-mapu-navy">
                      {elec.total_electors.toLocaleString()}
                    </div>
                  </div>
                  <div className="rounded bg-mapu-canvas px-2.5 py-1.5">
                    <div className="text-[10px] text-mapu-muted">Male / Female</div>
                    <div className="font-mono text-xs font-semibold text-mapu-text mt-0.5">
                      {(elec.male_electors ?? 0).toLocaleString()} /{' '}
                      {(elec.female_electors ?? 0).toLocaleString()}
                    </div>
                  </div>
                </div>
                <p className="text-[10px] text-mapu-muted leading-snug">
                  Hover or click any of the 48 booth pins on the map to inspect Male &amp; Female
                  voters for that booth.
                </p>
              </>
            ) : (
              <p className="text-xs text-mapu-muted">{elec.note}</p>
            )}
          </div>
        )}

        {constituencyOperational && (
          <div className="rounded-lg border border-mapu-border bg-white p-3 space-y-2 text-xs">
            <div className="text-[10px] font-bold uppercase tracking-wider text-mapu-navy">
              Operational Coverage Summary
            </div>
            <div className="grid grid-cols-2 gap-y-1.5 text-[11px]">
              <span className="text-mapu-muted">Assigned booths</span>
              <span className="font-mono font-semibold text-mapu-navy text-right">
                {constituencyOperational.assigned_booths} / {constituencyOperational.total_booths}
              </span>
              <span className="text-mapu-muted">Surveys submitted</span>
              <span className="font-mono font-semibold text-mapu-navy text-right">
                {constituencyOperational.submitted_v1}
                {constituencyOperational.visit_1_completion_pct !== null
                  ? ` (${constituencyOperational.visit_1_completion_pct}%)`
                  : ''}
              </span>
              {constituencyOperational.submitted_v2 > 0 && (
                <>
                  <span className="text-mapu-muted">Legacy Visit 2</span>
                  <span className="font-mono font-semibold text-mapu-navy text-right">
                    {constituencyOperational.submitted_v2} / {constituencyOperational.eligible_v2}
                    {constituencyOperational.visit_2_completion_pct !== null
                      ? ` (${constituencyOperational.visit_2_completion_pct}%)`
                      : ''}
                  </span>
                </>
              )}
              <span className="text-mapu-muted">Pending / Drafts</span>
              <span className="font-mono text-mapu-text text-right">
                {constituencyOperational.pending_assignments} / {constituencyOperational.draft_visits}
              </span>
            </div>
          </div>
        )}

        <CadreConstituencyCard cadreData={cadreData} onSelectBooth={onSelectBooth} />

        <GeographicQualityPanel quality={quality} />
      </div>
    );
  }

  const vs = selectedBooth.voter_summary;
  const maleCount = votersPage?.male_count ?? vs?.male_count ?? 0;
  const femaleCount = votersPage?.female_count ?? vs?.female_count ?? 0;
  const totalVoters = maleCount + femaleCount;

  return (
    <div className="space-y-4">
      <div className="flex items-start justify-between gap-2 pb-2.5 border-b border-mapu-border">
        <div className="min-w-0">
          <div className="flex items-center gap-1.5">
            <span className="font-mono text-xs font-bold text-mapu-navy">
              {selectedBooth.booth_code}
            </span>
            <StatusPill
              label={selectedBooth.coordinate_status}
              tone={
                selectedBooth.coordinate_status === 'verified'
                  ? 'emerald'
                  : selectedBooth.coordinate_status === 'candidate'
                    ? 'gold'
                    : 'slate'
              }
            />
          </div>
          <h2 className="text-sm font-bold text-mapu-text leading-snug mt-0.5">
            {selectedBooth.polling_station_name}
          </h2>
          <div className="text-[11px] text-mapu-muted">{selectedBooth.constituency_code}</div>
        </div>
        <button
          type="button"
          onClick={onClearBooth}
          aria-label="Close booth detail"
          className="p-1 rounded border border-mapu-border text-mapu-muted hover:text-mapu-navy hover:bg-mapu-canvas"
        >
          <X className="w-3.5 h-3.5" />
        </button>
      </div>

      {/* Male & Female Booth Voter Names & Filterable Roster */}
      <div className="rounded-lg border border-mapu-border bg-white p-3 space-y-2.5">
        <div className="flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-mapu-navy">
            <Users className="w-3.5 h-3.5" />
            <span>Booth Voters ({totalVoters.toLocaleString()})</span>
          </span>
          <div className="flex items-center gap-1.5 text-[10px] font-mono font-bold">
            <span className="px-1.5 py-0.5 rounded bg-blue-50 text-blue-900 border border-blue-200">
              M: {maleCount}
            </span>
            <span className="px-1.5 py-0.5 rounded bg-rose-50 text-rose-900 border border-rose-200">
              F: {femaleCount}
            </span>
          </div>
        </div>

        <div className="grid grid-cols-3 gap-1 p-0.5 rounded bg-mapu-canvas border border-mapu-border text-[11px] font-semibold">
          {(['all', 'male', 'female'] as const).map((g) => (
            <button
              key={g}
              type="button"
              onClick={() => setVoterGender(g)}
              className={`py-1 rounded capitalize transition-colors ${
                voterGender === g
                  ? 'bg-mapu-navy text-white'
                  : 'text-mapu-muted hover:text-mapu-navy'
              }`}
            >
              {g === 'all' ? `All (${totalVoters})` : g === 'male' ? `Male (${maleCount})` : `Female (${femaleCount})`}
            </button>
          ))}
        </div>

        <div className="relative">
          <Search className="w-3.5 h-3.5 text-mapu-muted absolute left-2 top-1/2 -translate-y-1/2" />
          <input
            type="search"
            value={voterSearch}
            onChange={(e) => setVoterSearch(e.target.value)}
            placeholder="Search voter name or house no..."
            className="w-full h-8 rounded border border-mapu-border bg-white pl-7 pr-2 text-xs"
          />
        </div>

        <div className="max-h-48 overflow-y-auto rounded border border-mapu-border divide-y divide-mapu-border bg-mapu-canvas/30">
          {votersLoading ? (
            <div className="p-3 text-center text-[11px] text-mapu-muted">Loading booth voters…</div>
          ) : !votersPage || votersPage.items.length === 0 ? (
            <div className="p-3 text-center text-[11px] text-mapu-muted">
              No matching voter records for this booth.
            </div>
          ) : (
            votersPage.items.map((v) => {
              const isMale = (v.gender || '').toLowerCase().startsWith('m');
              return (
                <div
                  key={v.id}
                  className="px-2.5 py-1.5 flex items-center justify-between gap-2 text-[11px] bg-white"
                >
                  <div className="min-w-0">
                    <div className="font-medium text-mapu-text truncate">
                      <span className="font-mono text-[10px] text-mapu-muted mr-1.5">
                        #{v.serial_number}
                      </span>
                      {v.full_name}
                    </div>
                    {(v.house_no || v.age) && (
                      <div className="text-[10px] text-mapu-muted truncate">
                        {v.house_no ? `H.No ${v.house_no}` : ''}
                        {v.house_no && v.age ? ' · ' : ''}
                        {v.age ? `Age ${v.age}` : ''}
                      </div>
                    )}
                  </div>
                  <span
                    className={`shrink-0 px-1.5 py-0.5 rounded text-[9px] font-bold uppercase ${
                      isMale
                        ? 'bg-blue-50 text-blue-800 border border-blue-200'
                        : 'bg-rose-50 text-rose-800 border border-rose-200'
                    }`}
                  >
                    {isMale ? 'Male' : 'Female'}
                  </span>
                </div>
              );
            })
          )}
        </div>
        {votersPage && votersPage.total > votersPage.items.length && (
          <div className="text-[10px] text-mapu-muted text-right">
            Showing {votersPage.items.length} of {votersPage.total.toLocaleString()} voters — use
            search to filter.
          </div>
        )}
      </div>

      {/* Party Cadres mapped to this booth */}
      <BoothCadreCard boothId={selectedBooth.booth_id} cadreData={cadreData} />

      {/* Coordinate & Verification Block */}
      <div className="rounded-lg border border-mapu-border bg-mapu-canvas/50 p-3 space-y-2 text-xs">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[10px] font-bold uppercase tracking-wider text-mapu-navy">
            WGS84 Coordinates (SRID {selectedBooth.srid})
          </span>
          {selectedBooth.coordinate_status === 'verified' ? (
            <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-emerald-700">
              <CheckCircle2 className="w-3.5 h-3.5" />
              Marked
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-amber-800">
              <MapPinOff className="w-3.5 h-3.5" />
              Unavailable
            </span>
          )}
        </div>

        {selectedBooth.longitude !== null && selectedBooth.latitude !== null ? (
          <div className="font-mono text-xs font-semibold text-mapu-navy flex items-center gap-1.5">
            <MapPin className="w-3.5 h-3.5 text-emerald-600" />
            <span>
              {selectedBooth.latitude.toFixed(6)}°N, {selectedBooth.longitude.toFixed(6)}°E
            </span>
          </div>
        ) : (
          <p className="text-[11px] text-mapu-muted">No GPS coordinates stored.</p>
        )}

        {isAdmin && (
          <button
            type="button"
            onClick={() => onOpenVerifyForBooth(selectedBooth.booth_id)}
            className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-md border border-mapu-navy/30 bg-white text-xs font-semibold text-mapu-navy hover:bg-mapu-tint"
          >
            <ShieldCheck className="w-3.5 h-3.5" />
            <span>Refine / Verify Pin Location</span>
          </button>
        )}
      </div>

      {/* Operational Telemetry */}
      <div className="rounded-lg border border-mapu-border bg-white p-3 space-y-2 text-xs">
        <div className="flex items-center justify-between">
          <span className="text-[10px] font-bold uppercase tracking-wider text-mapu-navy">
            Operational Telemetry
          </span>
          <span className="font-semibold text-[11px] text-mapu-navy">
            {selectedOperational
              ? operationalStateLabel(selectedOperational.operational_state)
              : 'Unavailable'}
          </span>
        </div>
        <div className="grid grid-cols-2 gap-y-1.5 text-[11px]">
          <span className="text-mapu-muted">Assigned workload</span>
          <span className="font-mono font-semibold text-mapu-navy text-right">
            {selectedOperational ? selectedOperational.assigned_references : 'Unavailable'}
          </span>
          <span className="text-mapu-muted">Visit 1 submitted</span>
          <span className="font-mono font-semibold text-mapu-navy text-right">
            {selectedOperational
              ? `${selectedOperational.submitted_v1}${
                  selectedOperational.visit_1_pct !== null
                    ? ` (${selectedOperational.visit_1_pct}%)`
                    : ''
                }`
              : 'Unavailable'}
          </span>
          <span className="text-mapu-muted">Visit 2 submitted</span>
          <span className="font-mono font-semibold text-mapu-navy text-right">
            {selectedOperational
              ? `${selectedOperational.submitted_v2}/${selectedOperational.eligible_v2}${
                  selectedOperational.visit_2_pct !== null
                    ? ` (${selectedOperational.visit_2_pct}%)`
                    : ''
                }`
              : 'Unavailable'}
          </span>
        </div>
      </div>

      {/* Actions */}
      <div className="flex flex-col gap-2">
        <Link
          href={`/admin/operations/booths/${selectedBooth.booth_id}`}
          className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-md border border-mapu-border bg-white text-xs font-semibold text-mapu-navy hover:bg-mapu-canvas"
        >
          <span>Open Booth Operations Detail</span>
          <ArrowUpRight className="w-3.5 h-3.5" />
        </Link>
        <button
          type="button"
          onClick={onAskGappa}
          className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary"
        >
          <Sparkles className="w-3.5 h-3.5 text-mapu-gold" />
          <span>Ask GAPPA about {selectedBooth.booth_code}</span>
        </button>
      </div>
    </div>
  );
}
