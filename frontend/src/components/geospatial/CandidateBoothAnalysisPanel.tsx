'use client';

import { useDeferredValue, useEffect, useState } from 'react';
import {
  BarChart3,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Info,
  MapPin,
  Search,
  Users,
  X,
} from 'lucide-react';
import { apiRequest, ApiError } from '../../api/client';
import { Button, StatusPill } from '../ui/EnterprisePrimitives';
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

const VOTER_PAGE_SIZE = 50;

interface CandidateBoothAnalysisPanelProps {
  selectedBooth: BoothGeospatialOut | null;
  selectedOperational: BoothOperationalMapItemOut | null;
  constituencyGeometry: ConstituencyGeometryOut | null;
  constituencyOperational: ConstituencyOperationalMapOut | null;
  cadreData: ConstituencyCadreGeospatialOut | null;
  quality: GeographicQualityOut | null;
  onSelectBooth?: (boothId: string) => void;
  onClearBooth: () => void;
}

function formatProgress(count: number, pct: number | null | undefined): string {
  if (pct === null || pct === undefined) return count.toLocaleString();
  return `${count.toLocaleString()} (${pct}%)`;
}

function ConstituencyOverview({
  constituencyGeometry,
  constituencyOperational,
  cadreData,
  quality,
  onSelectBooth,
}: {
  constituencyGeometry: ConstituencyGeometryOut | null;
  constituencyOperational: ConstituencyOperationalMapOut | null;
  cadreData: ConstituencyCadreGeospatialOut | null;
  quality: GeographicQualityOut | null;
  onSelectBooth?: (boothId: string) => void;
}) {
  const elec = constituencyOperational?.elector_summary;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-2 pb-2 border-b border-mapu-border">
        <div>
          <div className="text-[10px] font-bold uppercase tracking-wider text-mapu-muted">
            Constituency Analysis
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

      <div className="rounded-md border border-mapu-navy/15 bg-mapu-tint/50 px-3 py-2 text-[11px] text-mapu-navy flex items-start gap-2">
        <Info className="w-3.5 h-3.5 shrink-0 mt-0.5" />
        <span>
          Select any numbered booth pin on the map or pick a booth from the list to open its voter
          roster and booth-level analysis.
        </span>
      </div>

      {elec && (
        <div className="rounded-lg border border-mapu-border bg-white p-3 space-y-2">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[10px] font-bold uppercase tracking-wider text-mapu-navy">
              Official Elector Aggregate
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
                Official constituency-level elector aggregate from the published roll. Individual
                booth rosters open when a polling station is selected.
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
            <span className="text-mapu-muted">Submissions recorded</span>
            <span className="font-mono font-semibold text-mapu-navy text-right">
              {formatProgress(
                constituencyOperational.submitted_v1,
                constituencyOperational.visit_1_completion_pct
              )}
            </span>
            {constituencyOperational.submitted_v2 > 0 && (
              <>
                <span className="text-mapu-muted">Visit 2 submissions</span>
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
              {constituencyOperational.pending_assignments} /{' '}
              {constituencyOperational.draft_visits}
            </span>
          </div>
          <p className="text-[10px] text-mapu-muted leading-snug border-t border-mapu-border/70 pt-1.5">
            Aggregate coverage only. Submission counts below the candidate privacy threshold are
            suppressed; survey responses and respondent details are never included.
          </p>
        </div>
      )}

      <CadreConstituencyCard cadreData={cadreData} onSelectBooth={onSelectBooth} />

      <GeographicQualityPanel quality={quality} />
    </div>
  );
}

function SelectedBoothAnalysis({
  booth,
  operational,
  cadreData,
  onClearBooth,
}: {
  booth: BoothGeospatialOut;
  operational: BoothOperationalMapItemOut | null;
  cadreData: ConstituencyCadreGeospatialOut | null;
  onClearBooth: () => void;
}) {
  const [voterGender, setVoterGender] = useState<'all' | 'male' | 'female'>('all');
  const [voterSearch, setVoterSearch] = useState('');
  const deferredVoterSearch = useDeferredValue(voterSearch);
  const [voterOffset, setVoterOffset] = useState(0);
  const [votersPage, setVotersPage] = useState<BoothVoterListOut | null>(null);
  const [votersLoading, setVotersLoading] = useState(true);
  const [votersError, setVotersError] = useState<string | null>(null);
  const [reloadToken, setReloadToken] = useState(0);

  const trimmedSearch = deferredVoterSearch.trim();

  useEffect(() => {
    let cancelled = false;
    setVotersLoading(true);
    setVotersError(null);
    const params = new URLSearchParams({
      limit: String(VOTER_PAGE_SIZE),
      offset: String(voterOffset),
    });
    if (voterGender !== 'all') params.set('gender', voterGender);
    if (trimmedSearch) params.set('q', trimmedSearch);

    apiRequest<BoothVoterListOut>(
      `/geospatial/booths/${booth.booth_id}/voters?${params.toString()}`
    )
      .then((res) => {
        if (!cancelled) setVotersPage(res);
      })
      .catch((err) => {
        if (!cancelled) {
          setVotersError(
            err instanceof ApiError ? err.message : 'Unable to load the booth voter list.'
          );
        }
      })
      .finally(() => {
        if (!cancelled) setVotersLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [booth.booth_id, voterGender, trimmedSearch, voterOffset, reloadToken]);

  const vs = booth.voter_summary;
  const maleCount = votersPage?.male_count ?? vs?.male_count ?? 0;
  const femaleCount = votersPage?.female_count ?? vs?.female_count ?? 0;
  const otherCount =
    vs?.other_count ?? Math.max(0, (vs?.total_voters ?? 0) - maleCount - femaleCount);
  const totalVoters = vs?.total_voters ?? maleCount + femaleCount;

  const hasVoterFilters = voterGender !== 'all' || voterSearch.trim() !== '';
  const showingFrom = votersPage && votersPage.total > 0 ? votersPage.offset + 1 : 0;
  const showingTo = votersPage
    ? Math.min(votersPage.offset + votersPage.items.length, votersPage.total)
    : 0;

  const resetVoterFilters = () => {
    setVoterGender('all');
    setVoterSearch('');
    setVoterOffset(0);
  };

  return (
    <div className="space-y-4">
      <div className="flex items-start justify-between gap-2 pb-2.5 border-b border-mapu-border">
        <div className="min-w-0">
          <div className="flex items-center gap-1.5 flex-wrap">
            <span className="font-mono text-xs font-bold text-mapu-navy">
              {booth.booth_code}
            </span>
            <StatusPill
              label={booth.coordinate_status}
              tone={
                booth.coordinate_status === 'verified'
                  ? 'emerald'
                  : booth.coordinate_status === 'candidate'
                    ? 'gold'
                    : 'slate'
              }
            />
          </div>
          <h2 className="text-sm font-bold text-mapu-text leading-snug mt-0.5">
            {booth.polling_station_name}
          </h2>
          <div className="text-[11px] text-mapu-muted">{booth.constituency_code}</div>
        </div>
        <button
          type="button"
          onClick={onClearBooth}
          aria-label="Close booth analysis"
          className="p-1 rounded border border-mapu-border text-mapu-muted hover:text-mapu-navy hover:bg-mapu-canvas shrink-0"
        >
          <X className="w-3.5 h-3.5" />
        </button>
      </div>

      {/* Booth Voter Roster */}
      <div className="rounded-lg border border-mapu-border bg-white p-3 space-y-2.5">
        <div className="flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-mapu-navy">
            <Users className="w-3.5 h-3.5" />
            <span>Booth Voters ({totalVoters.toLocaleString()})</span>
          </span>
          <div className="flex items-center gap-1.5 text-[10px] font-mono font-bold">
            <span className="px-1.5 py-0.5 rounded bg-blue-50 text-blue-900 border border-blue-200">
              M: {maleCount.toLocaleString()}
            </span>
            <span className="px-1.5 py-0.5 rounded bg-rose-50 text-rose-900 border border-rose-200">
              F: {femaleCount.toLocaleString()}
            </span>
          </div>
        </div>

        <div className="grid grid-cols-3 gap-1 p-0.5 rounded bg-mapu-canvas border border-mapu-border text-[11px] font-semibold">
          {(['all', 'male', 'female'] as const).map((g) => (
            <button
              key={g}
              type="button"
              aria-pressed={voterGender === g}
              onClick={() => {
                setVoterGender(g);
                setVoterOffset(0);
              }}
              className={`py-1 rounded capitalize transition-colors ${
                voterGender === g
                  ? 'bg-mapu-navy text-white'
                  : 'text-mapu-muted hover:text-mapu-navy'
              }`}
            >
              {g === 'all'
                ? `All (${totalVoters.toLocaleString()})`
                : g === 'male'
                  ? `Male (${maleCount.toLocaleString()})`
                  : `Female (${femaleCount.toLocaleString()})`}
            </button>
          ))}
        </div>

        <div className="relative">
          <Search className="w-3.5 h-3.5 text-mapu-muted absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="search"
            value={voterSearch}
            onChange={(e) => {
              setVoterSearch(e.target.value);
              setVoterOffset(0);
            }}
            placeholder="Search voter name, house no, serial or relative..."
            aria-label="Search booth voters"
            className="w-full h-8 rounded border border-mapu-border bg-white pl-8 pr-2.5 text-xs"
          />
        </div>

        {votersError ? (
          <div
            role="alert"
            className="rounded border border-mapu-red/30 bg-red-50 px-2.5 py-3 text-[11px] text-mapu-red space-y-2"
          >
            <p>{votersError}</p>
            <button
              type="button"
              onClick={() => setReloadToken((n) => n + 1)}
              className="font-semibold underline underline-offset-2"
            >
              Retry voter list
            </button>
          </div>
        ) : (
          <>
            <div
              className={`max-h-64 overflow-y-auto rounded border border-mapu-border divide-y divide-mapu-border bg-mapu-canvas/30 ${
                votersLoading && votersPage ? 'opacity-60' : ''
              }`}
            >
              {votersLoading && !votersPage ? (
                <div className="p-3 text-center text-[11px] text-mapu-muted">
                  Loading booth voters…
                </div>
              ) : !votersPage || votersPage.items.length === 0 ? (
                <div className="p-3 text-center text-[11px] text-mapu-muted">
                  {hasVoterFilters
                    ? 'No voters match the current search or gender filter.'
                    : 'No voter records are available for this booth.'}
                </div>
              ) : (
                votersPage.items.map((v) => {
                  const g = (v.gender || '').toLowerCase();
                  const isMale = g.startsWith('m');
                  const isFemale = g.startsWith('f');
                  const meta = [
                    v.house_no ? `H.No ${v.house_no}` : null,
                    v.age ? `Age ${v.age}` : null,
                    v.relative_name ? `Rel: ${v.relative_name}` : null,
                  ]
                    .filter(Boolean)
                    .join(' · ');
                  return (
                    <div
                      key={v.id}
                      className="px-2.5 py-2 flex items-start justify-between gap-2 text-[11px] bg-white"
                    >
                      <div className="min-w-0">
                        <div className="font-medium text-mapu-text truncate">
                          <span className="font-mono text-[10px] text-mapu-muted mr-1.5">
                            #{v.serial_number}
                          </span>
                          {v.full_name}
                        </div>
                        <div
                          className="text-[10px] text-mapu-muted truncate"
                          title={meta || undefined}
                        >
                          {meta || 'No address details recorded'}
                        </div>
                      </div>
                      <span
                        className={`shrink-0 px-1.5 py-0.5 rounded text-[9px] font-bold uppercase ${
                          isMale
                            ? 'bg-blue-50 text-blue-800 border border-blue-200'
                            : isFemale
                              ? 'bg-rose-50 text-rose-800 border border-rose-200'
                              : 'bg-slate-100 text-slate-700 border border-slate-200'
                        }`}
                      >
                        {isMale ? 'Male' : isFemale ? 'Female' : 'Other'}
                      </span>
                    </div>
                  );
                })
              )}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 text-[10px] text-mapu-muted">
              <span>
                {votersPage && votersPage.total > 0
                  ? `Showing ${showingFrom.toLocaleString()}–${showingTo.toLocaleString()} of ${votersPage.total.toLocaleString()}${
                      hasVoterFilters ? ' matching' : ''
                    } voters`
                  : hasVoterFilters
                    ? 'No matching voters'
                    : 'No voters listed'}
              </span>
              <div className="flex items-center gap-1.5">
                {hasVoterFilters && (
                  <button
                    type="button"
                    onClick={resetVoterFilters}
                    className="h-7 px-2 rounded border border-mapu-border bg-white text-[10px] font-semibold text-mapu-muted hover:text-mapu-navy"
                  >
                    Reset
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setVoterOffset((o) => Math.max(0, o - VOTER_PAGE_SIZE))}
                  disabled={voterOffset === 0 || votersLoading}
                  aria-label="Previous voter page"
                  className="h-7 px-2 inline-flex items-center gap-0.5 rounded border border-mapu-border bg-white text-mapu-navy font-semibold disabled:opacity-40"
                >
                  <ChevronLeft className="w-3 h-3" />
                  <span>Prev</span>
                </button>
                <button
                  type="button"
                  onClick={() => setVoterOffset((o) => o + VOTER_PAGE_SIZE)}
                  disabled={
                    !votersPage ||
                    voterOffset + VOTER_PAGE_SIZE >= votersPage.total ||
                    votersLoading
                  }
                  aria-label="Next voter page"
                  className="h-7 px-2 inline-flex items-center gap-0.5 rounded border border-mapu-border bg-white text-mapu-navy font-semibold disabled:opacity-40"
                >
                  <span>Next</span>
                  <ChevronRight className="w-3 h-3" />
                </button>
              </div>
            </div>
          </>
        )}
      </div>

      {/* Party Cadres mapped to this booth */}
      <BoothCadreCard boothId={booth.booth_id} cadreData={cadreData} />

      {/* Booth Analysis (aggregate only) */}
      <div className="rounded-lg border border-mapu-border bg-white p-3 space-y-2.5 text-xs">
        <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-mapu-navy">
          <BarChart3 className="w-3.5 h-3.5" />
          <span>Booth Analysis</span>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <div className="rounded bg-mapu-canvas px-2.5 py-1.5">
            <div className="text-[10px] text-mapu-muted">Total Voters</div>
            <div className="font-mono text-sm font-bold text-mapu-navy">
              {totalVoters.toLocaleString()}
            </div>
          </div>
          <div className="rounded bg-mapu-canvas px-2.5 py-1.5">
            <div className="text-[10px] text-mapu-muted">Male / Female</div>
            <div className="font-mono text-xs font-semibold text-mapu-text mt-0.5">
              {maleCount.toLocaleString()} / {femaleCount.toLocaleString()}
            </div>
            {otherCount > 0 && (
              <div className="text-[10px] text-mapu-muted">
                Other: {otherCount.toLocaleString()}
              </div>
            )}
          </div>
        </div>

        <div className="pt-1.5 border-t border-mapu-border/70 space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[10px] font-bold uppercase tracking-wider text-mapu-muted">
              Operational Coverage
            </span>
            <span className="font-semibold text-mapu-navy">
              {operational
                ? operationalStateLabel(operational.operational_state)
                : 'No Operational Data'}
            </span>
          </div>
          <div className="grid grid-cols-2 gap-y-1.5 text-[11px]">
            <span className="text-mapu-muted">Assigned workload</span>
            <span className="font-mono font-semibold text-mapu-navy text-right">
              {operational ? operational.assigned_references.toLocaleString() : '0'}
            </span>
            <span className="text-mapu-muted">Visit 1 submitted</span>
            <span className="font-mono font-semibold text-mapu-navy text-right">
              {operational
                ? formatProgress(operational.submitted_v1, operational.visit_1_pct)
                : '0'}
            </span>
            {(operational?.eligible_v2 ?? 0) > 0 || (operational?.submitted_v2 ?? 0) > 0 ? (
              <>
                <span className="text-mapu-muted">Visit 2 submitted</span>
                <span className="font-mono font-semibold text-mapu-navy text-right">
                  {operational
                    ? `${operational.submitted_v2} / ${operational.eligible_v2}${
                        operational.visit_2_pct !== null
                          ? ` (${operational.visit_2_pct}%)`
                          : ''
                      }`
                    : '0'}
                </span>
              </>
            ) : null}
            <span className="text-mapu-muted">Pending / Drafts</span>
            <span className="font-mono text-mapu-text text-right">
              {operational
                ? `${operational.pending_assignments} / ${operational.draft_visits}`
                : '0 / 0'}
            </span>
          </div>
          <p className="text-[10px] text-mapu-muted leading-snug">
            Aggregate booth coverage only. Small submission counts are suppressed; survey answers,
            family-survey grade responses, and respondent details are excluded.
          </p>
        </div>
      </div>

      {/* Polling Station Location */}
      <div className="rounded-lg border border-mapu-border bg-mapu-canvas/50 p-3 space-y-2 text-xs">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[10px] font-bold uppercase tracking-wider text-mapu-navy">
            Polling Station Location
          </span>
          {booth.coordinate_status === 'verified' ? (
            <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-emerald-700">
              <CheckCircle2 className="w-3.5 h-3.5" />
              Verified
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-amber-800">
              <MapPin className="w-3.5 h-3.5" />
              {booth.coordinate_status}
            </span>
          )}
        </div>
        {booth.longitude !== null && booth.latitude !== null ? (
          <div className="font-mono text-xs font-semibold text-mapu-navy flex items-center gap-1.5">
            <MapPin className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
            <span>
              {booth.latitude.toFixed(6)}°N, {booth.longitude.toFixed(6)}°E
            </span>
          </div>
        ) : (
          <p className="text-[11px] text-mapu-muted">
            No verified GPS coordinates recorded for this booth.
          </p>
        )}
        {booth.within_constituency_boundary === false && (
          <p className="text-[11px] text-red-700 font-medium">
            Coordinate falls outside the constituency boundary — flagged for data-quality review.
          </p>
        )}
      </div>

      <Button variant="secondary" size="sm" onClick={onClearBooth} className="w-full">
        Clear Booth Selection
      </Button>
    </div>
  );
}

export function CandidateBoothAnalysisPanel({
  selectedBooth,
  selectedOperational,
  constituencyGeometry,
  constituencyOperational,
  cadreData,
  quality,
  onSelectBooth,
  onClearBooth,
}: CandidateBoothAnalysisPanelProps) {
  if (!selectedBooth) {
    return (
      <ConstituencyOverview
        constituencyGeometry={constituencyGeometry}
        constituencyOperational={constituencyOperational}
        cadreData={cadreData}
        quality={quality}
        onSelectBooth={onSelectBooth}
      />
    );
  }

  return (
    <SelectedBoothAnalysis
      key={selectedBooth.booth_id}
      booth={selectedBooth}
      operational={selectedOperational}
      cadreData={cadreData}
      onClearBooth={onClearBooth}
    />
  );
}
