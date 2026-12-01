"""Geospatial projection, metadata absence handling, spatial queries, and <=10m accuracy evaluator tests."""

import pytest

from app.geospatial.accuracy import compute_geodesic_distance_m, evaluate_georeferencing_accuracy
from app.geospatial.projection import get_utm_epsg, project_bbox_to_wgs84, project_pixel_to_wgs84
from app.geospatial.spatial import analyze_roads_and_route, find_nearby_facilities
from app.schemas.models import BoundingBox, CameraMetadata, GeorefEvalPoint, GeoreferenceStatus


def test_missing_gps_never_fabricates_coordinates():
    meta = CameraMetadata(latitude=None, longitude=None, altitude_m=100.0)
    lat, lon, status, note = project_pixel_to_wgs84(640.0, 360.0, meta)
    assert lat is None
    assert lon is None
    assert status == GeoreferenceStatus.UNAVAILABLE
    assert "unavailable" in note.lower()


def test_missing_altitude_never_fabricates_coordinates():
    meta = CameraMetadata(latitude=13.08, longitude=80.27, altitude_m=None)
    lat, lon, status, _ = project_pixel_to_wgs84(640.0, 360.0, meta)
    assert lat is None
    assert lon is None
    assert status == GeoreferenceStatus.UNAVAILABLE


def test_nadir_center_pixel_projects_to_uav_gps():
    meta = CameraMetadata(
        latitude=13.0785,
        longitude=80.2685,
        altitude_m=100.0,
        gimbal_pitch_deg=-90.0,
        yaw_deg=0.0,
        focal_length_mm=24.0,
        sensor_width_mm=36.0,
        image_width_px=1280,
        image_height_px=720,
    )
    lat, lon, status, _ = project_pixel_to_wgs84(640.0, 360.0, meta)
    assert status == GeoreferenceStatus.PRECISE_METADATA
    assert lat is not None and lon is not None
    err_m = compute_geodesic_distance_m(lat, lon, 13.0785, 80.2685)
    assert err_m < 0.05


def test_off_nadir_bbox_projection_is_physically_consistent():
    meta = CameraMetadata(
        latitude=13.0785,
        longitude=80.2685,
        altitude_m=80.0,
        gimbal_pitch_deg=-90.0,
        yaw_deg=0.0,
        hfov_deg=78.0,
        image_width_px=1280,
        image_height_px=720,
    )
    lat_center, lon_center, _, _ = project_pixel_to_wgs84(640.0, 360.0, meta)
    # Right side of image should project East (higher longitude)
    lat_right, lon_right, _, _ = project_bbox_to_wgs84(
        BoundingBox(x1=900, y1=320, x2=980, y2=360), meta
    )
    assert lon_right > lon_center
    dist_m = compute_geodesic_distance_m(lat_center, lon_center, lat_right, lon_right)
    assert 15.0 < dist_m < 60.0


def test_utm_epsg_hemispheres():
    assert get_utm_epsg(13.08, 80.27) == "EPSG:32644"
    assert get_utm_epsg(-33.86, 151.20) == "EPSG:32756"


def test_geodesic_accuracy_evaluator_separates_simulated_from_actual():
    sim_eval = evaluate_georeferencing_accuracy(
        [
            GeorefEvalPoint(
                label="sim-1",
                estimated_lat=13.07852,
                estimated_lon=80.26853,
                ground_truth_lat=13.07850,
                ground_truth_lon=80.26850,
                measurement_type="simulated_test",
            )
        ]
    )
    assert sim_eval.sample_count == 1
    assert sim_eval.mean_error_m < 10.0
    # Must NOT claim meeting field target when only simulated_test points are provided
    assert sim_eval.meets_10m_target is False
    assert "simulated" in sim_eval.verification_note.lower()

    actual_eval = evaluate_georeferencing_accuracy(
        [
            GeorefEvalPoint(
                label="field-1",
                estimated_lat=13.07852,
                estimated_lon=80.26853,
                ground_truth_lat=13.07850,
                ground_truth_lon=80.26850,
                measurement_type="actual_measured",
            )
        ]
    )
    assert actual_eval.meets_10m_target is True


def test_spatial_facility_and_road_blocking():
    facilities = find_nearby_facilities(13.0785, 80.2685, max_results=3)
    assert len(facilities) == 3
    assert facilities[0].distance_km <= facilities[1].distance_km

    roads, route_text, hospital, shelter, dist_km, coords = analyze_roads_and_route(
        13.0785, 80.2685, flood_coverage_pct=45.0
    )
    assert any(r["access_status"] == "blocked" for r in roads)
    assert hospital is not None
    assert shelter is not None
    assert dist_km is not None and dist_km > 0
    assert len(coords) >= 2
    assert "avoiding" in route_text.lower()
