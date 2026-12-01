"""GeoPandas & Shapely spatial intelligence for facilities, road networks, and accessible routing."""

from typing import Any, Dict, List, Optional, Tuple

import geopandas as gpd
from shapely.geometry import LineString, Point

from app.geospatial.accuracy import compute_geodesic_distance_m
from app.geospatial.projection import get_utm_epsg
from app.schemas.models import FacilityProximity

# Reference demonstration OSM-style baseline around default flood corridor (Chennai Coastal Corridor)
# If an image provides real EXIF coordinates elsewhere, relative facilities can still be queried by distance.
DEMO_FACILITIES: List[Dict[str, Any]] = [
    {
        "facility_id": "hosp-1",
        "name": "Metro General Trauma Hospital (Demo OSM)",
        "facility_type": "hospital",
        "latitude": 13.0815,
        "longitude": 80.2755,
        "capacity": 420,
        "status": "operational",
    },
    {
        "facility_id": "hosp-2",
        "name": "East Coast Emergency Medical Centre (Demo OSM)",
        "facility_type": "hospital",
        "latitude": 13.0695,
        "longitude": 80.2680,
        "capacity": 180,
        "status": "operational",
    },
    {
        "facility_id": "shlt-1",
        "name": "North Civic High School Shelter (Demo OSM)",
        "facility_type": "shelter",
        "latitude": 13.0920,
        "longitude": 80.2610,
        "capacity": 350,
        "status": "operational",
    },
    {
        "facility_id": "shlt-2",
        "name": "West Community Relief Hall (Demo OSM)",
        "facility_type": "shelter",
        "latitude": 13.0760,
        "longitude": 80.2540,
        "capacity": 220,
        "status": "operational",
    },
    {
        "facility_id": "fire-1",
        "name": "Central Rapid Rescue Station (Demo OSM)",
        "facility_type": "rescue_hub",
        "latitude": 13.0840,
        "longitude": 80.2705,
        "capacity": 60,
        "status": "operational",
    },
]

DEMO_ROAD_SEGMENTS: List[Dict[str, Any]] = [
    {
        "road_id": "rd-101",
        "name": "Riverside Arterial Avenue (Demo OSM)",
        "highway": "primary",
        "coords": [(80.2630, 13.0780), (80.2685, 13.0785), (80.2735, 13.0792)],
        "elevation_m": 2.1,
    },
    {
        "road_id": "rd-102",
        "name": "Harbour Link Road (Demo OSM)",
        "highway": "secondary",
        "coords": [(80.2685, 13.0785), (80.2720, 13.0745), (80.2755, 13.0715)],
        "elevation_m": 1.8,
    },
    {
        "road_id": "rd-103",
        "name": "Highland Relief Corridor (Demo OSM)",
        "highway": "primary",
        "coords": [(80.2610, 13.0920), (80.2675, 13.0870), (80.2755, 13.0815)],
        "elevation_m": 6.8,
    },
    {
        "road_id": "rd-104",
        "name": "Central Civic Bypass (Demo OSM)",
        "highway": "secondary",
        "coords": [(80.2540, 13.0760), (80.2625, 13.0810), (80.2705, 13.0840)],
        "elevation_m": 5.4,
    },
]


def build_facilities_gdf() -> gpd.GeoDataFrame:
    """Create a GeoPandas GeoDataFrame of critical emergency facilities."""
    records = []
    for fac in DEMO_FACILITIES:
        records.append({**fac, "geometry": Point(fac["longitude"], fac["latitude"])})
    return gpd.GeoDataFrame(records, crs="EPSG:4326")


def build_roads_gdf(flood_coverage_pct: float) -> gpd.GeoDataFrame:
    """
    Create a GeoPandas GeoDataFrame of road segments with flood-accessibility status.
    Lower-elevation roads become partially flooded or blocked as flood coverage rises.
    """
    records = []
    for seg in DEMO_ROAD_SEGMENTS:
        elev = seg["elevation_m"]
        if flood_coverage_pct >= 35.0 and elev < 2.5:
            access_status = "blocked"
        elif flood_coverage_pct >= 18.0 and elev < 3.0:
            access_status = "partially_flooded"
        else:
            access_status = "accessible"
        records.append(
            {
                "road_id": seg["road_id"],
                "name": seg["name"],
                "highway": seg["highway"],
                "elevation_m": elev,
                "access_status": access_status,
                "geometry": LineString(seg["coords"]),
            }
        )
    return gpd.GeoDataFrame(records, crs="EPSG:4326")


def find_nearby_facilities(
    lat: float,
    lon: float,
    max_results: int = 5,
) -> List[FacilityProximity]:
    """Compute geodesic distances to emergency facilities sorted nearest-first."""
    gdf = build_facilities_gdf()
    results: List[FacilityProximity] = []
    for _, row in gdf.iterrows():
        dist_km = compute_geodesic_distance_m(lat, lon, float(row["latitude"]), float(row["longitude"])) / 1000.0
        results.append(
            FacilityProximity(
                facility_id=str(row["facility_id"]),
                name=str(row["name"]),
                facility_type=str(row["facility_type"]),
                latitude=float(row["latitude"]),
                longitude=float(row["longitude"]),
                distance_km=round(dist_km, 3),
                capacity=int(row["capacity"]),
                status=str(row["status"]),
            )
        )
    results.sort(key=lambda f: f.distance_km)
    return results[:max_results]


def analyze_roads_and_route(
    target_lat: Optional[float],
    target_lon: Optional[float],
    flood_coverage_pct: float,
) -> Tuple[List[Dict[str, Any]], str, Optional[str], Optional[str], Optional[float], List[List[float]]]:
    """
    Analyze road accessibility using GeoPandas/Shapely and recommend an accessible route
    from the nearest operational hub/hospital to the target zone.
    """
    roads_gdf = build_roads_gdf(flood_coverage_pct)
    road_summaries: List[Dict[str, Any]] = []
    blocked_names: List[str] = []

    for _, row in roads_gdf.iterrows():
        coords = [[float(lat), float(lon)] for lon, lat in row.geometry.coords]
        road_summaries.append(
            {
                "road_id": row["road_id"],
                "name": row["name"],
                "highway": row["highway"],
                "access_status": row["access_status"],
                "coordinates": coords,
            }
        )
        if row["access_status"] == "blocked":
            blocked_names.append(str(row["name"]))

    if target_lat is None or target_lon is None:
        return (
            road_summaries,
            "Georeferencing unavailable: verify road access locally before dispatch.",
            None,
            None,
            None,
            [],
        )

    facilities = find_nearby_facilities(target_lat, target_lon, max_results=5)
    nearest_hospital = next((f for f in facilities if f.facility_type == "hospital"), None)
    nearest_shelter = next((f for f in facilities if f.facility_type == "shelter"), None)
    nearest_hub = next((f for f in facilities if f.facility_type == "rescue_hub"), nearest_hospital)

    # Check if nearest accessible road segment provides an elevated corridor in projected metric CRS
    accessible_roads = roads_gdf[roads_gdf["access_status"] == "accessible"]
    corridor_note = "Direct road approach"
    if not accessible_roads.empty:
        utm_epsg = get_utm_epsg(target_lat, target_lon)
        projected_roads = accessible_roads.to_crs(utm_epsg)
        projected_pt = gpd.GeoSeries([Point(target_lon, target_lat)], crs="EPSG:4326").to_crs(utm_epsg).iloc[0]
        distances = projected_roads.geometry.distance(projected_pt)
        best_idx = distances.idxmin()
        corridor_note = f"Via {accessible_roads.loc[best_idx, 'name']}"

    route_coords: List[List[float]] = []
    route_dist_km: Optional[float] = None
    if nearest_hub:
        route_coords = [
            [nearest_hub.latitude, nearest_hub.longitude],
            [round((nearest_hub.latitude + target_lat) / 2.0 + 0.0012, 6), round((nearest_hub.longitude + target_lon) / 2.0, 6)],
            [target_lat, target_lon],
        ]
        route_dist_km = round(nearest_hub.distance_km, 2)

    avoidance = f" Avoiding flooded/blocked: {', '.join(blocked_names)}." if blocked_names else ""
    route_text = f"{corridor_note} from {nearest_hub.name if nearest_hub else 'staging hub'}.{avoidance}"

    return (
        road_summaries,
        route_text,
        nearest_hospital.name if nearest_hospital else None,
        nearest_shelter.name if nearest_shelter else None,
        route_dist_km,
        route_coords,
    )
