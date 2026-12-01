"""Geodesic positional accuracy evaluation against the 10-metre target."""

from typing import Dict, List

from pyproj import Geod

from app.schemas.models import GeorefEvalPoint, GeorefEvalResponse

_WGS84_GEOD = Geod(ellps="WGS84")


def compute_geodesic_distance_m(
    lat1: float, lon1: float, lat2: float, lon2: float
) -> float:
    """Compute exact WGS84 geodesic distance in metres between two coordinates."""
    _, _, dist_m = _WGS84_GEOD.inv(lon1, lat1, lon2, lat2)
    return float(abs(dist_m))


def evaluate_georeferencing_accuracy(points: List[GeorefEvalPoint]) -> GeorefEvalResponse:
    """
    Evaluate positional errors against ground-truth coordinates.

    Explicitly separates actual measured errors from simulated test or unverified estimates.
    """
    errors: List[float] = []
    per_point: List[Dict[str, object]] = []
    breakdown: Dict[str, int] = {
        "actual_measured": 0,
        "simulated_test": 0,
        "unverified_estimate": 0,
    }

    for pt in points:
        err_m = round(
            compute_geodesic_distance_m(
                pt.estimated_lat,
                pt.estimated_lon,
                pt.ground_truth_lat,
                pt.ground_truth_lon,
            ),
            3,
        )
        errors.append(err_m)
        breakdown[pt.measurement_type] = breakdown.get(pt.measurement_type, 0) + 1
        per_point.append(
            {
                "label": pt.label,
                "error_m": err_m,
                "within_10m": err_m <= 10.0,
                "measurement_type": pt.measurement_type,
            }
        )

    mean_err = round(sum(errors) / len(errors), 3)
    within_10m = sum(1 for e in errors if e <= 10.0)
    has_actual = breakdown["actual_measured"] > 0

    if not has_actual:
        verification_note = (
            "Evaluation uses simulated_test or unverified_estimate points only; "
            "cannot claim field compliance with the <=10m target without actual_measured ground truth."
        )
    elif mean_err <= 10.0:
        verification_note = (
            f"Actual measured mean positional error is {mean_err:.2f}m across "
            f"{breakdown['actual_measured']} field sample(s) (meets <=10m target)."
        )
    else:
        verification_note = (
            f"Actual measured mean positional error is {mean_err:.2f}m, exceeding the <=10m target."
        )

    return GeorefEvalResponse(
        sample_count=len(points),
        mean_error_m=mean_err,
        max_error_m=round(max(errors), 3),
        min_error_m=round(min(errors), 3),
        within_10m_target_count=within_10m,
        meets_10m_target=(mean_err <= 10.0 and has_actual),
        measurement_type_breakdown=breakdown,
        per_point_errors_m=per_point,
        verification_note=verification_note,
    )
