Dwell backend (starter)

This is a minimal FastAPI backend that demonstrates the triage flow with a mocked LLM and mocked Maps service.

How to run (PowerShell):

```powershell
cd backend
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn backend.app.main:app --reload --port 8000
```

Endpoints:
- POST /api/triage  -> accepts JSON body matching `TriageInput` and returns a triage result.

Next steps to wire real services:
- Replace `app.llm.LLMClient` with an Ollama client that calls your local Ollama server or CLI (llama3 model).
- Replace `MapsService` mock with Google Places calls (cache responses).
  
To enable Google Maps Places for vendor lookups set these env vars before starting the app:

```powershell
# Enable Google Maps mode
$env:MAPS_MODE = 'google'
# Your Google Maps API key
$env:GOOGLE_MAPS_API_KEY = '<your_api_key>'
```

If `MAPS_MODE` is not set to `google` or `GOOGLE_MAPS_API_KEY` is missing, the server will use the mock MapsService.
