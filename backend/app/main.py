from fastapi import FastAPI, HTTPException, Body, Request, BackgroundTasks
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
import logging
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from .schemas import TriageInput, TriageOutput, RecommendedAction
import os
from .llm_ollama import OllamaClient
from .maps import MapsService
from .db import InMemoryDB

# Use OllamaClient exclusively. Fail fast if Ollama client cannot be instantiated.
try:
    llm = OllamaClient()
except Exception as e:
    raise RuntimeError(f"Failed to initialize OllamaClient: {e}")

app = FastAPI(title="Dwell Triage API")


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    # Attempt to read the body for debugging (may be empty or unreadable)
    try:
        body = await request.json()
    except Exception:
        body = None

    logging.error("Request validation error for %s: %s", request.url, exc.errors())
    # Return a helpful body so clients (or you) can see exactly what failed
    return JSONResponse(status_code=422, content={"detail": exc.errors(), "body": body})

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Maps selection via env var MAPS_MODE: 'mock' (default) or 'google'
MAPS_MODE = os.getenv("MAPS_MODE", "mock").lower()
if MAPS_MODE == "google":
    maps = MapsService(mock=False, api_key=os.getenv("GOOGLE_MAPS_API_KEY"))
else:
    maps = MapsService(mock=True)
db = InMemoryDB()
# (auth removed) simple dev server: no token generation or verification


# Debug helpers to help diagnose 422 errors from clients


@app.get("/debug/schema")
def debug_schema():
    """Return a sample TriageInput payload so clients can compare."""
    example = {
        "tenant_message": "There is a leak under my sink and water is pooling.",
        "tenant_id": "t-1",
        "property_id": "p-1",
        "unit": "101",
        "geolocation": {"lat": 37.7749, "lng": -122.4194},
        "recent_work_order_history": [],
        "tenant_photos": [],
    }
    return {"expected_example": example}


@app.post("/debug/echo")
async def debug_echo(payload: dict = Body(...)):
    """Echo back whatever JSON the client sent. Use this to verify Content-Type and body shape."""
    return {"received": payload}


@app.get("/debug/places_raw")
def debug_places_raw(query: str = "plumber", lat: float = 37.7749, lng: float = -122.4194, radius: int = 500):
    """Return the raw Google Places API response (or mock) for the given query and location."""
    return maps.raw_search(query, lat, lng, radius)


@app.get("/debug/ollama_raw")
def debug_ollama_raw(prompt: str = "Hello from debug"):
    """Return the raw assembled NDJSON items and assembled text from the Ollama streaming API."""
    try:
        # use the initialized Ollama client
        return llm.raw_stream(prompt)
    except Exception as e:
        return {"error": str(e)}


@app.get("/health/ollama")
def health_ollama():
    """Return Ollama connectivity and model availability."""
    try:
        return llm.ping()
    except Exception as e:
        return {"ok": False, "error": str(e)}


# auth endpoints removed; this dev server currently allows unauthenticated access


@app.post("/api/triage")
async def triage_message(payload: TriageInput, background_tasks: BackgroundTasks):
    """Accept a tenant report and process it asynchronously.

    To keep the tenant UI responsive we persist the message and schedule
    LLM triage + vendor lookup in the background. The endpoint returns
    immediately with the work_order_id. Clients should poll
    GET /api/work_orders/{id} for triage and vendor suggestions.
    """
    # persist raw message and immediately return an ack so the client won't time out
    work_order_id = db.save_message(payload)

    def _process_work_order(wid: int, p: TriageInput):
        # run the LLM (may be slow) and persist triage
        try:
            triage = llm.generate(p)
        except Exception as e:
            logging.error("LLM generate failed during background processing: %s", e)
            # Do not create a fallback triage. Leave triage as None and exit background processing.
            return

        # Post-processing overrides for common misclassifications (also applies when we used the fallback triage).
        try:
            msg = (p.tenant_message or '').lower() if getattr(p, 'tenant_message', None) else ''
        except Exception:
            msg = ''

        # Dogs barking -> other (not a maintenance vendor issue)
        if (('dog' in msg or 'dogs' in msg) and 'bark' in msg) or ('dogs barking' in msg):
            triage.category = 'other'

        # Broken / flickering light bulb -> electrical
        elif ((('light' in msg and 'bulb' in msg) or 'lightbulb' in msg) and
              any(k in msg for k in ('broken', 'flicker', 'flickering', 'not working', 'burned out', 'burnt out'))):
            triage.category = 'electrical'

        triage_dict = triage.dict()
        triage_dict["vendor_suggestions"] = []
        # store triage result first
        db.update_work_order(wid, dict(triage=triage_dict, vendors=[]))

        # determine whether to run vendor lookup
        vendor_needed = False
        vendor_query = triage.vendor_search_query or (f"{triage.category} repair" if triage.category else None)

        # If triage indicates 'other', skip vendor lookup entirely
        if getattr(triage, 'category', None) == 'other':
            logging.info("Skipping vendor search for work order %s: category is 'other'", wid)
            db.update_work_order(wid, dict(triage=triage.dict(), vendors=[]))
            return

        # simple heuristic fallback: if LLM didn't request vendors, infer from message keywords
        msg = (p.tenant_message or "").lower() if getattr(p, 'tenant_message', None) else (p.get('tenant_message', '') if isinstance(p, dict) else '')
        if not triage.need_vendor_search:
            if any(k in msg for k in ['leak', 'plumb', 'plumbing', 'water']):
                vendor_needed = True
                vendor_query = vendor_query or 'plumber'
            if any(k in msg for k in ['electr', 'power', 'outlet', 'breaker', 'spark']):
                vendor_needed = True
                vendor_query = vendor_query or 'electrician'
            if any(k in msg for k in ['lock', 'door', 'window', 'glass']):
                vendor_needed = True
                vendor_query = vendor_query or 'handyman'
        else:
            vendor_needed = True

        if vendor_needed and p.geolocation is not None:
            lat = p.geolocation["lat"]
            lng = p.geolocation["lng"]
            # allow the LLM to refine the vendor query for better results
            try:
                refined = None
                if hasattr(llm, 'refine_vendor_query'):
                    try:
                        refined = llm.refine_vendor_query(p, triage)
                    except Exception as e:
                        logging.warning("LLM refine_vendor_query failed: %s", e)
                final_query = refined or vendor_query or 'repair'
                logging.info("Running vendor search for work order %s with query=%s (refined=%s)", wid, final_query, refined)
                # search up to 10 miles (16093 meters)
                vendors = maps.search(final_query, lat, lng, radius=16093)
                db.update_work_order(wid, dict(vendors=vendors))
            except Exception as e:
                logging.error("Vendor search failed for work order %s: %s", wid, e)

    background_tasks.add_task(_process_work_order, work_order_id, payload)

    return {"work_order_id": work_order_id, "status": "accepted"}


@app.get('/api/work_orders')
def list_work_orders():
    """Return all stored work orders (in-memory)."""
    try:
        all_items = list(db._messages.values())
        return {"work_orders": all_items}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get('/api/work_orders/{wid}')
def get_work_order(wid: int):
    wo = db.get_work_order(wid)
    if not wo:
        raise HTTPException(status_code=404, detail='work order not found')
    return wo



@app.get('/api/properties')
def list_properties():
    try:
        return {"properties": db.get_properties()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get('/api/properties/{pid}')
def get_property(pid: str):
    p = db.get_property(pid)
    if not p:
        raise HTTPException(status_code=404, detail='property not found')
    return p


@app.post('/api/properties')
def create_property(payload: dict = Body(...)):
    if not payload.get('name') or not payload.get('address'):
        raise HTTPException(status_code=400, detail='name and address required')
    new = db.add_property(payload)
    return {'property': new, 'properties': db.get_properties()}


@app.post('/api/work_orders/{wid}/fetch_vendors')
def fetch_vendors_for_work_order(wid: int):
    """Trigger a vendor search for an existing work order and update it.

    This is intended for debugging/manager-triggered refreshes when the background
    task didn't populate vendors (e.g., older orders or dev-time failures).
    """
    wo = db.get_work_order(wid)
    if not wo:
        raise HTTPException(status_code=404, detail='work order not found')

    # choose a query: prefer triage.vendor_search_query, then triage.category, then heuristics from message
    triage = wo.get('triage') or {}
    vendor_query = triage.get('vendor_search_query') if isinstance(triage, dict) else None
    if not vendor_query:
        vendor_query = f"{triage.get('category')} repair" if triage and triage.get('category') else None

    msg = (wo.get('tenant_message') or '').lower()
    if not vendor_query:
        if any(k in msg for k in ['leak', 'plumb', 'plumbing', 'water']):
            vendor_query = 'plumber'
        elif any(k in msg for k in ['electr', 'power', 'outlet', 'breaker', 'spark']):
            vendor_query = 'electrician'
        elif any(k in msg for k in ['lock', 'door', 'window', 'glass', 'shade']):
            vendor_query = 'handyman'
        else:
            vendor_query = 'repair'

    geo = wo.get('geolocation')
    if not geo:
        raise HTTPException(status_code=400, detail='work order has no geolocation')

    try:
        vendors = maps.search(vendor_query, geo['lat'], geo['lng'])
        db.update_work_order(wid, dict(vendors=vendors))
        return {'ok': True, 'vendors_found': len(vendors)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post('/api/work_orders/create_test')
def create_test_work_order():
    """Create a test work order (dev) and populate vendor suggestions immediately.

    Returns the created work order after fetching vendors.
    """
    sample = {
        'tenant_message': 'Leaky faucet in kitchen',
        'tenant_name': 'Test Tenant',
        'property_id': 'p-1',
        'unit': '101',
        'geolocation': {'lat': 37.77586, 'lng': -122.41567},
    }
    # construct a minimal payload-like object
    class P:
        pass

    p = P()
    p.tenant_message = sample['tenant_message']
    p.tenant_id = None
    p.tenant_name = sample['tenant_name']
    p.property_id = sample['property_id']
    p.unit = sample['unit']
    p.geolocation = sample['geolocation']

    wid = db.save_message(p)
    # run vendor search immediately
    vendors = maps.search('plumber', p.geolocation['lat'], p.geolocation['lng'])
    db.update_work_order(wid, dict(vendors=vendors))
    return db.get_work_order(wid)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.app.main:app", host="127.0.0.1", port=8000, reload=True)
