"""Risk scoring engine and emergency response resource planning tests."""

from app.agents.response_agent import generate_response_plan
from app.agents.risk_agent import categorize_risk_score, compute_zone_risk_score
from app.schemas.models import (
    DamageAssessmentResult,
    EmergencyResourceItem,
    RiskAssessmentRecord,
    RiskCategory,
    RiskWeights,
)


def test_risk_categories_thresholds():
    assert categorize_risk_score(80.0) == RiskCategory.CRITICAL
    assert categorize_risk_score(60.0) == RiskCategory.HIGH
    assert categorize_risk_score(40.0) == RiskCategory.MEDIUM
    assert categorize_risk_score(15.0) == RiskCategory.LOW


def test_configurable_weights_change_risk_score():
    weights_people_heavy = RiskWeights(
        people=0.8, damage=0.05, flood=0.05, road_access=0.05, facility_proximity=0.05
    )
    weights_flood_heavy = RiskWeights(
        people=0.05, damage=0.05, flood=0.8, road_access=0.05, facility_proximity=0.05
    )

    score_a, _, reasons_a = compute_zone_risk_score(
        people_count=6,
        damaged_buildings=1,
        flood_coverage_pct=5.0,
        blocked_roads_count=0,
        nearest_facility_km=1.0,
        weights=weights_people_heavy,
    )
    score_b, _, _ = compute_zone_risk_score(
        people_count=6,
        damaged_buildings=1,
        flood_coverage_pct=5.0,
        blocked_roads_count=0,
        nearest_facility_km=1.0,
        weights=weights_flood_heavy,
    )
    assert score_a > score_b
    assert any("exposed person" in r.lower() for r in reasons_a)


def test_response_plan_respects_inventory_and_never_claims_deployed():
    resources = [
        EmergencyResourceItem(
            id="r1",
            resource_type="rescue_teams",
            name="Squads",
            total_available=2,
            base_location="Depot",
            latitude=13.08,
            longitude=80.27,
        ),
        EmergencyResourceItem(
            id="r2",
            resource_type="boats",
            name="Boats",
            total_available=1,
            base_location="Marina",
            latitude=13.07,
            longitude=80.28,
        ),
    ]
    risks = [
        RiskAssessmentRecord(
            id="z1",
            session_id="s1",
            zone_name="North-West Sector",
            latitude=13.079,
            longitude=80.268,
            risk_score=82.0,
            risk_category=RiskCategory.CRITICAL,
            people_count=5,
            damaged_buildings=2,
            flood_severity_score=70.0,
            road_access_penalty=35.0,
            facility_distance_km=1.2,
            reasons=["High people count"],
            recommended_action="Immediate rescue",
        ),
        RiskAssessmentRecord(
            id="z2",
            session_id="s1",
            zone_name="South-East Sector",
            latitude=13.077,
            longitude=80.270,
            risk_score=64.0,
            risk_category=RiskCategory.HIGH,
            people_count=2,
            damaged_buildings=1,
            flood_severity_score=50.0,
            road_access_penalty=35.0,
            facility_distance_km=1.5,
            reasons=["Flooded access"],
            recommended_action="Evacuation support",
        ),
    ]
    damage = DamageAssessmentResult(
        session_id="s1",
        flood_coverage_pct=38.0,
        flood_severity="MODERATE",
        potentially_damaged_buildings=3,
        total_buildings_observed=4,
        blocked_roads_count=1,
        blocked_road_names=["Riverside Arterial Avenue"],
        damage_severity_score=60.0,
        model_vs_heuristic_note="Test",
    )

    recs = generate_response_plan("s1", risks, damage, resources)
    assert len(recs) >= 2
    total_boats = sum(r.quantity for r in recs if r.resource_type == "boats")
    total_teams = sum(r.quantity for r in recs if r.resource_type == "rescue_teams")
    assert total_boats <= 1
    assert total_teams <= 2
    assert all(r.deployment_status == "PROPOSED_NOT_DEPLOYED" for r in recs)
