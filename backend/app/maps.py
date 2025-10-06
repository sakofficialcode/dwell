from typing import List, Dict, Tuple
import time
import httpx
import os
from urllib.parse import urlencode


# Simple in-memory TTL cache for maps queries to reduce API calls in dev/testing
class SimpleTTLCache:
    def __init__(self, ttl: int = 3600):
        self.ttl = ttl
        self._store: Dict[str, Tuple[float, List[Dict]]] = {}

    def get(self, key: str):
        rec = self._store.get(key)
        if not rec:
            return None
        ts, val = rec
        if time.time() - ts > self.ttl:
            del self._store[key]
            return None
        return val

    def set(self, key: str, val: List[Dict]):
        self._store[key] = (time.time(), val)


class MapsService:
    def __init__(self, mock: bool = True, api_key: str = None, cache_ttl: int = 3600):
        self.mock = mock
        self.api_key = api_key or os.getenv("GOOGLE_MAPS_API_KEY")
        self.cache = SimpleTTLCache(ttl=cache_ttl)

    def _cache_key(self, query: str, lat: float, lng: float, radius: int) -> str:
        return f"{query}|{lat:.6f}|{lng:.6f}|{radius}"

    def search(self, query: str, lat: float, lng: float, radius: int = 500) -> List[Dict]:
        # Default radius can be large (10 miles ~ 16093m). Cap to avoid extremely large queries.
        max_radius = 16093  # 10 miles in meters
        radius = min(radius, max_radius)

        if self.mock or not self.api_key:
            # deterministic sample data for dev
            return [
                {
                    "name": "FastFix Plumbing",
                    "place_id": "mock-1",
                    "rating": 4.7,
                    "user_ratings_total": 210,
                    "distance_m": 1200,
                    "location": {"lat": lat + 0.01, "lng": lng + 0.008},
                    "phone": "+1-555-123-4567",
                    "estimated_travel_time_minutes": 12,
                    "is_open_now": True,
                },
            ]

        key = self._cache_key(query, lat, lng, radius)
        cached = self.cache.get(key)
        if cached is not None:
            return cached

        # Use Nearby Search with keyword for service terms
        nearby_url = "https://maps.googleapis.com/maps/api/place/nearbysearch/json"
        params = {
            "location": f"{lat},{lng}",
            "radius": radius,
            "keyword": query,
            "key": self.api_key,
        }

        places: List[Dict] = []
        try:
            # Use a shorter client timeout and prefer rankby=distance (which is faster for nearby lookups)
            with httpx.Client(timeout=5.0) as client:
                # If radius is small, use rankby=distance to get nearest results
                if radius <= 1000:
                    params.pop('radius', None)
                    params['rankby'] = 'distance'

                r = client.get(nearby_url, params=params)
                r.raise_for_status()
                data = r.json()
                results = data.get("results", [])
                # We'll take top 1 and return basic nearby info. Avoid extra Place Details calls by default
                # because they add significant latency. Set MAPS_FETCH_DETAILS=1 in env to enable details.
                top = results[:1]
                fetch_details = os.getenv("MAPS_FETCH_DETAILS", "0") == "1"
                for p in top:
                    place = {
                        "name": p.get("name"),
                        "place_id": p.get("place_id"),
                        "rating": p.get("rating"),
                        "user_ratings_total": p.get("user_ratings_total"),
                        "location": p.get("geometry", {}).get("location"),
                        "vicinity": p.get("vicinity") or p.get("formatted_address"),
                    }

                    if fetch_details:
                        details = self._fetch_place_details(client, place_id=place.get("place_id"))
                        if details:
                            place.update(details)

                    # approximate distance (meters) using geometry if available
                    try:
                        plat = place["location"]["lat"]
                        plng = place["location"]["lng"]
                        # crude equirectangular approx
                        dx = (plat - lat) * 111320
                        dy = (plng - lng) * (40075000 * (abs(lat) / 360.0) / 360.0)
                        dist = int((dx * dx + dy * dy) ** 0.5)
                        place["distance_m"] = dist
                    except Exception:
                        place["distance_m"] = None

                    places.append(place)

        except Exception:
            # In production, log this and return an empty list/fallback
            return []

        self.cache.set(key, places)
        return places

    def _fetch_place_details(self, client: httpx.Client, place_id: str) -> Dict:
        details_url = "https://maps.googleapis.com/maps/api/place/details/json"
        params = {
            "place_id": place_id,
            "fields": "formatted_phone_number,opening_hours,formatted_address,website,utc_offset_minutes",
            "key": self.api_key,
        }
        try:
            r = client.get(details_url, params=params)
            r.raise_for_status()
            data = r.json()
            res = data.get("result", {})
            return {
                "phone": res.get("formatted_phone_number"),
                "is_open_now": res.get("opening_hours", {}).get("open_now") if res.get("opening_hours") else None,
                "address": res.get("formatted_address"),
                "website": res.get("website"),
            }
        except Exception:
            return {}

    def raw_search(self, query: str, lat: float, lng: float, radius: int = 500) -> Dict:
        """Return the raw Google Places Nearby Search JSON (or mock sample) for debugging."""
        if self.mock or not self.api_key:
            # return a richer mock raw response mimicking Google Places shape
            return {
                "results": [
                    {
                        "business_status": "OPERATIONAL",
                        "geometry": {"location": {"lat": lat + 0.01, "lng": lng + 0.008}},
                        "icon": "https://maps.gstatic.com/mapfiles/place_api/icons/v1/png_71/restaurant-71.png",
                        "name": "FastFix Plumbing",
                        "opening_hours": {"open_now": True},
                        "photos": [],
                        "place_id": "mock-1",
                        "plus_code": {},
                        "rating": 4.7,
                        "user_ratings_total": 210,
                        "vicinity": "123 Mock St",
                    }
                ],
                "status": "OK",
            }

        nearby_url = "https://maps.googleapis.com/maps/api/place/nearbysearch/json"
        params = {
            "location": f"{lat},{lng}",
            "radius": radius,
            "keyword": query,
            "key": self.api_key,
        }
        try:
            with httpx.Client(timeout=5.0) as client:
                r = client.get(nearby_url, params=params)
                r.raise_for_status()
                return r.json()
        except Exception as e:
            return {"error": str(e)}
