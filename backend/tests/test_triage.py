import pytest
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_triage_plumbing_flow():
    payload = {
        "tenant_message": "There is a leak under my sink and water is pooling.",
        "tenant_id": "t-1",
        "property_id": "p-1",
        "unit": "101",
        "geolocation": {"lat": 37.7749, "lng": -122.4194},
    }
    r = client.post("/api/triage", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["category"] == "plumbing"
    assert data["need_vendor_search"] is True


def test_triage_emergency_flow():
    payload = {
        "tenant_message": "I smell gas in my kitchen and there's a hissing sound.",
        "tenant_id": "t-2",
        "property_id": "p-1",
        "unit": "102",
        "geolocation": {"lat": 37.7749, "lng": -122.4194},
    }
    r = client.post("/api/triage", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["priority"] == "emergency"
    assert "potentially_hazardous" in data["safety_flags"]
