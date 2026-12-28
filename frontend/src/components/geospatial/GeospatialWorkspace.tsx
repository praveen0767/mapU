'use client';

import { useCallback, useDeferredValue, useEffect, useMemo, useState } from 'react';
import dynamic from 'next/dynamic';
import Link from 'next/link';
import {
  BarChart3,
  FileSpreadsheet,
  Layers,
  List,
  MapPin,
  Search,
  ShieldAlert,
  ShieldCheck,
  Users,
} from 'lucide-react';
import { apiRequest, ApiError } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { useGappa } from '../gappa/GappaContext';
import { useLocale } from '../../i18n';
import { PageHeader, SkeletonBlock, StatusPill } from '../ui/EnterprisePrimitives';
import type { Constituency, DailyAssignment, DailyPlannerView } from '../../types';
import { BoothDetailPanel } from './BoothDetailPanel';
import { CoordinateVerificationQueue } from './CoordinateVerificationQueue';
import { GeospatialLayerControl } from './GeospatialLayerControl';
import { GeospatialMetricCards } from './GeospatialMetricCards';
import { operationalStateColor, operationalStateLabel } from './mapLayers';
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
} from './types';

const GeospatialMapCanvas = dynamic(
  () => import('./GeospatialMapCanvas').then((m) => m.GeospatialMapCanvas),
  {
    ssr: false,
    loading: () => (
      <div className="mapu-panel min-h-[540px] flex flex-col items-center justify-center gap-3 p-6">
        <SkeletonBlock className="h-5 w-48" />
        <SkeletonBlock className="h-3 w-72" />
      </div>
    ),
  }
);

type LeftTab = 'booths' | 'layers' | 'verify';

export function GeospatialWorkspace() {
  const { t } = useLocale();
  const { user } = useAuth();
  const { updatePageContext, setOpen: setGappaOpen } = useGappa();

  const isAdmin = Boolean(
    user?.roles.includes('ADMIN') || user?.permissions.includes('geography:manage')
  );
  const canManageAssignments = Boolean(
    user?.roles.includes('ADMIN') || user?.permissions.includes('assignments:manage')
  );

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
  const [dailyPlanner, setDailyPlanner] = useState<DailyPlannerView | null>(null);
  const [dailyError, setDailyError] = useState<string | null>(null);

  const [leftTab, setLeftTab] = useState<LeftTab>('booths');
  const [boothSearch, setBoothSearch] = useState('');
  const deferredSearch = useDeferredValue(boothSearch);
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

  const [previewPin, setPreviewPin] = useState<{
    boothId: string;
    boothCode: string;
    longitude: number;
    latitude: number;
  } | null>(null);
  const [mapPickMode, setMapPickMode] = useState(false);
  const [pickedCoordinate, setPickedCoordinate] = useState<{
    longitude: number;
    latitude: number;
  } | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiRequest<Constituency[]>('/constituencies')
      .then((res) => {
        setConstituencies(res);
        const mandrem =
          res.find((c) => c.code.toUpperCase() === 'AC-01-MANDREM') ||
          res.find((c) => c.code.toUpperCase().startsWith('AC-01'));
        if (mandrem) {
          setConstituencyId(mandrem.id);
        } else if (res.length > 0) {
          setConstituencyId(res[0].id);
        } else {
          setLoading(false);
        }
      })
      .catch((err) => {
        setError(err instanceof ApiError ? err.message : 'Failed to load constituencies.');
        setLoading(false);
      });
  }, []);

  const fetchGeospatialBundle = useCallback(async () => {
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
        err instanceof ApiError ? err.message : 'Failed to load geospatial intelligence data.'
      );
    } finally {
      setLoading(false);
    }
  }, [constituencyId, periodStart, periodEnd]);

  useEffect(() => {
    fetchGeospatialBundle();
  }, [fetchGeospatialBundle]);

  const booths: BoothGeospatialOut[] = useMemo(() => boothsData?.booths || [], [boothsData]);

  const operationalByBoothId = useMemo(() => {
    const map: Record<string, BoothOperationalMapItemOut> = {};
    for (const item of operational?.booths || []) {
      map[item.booth_id] = item;
    }
    return map;
  }, [operational]);

  const cadreCountByBoothId = useMemo(() => {
    const map: Record<string, number> = {};
    for (const item of cadreData?.booths || []) {
      map[item.booth_id] = item.cadre_count;
    }
    return map;
  }, [cadreData]);

  const filteredBooths = useMemo(() => {
    const q = deferredSearch.trim().toLowerCase();
    if (!q) return booths;
    return booths.filter(
      (b) =>
        b.booth_code.toLowerCase().includes(q) ||
        b.polling_station_name.toLowerCase().includes(q)
    );
  }, [booths, deferredSearch]);

  useEffect(() => {
    if (!canManageAssignments) {
      setDailyPlanner(null);
      setDailyError(null);
      return;
    }
    let cancelled = false;
    apiRequest<DailyPlannerView>('/assignments/daily')
      .then((res) => {
        if (!cancelled) {
          setDailyPlanner(res);
          setDailyError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setDailyError(
            err instanceof ApiError ? err.message : 'Failed to load daily booth assignments.'
          );
        }
      });
    return () => {
      cancelled = true;
    };
  }, [canManageAssignments]);

  const dailyByBoothId = useMemo(() => {
    const map: Record<string, DailyAssignment[]> = {};
    if (!dailyPlanner) return map;
    for (const row of dailyPlanner.assignments) {
      if (row.status === 'cancelled') continue;
      if (!map[row.booth_id]) map[row.booth_id] = [];
      map[row.booth_id].push(row);
    }
    return map;
  }, [dailyPlanner]);

  const dailySummary = useMemo(() => {
    if (!dailyPlanner) return null;
    const active = dailyPlanner.assignments.filter((a) => a.status !== 'cancelled');
    const distinctBooths = new Set(active.map((a) => a.booth_id));
    const pendingAcceptance = active.filter((a) => a.status === 'assigned').length;
    const inProgress = active.filter(
      (a) => a.status === 'accepted' || a.status === 'in_progress'
    ).length;
    return {
      assignmentDate: dailyPlanner.assignment_date,
      totalAssignments: active.length,
      assignedBooths: distinctBooths.size,
      pendingAcceptance,
      inProgress,
    };
  }, [dailyPlanner]);

  const selectedConstituency = useMemo(
    () => constituencies.find((c) => c.id === constituencyId) || null,
    [constituencies, constituencyId]
  );

  const selectedBooth = useMemo(
    () => booths.find((b) => b.booth_id === selectedBoothId) || null,
    [booths, selectedBoothId]
  );

  const selectedOperational = useMemo(
    () => (selectedBoothId ? operationalByBoothId[selectedBoothId] || null : null),
    [selectedBoothId, operationalByBoothId]
  );

  useEffect(() => {
    updatePageContext({
      route: '/geospatial',
      module: 'geospatial',
      constituency_id: constituencyId || null,
      booth_id: selectedBoothId || null,
      period_start: periodStart || null,
      period_end: periodEnd || null,
      scope_label: selectedBooth
        ? `${selectedConstituency?.code || ''} · ${selectedBooth.booth_code}`
        : selectedConstituency?.code || null,
    });
  }, [
    constituencyId,
    selectedConstituency,
    selectedBoothId,
    selectedBooth,
    periodStart,
    periodEnd,
    updatePageContext,
  ]);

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

  const handleOpenVerifyForBooth = useCallback(
    (boothId: string) => {
      if (!isAdmin) return;
      setSelectedBoothId(boothId);
      setLeftTab('verify');
    },
    [isAdmin]
  );

  const handleMapPickCoordinate = useCallback((lon: number, lat: number) => {
    setPickedCoordinate({ longitude: lon, latitude: lat });
  }, []);

  return (
    <div className="space-y-4">
      <PageHeader
        eyebrow="Enterprise GIS & Spatial Intelligence"
        title={t('geospatial.heading')}
        subtitle="PostgreSQL-backed constituency boundaries, verified polling-station coordinates, interactive operational layers, and booth-level voter & survey inspection."
        actions={
          <>
            <Link href="/intelligence" className="mapu-btn-secondary">
              <BarChart3 className="w-3.5 h-3.5" />
              <span>{t('nav.intelligence')}</span>
            </Link>
            <Link href="/reports" className="mapu-btn-secondary">
              <FileSpreadsheet className="w-3.5 h-3.5" />
              <span>{t('nav.reports')}</span>
            </Link>
            <button
              type="button"
              onClick={() => setShowPeriod((v) => !v)}
              className="mapu-btn-secondary"
            >
              <span>{showPeriod ? 'Hide Dates' : 'Date Window'}</span>
              {(periodStart || periodEnd) && (
                <span className="w-1.5 h-1.5 rounded-full bg-mapu-gold" />
              )}
            </button>
          </>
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
              className="text-xs font-semibold text-mapu-navy hover:underline ml-2"
            >
              Clear
            </button>
          )}
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-mapu-red/30 bg-red-50 px-4 py-2.5 text-xs text-mapu-red flex items-center gap-2"
        >
          <ShieldAlert className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {dailyError && (
        <div
          role="alert"
          className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-2 text-xs text-amber-900 flex items-center gap-2"
        >
          <ShieldAlert className="w-4 h-4 shrink-0" />
          <span>Daily assignment planner unavailable: {dailyError}</span>
        </div>
      )}

      {/* Compact Hairline Analytics Strip */}
      <GeospatialMetricCards
        operational={operational}
        quality={quality}
        dailySummary={dailySummary}
      />

      {/* Map-First Responsive Grid: Map appears FIRST on mobile/tablet, centre on desktop */}
      <div className="grid grid-cols-1 xl:grid-cols-[296px_minmax(0,1fr)_324px] gap-4 items-start">
        {/* CENTRE (Order 1 on mobile, Order 2 on desktop) — Interactive MapLibre Canvas */}
        <section
          aria-label="Interactive Constituency Map"
          className="order-1 xl:order-2 min-w-0 space-y-2"
        >
          <GeospatialMapCanvas
            constituencyGeometry={geometry}
            booths={booths}
            operationalByBoothId={operationalByBoothId}
            cadreData={cadreData}
            selectedBoothId={selectedBoothId}
            onSelectBooth={setSelectedBoothId}
            visibility={visibility}
            markerMode={markerMode}
            previewPin={previewPin}
            mapPickMode={mapPickMode}
            onMapPickCoordinate={handleMapPickCoordinate}
            onRefresh={fetchGeospatialBundle}
            onToggleQualityView={() => {
              setSelectedBoothId(null);
              handleChangeMarkerMode('quality');
            }}
            loading={loading}
          />

          {/* Mobile Tap-to-Inspect Bottom Sheet Anchor */}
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
                href="#geo-intelligence-panel"
                className="shrink-0 px-3 py-1.5 rounded-md bg-mapu-navy text-white text-[11px] font-semibold"
              >
                Inspect ↓
              </a>
            </div>
          )}
        </section>

        {/* LEFT PANEL (Order 2 on mobile, Order 1 on desktop) — Booths, Layers & Verification */}
        <aside className="order-2 xl:order-1 mapu-panel p-3 space-y-3 xl:h-[calc(100vh-225px)] xl:min-h-[480px] xl:flex xl:flex-col">
          <div className="space-y-1">
            <label
              htmlFor="geo-constituency-select"
              className="text-[10px] font-semibold uppercase tracking-[0.07em] text-mapu-muted block"
            >
              Authorised Constituency
            </label>
            <select
              id="geo-constituency-select"
              value={constituencyId}
              onChange={(e) => {
                setConstituencyId(e.target.value);
                setSelectedBoothId(null);
                setPreviewPin(null);
                setMapPickMode(false);
                setCadreData(null);
              }}
              className="mapu-select w-full h-9 text-xs font-semibold text-mapu-navy"
            >
              {constituencies.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.code} — {c.name}
                </option>
              ))}
            </select>
          </div>

          <div
            className={`grid gap-1 p-0.5 rounded-md bg-mapu-surface border border-mapu-border ${
              isAdmin ? 'grid-cols-3' : 'grid-cols-2'
            }`}
          >
            <button
              type="button"
              onClick={() => {
                setLeftTab('booths');
                setMapPickMode(false);
                setPreviewPin(null);
              }}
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
              onClick={() => {
                setLeftTab('layers');
                setMapPickMode(false);
                setPreviewPin(null);
              }}
              className={`inline-flex items-center justify-center gap-1 py-1.5 rounded text-[11px] font-semibold transition-colors ${
                leftTab === 'layers'
                  ? 'bg-white text-mapu-navy shadow-xs'
                  : 'text-mapu-muted hover:text-mapu-navy'
              }`}
            >
              <Layers className="w-3.5 h-3.5" />
              <span>Layers</span>
            </button>
            {isAdmin && (
              <button
                type="button"
                onClick={() => setLeftTab('verify')}
                className={`inline-flex items-center justify-center gap-1 py-1.5 rounded text-[11px] font-semibold transition-colors ${
                  leftTab === 'verify'
                    ? 'bg-white text-mapu-navy shadow-xs'
                    : 'text-mapu-muted hover:text-mapu-navy'
                }`}
              >
                <ShieldCheck className="w-3.5 h-3.5" />
                <span>Verify</span>
              </button>
            )}
          </div>

          <div className="max-h-[360px] xl:max-h-none xl:flex-1 xl:min-h-0 overflow-y-auto pr-0.5">
            {leftTab === 'booths' && (
              <div className="space-y-2">
                <div className="relative">
                  <Search className="w-3.5 h-3.5 text-mapu-muted absolute left-2.5 top-1/2 -translate-y-1/2" />
                  <input
                    type="search"
                    value={boothSearch}
                    onChange={(e) => setBoothSearch(e.target.value)}
                    placeholder="Search booth code or station..."
                    className="mapu-input h-8 pl-8 pr-2.5 text-xs"
                  />
                </div>

                {loading && booths.length === 0 ? (
                  <div className="space-y-2">
                    <SkeletonBlock className="h-12 w-full" />
                    <SkeletonBlock className="h-12 w-full" />
                    <SkeletonBlock className="h-12 w-full" />
                  </div>
                ) : filteredBooths.length === 0 ? (
                  <div className="py-8 text-center text-xs text-mapu-muted">
                    No matching polling stations found.
                  </div>
                ) : (
                  <div className="space-y-1.5">
                    {filteredBooths.map((b) => {
                      const op = operationalByBoothId[b.booth_id];
                      const isSel = selectedBoothId === b.booth_id;
                      const stateColor = operationalStateColor(
                        op?.operational_state || 'no_operational_data'
                      );
                      const cadreCount = cadreCountByBoothId[b.booth_id] ?? 0;
                      return (
                        <button
                          key={b.booth_id}
                          type="button"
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
                                className="w-2 h-2 rounded-full shrink-0"
                                style={{ backgroundColor: stateColor }}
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
                          <div className="flex items-center justify-between text-[10.5px] text-mapu-muted pt-0.5">
                            <span>
                              {operationalStateLabel(
                                op?.operational_state || 'no_operational_data'
                              )}
                            </span>
                            <span className="font-mono tabular-nums">
                              {dailyByBoothId[b.booth_id]?.length
                                ? `${dailyByBoothId[b.booth_id].length} scheduled`
                                : (op?.submitted_v1 ?? 0) > 0
                                  ? `${op?.submitted_v1} submitted`
                                  : '0 submitted'}
                            </span>
                          </div>
                          {dailyByBoothId[b.booth_id]?.length ? (
                            <div className="pt-1 border-t border-mapu-border/60 space-y-0.5">
                              {dailyByBoothId[b.booth_id].map((da) => (
                                <div
                                  key={da.id}
                                  className="flex items-center justify-between text-[10.5px] text-mapu-navy"
                                >
                                  <span className="truncate font-medium">
                                    {da.field_worker_name}
                                  </span>
                                  <span className="font-mono text-[10px] capitalize text-mapu-muted shrink-0 ml-2">
                                    {da.status.replace('_', ' ')}
                                  </span>
                                </div>
                              ))}
                            </div>
                          ) : null}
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
              />
            )}

            {leftTab === 'verify' && isAdmin && (
              <CoordinateVerificationQueue
                booths={booths}
                selectedBoothId={selectedBoothId}
                onSelectBooth={setSelectedBoothId}
                mapPickMode={mapPickMode}
                onToggleMapPickMode={setMapPickMode}
                pickedCoordinate={pickedCoordinate}
                onPreviewPinChange={setPreviewPin}
                onCoordinateUpdated={fetchGeospatialBundle}
              />
            )}
          </div>
        </aside>

        {/* RIGHT PANEL (Order 3) — Contextual Constituency / Booth Intelligence & Quality */}
        <aside
          id="geo-intelligence-panel"
          className="order-3 mapu-panel p-3.5 xl:h-[calc(100vh-225px)] xl:min-h-[480px] xl:overflow-y-auto"
        >
          <BoothDetailPanel
            selectedBooth={selectedBooth}
            selectedOperational={selectedOperational}
            constituencyGeometry={geometry}
            constituencyOperational={operational}
            cadreData={cadreData}
            quality={quality}
            isAdmin={isAdmin}
            onSelectBooth={setSelectedBoothId}
            onClearBooth={() => setSelectedBoothId(null)}
            onOpenVerifyForBooth={handleOpenVerifyForBooth}
            onAskGappa={() => setGappaOpen(true)}
          />
        </aside>
      </div>
    </div>
  );
}
