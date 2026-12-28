'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import dynamic from 'next/dynamic';
import { Layers, MapPin, Palette, RefreshCw, Users } from 'lucide-react';
import { apiRequest, ApiError } from '../../api/client';
import { SkeletonBlock } from '../ui/EnterprisePrimitives';
import { GeospatialLayerControl } from './GeospatialLayerControl';
import type {
  ActiveMarkerMode,
  BoothGeospatialOut,
  BoothOperationalMapItemOut,
  ConstituencyBoothsGeospatialOut,
  ConstituencyCadreGeospatialOut,
  ConstituencyGeometryOut,
  ConstituencyLayersOut,
  ConstituencyOperationalMapOut,
  LayerVisibilityState,
} from './types';

const GeospatialMapCanvas = dynamic(
  () => import('./GeospatialMapCanvas').then((m) => m.GeospatialMapCanvas),
  {
    ssr: false,
    loading: () => (
      <div className="mapu-panel min-h-[420px] sm:min-h-[520px] flex flex-col items-center justify-center gap-3 p-6">
        <SkeletonBlock className="h-5 w-48" />
        <SkeletonBlock className="h-3 w-72" />
      </div>
    ),
  }
);

const MARKER_MODE_LABELS: Record<ActiveMarkerMode, string> = {
  operational: 'Operational status',
  visit_1: 'Visit 1 coverage',
  visit_2: 'Visit 2 coverage',
  overall: 'Overall coverage',
  quality: 'Geographic data quality',
};

interface CadreDirectoryMapPanelProps {
  constituencyId: string | null;
  selectedBoothId: string | null;
  onSelectBooth: (boothId: string | null) => void;
  directoryLoading?: boolean;
}

export function CadreDirectoryMapPanel({
  constituencyId,
  selectedBoothId,
  onSelectBooth,
  directoryLoading = false,
}: CadreDirectoryMapPanelProps) {
  const [geometry, setGeometry] = useState<ConstituencyGeometryOut | null>(null);
  const [boothsData, setBoothsData] = useState<ConstituencyBoothsGeospatialOut | null>(null);
  const [operational, setOperational] = useState<ConstituencyOperationalMapOut | null>(null);
  const [layersData, setLayersData] = useState<ConstituencyLayersOut | null>(null);
  const [cadreData, setCadreData] = useState<ConstituencyCadreGeospatialOut | null>(null);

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
  const [showControls, setShowControls] = useState(false);

  const [reloadToken, setReloadToken] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(() => setReloadToken((value) => value + 1), []);

  useEffect(() => {
    setGeometry(null);
    setBoothsData(null);
    setOperational(null);
    setLayersData(null);
    setCadreData(null);
    setError(null);
  }, [constituencyId]);

  useEffect(() => {
    if (!constituencyId) {
      setLoading(false);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);

    Promise.all([
      apiRequest<ConstituencyGeometryOut>(
        `/geospatial/constituencies/${constituencyId}/geometry`
      ),
      apiRequest<ConstituencyBoothsGeospatialOut>(
        `/geospatial/constituencies/${constituencyId}/booths`
      ),
      apiRequest<ConstituencyOperationalMapOut>(
        `/geospatial/constituencies/${constituencyId}/operational`
      ),
      apiRequest<ConstituencyLayersOut>(`/geospatial/constituencies/${constituencyId}/layers`),
      apiRequest<ConstituencyCadreGeospatialOut>(
        `/geospatial/constituencies/${constituencyId}/cadres`
      ),
    ])
      .then(([geomRes, boothsRes, opRes, layersRes, cadresRes]) => {
        if (cancelled) return;
        setGeometry(geomRes);
        setBoothsData(boothsRes);
        setOperational(opRes);
        setLayersData(layersRes);
        setCadreData(cadresRes);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(
          err instanceof ApiError ? err.message : 'Unable to load the cadre geospatial view.'
        );
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [constituencyId, reloadToken]);

  const booths: BoothGeospatialOut[] = useMemo(() => boothsData?.booths || [], [boothsData]);

  const operationalByBoothId = useMemo(() => {
    const map: Record<string, BoothOperationalMapItemOut> = {};
    for (const item of operational?.booths || []) map[item.booth_id] = item;
    return map;
  }, [operational]);

  const selectedBooth = useMemo(
    () => (selectedBoothId ? booths.find((b) => b.booth_id === selectedBoothId) || null : null),
    [booths, selectedBoothId]
  );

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
    onSelectBooth(null);
    handleChangeMarkerMode('quality');
  }, [handleChangeMarkerMode, onSelectBooth]);

  const showDirectoryLoading = !constituencyId && directoryLoading;

  return (
    <section aria-label="Cadre Geospatial Presence" className="space-y-2">
      {/* Map Header */}
      <div className="rounded-lg border border-violet-200 bg-violet-50/40 px-3.5 py-3 flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-2.5 min-w-0">
          <span className="w-8 h-8 rounded-lg bg-violet-100 border border-violet-200 flex items-center justify-center shrink-0">
            <Users className="w-4 h-4 text-violet-900" />
          </span>
          <div className="min-w-0">
            <h2 className="text-sm font-bold text-mapu-navy">Cadre Geospatial Presence</h2>
            <p className="text-[11px] text-mapu-muted leading-snug">
              Party cadres grouped by mapped polling booth and plotted at the booth&rsquo;s verified
              coordinate. Click a purple count badge or booth pin to filter the roster below.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {selectedBooth ? (
            <>
              <span className="inline-flex items-center gap-1 px-2 py-1 rounded-md bg-violet-100 border border-violet-200 text-[10px] font-semibold text-violet-900">
                <MapPin className="w-3 h-3" />
                Roster filtered to {selectedBooth.booth_code}
              </span>
              <button
                type="button"
                onClick={() => onSelectBooth(null)}
                className="px-2 py-1 rounded-md border border-violet-200 bg-white text-[10px] font-semibold text-violet-900 hover:bg-violet-50"
              >
                Show all booths
              </button>
            </>
          ) : cadreData ? (
            <>
              <span className="px-2 py-1 rounded-md bg-white border border-violet-200 text-[10px] font-mono font-bold text-violet-900">
                {cadreData.total_cadres.toLocaleString()} cadres
              </span>
              <span className="px-2 py-1 rounded-md bg-white border border-violet-200 text-[10px] font-semibold text-violet-900">
                {cadreData.booths_with_cadres} cadre booths
              </span>
              {cadreData.unmapped_booths > 0 && (
                <span className="px-2 py-1 rounded-md bg-slate-50 border border-slate-200 text-[10px] font-semibold text-slate-700">
                  {cadreData.unmapped_booths} unmapped
                </span>
              )}
            </>
          ) : null}
        </div>
      </div>

      {/* Colour Grading Strip */}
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
          onClick={() => setShowControls((value) => !value)}
          aria-expanded={showControls}
          className="inline-flex items-center gap-1 text-[11px] font-semibold text-mapu-navy hover:underline shrink-0"
        >
          <Layers className="w-3.5 h-3.5" />
          <span>{showControls ? 'Hide mode & layers' : 'Change mode'}</span>
        </button>
      </div>

      {showControls && (
        <div className="mapu-panel p-3">
          <GeospatialLayerControl
            layers={layersData?.layers || []}
            visibility={visibility}
            onToggleLayer={handleToggleLayer}
            markerMode={markerMode}
            onChangeMarkerMode={handleChangeMarkerMode}
            markerSectionTitle="Colour Grading"
            markerSectionHint="Colour booth pins by operational status, visit coverage, or geographic data quality. Toggle GIS layers including Party Cadre Locations."
          />
        </div>
      )}

      {showDirectoryLoading ? (
        <div className="mapu-panel min-h-[420px] sm:min-h-[520px] flex flex-col items-center justify-center gap-3 p-6">
          <SkeletonBlock className="h-5 w-48" />
          <SkeletonBlock className="h-3 w-72" />
        </div>
      ) : !constituencyId ? (
        <div className="mapu-panel p-8 text-center text-xs text-mapu-muted space-y-2">
          <MapPin className="w-5 h-5 mx-auto text-mapu-muted" />
          <p>No party cadre geospatial data is available for the current directory.</p>
        </div>
      ) : error && !geometry ? (
        <div
          role="alert"
          className="mapu-panel flex flex-wrap items-center justify-between gap-3 border-mapu-red/30 bg-red-50 px-4 py-3 text-xs text-mapu-red"
        >
          <div>
            <p className="font-semibold">Cadre geospatial view could not be loaded.</p>
            <p className="mt-1">{error}</p>
          </div>
          <button
            type="button"
            onClick={reload}
            disabled={loading}
            className="h-8 rounded border border-mapu-red/30 bg-white px-3 font-semibold disabled:opacity-50"
          >
            {loading ? 'Retrying…' : 'Try again'}
          </button>
        </div>
      ) : !geometry ? (
        <div className="mapu-panel min-h-[420px] sm:min-h-[520px] flex flex-col items-center justify-center gap-3 p-6">
          <SkeletonBlock className="h-5 w-48" />
          <SkeletonBlock className="h-3 w-72" />
        </div>
      ) : (
        <>
          {error && (
            <div
              role="alert"
              className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-mapu-red/30 bg-red-50 px-3 py-2 text-[11px] text-mapu-red"
            >
              <span>{error}</span>
              <button
                type="button"
                onClick={reload}
                className="inline-flex items-center gap-1 font-semibold underline"
              >
                <RefreshCw className="w-3 h-3" />
                Retry
              </button>
            </div>
          )}

          <GeospatialMapCanvas
            constituencyGeometry={geometry}
            booths={booths}
            operationalByBoothId={operationalByBoothId}
            cadreData={cadreData}
            selectedBoothId={selectedBoothId}
            onSelectBooth={onSelectBooth}
            visibility={visibility}
            markerMode={markerMode}
            previewPin={null}
            mapPickMode={false}
            onRefresh={reload}
            onToggleQualityView={handleToggleQualityView}
            loading={loading}
          />

          <p className="text-[10px] text-mapu-muted leading-snug px-0.5">
            Cadre records carry no separate GPS coordinates; each count badge is plotted at its
            mapped polling station&rsquo;s verified coordinate. Booths without verified coordinates
            remain in the cadre roster below but are not placed on the map.
          </p>
        </>
      )}
    </section>
  );
}
