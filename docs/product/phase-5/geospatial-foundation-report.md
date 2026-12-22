# mapU — Simple Geospatial Foundation Report (MapLibre GL + OpenFreeMap + Goa Geography)

**Date:** 2026-12-21  
**Branch:** `feature/phase-2a-foundation`  
**Scope:** Existing `/geospatial` frontend route (`GeospatialIntelligencePage.tsx` + `GoaMapLibreCanvas.tsx`) and locally served Goa constituency GeoJSON. Zero Docker, Qdrant, PostgreSQL migration, or paid API changes.

---

## 1. Implementation Summary & Status

| Component | Status | Direct Evidence |
|---|---|---|
| MapLibre GL JS Installation | **PASS** | Installed `maplibre-gl@^6.23.0` only in `frontend/package.json`; official CSS imported (`maplibre-gl/dist/maplibre-gl.css`). Zero Mapbox/Google/PMTiles SDKs added. |
| OpenFreeMap Positron Basemap | **PASS** | Verified live endpoint `https://tiles.openfreemap.org/styles/positron` (`HTTP 200`, `25,202` bytes); zero API keys required. Configured with Goa initial centre `[74.02, 15.38]`, `NavigationControl`, metric `ScaleControl`, non-compact `AttributionControl`, `ResizeObserver` (`map.resize()` on GAPPA drawer/layout changes), StrictMode-safe cleanup (`map.remove()`), and style-error + Retry overlay. |
| Goa 40-AC Constituency Geometry | **PASS (Provisional)** | Acquired full DataMeet `assembly-constituencies` Shapefile companion set (`India_AC.shp`, `.dbf`, `.shx`, `.prj` = `GCS_WGS_1984`, `README.md`, `LICENSE`), validated `4,182` records across `.shx`/`.dbf`, filtered strictly Goa `1 <= AC_NO <= 40` (excluded `1` unnamed `AC_NO=0` estuary sliver), validated RFC 7946 ring orientation & finite coordinates, assigned canonical IDs `IN-GA-AC-1`..`IN-GA-AC-40`, and exported locally to `frontend/public/geodata/goa_assembly_constituencies.geojson` (`47,340` bytes, SHA-256 `6eed58bada420ab6ef1f1c6d571cfbf459b8b4d4b890bde589b968c51b2adbb0`) + `manifest.json`. |
| Mandrem AC-01 Verification | **PASS (Provisional)** | `IN-GA-AC-1` (`AC-01-MANDREM`, `ST_CODE=30`, `NORTH GOA`) bbox `[73.675382, 15.622527, 73.823621, 15.730098]` matches North Goa Tiracol–Querim–Arambol–Mandrem–Morjim–Parcem–Tuem–Virnora geography. Marked `geometry_verification_status: "provisional"` pending official ECI/CEO Goa digital boundary shapefile. |
| Mandrem 48-Booth Registry & Coordinates | **PASS (Honest Unavailable)** | Confirmed `48` verified official booth metadata records in `data/reference/mandrem/processed/mandrem_booth_registry.json`; `verified_coordinates_present = false`. UI renders official booth codes/names with explicit **`Booth Coordinates Unavailable`** status — zero random/fabricated pins and zero automatic geocoding. |
| Map Layers & Dynamic Feature State | **PASS** | Single local GeoJSON source with `promoteId: 'feature_id'`; layers `goa-ac-fill`, `goa-ac-outline`, `goa-ac-selected-gold`. Operational layer switches (`references_assigned_share`, `visit_1_progress`, `visit_2_progress`, `completed_submissions`) update styling exclusively via `map.setFeatureState()` without reloading GeoJSON. Legend distinguishes `Available Metric (0–100%)`, `Suppressed`, `Unavailable / Unverified Scope`, and `Provisional` geometry. |
| Authenticated Backend Integration | **PASS** | Uses existing `apiRequest` (cookies + CSRF + RBAC + scope) against `/api/v1/constituencies`, `/api/v1/booths`, `/api/v1/intelligence/overview`, `/api/v1/intelligence/booths`, and `/api/v1/intelligence/historical-context`. Clicking unauthorised Goa ACs displays a scope notice without querying restricted backend records. Selected constituency/booth syncs with `GappaContext`. |
| Build & i18n Verification | **PASS** | `node frontend/scripts/validate-i18n.mjs` passed (`en=190, kok=190, hi=190`, `100%` parity, `fallback_leakage=0`). `npm --prefix frontend run build` (`tsc -b && vite build`) exited `0` (`2056` modules, `13.77s`), bundling `dist/geodata/goa_assembly_constituencies.geojson` & `manifest.json`. |
| Live Browser Visual Inspection | **PENDING / BLOCKED** | Host Chrome DevTools (`DevToolsActivePort` ENOENT) and Docker Engine remain offline in this session; runtime WebGL rendering should be visually verified at `/geospatial` once local dev/Docker stack is started. |

## 2. Source Attribution & Checksums
- **Basemap:** OpenFreeMap Positron (`https://tiles.openfreemap.org/styles/positron`), OpenStreetMap contributors.
- **Constituency Boundaries:** DataMeet Community Maps (`https://github.com/datameet/maps/tree/master/assembly-constituencies`, Licence: `CC-BY-SA-2.5-IN`). Full companion SHA-256 hashes recorded in `frontend/public/geodata/manifest.json`.
  - `goa_assembly_constituencies.geojson`: `6eed58bada420ab6ef1f1c6d571cfbf459b8b4d4b890bde589b968c51b2adbb0` (`47,340` bytes, 40 features).

## 3. Remaining Geometry & Deployment Dependencies
1. **Official ECI / CEO Goa Digital Boundary Shapefile:** Needed to promote `IN-GA-AC-1`..`IN-GA-AC-40` from `provisional` to `verified`.
2. **Verified Polling-Station Coordinates:** Required from an official/field-verified source before rendering a `Point` FeatureCollection for the 48 Mandrem polling stations.
3. **Future Nginx CSP Update (Deferred — No Docker Changes in This Scope):** When running behind `deploy/nginx/default.conf`, `Content-Security-Policy` will need `tiles.openfreemap.org` added to `connect-src` and `worker-src 'self' blob:` for MapLibre WebGL workers.
