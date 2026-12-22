# mapU — Map Diagnostic Report (AC-01 Mandrem, Goa)

**Date:** 2026-12-22  
**Constituency Scope:** `AC-01-MANDREM` (`1 - Mandrem`, North Goa)  
**Target Renderer:** MapLibre GL JS `6.23.0` + OpenFreeMap Positron (`https://tiles.openfreemap.org/styles/positron`)  

---

## 1. Inspected Assets & Components

| Component / Asset | Path | Findings |
|---|---|---|
| MapLibre canvas | `frontend/src/components/intelligence/GoaMapLibreCanvas.tsx` | Hardcodes `GOA_CENTER = [74.02, 15.38]` (central/south Goa) at `zoom: 9.1`; defers GeoJSON fetch until `map.on('load')`; has no booth marker source or booth hover/click handlers. |
| Geospatial page | `frontend/src/screens/GeospatialIntelligencePage.tsx` | Initialises `constituencyId = ''` (`selectedFeatureId = null`), mounts the map immediately before `/constituencies` resolves, hardcodes `boothCoordinatesAvailable={false}`, and has no backend geospatial API or coordinate verification UI. |
| Goa AC GeoJSON | `frontend/public/geodata/goa_assembly_constituencies.geojson` | 40 Goa Assembly Constituency features (`47,340` bytes, SHA-256 `6eed58bada420ab6ef1f1c6d571cfbf459b8b4d4b890bde589b968c51b2adbb0`), derived from DataMeet `assembly-constituencies/India_AC.shp` (`CC-BY-SA-2.5-IN`). |
| Geodata manifest | `frontend/public/geodata/manifest.json` | Explicitly labels Mandrem geometry as `provisional` and booth coordinates as `coordinates_unavailable` (`48` verified polling station names). |
| PostgreSQL 17.12 | `mapu-postgres-dev` (`postgres:17-alpine`) | `pg_available_extensions` contains **0** PostGIS extensions. `booths` has 49 rows (48 Mandrem + 1 synthetic pilot), `booth_electors` has `32,922` rows across 48 Mandrem booths, `assignments` has 11 rows, `visits` has 12 rows. No geospatial geometry or coordinate verification tables exist yet. |
| Nginx CSP | `deploy/nginx/default.conf` | Permits `worker-src 'self' blob:`, `connect-src 'self' https://tiles.openfreemap.org`, `img-src 'self' data: blob: https://tiles.openfreemap.org`, and serves same-origin `/maplibre/maplibre-gl-worker.js`. |

---

## 2. Geometry & Coordinate Validation (`goa_assembly_constituencies.geojson`)

All 40 features in `frontend/public/geodata/goa_assembly_constituencies.geojson` were programmatically validated:

- **Feature Count:** `40` (Goa AC-01 through AC-40)
- **Ring Closure Check:** `40/40` features closed (`first_vertex == last_vertex`)
- **Coordinate Order & CRS Check:** Valid WGS84 (`EPSG:4326`) `[longitude, latitude]` order across all 40 features (`73.5°E–74.5°E`, `14.8°N–15.9°N`); **0** coordinate inversions or out-of-Goa vertices.

### Mandrem (`AC-01-MANDREM`) Feature Properties
- **Feature ID:** `IN-GA-AC-1`
- **Authoritative Constituency Code:** `AC-01-MANDREM`
- **AC Number / Name:** `1` / `Mandrem`
- **State / District / PC:** `Goa` (`state_code: "30"`) / `NORTH GOA` / `NORTH GOA` (`pc_no: 1`)
- **Geometry Type:** `Polygon` (`33` vertices, closed ring `[73.675382, 15.727022]`)
- **Verified Bounding Box (`[minLon, minLat, maxLon, maxLat]`):** `[73.675382, 15.622527, 73.823621, 15.730098]`
- **Centroid Extent:** `~73.7495°E, 15.6763°N` (North Goa / Pernem — Tiracol, Querim, Paliem, Arambol, Mandrem, Morjim, Agarwada, Chopdem, Parcem, Tuem, Virnora)
- **Verification Status:** `provisional` (DataMeet `India_AC.shp`, pending official ECI/CEO Goa digital boundary shapefile)

---

## 3. Root Causes Identified

1. **Unfocused Initial Center & Async Mount Race Condition:**  
   `GoaMapLibreCanvas` initialised with hardcoded `GOA_CENTER = [74.02, 15.38]` at `zoom = 9.1` before `GeospatialIntelligencePage` resolved `/constituencies` or set `constituencyId`. In addition, GeoJSON loading was blocked behind `map.on('load')` (waiting on remote vector tiles). If remote tiles loaded slowly or the container underwent a post-mount flex resize, `fitBounds` either raced with an un-sized viewport or fell back to the broad Goa/Konkan view.
2. **Stale Reset Behaviour:**  
   Clicking `Reset View` called `flyTo({ center: GOA_CENTER, zoom: 9.1 })` and cleared selection, dropping the user back to an unrelated southern Goa regional view rather than fitting the active constituency's verified bounding box.
3. **No Backend Geospatial Source of Truth:**  
   Constituency geometry, bounding box, booth coordinates, operational map layers, and geographic quality metrics were not exposed through PostgreSQL-backed FastAPI endpoints. The frontend relied on a regex (`toGoaFeatureId`) and hardcoded `boothCoordinatesAvailable={false}`.
4. **Missing Booth Coordinate Storage, Marker Layers, and Verification Queue:**  
   PostgreSQL had no geospatial metadata tables, no booth-point GeoJSON source, no operational/visit-progress marker styling, no hover/click booth interactions, and no Admin coordinate verification workflow.

---

## 4. Corrective Architecture Implemented

1. **PostgreSQL Geospatial Metadata Tables (`constituency_geospatial_metadata`, `booth_geospatial_metadata`):**  
   Structured SRID `4326` WGS84 storage with GeoJSON `geometry_json`, bounding boxes, coordinate provenance, verification state (`unavailable`, `candidate`, `verified`, `rejected`), boundary containment check, reviewer identity, and verification timestamp (with explicit documentation of `postgres:17-alpine` PostGIS absence and forward compatibility with PostGIS `geometry(Point, 4326)` + GiST).
2. **Authoritative FastAPI Geospatial API (`/api/v1/geospatial/*`):**  
   - `GET /api/v1/geospatial/constituencies/{constituency_id}/geometry`
   - `GET /api/v1/geospatial/constituencies/{constituency_id}/booths`
   - `GET /api/v1/geospatial/constituencies/{constituency_id}/operational`
   - `GET /api/v1/geospatial/constituencies/{constituency_id}/quality`
   - `GET /api/v1/geospatial/constituencies/{constituency_id}/layers`
   - Admin-only coordinate verification endpoints (`POST .../candidate`, `POST .../verify`, `POST .../reject`) with mandatory audit logging.
3. **Deterministic Constituency Viewport Fitting:**  
   The map loads the authoritative constituency geometry and bounding box directly from `/api/v1/geospatial/constituencies/{id}/geometry`, validates WGS84 bounds before fitting, calls `fitBounds` with sensible padding and `maxZoom: 13.5` as soon as the map style and geometry are ready (without waiting on unrelated state or stale viewports), and fits Mandrem AC-01 cleanly on load and on `Fit Constituency` / `Reset View`.
4. **Separate MapLibre Sources, Interactive Layers, Hover/Click UX, and Verification Queue:**  
   Separate stable sources for constituency boundary, verified booth markers, and Admin candidate previews; real MapLibre feature-state hover tooltips and click drawers; and an Admin-only Coordinate Verification Queue for all 48 Mandrem booths.
