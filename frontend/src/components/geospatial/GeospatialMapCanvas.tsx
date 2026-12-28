'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import * as maplibregl from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import {
  AlertTriangle,
  Crosshair,
  Eye,
  EyeOff,
  Maximize2,
  Minimize2,
  MousePointerClick,
  RefreshCw,
  RotateCcw,
  ShieldCheck,
} from 'lucide-react';
import { BoothHoverTooltip } from './BoothHoverTooltip';
import { GeospatialLegend } from './GeospatialLegend';
import {
  buildBoundaryFeatureCollection,
  buildCadrePresenceFeatureCollection,
  buildCandidateBoothFeatureCollection,
  buildOutsideMaskFeatureCollection,
  buildVerifiedBoothFeatureCollection,
  fitConstituencyBounds,
  getCadreBadgeColorExpression,
  getCadreBadgeRadiusExpression,
  getConstrainedMaxBounds,
  getMarkerColorExpression,
  LAYER_BOOTH_CIRCLES,
  LAYER_BOOTH_HALO,
  LAYER_BOOTH_LABELS,
  LAYER_BOUNDARY_ACCENT,
  LAYER_BOUNDARY_FILL,
  LAYER_BOUNDARY_OUTLINE,
  LAYER_CADRE_BADGE,
  LAYER_CADRE_LABELS,
  LAYER_CADRE_RING,
  LAYER_CANDIDATE_DOT,
  LAYER_CANDIDATE_RING,
  LAYER_OUTSIDE_MASK,
  OPENFREEMAP_POSITRON_STYLE,
  SOURCE_BOOTH_CANDIDATE,
  SOURCE_BOOTH_VERIFIED,
  SOURCE_BOUNDARY,
  SOURCE_CADRE_PRESENCE,
  SOURCE_OUTSIDE_MASK,
} from './mapLayers';
import type {
  ActiveMarkerMode,
  BoothCadreGeospatialOut,
  BoothGeospatialOut,
  BoothOperationalMapItemOut,
  ConstituencyCadreGeospatialOut,
  ConstituencyGeometryOut,
  HoveredFeatureInfo,
  LayerVisibilityState,
} from './types';

interface GeospatialMapCanvasProps {
  constituencyGeometry: ConstituencyGeometryOut | null;
  booths: BoothGeospatialOut[];
  operationalByBoothId: Record<string, BoothOperationalMapItemOut>;
  cadreData?: ConstituencyCadreGeospatialOut | null;
  selectedBoothId: string | null;
  onSelectBooth: (boothId: string | null) => void;
  visibility: LayerVisibilityState;
  markerMode: ActiveMarkerMode;
  previewPin: { boothId: string; boothCode: string; longitude: number; latitude: number } | null;
  mapPickMode: boolean;
  onMapPickCoordinate?: (lon: number, lat: number) => void;
  onRefresh: () => void;
  onToggleQualityView: () => void;
  loading?: boolean;
}

export function GeospatialMapCanvas({
  constituencyGeometry,
  booths,
  operationalByBoothId,
  cadreData = null,
  selectedBoothId,
  onSelectBooth,
  visibility,
  markerMode,
  previewPin,
  mapPickMode,
  onMapPickCoordinate,
  onRefresh,
  onToggleQualityView,
  loading = false,
}: GeospatialMapCanvasProps) {
  const wrapperRef = useRef<HTMLDivElement | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const hoveredBoothRef = useRef<string | null>(null);
  const fittedConstituencyRef = useRef<string | null>(null);

  const boothsByIdRef = useRef<Record<string, BoothGeospatialOut>>({});
  const opByIdRef = useRef<Record<string, BoothOperationalMapItemOut>>(operationalByBoothId);
  const cadreByBoothIdRef = useRef<Record<string, BoothCadreGeospatialOut>>({});
  const constGeomRef = useRef<ConstituencyGeometryOut | null>(constituencyGeometry);
  const onSelectBoothRef = useRef(onSelectBooth);
  const mapPickRef = useRef(mapPickMode);
  const onPickCoordRef = useRef(onMapPickCoordinate);

  const [mapReady, setMapReady] = useState(false);
  const [mapError, setMapError] = useState<string | null>(null);
  const [retryToken, setRetryToken] = useState(0);
  const [showLegend, setShowLegend] = useState(true);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [hoverInfo, setHoverInfo] = useState<HoveredFeatureInfo | null>(null);

  const boothsById = useMemo(() => {
    const m: Record<string, BoothGeospatialOut> = {};
    for (const b of booths) m[b.booth_id] = b;
    return m;
  }, [booths]);

  const cadreByBoothId = useMemo(() => {
    const m: Record<string, BoothCadreGeospatialOut> = {};
    for (const c of cadreData?.booths || []) m[c.booth_id] = c;
    return m;
  }, [cadreData]);

  const mappedCadreBoothCount = useMemo(
    () =>
      (cadreData?.booths || []).filter(
        (b) =>
          b.coordinate_status === 'verified' &&
          b.longitude !== null &&
          b.latitude !== null &&
          b.cadre_count > 0
      ).length,
    [cadreData]
  );

  useEffect(() => {
    boothsByIdRef.current = boothsById;
  }, [boothsById]);

  useEffect(() => {
    cadreByBoothIdRef.current = cadreByBoothId;
  }, [cadreByBoothId]);

  useEffect(() => {
    opByIdRef.current = operationalByBoothId;
  }, [operationalByBoothId]);

  useEffect(() => {
    constGeomRef.current = constituencyGeometry;
  }, [constituencyGeometry]);

  useEffect(() => {
    onSelectBoothRef.current = onSelectBooth;
  }, [onSelectBooth]);

  useEffect(() => {
    mapPickRef.current = mapPickMode;
    const map = mapRef.current;
    if (map) {
      map.getCanvas().style.cursor = mapPickMode ? 'crosshair' : '';
    }
  }, [mapPickMode]);

  useEffect(() => {
    onPickCoordRef.current = onMapPickCoordinate;
  }, [onMapPickCoordinate]);

  const verifiedCount = useMemo(
    () => booths.filter((b) => b.coordinate_status === 'verified' && b.geometry !== null).length,
    [booths]
  );

  const candidateCount = useMemo(() => {
    let n = booths.filter((b) => b.candidate !== null).length;
    if (previewPin && !boothsById[previewPin.boothId]?.candidate) n += 1;
    return n;
  }, [booths, boothsById, previewPin]);

  // Initialise MapLibre GL once per mount/retry with constituency-only spotlight & zoom lock
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    let active = true;
    setMapReady(false);
    setMapError(null);
    fittedConstituencyRef.current = null;

    maplibregl.setWorkerUrl(`${window.location.origin}/maplibre/maplibre-gl-worker.js`);

    const initCenter: [number, number] =
      constGeomRef.current?.center && constGeomRef.current.center.length === 2
        ? [constGeomRef.current.center[0], constGeomRef.current.center[1]]
        : [73.7495, 15.6763];

    const map = new maplibregl.Map({
      container,
      style: OPENFREEMAP_POSITRON_STYLE,
      center: initCenter,
      zoom: 11.1,
      minZoom: 10.3,
      maxZoom: 18,
      attributionControl: false,
    });
    mapRef.current = map;

    map.addControl(new maplibregl.NavigationControl({ showCompass: true }), 'top-right');
    map.addControl(new maplibregl.ScaleControl({ maxWidth: 120, unit: 'metric' }), 'bottom-left');
    map.addControl(
      new maplibregl.AttributionControl({
        compact: true,
        customAttribution: 'AC-01 Mandrem Only · mapU GIS (WGS84 SRID 4326)',
      }),
      'bottom-right'
    );

    const resizeObserver = new ResizeObserver(() => {
      if (mapRef.current) {
        mapRef.current.resize();
      }
    });
    resizeObserver.observe(container);

    const handleError = (ev: maplibregl.ErrorEvent) => {
      if (!active) return;
      const msg = ev.error?.message || 'Unable to load OpenFreeMap Positron basemap tiles.';
      if (!map.isStyleLoaded()) {
        setMapError(msg);
      }
    };

    const initSourcesAndLayers = () => {
      if (!active || !mapRef.current) return;

      // 1. Inverse World Mask — hides everything OUTSIDE our constituency boundary cleanly!
      if (!map.getSource(SOURCE_OUTSIDE_MASK)) {
        map.addSource(SOURCE_OUTSIDE_MASK, {
          type: 'geojson',
          data: buildOutsideMaskFeatureCollection(constGeomRef.current),
        });
      }
      if (!map.getSource(SOURCE_BOUNDARY)) {
        map.addSource(SOURCE_BOUNDARY, {
          type: 'geojson',
          data: buildBoundaryFeatureCollection(constGeomRef.current),
          promoteId: 'id',
        });
      }
      if (!map.getSource(SOURCE_BOOTH_VERIFIED)) {
        map.addSource(SOURCE_BOOTH_VERIFIED, {
          type: 'geojson',
          data: { type: 'FeatureCollection', features: [] },
          promoteId: 'id',
        });
      }
      if (!map.getSource(SOURCE_BOOTH_CANDIDATE)) {
        map.addSource(SOURCE_BOOTH_CANDIDATE, {
          type: 'geojson',
          data: { type: 'FeatureCollection', features: [] },
          promoteId: 'id',
        });
      }
      if (!map.getSource(SOURCE_CADRE_PRESENCE)) {
        map.addSource(SOURCE_CADRE_PRESENCE, {
          type: 'geojson',
          data: { type: 'FeatureCollection', features: [] },
          promoteId: 'id',
        });
      }

      // Opaque exterior mask so only our constituency is visible
      if (!map.getLayer(LAYER_OUTSIDE_MASK)) {
        map.addLayer({
          id: LAYER_OUTSIDE_MASK,
          type: 'fill',
          source: SOURCE_OUTSIDE_MASK,
          paint: {
            'fill-color': '#EEF2F7',
            'fill-opacity': 1,
          },
        });
      }

      // Layer A: Constituency Boundary (subtle inner tint + crisp navy border + gold accent)
      if (!map.getLayer(LAYER_BOUNDARY_FILL)) {
        map.addLayer({
          id: LAYER_BOUNDARY_FILL,
          type: 'fill',
          source: SOURCE_BOUNDARY,
          paint: {
            'fill-color': '#1E3A8A',
            'fill-opacity': 0.06,
          },
        });
      }
      if (!map.getLayer(LAYER_BOUNDARY_OUTLINE)) {
        map.addLayer({
          id: LAYER_BOUNDARY_OUTLINE,
          type: 'line',
          source: SOURCE_BOUNDARY,
          paint: {
            'line-color': '#0B1F49',
            'line-width': 3.0,
          },
        });
      }
      if (!map.getLayer(LAYER_BOUNDARY_ACCENT)) {
        map.addLayer({
          id: LAYER_BOUNDARY_ACCENT,
          type: 'line',
          source: SOURCE_BOUNDARY,
          paint: {
            'line-color': '#D4B875',
            'line-width': 1.5,
            'line-dasharray': [4, 3],
            'line-offset': -2.5,
          },
        });
      }

      // Layer F: Admin Candidate Preview Pins
      if (!map.getLayer(LAYER_CANDIDATE_RING)) {
        map.addLayer({
          id: LAYER_CANDIDATE_RING,
          type: 'circle',
          source: SOURCE_BOOTH_CANDIDATE,
          paint: {
            'circle-radius': 12,
            'circle-color': '#FEF3C7',
            'circle-opacity': 0.65,
            'circle-stroke-color': '#D97706',
            'circle-stroke-width': 2,
          },
        });
      }
      if (!map.getLayer(LAYER_CANDIDATE_DOT)) {
        map.addLayer({
          id: LAYER_CANDIDATE_DOT,
          type: 'circle',
          source: SOURCE_BOOTH_CANDIDATE,
          paint: {
            'circle-radius': 5.5,
            'circle-color': '#D97706',
            'circle-stroke-color': '#FFFFFF',
            'circle-stroke-width': 1.5,
          },
        });
      }

      // Layer G: Party Cadre presence ring around booths with mapped cadres
      if (!map.getLayer(LAYER_CADRE_RING)) {
        map.addLayer({
          id: LAYER_CADRE_RING,
          type: 'circle',
          source: SOURCE_CADRE_PRESENCE,
          layout: { visibility: 'none' },
          paint: {
            'circle-radius': 14,
            'circle-color': '#7C3AED',
            'circle-opacity': 0.08,
            'circle-stroke-color': '#7C3AED',
            'circle-stroke-width': 2.2,
            'circle-stroke-opacity': 0.9,
          },
        });
      }

      // Layer B/C/D: All 48 Marked Booth Point Pins + Numbered Labels (1–48)
      if (!map.getLayer(LAYER_BOOTH_HALO)) {
        map.addLayer({
          id: LAYER_BOOTH_HALO,
          type: 'circle',
          source: SOURCE_BOOTH_VERIFIED,
          paint: {
            'circle-radius': [
              'case',
              ['boolean', ['feature-state', 'selected'], false],
              17,
              ['boolean', ['feature-state', 'hovered'], false],
              15,
              10.5,
            ],
            'circle-color': [
              'case',
              ['boolean', ['feature-state', 'selected'], false],
              '#D4B875',
              ['boolean', ['feature-state', 'hovered'], false],
              '#2563EB',
              '#0B1F49',
            ],
            'circle-opacity': [
              'case',
              ['boolean', ['feature-state', 'selected'], false],
              0.42,
              ['boolean', ['feature-state', 'hovered'], false],
              0.3,
              0.12,
            ],
          },
        });
      }
      if (!map.getLayer(LAYER_BOOTH_CIRCLES)) {
        map.addLayer({
          id: LAYER_BOOTH_CIRCLES,
          type: 'circle',
          source: SOURCE_BOOTH_VERIFIED,
          paint: {
            'circle-radius': [
              'case',
              ['boolean', ['feature-state', 'selected'], false],
              11,
              ['boolean', ['feature-state', 'hovered'], false],
              10.5,
              8.5,
            ],
            'circle-color': getMarkerColorExpression('operational'),
            'circle-stroke-color': [
              'case',
              ['boolean', ['feature-state', 'selected'], false],
              '#D4B875',
              '#FFFFFF',
            ],
            'circle-stroke-width': [
              'case',
              ['boolean', ['feature-state', 'selected'], false],
              2.8,
              1.8,
            ],
          },
        });
      }
      if (!map.getLayer(LAYER_BOOTH_LABELS)) {
        map.addLayer({
          id: LAYER_BOOTH_LABELS,
          type: 'symbol',
          source: SOURCE_BOOTH_VERIFIED,
          minzoom: 10.5,
          layout: {
            'text-field': ['get', 'booth_num'],
            'text-size': 9.5,
            'text-allow-overlap': true,
            'text-ignore-placement': true,
            'text-font': ['Noto Sans Bold', 'Open Sans Bold', 'Arial Unicode MS Bold'],
          },
          paint: {
            'text-color': '#FFFFFF',
          },
        });
      }

      // Layer G: Party Cadre count badges, offset from the booth pin for readability
      if (!map.getLayer(LAYER_CADRE_BADGE)) {
        map.addLayer({
          id: LAYER_CADRE_BADGE,
          type: 'circle',
          source: SOURCE_CADRE_PRESENCE,
          layout: { visibility: 'none' },
          paint: {
            'circle-radius': getCadreBadgeRadiusExpression(),
            'circle-color': getCadreBadgeColorExpression(),
            'circle-translate': [15, -15],
            'circle-translate-anchor': 'viewport',
            'circle-stroke-color': '#FFFFFF',
            'circle-stroke-width': 1.8,
          },
        });
      }
      if (!map.getLayer(LAYER_CADRE_LABELS)) {
        map.addLayer({
          id: LAYER_CADRE_LABELS,
          type: 'symbol',
          source: SOURCE_CADRE_PRESENCE,
          layout: {
            'text-field': ['to-string', ['get', 'cadre_count']],
            'text-size': 9.5,
            'text-allow-overlap': true,
            'text-ignore-placement': true,
            'text-anchor': 'center',
            'text-font': ['Noto Sans Bold', 'Open Sans Bold', 'Arial Unicode MS Bold'],
            visibility: 'none',
          },
          paint: {
            'text-color': '#FFFFFF',
            'text-translate': [15, -15],
            'text-translate-anchor': 'viewport',
          },
        });
      }

      if (constGeomRef.current?.bbox) {
        const boundsLock = getConstrainedMaxBounds(constGeomRef.current.bbox);
        if (boundsLock) map.setMaxBounds(boundsLock);
        fitConstituencyBounds(map, constGeomRef.current.bbox, false);
        fittedConstituencyRef.current = constGeomRef.current.constituency_id;
      }

      setMapReady(true);
    };

    const clearHoverState = () => {
      if (hoveredBoothRef.current) {
        if (map.getSource(SOURCE_BOOTH_VERIFIED)) {
          map.setFeatureState(
            { source: SOURCE_BOOTH_VERIFIED, id: hoveredBoothRef.current },
            { hovered: false }
          );
        }
        hoveredBoothRef.current = null;
      }
    };

    const handleMouseMove = (e: maplibregl.MapMouseEvent) => {
      if (mapPickRef.current) {
        map.getCanvas().style.cursor = 'crosshair';
        setHoverInfo(null);
        return;
      }
      const queryLayers = [
        LAYER_CADRE_BADGE,
        LAYER_BOOTH_CIRCLES,
        LAYER_CANDIDATE_DOT,
        LAYER_BOUNDARY_FILL,
      ].filter((id) => Boolean(map.getLayer(id)));
      if (queryLayers.length === 0) return;

      const feats = map.queryRenderedFeatures(e.point, { layers: queryLayers });
      const cw = container.clientWidth;
      const ch = container.clientHeight;

      const cadreHit = feats.find((f) => f.layer.id === LAYER_CADRE_BADGE);
      if (cadreHit) {
        clearHoverState();
        const bid = String(cadreHit.properties?.booth_id || cadreHit.id || '');
        if (!bid) return;
        map.getCanvas().style.cursor = 'pointer';
        setHoverInfo({
          kind: 'cadre',
          x: e.point.x,
          y: e.point.y,
          containerWidth: cw,
          containerHeight: ch,
          booth: boothsByIdRef.current[bid],
          operational: opByIdRef.current[bid],
          cadre: cadreByBoothIdRef.current[bid],
        });
        return;
      }

      const top = feats[0];

      if (!top) {
        clearHoverState();
        map.getCanvas().style.cursor = '';
        setHoverInfo(null);
        return;
      }

      if (top.layer.id === LAYER_BOOTH_CIRCLES) {
        const bid = String(top.properties?.booth_id || top.id || '');
        if (!bid) return;
        map.getCanvas().style.cursor = 'pointer';
        if (hoveredBoothRef.current !== bid) {
          clearHoverState();
          hoveredBoothRef.current = bid;
          map.setFeatureState({ source: SOURCE_BOOTH_VERIFIED, id: bid }, { hovered: true });
        }
        setHoverInfo({
          kind: 'booth',
          x: e.point.x,
          y: e.point.y,
          containerWidth: cw,
          containerHeight: ch,
          booth: boothsByIdRef.current[bid],
          operational: opByIdRef.current[bid],
          cadre: cadreByBoothIdRef.current[bid],
        });
        return;
      }

      if (top.layer.id === LAYER_CANDIDATE_DOT) {
        clearHoverState();
        const bid = String(top.properties?.booth_id || top.id || '');
        map.getCanvas().style.cursor = 'pointer';
        setHoverInfo({
          kind: 'candidate',
          x: e.point.x,
          y: e.point.y,
          containerWidth: cw,
          containerHeight: ch,
          booth: boothsByIdRef.current[bid],
          operational: opByIdRef.current[bid],
          cadre: cadreByBoothIdRef.current[bid],
        });
        return;
      }

      if (top.layer.id === LAYER_BOUNDARY_FILL) {
        clearHoverState();
        map.getCanvas().style.cursor = '';
        setHoverInfo({
          kind: 'constituency',
          x: e.point.x,
          y: e.point.y,
          containerWidth: cw,
          containerHeight: ch,
          constituency: constGeomRef.current || undefined,
        });
      }
    };

    const handleMouseLeave = () => {
      clearHoverState();
      if (!mapPickRef.current) map.getCanvas().style.cursor = '';
      setHoverInfo(null);
    };

    const handleClick = (e: maplibregl.MapMouseEvent) => {
      if (mapPickRef.current && onPickCoordRef.current) {
        onPickCoordRef.current(
          Number(e.lngLat.lng.toFixed(6)),
          Number(e.lngLat.lat.toFixed(6))
        );
        return;
      }
      const clickableLayers = [
        LAYER_CADRE_BADGE,
        LAYER_BOOTH_CIRCLES,
        LAYER_CANDIDATE_DOT,
      ].filter((id) => Boolean(map.getLayer(id)));
      if (clickableLayers.length === 0) return;
      const feats = map.queryRenderedFeatures(e.point, { layers: clickableLayers });
      const top = feats.find((f) => f.layer.id === LAYER_CADRE_BADGE) || feats[0];
      if (top) {
        const bid = String(top.properties?.booth_id || top.id || '');
        if (bid) {
          onSelectBoothRef.current(bid);
        }
      }
    };

    map.on('error', handleError);
    map.on('load', initSourcesAndLayers);
    map.on('mousemove', handleMouseMove);
    map.on('mouseout', handleMouseLeave);
    map.on('click', handleClick);

    return () => {
      active = false;
      map.off('error', handleError);
      map.off('load', initSourcesAndLayers);
      map.off('mousemove', handleMouseMove);
      map.off('mouseout', handleMouseLeave);
      map.off('click', handleClick);
      resizeObserver.disconnect();
      hoveredBoothRef.current = null;
      map.remove();
      mapRef.current = null;
    };
  }, [retryToken]);

  // Update constituency mask + boundary + strict maxBounds & fitBounds on constituency change
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;

    const maskSrc = map.getSource(SOURCE_OUTSIDE_MASK) as maplibregl.GeoJSONSource | undefined;
    if (maskSrc) {
      maskSrc.setData(buildOutsideMaskFeatureCollection(constituencyGeometry));
    }

    const src = map.getSource(SOURCE_BOUNDARY) as maplibregl.GeoJSONSource | undefined;
    if (src) {
      src.setData(buildBoundaryFeatureCollection(constituencyGeometry));
    }

    if (
      constituencyGeometry?.bbox &&
      constituencyGeometry.geometry_valid &&
      fittedConstituencyRef.current !== constituencyGeometry.constituency_id
    ) {
      map.setMaxBounds(null);
      fitConstituencyBounds(map, constituencyGeometry.bbox, true);
      const boundsLock = getConstrainedMaxBounds(constituencyGeometry.bbox);
      if (boundsLock) {
        setTimeout(() => {
          mapRef.current?.setMaxBounds(boundsLock);
        }, 500);
      }
      fittedConstituencyRef.current = constituencyGeometry.constituency_id;
    }
  }, [constituencyGeometry, mapReady]);

  // Update verified booth & candidate sources without recreating the map instance
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const vSrc = map.getSource(SOURCE_BOOTH_VERIFIED) as maplibregl.GeoJSONSource | undefined;
    if (vSrc) {
      vSrc.setData(buildVerifiedBoothFeatureCollection(booths, operationalByBoothId));
    }
    const cSrc = map.getSource(SOURCE_BOOTH_CANDIDATE) as maplibregl.GeoJSONSource | undefined;
    if (cSrc) {
      cSrc.setData(buildCandidateBoothFeatureCollection(booths, previewPin));
    }
    const cadreSrc = map.getSource(SOURCE_CADRE_PRESENCE) as maplibregl.GeoJSONSource | undefined;
    if (cadreSrc) {
      cadreSrc.setData(buildCadrePresenceFeatureCollection(cadreData));
    }
  }, [booths, operationalByBoothId, previewPin, cadreData, mapReady]);

  // Synchronise selected feature state & pan gently to selected booth
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady || !map.getSource(SOURCE_BOOTH_VERIFIED)) return;

    for (const b of booths) {
      if (b.coordinate_status !== 'verified') continue;
      map.setFeatureState(
        { source: SOURCE_BOOTH_VERIFIED, id: b.booth_id },
        { selected: b.booth_id === selectedBoothId }
      );
    }

    if (selectedBoothId) {
      const target = boothsById[selectedBoothId];
      if (
        target?.coordinate_status === 'verified' &&
        target.longitude !== null &&
        target.latitude !== null
      ) {
        map.easeTo({
          center: [target.longitude, target.latitude],
          zoom: Math.max(map.getZoom(), 13.6),
          duration: 450,
        });
      }
    }
  }, [selectedBoothId, booths, boothsById, mapReady]);

  // Update dynamic marker colors & layer visibilities cleanly in-place
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;

    const showBoundary = visibility.constituency_boundary;
    const showPins =
      visibility.polling_station_markers ||
      visibility.operational_coverage ||
      visibility.visit_progression;
    const showCandidates = visibility.data_quality || Boolean(previewPin);
    const showCadres = visibility.cadre_locations && mappedCadreBoothCount > 0;

    const setVis = (layerId: string, on: boolean) => {
      if (map.getLayer(layerId)) {
        map.setLayoutProperty(layerId, 'visibility', on ? 'visible' : 'none');
      }
    };

    setVis(LAYER_OUTSIDE_MASK, true);
    setVis(LAYER_BOUNDARY_FILL, showBoundary);
    setVis(LAYER_BOUNDARY_OUTLINE, showBoundary);
    setVis(LAYER_BOUNDARY_ACCENT, showBoundary);
    setVis(LAYER_BOOTH_HALO, showPins);
    setVis(LAYER_BOOTH_CIRCLES, showPins);
    setVis(LAYER_BOOTH_LABELS, showPins);
    setVis(LAYER_CANDIDATE_RING, showCandidates);
    setVis(LAYER_CANDIDATE_DOT, showCandidates);
    setVis(LAYER_CADRE_RING, showCadres);
    setVis(LAYER_CADRE_BADGE, showCadres);
    setVis(LAYER_CADRE_LABELS, showCadres);

    if (map.getLayer(LAYER_BOOTH_CIRCLES)) {
      map.setPaintProperty(LAYER_BOOTH_CIRCLES, 'circle-color', getMarkerColorExpression(markerMode));
    }
    if (map.getLayer(LAYER_BOUNDARY_FILL)) {
      map.setPaintProperty(
        LAYER_BOUNDARY_FILL,
        'fill-color',
        visibility.elector_aggregates ? '#1E3A8A' : '#475569'
      );
    }
  }, [visibility, markerMode, previewPin, mapReady, mappedCadreBoothCount]);

  useEffect(() => {
    const onFsChange = () => {
      setIsFullscreen(Boolean(document.fullscreenElement));
      setTimeout(() => mapRef.current?.resize(), 100);
    };
    document.addEventListener('fullscreenchange', onFsChange);
    return () => document.removeEventListener('fullscreenchange', onFsChange);
  }, []);

  const handleFitConstituency = () => {
    const map = mapRef.current;
    if (!map || !constituencyGeometry?.bbox) return;
    fitConstituencyBounds(map, constituencyGeometry.bbox, true);
  };

  const handleResetView = () => {
    onSelectBooth(null);
    handleFitConstituency();
  };

  const handleToggleFullscreen = async () => {
    if (!wrapperRef.current) return;
    if (!document.fullscreenElement) {
      await wrapperRef.current.requestFullscreen?.();
    } else {
      await document.exitFullscreen?.();
    }
  };

  return (
    <div ref={wrapperRef} className="mapu-panel overflow-hidden flex flex-col bg-white">
      {/* Enterprise GIS Map Toolbar (Compact single-row on desktop, clean wrap on mobile) */}
      <div className="px-3 py-2 border-b border-mapu-border bg-white flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex flex-wrap items-center gap-1.5 min-w-0">
          <span className="font-mono text-xs font-bold text-mapu-navy">
            {constituencyGeometry?.constituency_code || 'Loading…'}
          </span>
          <span className="px-2 py-0.5 rounded-md bg-mapu-success-container text-mapu-success border border-mapu-success/20 text-[10px] font-semibold">
            {verifiedCount}/{booths.length} Marked
          </span>
          {mapPickMode && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-mapu-warning text-white text-[10px] font-bold">
              <MousePointerClick className="w-3 h-3" />
              Click map to pick GPS
            </span>
          )}
        </div>

        <div className="flex items-center gap-1 shrink-0">
          <button
            type="button"
            onClick={handleFitConstituency}
            disabled={!constituencyGeometry?.bbox}
            title="Fit selected constituency"
            aria-label="Fit selected constituency"
            className="h-7 inline-flex items-center gap-1 px-2 rounded-md border border-mapu-border bg-white text-[11px] text-mapu-navy font-semibold hover:bg-mapu-canvas disabled:opacity-50"
          >
            <Crosshair className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Fit</span>
          </button>
          <button
            type="button"
            onClick={handleResetView}
            title="Reset view to active constituency"
            aria-label="Reset view"
            className="h-7 inline-flex items-center gap-1 px-2 rounded-md border border-mapu-border bg-white text-[11px] text-mapu-navy font-semibold hover:bg-mapu-canvas"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Reset</span>
          </button>
          <button
            type="button"
            onClick={onToggleQualityView}
            title="Inspect geographic verification & quality"
            aria-label="Quality view"
            className="h-7 inline-flex items-center gap-1 px-2 rounded-md border border-mapu-border bg-white text-[11px] text-mapu-navy font-semibold hover:bg-mapu-canvas"
          >
            <ShieldCheck className="w-3.5 h-3.5" />
            <span className="hidden xl:inline">Quality</span>
          </button>
          <button
            type="button"
            onClick={() => setShowLegend((v) => !v)}
            title="Toggle legend"
            aria-label="Toggle legend"
            className="h-7 inline-flex items-center gap-1 px-2 rounded-md border border-mapu-border bg-white text-[11px] text-mapu-navy font-semibold hover:bg-mapu-canvas"
          >
            {showLegend ? <Eye className="w-3.5 h-3.5" /> : <EyeOff className="w-3.5 h-3.5" />}
            <span className="hidden xl:inline">Legend</span>
          </button>
          <button
            type="button"
            onClick={handleToggleFullscreen}
            title="Toggle fullscreen"
            aria-label="Toggle fullscreen"
            className="w-7 h-7 inline-flex items-center justify-center rounded-md border border-mapu-border bg-white text-mapu-navy hover:bg-mapu-canvas"
          >
            {isFullscreen ? (
              <Minimize2 className="w-3.5 h-3.5" />
            ) : (
              <Maximize2 className="w-3.5 h-3.5" />
            )}
          </button>
          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            title="Refresh geospatial telemetry"
            aria-label="Refresh map"
            className="w-7 h-7 inline-flex items-center justify-center rounded-md border border-mapu-border bg-white text-mapu-navy hover:bg-mapu-canvas disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* Main Interactive Map Viewport (strictly masked & zoomed to AC-01 Mandrem) */}
      <div className="relative flex-1 min-h-[380px] sm:min-h-[480px] lg:min-h-[600px] w-full bg-[#EEF2F7]">
        <div ref={containerRef} className="w-full h-full min-h-[380px] sm:min-h-[480px] lg:min-h-[600px]" />

        {!mapReady && !mapError && (
          <div className="absolute inset-0 flex items-center justify-center bg-[#EEF2F7]/90 text-xs font-semibold text-mapu-navy pointer-events-none">
            Loading AC-01 Mandrem constituency map &amp; 48 booth markers…
          </div>
        )}

        {mapError && (
          <div className="absolute inset-0 flex flex-col items-center justify-center bg-white/95 p-6 text-center space-y-3 z-20">
            <AlertTriangle className="w-6 h-6 text-mapu-red" />
            <div className="text-sm font-bold text-mapu-navy">Basemap Temporarily Unavailable</div>
            <p className="text-xs text-mapu-muted max-w-md">{mapError}</p>
            <button
              type="button"
              onClick={() => setRetryToken((prev) => prev + 1)}
              className="px-3.5 py-1.5 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary"
            >
              Retry Map Load
            </button>
          </div>
        )}

        {/* Real Feature-State Hover Tooltip with Male & Female Voter Names */}
        <BoothHoverTooltip hover={hoverInfo} />
      </div>

      {showLegend && (
        <GeospatialLegend
          markerMode={markerMode}
          boundaryStatus={constituencyGeometry?.verification_status || 'unavailable'}
          verifiedBoothCount={verifiedCount}
          candidateCount={candidateCount}
          cadreTotal={cadreData?.total_cadres ?? 0}
          cadreBoothCount={cadreData?.booths_with_cadres ?? 0}
          cadreLayerVisible={visibility.cadre_locations && mappedCadreBoothCount > 0}
        />
      )}
    </div>
  );
}
