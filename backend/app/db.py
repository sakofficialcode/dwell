from typing import Dict, Any
import time


class InMemoryDB:
    def __init__(self):
        self._messages = {}
        self._counter = 1
        # no in-memory auth users (auth removed)
        # synthetic properties and tenants for testing
        # Each property has an id, name, address, geolocation and a list of tenants
        self._properties = [
            {
                "id": "p-1",
                "name": "Mission Lofts",
                "address": "1360 Mission St, San Francisco, CA",
                "geolocation": {"lat": 37.77586, "lng": -122.41567},
                "tenants": [
                    {"tenant_id": "t-101", "name": "Alice", "unit": "101"},
                    {"tenant_id": "t-102", "name": "Bob", "unit": "102"},
                ],
            },
            {
                "id": "p-2",
                "name": "Market Street Apartments",
                "address": "825 Market St, San Francisco, CA",
                "geolocation": {"lat": 37.7833, "lng": -122.4089},
                "tenants": [
                    {"tenant_id": "t-201", "name": "Carol", "unit": "2A"},
                    {"tenant_id": "t-202", "name": "Dave", "unit": "2B"},
                ],
            },
            {
                "id": "p-3",
                "name": "Bayview Commons",
                "address": "200 Bay St, San Francisco, CA",
                "geolocation": {"lat": 37.8044, "lng": -122.4108},
                "tenants": [
                    {"tenant_id": "t-301", "name": "Eve", "unit": "3"},
                ],
            },
            {
                "id": "p-4",
                "name": "Sunset Residences",
                "address": "45 Sunset Blvd, San Francisco, CA",
                "geolocation": {"lat": 37.7600, "lng": -122.4940},
                "tenants": [
                    {"tenant_id": "t-401", "name": "Frank", "unit": "4"},
                    {"tenant_id": "t-402", "name": "Grace", "unit": "4B"},
                ],
            },
            {
                "id": "p-5",
                "name": "Downtown Suites",
                "address": "50 Main St, San Francisco, CA",
                "geolocation": {"lat": 37.7900, "lng": -122.4000},
                "tenants": [
                    {"tenant_id": "t-501", "name": "Heidi", "unit": "5"},
                ],
            },
        ]

    def save_message(self, payload) -> int:
        wid = self._counter
        self._counter += 1
        self._messages[wid] = {
            "id": wid,
            "tenant_message": payload.tenant_message,
            "tenant_id": payload.tenant_id,
            "tenant_name": getattr(payload, 'tenant_name', None),
            "property_id": payload.property_id,
            "unit": payload.unit,
            "geolocation": payload.geolocation,
            "created_at": time.time(),
            "triage": None,
            "vendors": [],
        }
        return wid

    def update_work_order(self, wid: int, data: Dict[str, Any]):
        if wid not in self._messages:
            raise KeyError("work order not found")
        self._messages[wid].update(data)

    def get_work_order(self, wid: int):
        return self._messages.get(wid)

    # property helpers for frontend testing
    def get_properties(self):
        return self._properties

    def get_property(self, pid: str):
        for p in self._properties:
            if p["id"] == pid:
                return p
        return None

    def add_property(self, prop: Dict[str, Any]):
        # generate a new id based on existing properties
        existing_ids = [int(p["id"].split("-")[-1]) for p in self._properties if p.get("id") and p["id"].startswith("p-")]
        next_id = max(existing_ids) + 1 if existing_ids else 1
        new = {
            "id": f"p-{next_id}",
            "name": prop.get("name"),
            "address": prop.get("address"),
            "geolocation": prop.get("geolocation") or {"lat": 0.0, "lng": 0.0},
            "tenants": prop.get("tenants") or [],
        }
        self._properties.append(new)
        return new

    # user helpers
    # auth removed for dev simplicity
