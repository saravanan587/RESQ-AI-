"""Agent 5: Emergency Response Planning Agent for proposed resource allocation and routing."""

import time
import uuid
from datetime import datetime, timezone
from typing import Dict, List

from app.agents.state import DisasterPipelineState, make_agent_log
from app.geospatial.spatial import analyze_roads_and_route
from app.schemas.models import (
    AgentStatusEnum,
    DamageAssessmentResult,
    EmergencyResourceItem,
    ResponseRecommendation,
    RiskAssessmentRecord,
    RiskCategory,
)


def generate_response_plan(
    session_id: str,
    risk_assessments: List[RiskAssessmentRecord],
    damage: DamageAssessmentResult,
    resources: List[EmergencyResourceItem],
) -> List[ResponseRecommendation]:
    """
    Generate decision-support resource allocation and route recommendations.

    Respects configured resource capacities and strictly labels outputs as
    PROPOSED_NOT_DEPLOYED (never claiming actual dispatch occurred).
    """
    remaining: Dict[str, int] = {r.resource_type: r.total_available for r in resources}
    recommendations: List[ResponseRecommendation] = []

    for zone in risk_assessments:
        _, route_text, hospital, shelter, dist_km, route_coords = analyze_roads_and_route(
            zone.latitude, zone.longitude, damage.flood_coverage_pct
        )

        # Allocate rescue teams for CRITICAL / HIGH / person-present zones
        if (zone.risk_category in (RiskCategory.CRITICAL, RiskCategory.HIGH) or zone.people_count > 0) and remaining.get("rescue_teams", 0) > 0:
            qty = min(remaining["rescue_teams"], 2 if zone.risk_category == RiskCategory.CRITICAL else 1)
            remaining["rescue_teams"] -= qty
            recommendations.append(
                ResponseRecommendation(
                    id=str(uuid.uuid4()),
                    session_id=session_id,
                    zone_name=zone.zone_name,
                    priority=zone.risk_category,
                    resource_type="rescue_teams",
                    quantity=qty,
                    reason=(
                        f"{zone.risk_category.value} risk ({zone.risk_score:.1f}/100) with "
                        f"{zone.people_count} detected person(s)."
                    ),
                    suggested_route=route_text,
                    nearest_hospital=hospital,
                    nearest_shelter=shelter,
                    route_distance_km=dist_km,
                    route_coordinates=route_coords,
                    deployment_status="PROPOSED_NOT_DEPLOYED",
                )
            )

        # Allocate boats when flood coverage is >= 15% or roads are blocked
        if (damage.flood_coverage_pct >= 15.0 or damage.blocked_roads_count > 0) and remaining.get("boats", 0) > 0:
            qty = min(remaining["boats"], 2 if zone.risk_category == RiskCategory.CRITICAL else 1)
            remaining["boats"] -= qty
            recommendations.append(
                ResponseRecommendation(
                    id=str(uuid.uuid4()),
                    session_id=session_id,
                    zone_name=zone.zone_name,
                    priority=zone.risk_category,
                    resource_type="boats",
                    quantity=qty,
                    reason=(
                        f"Flood extent {damage.flood_coverage_pct:.1f}% and "
                        f"{damage.blocked_roads_count} obstructed road(s) warrant water-capable access."
                    ),
                    suggested_route=route_text,
                    nearest_hospital=hospital,
                    nearest_shelter=shelter,
                    route_distance_km=dist_km,
                    route_coordinates=route_coords,
                    deployment_status="PROPOSED_NOT_DEPLOYED",
                )
            )

        # Allocate ambulances & medical kits when people are present or damage is high
        if (zone.people_count > 0 or zone.damaged_buildings > 0) and remaining.get("ambulances", 0) > 0:
            qty = min(remaining["ambulances"], max(1, (zone.people_count + 2) // 3))
            remaining["ambulances"] -= qty
            recommendations.append(
                ResponseRecommendation(
                    id=str(uuid.uuid4()),
                    session_id=session_id,
                    zone_name=zone.zone_name,
                    priority=zone.risk_category,
                    resource_type="ambulances",
                    quantity=qty,
                    reason=f"Medical evacuation standby for {zone.people_count} person(s) and {zone.damaged_buildings} impacted structure(s).",
                    suggested_route=route_text,
                    nearest_hospital=hospital,
                    nearest_shelter=shelter,
                    route_distance_km=dist_km,
                    route_coordinates=route_coords,
                    deployment_status="PROPOSED_NOT_DEPLOYED",
                )
            )

        if zone.people_count > 0 and remaining.get("medical_kits", 0) > 0:
            qty = min(remaining["medical_kits"], max(2, zone.people_count * 2))
            remaining["medical_kits"] -= qty
            recommendations.append(
                ResponseRecommendation(
                    id=str(uuid.uuid4()),
                    session_id=session_id,
                    zone_name=zone.zone_name,
                    priority=zone.risk_category,
                    resource_type="medical_kits",
                    quantity=qty,
                    reason=f"Field triage kit allocation for {zone.people_count} detected individual(s).",
                    suggested_route=route_text,
                    nearest_hospital=hospital,
                    nearest_shelter=shelter,
                    route_distance_km=dist_km,
                    route_coordinates=route_coords,
                    deployment_status="PROPOSED_NOT_DEPLOYED",
                )
            )

    # Ensure at least one preparedness recommendation exists for low-risk monitoring scenes
    if not recommendations and risk_assessments:
        top_zone = risk_assessments[0]
        _, route_text, hospital, shelter, dist_km, route_coords = analyze_roads_and_route(
            top_zone.latitude, top_zone.longitude, damage.flood_coverage_pct
        )
        if remaining.get("food_supplies", 0) > 0:
            qty = min(remaining["food_supplies"], 20)
            recommendations.append(
                ResponseRecommendation(
                    id=str(uuid.uuid4()),
                    session_id=session_id,
                    zone_name=top_zone.zone_name,
                    priority=top_zone.risk_category,
                    resource_type="food_supplies",
                    quantity=qty,
                    reason="Preventive relief supply staging near monitored corridor.",
                    suggested_route=route_text,
                    nearest_hospital=hospital,
                    nearest_shelter=shelter,
                    route_distance_km=dist_km,
                    route_coordinates=route_coords,
                    deployment_status="PROPOSED_NOT_DEPLOYED",
                )
            )

    return recommendations


def run_response_planning_agent(state: DisasterPipelineState) -> DisasterPipelineState:
    """Execute Agent 5 to generate explainable rescue & resource recommendations."""
    started_perf = time.perf_counter()
    started_iso = datetime.now(timezone.utc).isoformat()
    session_id = state["session_id"]
    logs = list(state.get("agent_logs", []))

    try:
        recommendations = generate_response_plan(
            session_id=session_id,
            risk_assessments=state.get("risk_assessments", []),
            damage=state["damage_assessment"],
            resources=state.get("available_resources", []),
        )
        decisions = [
            f"Generated {len(recommendations)} proposed resource allocation plan(s) (status: PROPOSED_NOT_DEPLOYED).",
            "Verified accessible corridors using GeoPandas road elevation status.",
            "Matched prioritized sectors with nearest operational hospital and shelter facilities.",
        ]

        logs.append(
            make_agent_log(
                session_id=session_id,
                agent_name="Emergency Response Planning Agent",
                status=AgentStatusEnum.COMPLETED,
                started_perf=started_perf,
                started_iso=started_iso,
                summary=f"Recommended {len(recommendations)} decision-support action(s) without claiming live deployment.",
                decisions=decisions,
            )
        )
        return {**state, "recommendations": recommendations, "agent_logs": logs}
    except Exception as exc:
        logs.append(
            make_agent_log(
                session_id=session_id,
                agent_name="Emergency Response Planning Agent",
                status=AgentStatusEnum.FAILED,
                started_perf=started_perf,
                started_iso=started_iso,
                summary="Response planning failed.",
                decisions=[],
                error_message=str(exc),
            )
        )
        raise
