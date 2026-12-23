'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import dynamic from 'next/dynamic';
import { MapPin, RefreshCw, ShieldCheck } from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { GeospatialMetricCards } from '../components/geospatial/GeospatialMetricCards';
import type {
  BoothGeospatialOut,
  BoothOperationalMapItemOut,
  ConstituencyBoothsGeospatialOut,
  ConstituencyGeometryOut,
  ConstituencyOperationalMapOut,
  GeographicQualityOut,
  LayerVisibilityState,
} from '../components/geospatial/types';
import {
  Button,
  DataQualityBadge,
  ErrorStatePanel,
  PageHeader,
  SectionCard,
  SkeletonBlock,
  StatusPill,
} from '../components/ui/EnterprisePrimitives';
import type { Constituency } from '../types';

const GeospatialMapCanvas = dynamic(
  () =>
    import('../components/geospatial/GeospatialMapCanvas').then((m) => m.GeospatialMapCanvas),
  {
    ssr: false,
    loading: () => (
      <div className="mapu-panel min-h-[520px] flex flex-col items-center justify-center gap-3 p-6">
        <SkeletonBlock className="h-5 w-48" />
        <SkeletonBlock className="h-3 w-72" />
      </div>
    ),
  }
);

export function CandidateGeospatialPage() {
  const [constituencies, setConstituencies] = useState<Constituency[]>([]);
  const [constituencyId, setConstituencyId] = useState('');
  const [geometry, setGeometry] = useState<ConstituencyGeometryOut | null>(null);
  const [boothsData, setBoothsData] = useState<ConstituencyBoothsGeospatialOut | null>(null);
  const [operational, setOperational] = useState<ConstituencyOperationalMapOut | null>(null);
  const [quality, setQuality] = useState<GeographicQualityOut | null>(null);
  const [selectedBoothId, setSelectedBoothId] = useState<string | null>(null);
  const [boothVoters, setBoothVoters] = useState<
    Array<{ id: string; serial_no: number | null; elector_name: string; short_address: string }>
  >([]);
  const [votersLoading, setVotersLoading] = useState(false);

  useEffect(() => {
    if (!constituencyId || !selectedBoothId) {
      setBoothVoters([]);
      return;
    }
    let cancelled = false;
    setVotersLoading(true);
    apiRequest<{
      items: Array<{ id: string; serial_no: number | null; elector_name: string; short_address: string }>;
    }>(`/geospatial/constituencies/${constituencyId}/booths/${selectedBoothId}/voters?limit=100`)
      .then((res) => {
        if (!cancelled) setBoothVoters(res.items || []);
      })
      .catch(() => {
        if (!cancelled) setBoothVoters([]);
      })
      .finally(() => {
        if (!cancelled) setVotersLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [constituencyId, selectedBoothId]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const visibility: LayerVisibilityState = {
    constituency_boundary: true,
    polling_station_markers: true,
    operational_coverage: true,
    visit_progression: false,
    elector_aggregates: true,
    data_quality: true,
  };

  useEffect(() => {
    apiRequest<Constituency[]>('/constituencies')
      .then((res) => {
        setConstituencies(res);
        const mandrem =
          res.find((c) => c.code.toUpperCase() === 'AC-01-MANDREM') ||
          res.find((c) => c.code.toUpperCase().startsWith('AC-01'));
        if (mandrem) setConstituencyId(mandrem.id);
        else if (res.length > 0) setConstituencyId(res[0].id);
        else setLoading(false);
      })
      .catch((err) => {
        setError(err instanceof ApiError ? err.message : 'Unable to load constituencies.');
        setLoading(false);
      });
  }, []);

  const fetchData = useCallback(async () => {
    if (!constituencyId) return;
    setLoading(true);
    setError(null);
    try {
      const [geomRes, boothsRes, opRes, qualRes] = await Promise.all([
        apiRequest<ConstituencyGeometryOut>(
          `/geospatial/constituencies/${constituencyId}/geometry`
        ),
        apiRequest<ConstituencyBoothsGeospatialOut>(
          `/geospatial/constituencies/${constituencyId}/booths`
        ),
        apiRequest<ConstituencyOperationalMapOut>(
          `/geospatial/constituencies/${constituencyId}/operational`
        ),
        apiRequest<GeographicQualityOut>(
          `/geospatial/constituencies/${constituencyId}/quality`
        ),
      ]);
      setGeometry(geomRes);
      setBoothsData(boothsRes);
      setOperational(opRes);
      setQuality(qualRes);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load geospatial aggregates.');
    } finally {
      setLoading(false);
    }
  }, [constituencyId]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const booths: BoothGeospatialOut[] = useMemo(() => boothsData?.booths || [], [boothsData]);
  const operationalByBoothId = useMemo(() => {
    const map: Record<string, BoothOperationalMapItemOut> = {};
    for (const item of operational?.booths || []) map[item.booth_id] = item;
    return map;
  }, [operational]);

  const selectedBooth = useMemo(
    () => booths.find((b) => b.booth_id === selectedBoothId) || null,
    [booths, selectedBoothId]
  );

  const verifiedBooths = booths.filter((b) => b.coordinate_status === 'verified').length;
  const unlocatedBooths = booths.length - verifiedBooths;

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Executive Geospatial Briefing"
        title="Constituency Geospatial Overview"
        subtitle="Approved constituency-level and booth-level aggregate coverage. Small counts below the provisional privacy threshold are suppressed; individual voter identities are strictly excluded."
        meta={
          <StatusPill label="Read-Only Executive View" tone="navy" />
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Constituency"
              value={constituencyId}
              onChange={(e) => {
                setConstituencyId(e.target.value);
                setSelectedBoothId(null);
              }}
              className="mapu-select h-9 text-xs font-semibold text-mapu-navy"
            >
              {constituencies.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.code} — {c.name}
                </option>
              ))}
            </select>
            <Button
              variant="primary"
              loading={loading}
              onClick={fetchData}
              leftIcon={<RefreshCw className="w-3.5 h-3.5" />}
            >
              Refresh
            </Button>
          </div>
        }
      />

      {error && <ErrorStatePanel message={error} onRetry={fetchData} />}

      <GeospatialMetricCards operational={operational} quality={quality} />

      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_340px] gap-5 items-start">
        <section aria-label="Constituency Map">
          <GeospatialMapCanvas
            constituencyGeometry={geometry}
            booths={booths}
            operationalByBoothId={operationalByBoothId}
            selectedBoothId={selectedBoothId}
            onSelectBooth={setSelectedBoothId}
            visibility={visibility}
            markerMode="operational"
            previewPin={null}
            mapPickMode={false}
            onRefresh={fetchData}
            onToggleQualityView={() => {}}
            loading={loading}
          />
        </section>

        <aside className="space-y-4">
          <SectionCard
            title={selectedBooth ? selectedBooth.booth_code : 'Constituency Aggregate Summary'}
            subtitle={
              selectedBooth
                ? selectedBooth.polling_station_name
                : 'Select a verified booth pin on the map to inspect its aggregate status.'
            }
          >
            {selectedBooth ? (
              <div className="space-y-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-mapu-muted">Coordinate Status</span>
                  <DataQualityBadge
                    state={
                      selectedBooth.coordinate_status === 'verified' ? 'verified' : 'unavailable'
                    }
                  />
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-mapu-muted">Aggregate Submissions</span>
                  <span className="font-mono font-bold text-mapu-navy">
                    {operationalByBoothId[selectedBooth.booth_id]?.submitted_v1 ?? 0}
                  </span>
                </div>
                <div className="pt-2 border-t border-mapu-border/70 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-mapu-navy">
                      Voter List ({boothVoters.length})
                    </span>
                    {votersLoading && <span className="text-mapu-muted">Loading…</span>}
                  </div>
                  <div className="max-h-64 overflow-y-auto divide-y divide-mapu-border/60 border border-mapu-border/70 rounded-md">
                    {boothVoters.map((v) => (
                      <div key={v.id} className="px-2.5 py-1.5">
                        <div className="font-medium text-mapu-navy truncate">
                          {v.serial_no ? `#${v.serial_no} ` : ''}
                          {v.elector_name}
                        </div>
                        <div className="text-[11px] text-mapu-muted truncate">
                          {v.short_address}
                        </div>
                      </div>
                    ))}
                    {!votersLoading && boothVoters.length === 0 && (
                      <div className="px-2.5 py-3 text-center text-mapu-muted">
                        No voter records loaded.
                      </div>
                    )}
                  </div>
                </div>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setSelectedBoothId(null)}
                  className="w-full"
                >
                  Clear Selection
                </Button>
              </div>
            ) : (
              <div className="space-y-3 text-xs">
                <div className="flex items-center justify-between py-1.5 border-b border-mapu-border/70">
                  <span className="text-mapu-muted">Verified Booth Markers</span>
                  <span className="font-mono font-bold text-mapu-navy">
                    {verifiedBooths} / {booths.length}
                  </span>
                </div>
                <div className="flex items-center justify-between py-1.5 border-b border-mapu-border/70">
                  <span className="text-mapu-muted">Unlocated Booths</span>
                  <span className="font-mono font-bold text-mapu-navy">{unlocatedBooths}</span>
                </div>
                {operational?.elector_summary?.available && (
                  <div className="flex items-center justify-between py-1.5 border-b border-mapu-border/70">
                    <span className="text-mapu-muted">Constituency Aggregate Electors</span>
                    <span className="font-mono font-bold text-mapu-navy">
                      {operational.elector_summary.total_electors?.toLocaleString()}
                    </span>
                  </div>
                )}
                <div className="rounded-md bg-mapu-tint/70 border border-mapu-navy/10 p-3 text-[11px] text-mapu-navy flex items-start gap-2">
                  <ShieldCheck className="w-4 h-4 text-mapu-navy shrink-0 mt-0.5" />
                  <span>
                    Candidate view enforces automatic small-group suppression and omits all
                    personal respondent or voter-roll records.
                  </span>
                </div>
              </div>
            )}
          </SectionCard>

          {unlocatedBooths > 0 && (
            <SectionCard title="Unlocated Polling Stations" subtitle="Listed without invented pins">
              <div className="space-y-1.5 max-h-48 overflow-y-auto text-xs">
                {booths
                  .filter((b) => b.coordinate_status !== 'verified')
                  .map((b) => (
                    <div
                      key={b.booth_id}
                      className="flex items-center gap-2 rounded border border-mapu-border px-2.5 py-1.5"
                    >
                      <MapPin className="w-3.5 h-3.5 text-mapu-muted shrink-0" />
                      <span className="font-mono font-bold text-mapu-navy">{b.booth_code}</span>
                      <span className="truncate text-mapu-muted">{b.polling_station_name}</span>
                    </div>
                  ))}
              </div>
            </SectionCard>
          )}
        </aside>
      </div>
    </div>
  );
}
