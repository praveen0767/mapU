'use client';

import { useEffect, useRef, useState } from 'react';
import * as maplibregl from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import { AlertTriangle, Crosshair, Layers, RotateCcw } from 'lucide-react';
import { useLocale } from '../../i18n';

export const OPENFREEMAP_POSITRON_STYLE = 'https://tiles.openfreemap.org/styles/positron';
export const GOA_GEOJSON_URL = '/geodata/goa_assembly_constituencies.geojson';

const GOA_CENTER: [number, number] = [74.02, 15.38];
const GOA_DEFAULT_ZOOM = 9.1;

export type FeatureMetricStatus = 'available' | 'suppressed' | 'unavailable' | 'unverified';

export interface ConstituencyFeatureMetric {
  featureId: string;
  constituencyId?: string;
  constituencyCode?: string;
  status: FeatureMetricStatus;
  ratio: number | null;
  numerator: number | null;
  denominator: number | null;
  authorized: boolean;
}

interface HoverInfo {
  featureId: string;
  acNo: number;
  acName: string;
  distName: string;
  verificationStatus: string;
  metric?: ConstituencyFeatureMetric;
}

interface GoaMapLibreCanvasProps {
  metricsByFeatureId: Record<string, ConstituencyFeatureMetric>;
  selectedFeatureId: string | null;
  onSelectFeature: (featureId: string, acNo: number, acName: string) => void;
  onResetSelection: () => void;
  activeLayerLabel: string;
  boothCoordinatesAvailable: boolean;
  verifiedBoothCount: number;
}

export function GoaMapLibreCanvas({
  metricsByFeatureId,
  selectedFeatureId,
  onSelectFeature,
  onResetSelection,
  activeLayerLabel,
  boothCoordinatesAvailable,
  verifiedBoothCount,
}: GoaMapLibreCanvasProps) {
  const { t } = useLocale();
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const bboxesRef = useRef<Record<string, [number, number, number, number]>>({});
  const hoveredIdRef = useRef<string | null>(null);
  const onSelectRef = useRef(onSelectFeature);
  const metricsRef = useRef(metricsByFeatureId);

  const [styleLoaded, setStyleLoaded] = useState(false);
  const [boundaryLoaded, setBoundaryLoaded] = useState(false);
  const [boundaryError, setBoundaryError] = useState<string | null>(null);
  const [mapError, setMapError] = useState<string | null>(null);
  const [retryToken, setRetryToken] = useState(0);
  const [showBoundaries, setShowBoundaries] = useState(true);
  const [showMetricFill, setShowMetricFill] = useState(true);
  const [hoverInfo, setHoverInfo] = useState<HoverInfo | null>(null);

  useEffect(() => {
    onSelectRef.current = onSelectFeature;
  }, [onSelectFeature]);

  useEffect(() => {
    metricsRef.current = metricsByFeatureId;
  }, [metricsByFeatureId]);

  // Initialise MapLibre GL once per mount/retry with StrictMode-safe cleanup
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    let active = true;
    setStyleLoaded(false);
    setBoundaryLoaded(false);
    setMapError(null);
    setBoundaryError(null);

    // Explicitly point MapLibre GL v6 to the same-origin worker bundle so Next.js
    // standalone production chunks never resolve a 404 relative to /_next/static/chunks/.
    maplibregl.setWorkerUrl(`${window.location.origin}/maplibre/maplibre-gl-worker.js`);

    const map = new maplibregl.Map({
      container,
      style: OPENFREEMAP_POSITRON_STYLE,
      center: GOA_CENTER,
      zoom: GOA_DEFAULT_ZOOM,
      minZoom: 7.5,
      maxZoom: 16,
      attributionControl: false,
    });
    mapRef.current = map;

    map.addControl(new maplibregl.NavigationControl({ showCompass: true }), 'top-right');
    map.addControl(new maplibregl.ScaleControl({ maxWidth: 120, unit: 'metric' }), 'bottom-left');
    map.addControl(
      new maplibregl.AttributionControl({
        compact: false,
        customAttribution: 'Goa AC Boundaries © DataMeet (CC-BY-SA-2.5-IN, provisional)',
      }),
      'bottom-right'
    );

    const resizeObserver = new ResizeObserver(() => {
      if (mapRef.current) {
        mapRef.current.resize();
      }
    });
    resizeObserver.observe(container);

    map.on('error', (ev) => {
      if (!active) return;
      const msg = ev.error?.message || 'Unable to load OpenFreeMap Positron basemap tiles.';
      if (!map.isStyleLoaded()) {
        setMapError(msg);
      }
    });

    map.on('load', async () => {
      if (!active) return;
      setStyleLoaded(true);

      try {
        const res = await fetch(GOA_GEOJSON_URL);
        if (!res.ok) {
          throw new Error(`HTTP ${res.status} loading Goa constituency boundaries`);
        }
        const geojson = (await res.json()) as {
          type: 'FeatureCollection';
          features: Array<{
            id?: string;
            bbox?: [number, number, number, number];
            properties: {
              feature_id: string;
              ac_no: number;
              ac_name: string;
              dist_name?: string;
              geometry_verification_status?: string;
              bbox?: [number, number, number, number];
            };
          }>;
        };
        if (!active || !mapRef.current) return;

        const bboxMap: Record<string, [number, number, number, number]> = {};
        for (const f of geojson.features) {
          const fid = f.properties.feature_id;
          const b = f.bbox || f.properties.bbox;
          if (fid && b && b.length === 4) {
            bboxMap[fid] = b;
          }
        }
        bboxesRef.current = bboxMap;

        map.addSource('goa-constituencies', {
          type: 'geojson',
          data: geojson as unknown as GeoJSON.GeoJSON,
          promoteId: 'feature_id',
        });

        // Fill layer driven strictly by MapLibre feature-state (no GeoJSON reload on metric change)
        map.addLayer({
          id: 'goa-ac-fill',
          type: 'fill',
          source: 'goa-constituencies',
          paint: {
            'fill-color': [
              'case',
              ['==', ['feature-state', 'metricState'], 'suppressed'],
              '#FDE68A',
              ['==', ['feature-state', 'metricState'], 'available'],
              [
                'interpolate',
                ['linear'],
                ['coalesce', ['feature-state', 'metricValue'], 0],
                0,
                '#DCE6F5',
                0.5,
                '#6F91C4',
                1,
                '#0B1F49',
              ],
              '#CBD5E1',
            ],
            'fill-opacity': [
              'case',
              ['boolean', ['feature-state', 'selected'], false],
              0.68,
              ['boolean', ['feature-state', 'hovered'], false],
              0.52,
              ['==', ['feature-state', 'metricState'], 'available'],
              0.48,
              ['==', ['feature-state', 'metricState'], 'suppressed'],
              0.55,
              0.22,
            ],
          },
        });

        // Boundary outline layer
        map.addLayer({
          id: 'goa-ac-outline',
          type: 'line',
          source: 'goa-constituencies',
          paint: {
            'line-color': [
              'case',
              ['boolean', ['feature-state', 'selected'], false],
              '#0B1F49',
              ['boolean', ['feature-state', 'hovered'], false],
              '#102A5C',
              '#475569',
            ],
            'line-width': [
              'case',
              ['boolean', ['feature-state', 'selected'], false],
              2.6,
              ['boolean', ['feature-state', 'hovered'], false],
              1.8,
              0.9,
            ],
          },
        });

        // Gold highlight accent for active selected constituency
        map.addLayer({
          id: 'goa-ac-selected-gold',
          type: 'line',
          source: 'goa-constituencies',
          paint: {
            'line-color': '#D4B875',
            'line-width': ['case', ['boolean', ['feature-state', 'selected'], false], 1.4, 0],
            'line-offset': -2,
          },
        });

        map.on('mousemove', 'goa-ac-fill', (e) => {
          const feat = e.features?.[0];
          if (!feat || !feat.properties) return;
          const fid = String(feat.properties.feature_id || '');
          if (!fid) return;

          map.getCanvas().style.cursor = 'pointer';
          if (hoveredIdRef.current && hoveredIdRef.current !== fid) {
            map.setFeatureState(
              { source: 'goa-constituencies', id: hoveredIdRef.current },
              { hovered: false }
            );
          }
          hoveredIdRef.current = fid;
          map.setFeatureState({ source: 'goa-constituencies', id: fid }, { hovered: true });

          setHoverInfo({
            featureId: fid,
            acNo: Number(feat.properties.ac_no),
            acName: String(feat.properties.ac_name || ''),
            distName: String(feat.properties.dist_name || 'Goa'),
            verificationStatus: String(
              feat.properties.geometry_verification_status || 'provisional'
            ),
            metric: metricsRef.current[fid],
          });
        });

        map.on('mouseleave', 'goa-ac-fill', () => {
          map.getCanvas().style.cursor = '';
          if (hoveredIdRef.current) {
            map.setFeatureState(
              { source: 'goa-constituencies', id: hoveredIdRef.current },
              { hovered: false }
            );
            hoveredIdRef.current = null;
          }
          setHoverInfo(null);
        });

        map.on('click', 'goa-ac-fill', (e) => {
          const feat = e.features?.[0];
          if (!feat || !feat.properties) return;
          const fid = String(feat.properties.feature_id || '');
          const acNo = Number(feat.properties.ac_no);
          const acName = String(feat.properties.ac_name || '');
          if (fid) {
            onSelectRef.current(fid, acNo, acName);
          }
        });

        setBoundaryLoaded(true);
      } catch (err) {
        if (!active) return;
        setBoundaryError(
          err instanceof Error ? err.message : 'Goa constituency boundary dataset unavailable.'
        );
      }
    });

    return () => {
      active = false;
      resizeObserver.disconnect();
      hoveredIdRef.current = null;
      map.remove();
      mapRef.current = null;
    };
  }, [retryToken]);

  // Synchronise dynamic feature states without reloading GeoJSON
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !boundaryLoaded || !map.getSource('goa-constituencies')) return;

    for (let ac = 1; ac <= 40; ac++) {
      const fid = `IN-GA-AC-${ac}`;
      const m = metricsByFeatureId[fid];
      map.setFeatureState(
        { source: 'goa-constituencies', id: fid },
        {
          metricState: m ? m.status : 'unverified',
          metricValue: m && m.ratio !== null ? m.ratio : 0,
          authorized: Boolean(m?.authorized),
          selected: selectedFeatureId === fid,
        }
      );
    }
  }, [metricsByFeatureId, selectedFeatureId, boundaryLoaded]);

  // Fit viewport to the selected constituency's verified GeoJSON bounds so the map
  // never shows an unrelated region (e.g. South Goa) under a Mandrem AC-01 heading.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !boundaryLoaded || !selectedFeatureId) return;
    const bbox = bboxesRef.current[selectedFeatureId];
    if (!bbox) return;
    const [minX, minY, maxX, maxY] = bbox;
    map.fitBounds(
      [
        [minX, minY],
        [maxX, maxY],
      ],
      { padding: 52, duration: 500, maxZoom: 12.2 }
    );
  }, [selectedFeatureId, boundaryLoaded]);

  // Toggle MapLibre layer visibility cleanly
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !boundaryLoaded) return;
    if (map.getLayer('goa-ac-outline')) {
      map.setLayoutProperty('goa-ac-outline', 'visibility', showBoundaries ? 'visible' : 'none');
    }
    if (map.getLayer('goa-ac-selected-gold')) {
      map.setLayoutProperty(
        'goa-ac-selected-gold',
        'visibility',
        showBoundaries ? 'visible' : 'none'
      );
    }
    if (map.getLayer('goa-ac-fill')) {
      map.setLayoutProperty(
        'goa-ac-fill',
        'visibility',
        showBoundaries && showMetricFill ? 'visible' : 'none'
      );
    }
  }, [showBoundaries, showMetricFill, boundaryLoaded]);

  const handleFitSelected = () => {
    const map = mapRef.current;
    if (!map) return;
    if (selectedFeatureId && bboxesRef.current[selectedFeatureId]) {
      const [minX, minY, maxX, maxY] = bboxesRef.current[selectedFeatureId];
      map.fitBounds(
        [
          [minX, minY],
          [maxX, maxY],
        ],
        { padding: 48, duration: 450 }
      );
      return;
    }
    map.flyTo({ center: GOA_CENTER, zoom: GOA_DEFAULT_ZOOM, duration: 450 });
  };

  const handleResetView = () => {
    onResetSelection();
    mapRef.current?.flyTo({ center: GOA_CENTER, zoom: GOA_DEFAULT_ZOOM, duration: 450 });
  };

  return (
    <div className="bg-white rounded-lg border border-mapu-border overflow-hidden">
      {/* Map Control Bar */}
      <div className="px-4 py-2.5 border-b border-mapu-border bg-mapu-canvas flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex flex-wrap items-center gap-3">
          <span className="inline-flex items-center gap-1.5 font-semibold text-mapu-navy">
            <Layers className="w-3.5 h-3.5" />
            <span>{activeLayerLabel}</span>
          </span>
          <label className="inline-flex items-center gap-1.5 text-mapu-text cursor-pointer">
            <input
              type="checkbox"
              checked={showBoundaries}
              onChange={(e) => setShowBoundaries(e.target.checked)}
              className="rounded border-mapu-border text-mapu-navy"
            />
            <span>{t('geospatial.mapBoundaryLayer')}</span>
          </label>
          <label className="inline-flex items-center gap-1.5 text-mapu-text cursor-pointer">
            <input
              type="checkbox"
              checked={showMetricFill}
              disabled={!showBoundaries}
              onChange={(e) => setShowMetricFill(e.target.checked)}
              className="rounded border-mapu-border text-mapu-navy"
            />
            <span>{t('geospatial.mapMetricLayer')}</span>
          </label>
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-mapu-gold-container text-mapu-gold-text text-[11px] font-medium">
            {boothCoordinatesAvailable
              ? `${verifiedBoothCount} pins`
              : `${t('geospatial.mapBoothCoordsUnavailable')} (${verifiedBoothCount})`}
          </span>
        </div>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={handleFitSelected}
            disabled={!boundaryLoaded}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-mapu-border bg-white text-mapu-navy font-semibold hover:bg-mapu-tint disabled:opacity-50"
          >
            <Crosshair className="w-3.5 h-3.5" />
            <span>{t('geospatial.mapFitBoundary')}</span>
          </button>
          <button
            type="button"
            onClick={handleResetView}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-mapu-border bg-white text-mapu-navy font-semibold hover:bg-mapu-tint"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span>{t('geospatial.mapResetView')}</span>
          </button>
        </div>
      </div>

      {/* Map Viewport (occupies ~65-75% of desktop workspace) */}
      <div className="relative h-[460px] lg:h-[calc(100vh-235px)] min-h-[460px] w-full bg-mapu-surface">
        <div ref={containerRef} className="w-full h-full" />

        {!styleLoaded && !mapError && (
          <div className="absolute inset-0 flex items-center justify-center bg-mapu-canvas/85 text-xs font-medium text-mapu-navy pointer-events-none">
            {t('common.loading')}
          </div>
        )}

        {mapError && (
          <div className="absolute inset-0 flex flex-col items-center justify-center bg-white/95 p-6 text-center space-y-3">
            <AlertTriangle className="w-6 h-6 text-mapu-red" />
            <div className="text-sm font-semibold text-mapu-navy">
              {t('geospatial.mapStyleErrorTitle')}
            </div>
            <p className="text-xs text-mapu-muted max-w-md">{mapError}</p>
            <button
              type="button"
              onClick={() => setRetryToken((prev) => prev + 1)}
              className="px-3.5 py-1.5 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary"
            >
              {t('common.retry')}
            </button>
          </div>
        )}

        {boundaryError && !mapError && (
          <div className="absolute top-3 left-3 max-w-sm rounded-md bg-white/95 border border-mapu-gold p-2.5 text-[11px] text-mapu-gold-text shadow-sm">
            {boundaryError}
          </div>
        )}

        {/* Hover Tooltip */}
        {hoverInfo && (
          <div className="absolute top-3 left-3 z-10 pointer-events-none rounded-md bg-white/95 border border-mapu-border shadow-md px-3 py-2 text-xs max-w-xs space-y-0.5">
            <div className="flex items-center justify-between gap-2">
              <span className="font-mono font-bold text-mapu-navy">{hoverInfo.featureId}</span>
              <span className="px-1.5 py-0.5 rounded bg-mapu-gold-container text-mapu-gold-text text-[10px] font-semibold uppercase">
                {hoverInfo.verificationStatus}
              </span>
            </div>
            <div className="font-semibold text-mapu-text">
              AC-{String(hoverInfo.acNo).padStart(2, '0')} · {hoverInfo.acName}
            </div>
            <div className="text-[11px] text-mapu-muted">{hoverInfo.distName}</div>
            {hoverInfo.metric ? (
              <div className="pt-1 border-t border-mapu-border text-[11px] font-mono text-mapu-navy">
                {hoverInfo.metric.status === 'suppressed'
                  ? t('common.suppressed')
                  : hoverInfo.metric.status === 'available'
                    ? `${hoverInfo.metric.ratio !== null ? `${Math.round(hoverInfo.metric.ratio * 1000) / 10}%` : '—'} (${hoverInfo.metric.numerator ?? 0}/${hoverInfo.metric.denominator ?? 0})`
                    : t('common.unavailable')}
              </div>
            ) : (
              <div className="pt-1 border-t border-mapu-border text-[11px] text-mapu-muted">
                {t('common.unavailable')}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Explicit Legend distinguishing available / suppressed / unavailable / provisional */}
      <div className="px-4 py-2.5 border-t border-mapu-border bg-white flex flex-wrap items-center justify-between gap-3 text-[11px] text-mapu-muted">
        <div className="flex flex-wrap items-center gap-4">
          <span className="inline-flex items-center gap-1.5">
            <span className="w-3 h-3 rounded-sm bg-[#DCE6F5] border border-mapu-navy/40 inline-block" />
            <span className="w-3 h-3 rounded-sm bg-[#0B1F49] inline-block" />
            <span>{t('geospatial.legendAvailable')}</span>
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-3 h-3 rounded-sm bg-[#FDE68A] border border-amber-500/40 inline-block" />
            <span>{t('common.suppressed')}</span>
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-3 h-3 rounded-sm bg-[#CBD5E1] border border-slate-400 inline-block" />
            <span>{t('geospatial.legendUnavailable')}</span>
          </span>
        </div>
        <span className="font-mono text-[10px] text-mapu-gold-text">
          {t('geospatial.legendProvisional')}
        </span>
      </div>
    </div>
  );
}
