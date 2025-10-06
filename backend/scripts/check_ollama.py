import time
import sys
import json
import httpx


BACKEND = "http://localhost:8000"


def check_health(client: httpx.Client) -> bool:
    try:
        r = client.get(f"{BACKEND}/health/ollama", timeout=5.0)
        r.raise_for_status()
        data = r.json()
        print("[health]", json.dumps(data, indent=2))
        return bool(data.get("ok") and data.get("model_available"))
    except Exception as e:
        print("[health] ERROR:", e)
        return False


def debug_generate(client: httpx.Client, prompt: str = "Hello from debug") -> None:
    try:
        r = client.get(f"{BACKEND}/debug/ollama_raw", params={"prompt": prompt}, timeout=20.0)
        r.raise_for_status()
        data = r.json()
        assembled = (data.get("assembled") or "")
        print(f"[debug/generate] assembled length={len(assembled)} preview=", assembled[:200].replace("\n", " "))
    except Exception as e:
        print("[debug/generate] ERROR:", e)


def sample_triage(client: httpx.Client) -> None:
    payload = {
        "tenant_message": "There's a leak under my sink and water pooling on the floor.",
        "property_id": "p-1",
        "unit": "101",
        "geolocation": {"lat": 37.77586, "lng": -122.41567},
    }
    try:
        r = client.post(f"{BACKEND}/api/triage", json=payload, timeout=10.0)
        r.raise_for_status()
        ack = r.json()
        wid = ack.get("work_order_id")
        print("[triage] ack=", ack)
        if not wid:
            return
        # poll up to 30s for triage + vendors
        deadline = time.time() + 30
        while time.time() < deadline:
            wr = client.get(f"{BACKEND}/api/work_orders/{wid}", timeout=5.0)
            if wr.status_code != 200:
                time.sleep(1)
                continue
            wo = wr.json()
            triage = wo.get("triage")
            vendors = wo.get("vendors") or []
            if triage:
                print("[triage] category=", triage.get("category"), "priority=", triage.get("priority"))
            if vendors:
                print("[vendors] count=", len(vendors), "first=", vendors[0].get("name"))
            if triage and vendors:
                break
            time.sleep(2)
    except Exception as e:
        print("[triage] ERROR:", e)


def main():
    global BACKEND
    base = sys.argv[1] if len(sys.argv) > 1 else BACKEND
    BACKEND = base.rstrip("/")
    print("Using backend:", BACKEND)
    with httpx.Client() as client:
        ok = check_health(client)
        if not ok:
            print("Ollama not ready or model unavailable. See /health output above.")
        debug_generate(client, prompt="Say 'ok' if you can read this.")
        sample_triage(client)


if __name__ == "__main__":
    main()


