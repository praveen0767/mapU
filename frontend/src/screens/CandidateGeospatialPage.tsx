'use client';

import { useCallback, useDeferredValue, useEffect, useMemo, useState } from 'react';
import dynamic from 'next/dynamic';
import {
  CalendarRange,
  Layers,
  List,
  MapPin,
  Palette,
  RefreshCw,
  Search,
  Users,
} from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { CandidateBoothAnalysisPanel } from '../components/geospatial/CandidateBoothAnalysisPanel';
import { GeospatialLayerControl } from '../components/geospatial/GeospatialLayerControl';
import { GeospatialMetricCards } from '../components/geospatial/GeospatialMetricCards';
import {
  getBoothMarkerColor,
  operationalStateLabel,
} from '../components/geospatial/mapLayers';
import type {
  ActiveMarkerMode,
  BoothGeospatialOut,
  BoothOperationalMapItemOut,
  ConstituencyBoothsGeospatialOut,
  ConstituencyCadreGeospatialOut,
  ConstituencyGeometryOut,
  ConstituencyLayersOut,
  ConstituencyOperationalMapOut,
  GeographicQualityOut,
  LayerVisibilityState,
} from '../components/geospatial/types';
import {
  Button,
  EmptyStatePanel,
  ErrorStatePanel,
  PageHeader,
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

type LeftTab = 'booths' | 'layers';

const MARKER_MODE_LABELS: Record<ActiveMarkerMode, string> = {
  operational: 'Operational status',
  visit_1: 'Visit 1 coverage',
  visit_2: 'Visit 2 coverage',
  overall: 'Overall coverage',
  quality: 'Geographic data quality',
};

export function CandidateGeospatialPage() {
  const [constituencies, setConstituencies] = useState<Constituency[]>([]);
  const [constituencyId, setConstituencyId] = useState('');
  const [periodStart, setPeriodStart] = useState('');
  const [periodEnd, setPeriodEnd] = useState('');
  const [showPeriod, setShowPeriod] = useState(false);

  const [geometry, setGeometry] = useState<ConstituencyGeometryOut | null>(null);
  const [boothsData, setBoothsData] = useState<ConstituencyBoothsGeospatialOut | null>(null);
  const [operational, setOperational] = useState<ConstituencyOperationalMapOut | null>(null);
  const [quality, setQuality] = useState<GeographicQualityOut | null>(null);
  const [layersData, setLayersData] = useState<ConstituencyLayersOut | null>(null);
  const [cadreData, setCadreData] = useState<ConstituencyCadreGeospatialOut | null>(null);

  const [leftTab, setLeftTab] = useState<LeftTab>('booths');
  const [boothSearch, setBoothSearch] = useState('');
  const deferredBoothSearch = useDeferredValue(boothSearch);
  const [selectedBoothId, setSelectedBoothId] = useState<string | null>(null);

  const [markerMode, setMarkerMode] = useState<ActiveMarkerMode>('operational');
  const [visibility, setVisibility] = useState<LayerVisibilityState>({
    constituency_boundary: true,
    polling_station_markers: true,
    operational_coverage: true,
    visit_progression: false,
    elector_aggregates: true,
    data_quality: true,
    cadre_locations: true,
  });

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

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
      const opParams = new URLSearchParams();
      if (periodStart) opParams.set('period_start', periodStart);
      if (periodEnd) opParams.set('period_end', periodEnd);
      const opQs = opParams.toString() ? `?${opParams.toString()}` : '';

      const [geomRes, boothsRes, opRes, qualRes, layersRes, cadresRes] = await Promise.all([
        apiRequest<ConstituencyGeometryOut>(
          `/geospatial/constituencies/${constituencyId}/geometry`
        ),
        apiRequest<ConstituencyBoothsGeospatialOut>(
          `/geospatial/constituencies/${constituencyId}/booths`
        ),
        apiRequest<ConstituencyOperationalMapOut>(
          `/geospatial/constituencies/${constituencyId}/operational${opQs}`
        ),
        apiRequest<GeographicQualityOut>(
          `/geospatial/constituencies/${constituencyId}/quality`
        ),
        apiRequest<ConstituencyLayersOut>(
          `/geospatial/constituencies/${constituencyId}/layers`
        ),
        apiRequest<ConstituencyCadreGeospatialOut>(
          `/geospatial/constituencies/${constituencyId}/cadres`
        ).catch(() => null),
      ]);
      setGeometry(geomRes);
      setBoothsData(boothsRes);
      setOperational(opRes);
      setQuality(qualRes);
      setLayersData(layersRes);
      setCadreData(cadresRes);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : 'Failed to load constituency booth analysis.'
      );
    } finally {
      setLoading(false);
    }
  }, [constituencyId, periodStart, periodEnd]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const booths: BoothGeospatialOut[] = useMemo(() => boothsData?.booths || [], [boothsData]);

  const operationalByBoothId = useMemo(() => {
    const map: Record<string, BoothOperationalMapItemOut> = {};
    for (const item of operational?.booths || []) map[item.booth_id] = item;
    return map;
  }, [operational]);

  const cadreCountByBoothId = useMemo(() => {
    const map: Record<string, number> = {};
    for (const item of cadreData?.booths || []) map[item.booth_id] = item.cadre_count;
    return map;
  }, [cadreData]);

  const filteredBooths = useMemo(() => {
    const q = deferredBoothSearch.trim().toLowerCase();
    if (!q) return booths;
    return booths.filter(
      (b) =>
        b.booth_code.toLowerCase().includes(q) ||
        b.polling_station_name.toLowerCase().includes(q) ||
        (b.booth_short || '').toLowerCase().includes(q)
    );
  }, [booths, deferredBoothSearch]);

  const selectedBooth = useMemo(
    () => booths.find((b) => b.booth_id === selectedBoothId) || null,
    [booths, selectedBoothId]
  );

  const selectedOperational = useMemo(
    () => (selectedBoothId ? operationalByBoothId[selectedBoothId] || null : null),
    [selectedBoothId, operationalByBoothId]
  );

  const handleConstituencyChange = (nextId: string) => {
    setConstituencyId(nextId);
    setSelectedBoothId(null);
    setBoothSearch('');
    setLeftTab('booths');
    setGeometry(null);
    setBoothsData(null);
    setOperational(null);
    setQuality(null);
    setLayersData(null);
    setCadreData(null);
  };

  const handleToggleLayer = useCallback((layerId: keyof LayerVisibilityState) => {
    setVisibility((prev) => ({ ...prev, [layerId]: !prev[layerId] }));
  }, []);

  const handleChangeMarkerMode = useCallback((mode: ActiveMarkerMode) => {
    setMarkerMode(mode);
    setVisibility((prev) => ({
      ...prev,
      polling_station_markers: true,
      operational_coverage: mode === 'operational',
      visit_progression: mode === 'visit_1' || mode === 'visit_2' || mode === 'overall',
      data_quality: mode === 'quality' ? true : prev.data_quality,
    }));
  }, []);

  const handleToggleQualityView = useCallback(() => {
    setSelectedBoothId(null);
    handleChangeMarkerMode('quality');
  }, [handleChangeMarkerMode]);

  const handleOpenColourMode = () => {
    setLeftTab('layers');
    document.getElementById('candidate-map-controls')?.scrollIntoView({
      behavior: 'smooth',
      block: 'nearest',
    });
  };

  return (
    <div className="space-y-4">
      <PageHeader
        eyebrow="Candidate Portal · Booth Intelligence"
        title="Constituency Map & Booth Analysis"
        subtitle="Colour-graded polling-station map with booth voter lists, party cadre presence, and aggregate booth-level analysis for your authorised constituency. Survey responses and respondent details are never exposed; small submission counts below the privacy threshold are suppressed."
        meta={
          <>
            <StatusPill label="Read-Only Candidate View" tone="navy" />
            <StatusPill label="Voter Roster & Aggregates Only" tone="slate" showDot={false} />
          </>
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Constituency"
              value={constituencyId}
              onChange={(e) => handleConstituencyChange(e.target.value)}
              disabled={constituencies.length === 0}
              className="mapu-select h-9 text-xs font-semibold text-mapu-navy"
            >
              {constituencies.length === 0 && <option value="">No constituency scope</option>}
              {constituencies.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.code} — {c.name}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => setShowPeriod((v) => !v)}
              aria-expanded={showPeriod}
              className={`h-9 inline-flex items-center gap-1.5 px-3 rounded-md border text-xs font-semibold transition-colors ${
                showPeriod || periodStart || periodEnd
                  ? 'border-mapu-navy bg-mapu-tint text-mapu-navy'
                  : 'border-mapu-border bg-white text-mapu-navy hover:bg-mapu-canvas'
              }`}
            >
              <CalendarRange className="w-3.5 h-3.5" />
              <span>Date Window</span>
              {(periodStart || periodEnd) && (
                <span className="w-1.5 h-1.5 rounded-full bg-mapu-gold" aria-hidden="true" />
              )}
            </button>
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

      {showPeriod && (
        <div className="mapu-panel px-4 py-2.5 flex flex-wrap items-center gap-2 text-xs">
          <span className="text-[11px] font-bold uppercase tracking-wider text-mapu-muted">
            Operational Period:
          </span>
          <input
            type="date"
            aria-label="Period start"
            value={periodStart}
            onChange={(e) => setPeriodStart(e.target.value)}
            className="h-8 rounded-md border border-mapu-border px-2 text-xs"
          />
          <span className="text-mapu-muted">to</span>
          <input
            type="date"
            aria-label="Period end"
            value={periodEnd}
            onChange={(e) => setPeriodEnd(e.target.value)}
            className="h-8 rounded-md border border-mapu-border px-2 text-xs"
          />
          {(periodStart || periodEnd) && (
            <button
              type="button"
              onClick={() => {
                setPeriodStart('');
                setPeriodEnd('');
              }}
              className="text-xs font-semibold text-mapu-navy hover:underline ml-1"
            >
              Clear dates
            </button>
          )}
        </div>
      )}

      {error && (
        <ErrorStatePanel
          title="Unable to load constituency data"
          message={error}
          onRetry={fetchData}
        />
      )}

      {!loading && !constituencyId ? (
        error ? null : (
          <EmptyStatePanel
            title="No constituency scope assigned"
            description="Your candidate account is not currently linked to an authorised constituency. Contact an administrator to assign your constituency scope."
            icon={<MapPin className="w-5 h-5" />}
          />
        )
      ) : (
        <>
          <GeospatialMetricCards operational={operational} quality={quality} />

          <div className="grid grid-cols-1 xl:grid-cols-[276px_minmax(0,1fr)_348px] gap-4 items-start">
            {/* CENTRE — Interactive Map (first on mobile/tablet) */}
            <section
              aria-label="Interactive Constituency Map"
              className="order-1 xl:order-2 min-w-0 space-y-2"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-mapu-border bg-white px-3 py-2 text-[11px]">
                <div className="flex items-center gap-2 min-w-0">
                  <Palette className="w-3.5 h-3.5 text-mapu-navy shrink-0" />
                  <span className="font-bold uppercase tracking-wider text-mapu-muted text-[10px]">
                    Colour Grading
                  </span>
                  <span className="font-semibold text-mapu-navy truncate">
                    {MARKER_MODE_LABELS[markerMode]}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={handleOpenColourMode}
                  className="inline-flex items-center gap-1 text-[11px] font-semibold text-mapu-navy hover:underline shrink-0"
                >
                  <Layers className="w-3.5 h-3.5" />
                  <span>Change mode</span>
                </button>
              </div>

              <GeospatialMapCanvas
                constituencyGeometry={geometry}
                booths={booths}
                operationalByBoothId={operationalByBoothId}
                cadreData={cadreData}
                selectedBoothId={selectedBoothId}
                onSelectBooth={setSelectedBoothId}
                visibility={visibility}
                markerMode={markerMode}
                previewPin={null}
                mapPickMode={false}
                onRefresh={fetchData}
                onToggleQualityView={handleToggleQualityView}
                loading={loading}
              />

              {selectedBooth && (
                <div className="xl:hidden mapu-panel p-3 flex items-center justify-between gap-2 bg-mapu-tint/60 border-mapu-navy/30">
                  <div className="min-w-0 flex items-center gap-2">
                    <MapPin className="w-4 h-4 text-mapu-navy shrink-0" />
                    <div className="min-w-0">
                      <div className="font-mono text-xs font-bold text-mapu-navy">
                        {selectedBooth.booth_code}
                      </div>
                      <div className="text-[11px] text-mapu-text truncate">
                        {selectedBooth.polling_station_name}
                      </div>
                    </div>
                  </div>
                  <a
                    href="#candidate-booth-analysis"
                    className="shrink-0 px-3 py-1.5 rounded-md bg-mapu-navy text-white text-[11px] font-semibold"
                  >
                    Inspect booth ↓
                  </a>
                </div>
              )}
            </section>

            {/* LEFT — Booths & Colour Grading / Layers */}
            <aside
              id="candidate-map-controls"
              className="order-2 xl:order-1 mapu-panel p-3 space-y-3 xl:h-[calc(100vh-225px)] xl:min-h-[480px] xl:flex xl:flex-col"
            >
              <div className="grid grid-cols-2 gap-1 p-0.5 rounded-md bg-mapu-surface border border-mapu-border">
                <button
                  type="button"
                  onClick={() => setLeftTab('booths')}
                  className={`inline-flex items-center justify-center gap-1 py-1.5 rounded text-[11px] font-semibold transition-colors ${
                    leftTab === 'booths'
                      ? 'bg-white text-mapu-navy shadow-xs'
                      : 'text-mapu-muted hover:text-mapu-navy'
                  }`}
                >
                  <List className="w-3.5 h-3.5" />
                  <span>Booths ({booths.length})</span>
                </button>
                <button
                  type="button"
                  onClick={() => setLeftTab('layers')}
                  className={`inline-flex items-center justify-center gap-1 py-1.5 rounded text-[11px] font-semibold transition-colors ${
                    leftTab === 'layers'
                      ? 'bg-white text-mapu-navy shadow-xs'
                      : 'text-mapu-muted hover:text-mapu-navy'
                  }`}
                >
                  <Layers className="w-3.5 h-3.5" />
                  <span>Colour &amp; Layers</span>
                </button>
              </div>

              <div className="max-h-[360px] xl:max-h-none xl:flex-1 xl:min-h-0 overflow-y-auto pr-0.5">
                {leftTab === 'booths' && (
                  <div className="space-y-2">
                    <div className="relative">
                      <Search className="w-3.5 h-3.5 text-mapu-muted absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                      <input
                        type="search"
                        value={boothSearch}
                        onChange={(e) => setBoothSearch(e.target.value)}
                        placeholder="Search booth code or station..."
                        aria-label="Search polling booths"
                        className="mapu-input h-8 pl-8 pr-2.5 text-xs"
                      />
                    </div>

                    {loading && booths.length === 0 ? (
                      <div className="space-y-2">
                        <SkeletonBlock className="h-14 w-full" />
                        <SkeletonBlock className="h-14 w-full" />
                        <SkeletonBlock className="h-14 w-full" />
                      </div>
                    ) : filteredBooths.length === 0 ? (
                      <div className="py-8 text-center text-xs text-mapu-muted">
                        No polling stations match your search.
                      </div>
                    ) : (
                      <div className="space-y-1.5">
                        {filteredBooths.map((b) => {
                          const op = operationalByBoothId[b.booth_id];
                          const isSel = selectedBoothId === b.booth_id;
                          const markerColor = getBoothMarkerColor(markerMode, b, op);
                          const voterTotal = b.voter_summary?.total_voters ?? 0;
                          const cadreCount = cadreCountByBoothId[b.booth_id] ?? 0;
                          return (
                            <button
                              key={b.booth_id}
                              type="button"
                              aria-pressed={isSel}
                              onClick={() => setSelectedBoothId(b.booth_id)}
                              className={`w-full text-left rounded-md border p-2.5 transition-colors space-y-1 ${
                                isSel
                                  ? 'border-mapu-navy bg-mapu-tint/70 shadow-xs'
                                  : 'border-mapu-border bg-white hover:bg-mapu-canvas/70'
                              }`}
                            >
                              <div className="flex items-center justify-between gap-2">
                                <span className="inline-flex items-center gap-1.5 font-mono text-xs font-bold text-mapu-navy">
                                  <span
                                    className="w-2.5 h-2.5 rounded-full shrink-0 ring-2 ring-white"
                                    style={{ backgroundColor: markerColor }}
                                    aria-hidden="true"
                                  />
                                  {b.booth_code}
                                </span>
                                <span className="inline-flex items-center gap-1.5 shrink-0">
                                  {cadreCount > 0 && (
                                    <span className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded bg-violet-50 border border-violet-200 text-[10px] font-mono font-bold text-violet-900">
                                      <Users className="w-2.5 h-2.5" />
                                      {cadreCount}
                                    </span>
                                  )}
                                  <StatusPill
                                    label={b.coordinate_status}
                                    tone={
                                      b.coordinate_status === 'verified'
                                        ? 'emerald'
                                        : b.coordinate_status === 'candidate'
                                          ? 'gold'
                                          : 'slate'
                                    }
                                  />
                                </span>
                              </div>
                              <div className="text-[11.5px] font-medium text-mapu-text leading-snug line-clamp-2">
                                {b.polling_station_name}
                              </div>
                              <div className="flex items-center justify-between gap-2 text-[10.5px] text-mapu-muted pt-0.5">
                                <span className="truncate">
                                  {operationalStateLabel(
                                    op?.operational_state || 'no_operational_data'
                                  )}
                                </span>
                                <span className="inline-flex items-center gap-1 font-mono tabular-nums shrink-0">
                                  <Users className="w-3 h-3" />
                                  {voterTotal.toLocaleString()} voters
                                </span>
                              </div>
                            </button>
                          );
                        })}
                      </div>
                    )}
                  </div>
                )}

                {leftTab === 'layers' && (
                  <GeospatialLayerControl
                    layers={layersData?.layers || []}
                    visibility={visibility}
                    onToggleLayer={handleToggleLayer}
                    markerMode={markerMode}
                    onChangeMarkerMode={handleChangeMarkerMode}
                    markerSectionTitle="Colour Grading"
                    markerSectionHint="Colour booth pins by operational status, visit coverage, or geographic data quality. Select a pin on the map to open its voter list and booth analysis."
                  />
                )}
              </div>
            </aside>

            {/* RIGHT — Booth Voter Roster & Aggregate Booth Analysis */}
            <aside
              id="candidate-booth-analysis"
              className="order-3 mapu-panel p-3.5 xl:h-[calc(100vh-225px)] xl:min-h-[480px] xl:overflow-y-auto"
            >
              <CandidateBoothAnalysisPanel
                selectedBooth={selectedBooth}
                selectedOperational={selectedOperational}
                constituencyGeometry={geometry}
                constituencyOperational={operational}
                cadreData={cadreData}
                quality={quality}
                onSelectBooth={setSelectedBoothId}
                onClearBooth={() => setSelectedBoothId(null)}
              />
            </aside>
          </div>
        </>
      )}
    </div>
  );
}
