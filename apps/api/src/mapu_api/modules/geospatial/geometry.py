"""Pure-Python WGS84 (EPSG:4326) GeoJSON validation, bounding-box, and containment utilities."""

from collections import defaultdict
from typing import Any


def _validate_ring(ring: Any, label: str) -> tuple[list[str], list[tuple[float, float]]]:
    issues: list[str] = []
    pts: list[tuple[float, float]] = []
    if not isinstance(ring, list) or len(ring) < 4:
        return [f"{label} must have at least 4 coordinates to form a closed ring."], []
    for idx, coord in enumerate(ring):
        if (
            not isinstance(coord, (list, tuple))
            or len(coord) < 2
            or not isinstance(coord[0], (int, float))
            or not isinstance(coord[1], (int, float))
        ):
            issues.append(f"{label}[{idx}] is not a valid [lon, lat] numeric coordinate.")
            continue
        lon, lat = float(coord[0]), float(coord[1])
        if not (-180.0 <= lon <= 180.0) or not (-90.0 <= lat <= 90.0):
            issues.append(f"{label}[{idx}] ({lon}, {lat}) is outside WGS84 bounds.")
            continue
        pts.append((lon, lat))
    if pts and pts[0] != pts[-1]:
        issues.append(f"{label} is not closed (first vertex != last vertex).")
    return issues, pts


def validate_geojson_polygon(
    geometry: dict[str, Any] | None,
) -> tuple[bool, list[str], list[float] | None]:
    """Validate a GeoJSON Polygon or MultiPolygon in WGS84 and return (valid, issues, bbox)."""
    if not isinstance(geometry, dict):
        return False, ["Geometry object is missing or not a JSON object."], None
    gtype = geometry.get("type")
    coords = geometry.get("coordinates")
    if gtype not in ("Polygon", "MultiPolygon"):
        return False, [f"Unsupported boundary geometry type: {gtype!r}."], None
    if not isinstance(coords, list) or not coords:
        return False, ["Geometry coordinates are empty."], None

    issues: list[str] = []
    all_pts: list[tuple[float, float]] = []
    if gtype == "Polygon":
        for r_idx, ring in enumerate(coords):
            r_issues, r_pts = _validate_ring(ring, f"ring[{r_idx}]")
            issues.extend(r_issues)
            all_pts.extend(r_pts)
    else:
        for p_idx, poly in enumerate(coords):
            if not isinstance(poly, list) or not poly:
                issues.append(f"polygon[{p_idx}] is empty.")
                continue
            for r_idx, ring in enumerate(poly):
                r_issues, r_pts = _validate_ring(ring, f"polygon[{p_idx}].ring[{r_idx}]")
                issues.extend(r_issues)
                all_pts.extend(r_pts)

    if not all_pts:
        return False, issues or ["Geometry contains no valid coordinates."], None

    lons = [p[0] for p in all_pts]
    lats = [p[1] for p in all_pts]
    min_lon, max_lon = min(lons), max(lons)
    min_lat, max_lat = min(lats), max(lats)
    if min_lon == max_lon or min_lat == max_lat:
        issues.append("Geometry has zero geographic extent.")

    bbox = [round(min_lon, 6), round(min_lat, 6), round(max_lon, 6), round(max_lat, 6)]
    return len(issues) == 0, issues, bbox


def _point_in_ring(lon: float, lat: float, ring: list[list[float]]) -> bool:
    inside = False
    n = len(ring)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = float(ring[i][0]), float(ring[i][1])
        xj, yj = float(ring[j][0]), float(ring[j][1])
        intersects = ((yi > lat) != (yj > lat)) and (
            lon < (xj - xi) * (lat - yi) / ((yj - yi) if yj != yi else 1e-12) + xi
        )
        if intersects:
            inside = not inside
        j = i
    return inside


def _point_in_polygon_coords(lon: float, lat: float, poly_coords: list[list[list[float]]]) -> bool:
    if not poly_coords:
        return False
    if not _point_in_ring(lon, lat, poly_coords[0]):
        return False
    for hole in poly_coords[1:]:
        if _point_in_ring(lon, lat, hole):
            return False
    return True


def point_in_geojson_geometry(lon: float, lat: float, geometry: dict[str, Any] | None) -> bool:
    """Return True if WGS84 point (lon, lat) lies inside a GeoJSON Polygon or MultiPolygon."""
    if not isinstance(geometry, dict):
        return False
    gtype = geometry.get("type")
    coords = geometry.get("coordinates")
    if not isinstance(coords, list) or not coords:
        return False
    if gtype == "Polygon":
        return _point_in_polygon_coords(lon, lat, coords)
    if gtype == "MultiPolygon":
        return any(_point_in_polygon_coords(lon, lat, poly) for poly in coords)
    return False


def make_point_geojson(lon: float, lat: float) -> dict[str, Any]:
    return {"type": "Point", "coordinates": [round(float(lon), 6), round(float(lat), 6)]}


def detect_duplicate_coordinate_groups(
    points: list[tuple[str, float, float]],
) -> list[dict[str, Any]]:
    """Group booth codes sharing identical rounded (6dp, ~0.11m) coordinates."""
    buckets: dict[tuple[float, float], list[str]] = defaultdict(list)
    for code, lon, lat in points:
        buckets[(round(lon, 6), round(lat, 6))].append(code)
    groups = []
    for (lon, lat), codes in sorted(buckets.items()):
        if len(codes) > 1:
            groups.append({"longitude": lon, "latitude": lat, "booth_codes": sorted(codes)})
    return groups
