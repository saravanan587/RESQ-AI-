"""FastAPI integration tests covering health, uploads, demo workflow, settings, resources, and exports."""

import cv2
import numpy as np


def _create_test_jpg_bytes() -> bytes:
    img = np.zeros((240, 320, 3), dtype=np.uint8)
    img[:, :] = (65, 88, 110)
    cv2.rectangle(img, (40, 40), (140, 140), (180, 175, 165), -1)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return buf.tobytes()


def test_health_and_system_info(api_client):
    res = api_client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    info = api_client.get("/api/system/info")
    assert info.status_code == 200
    assert info.json()["app_name"] == "RESQ-AI"
    assert "sentinel_1_2" in info.json()["integrations"]


def test_demo_workflow_and_exports(api_client):
    demo_res = api_client.post("/api/analyze/demo?scenario=flood_pair")
    assert demo_res.status_code == 200
    data = demo_res.json()
    session_id = data["session_id"]
    assert data["is_demo_data"] is True
    assert len(data["agent_logs"]) == 5

    csv_res = api_client.get(f"/api/reports/csv?session_id={session_id}")
    assert csv_res.status_code == 200
    assert "object_id,object_class" in csv_res.text

    gj_res = api_client.get(f"/api/reports/geojson?session_id={session_id}")
    assert gj_res.status_code == 200
    assert gj_res.json()["type"] == "FeatureCollection"

    summary_res = api_client.get(f"/api/reports/summary?session_id={session_id}")
    assert summary_res.status_code == 200
    assert summary_res.json()["session"]["session_id"] == session_id

    plan_res = api_client.get(f"/api/reports/plan?session_id={session_id}")
    assert plan_res.status_code == 200
    assert "PROPOSED_NOT_DEPLOYED" in plan_res.text


def test_upload_image_and_reject_invalid_upload(api_client):
    bad_res = api_client.post(
        "/api/analyze/image",
        files={"file": ("bad.txt", b"not an image", "text/plain")},
    )
    assert bad_res.status_code == 400

    jpg = _create_test_jpg_bytes()
    ok_res = api_client.post(
        "/api/analyze/image",
        files={"file": ("uav_frame.jpg", jpg, "image/jpeg")},
        data={"source_type": "drone_image", "latitude": "13.08", "longitude": "80.27", "altitude_m": "80"},
    )
    assert ok_res.status_code == 200
    payload = ok_res.json()
    assert payload["is_demo_data"] is False
    assert payload["annotated_file_url"] is not None

    # Verify annotated file can be fetched
    img_res = api_client.get(payload["annotated_file_url"])
    assert img_res.status_code == 200


def test_resources_and_risk_weights_update(api_client):
    res_list = api_client.get("/api/resources")
    assert res_list.status_code == 200
    items = res_list.json()
    assert len(items) >= 5

    target_id = items[0]["id"]
    patch_res = api_client.patch(f"/api/resources/{target_id}", json={"total_available": 15})
    assert patch_res.status_code == 200
    assert patch_res.json()["total_available"] == 15

    put_weights = api_client.put(
        "/api/settings/risk-weights",
        json={
            "people": 0.4,
            "damage": 0.2,
            "flood": 0.2,
            "road_access": 0.1,
            "facility_proximity": 0.1,
        },
    )
    assert put_weights.status_code == 200
    assert put_weights.json()["people"] == 0.4

    invalid_weights = api_client.put(
        "/api/settings/risk-weights",
        json={"people": 0, "damage": 0, "flood": 0, "road_access": 0, "facility_proximity": 0},
    )
    assert invalid_weights.status_code == 422
