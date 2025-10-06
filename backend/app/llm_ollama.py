import httpx
import os
import logging
from .schemas import TriageInput, TriageOutput, RecommendedAction, CostRange


class OllamaClient:
    """A minimal Ollama HTTP client that posts the tenant message to a local Ollama server.

    Expects an Ollama server running at http://localhost:11434 and a model named `llama3`.
    Replace or extend fields and prompt as needed.
    """

    def __init__(self, base_url: str = "http://localhost:11434", model: str = "llama3"):
        # allow configuration via environment variables
        env_base = os.getenv("OLLAMA_BASE_URL")
        env_model = os.getenv("OLLAMA_MODEL")
        self.base_url = (env_base or base_url).rstrip("/")
        self.model = env_model or model
        self._resolved_model = None  # cached concrete tag (e.g., "llama3:latest")
        # configurable timeout for long-running generations (e.g., cold model loads)
        try:
            self.timeout_seconds = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "120"))
        except Exception:
            self.timeout_seconds = 120.0

    def _get_effective_model(self) -> str:
        """Resolve the configured model to an available tag when possible.

        Attempts exact match, then ":latest" on the base name, then any tag sharing the base prefix.
        Caches the result to avoid repeated network calls.
        """
        if self._resolved_model:
            return self._resolved_model
        try:
            with httpx.Client(timeout=3.0) as client:
                r = client.get(f"{self.base_url}/api/tags")
                r.raise_for_status()
                data = r.json() or {}
                tags = [t.get('name') for t in (data.get('models') or data.get('tags') or []) if t.get('name')]
                # exact match
                if self.model in tags:
                    self._resolved_model = self.model
                    return self._resolved_model
                # try base:latest
                base = self.model.split(":")[0]
                latest = f"{base}:latest"
                if latest in tags:
                    self._resolved_model = latest
                    return self._resolved_model
                # fallback: first tag that starts with base:
                for t in tags:
                    if t.startswith(base + ":"):
                        self._resolved_model = t
                        return self._resolved_model
        except Exception:
            # ignore and fall through to configured model
            pass
        self._resolved_model = self.model
        return self._resolved_model

    def ping(self) -> dict:
        """Check connectivity to Ollama server and availability of the configured model."""
        try:
            with httpx.Client(timeout=3.0) as client:
                r = client.get(f"{self.base_url}/api/tags")
                r.raise_for_status()
                data = r.json() or {}
                tags = [t.get('name') for t in (data.get('models') or data.get('tags') or []) if t.get('name')]
                base = self.model.split(":")[0]
                exact = self.model in tags
                base_latest = f"{base}:latest" in tags
                any_prefixed = any(t.startswith(base + ":") for t in tags)
                return {
                    "ok": True,
                    "base_url": self.base_url,
                    "model": self.model,
                    "models": tags,
                    "model_available": bool(exact or base_latest or any_prefixed),
                    "resolved_model": self._get_effective_model(),
                }
        except Exception as e:
            return {"ok": False, "error": str(e), "base_url": self.base_url, "model": self.model}

    def generate(self, payload: TriageInput) -> TriageOutput:
        # Build a simple prompt that asks for JSON matching our schema.
        # Provide a clear, few-shot instruction so the model reliably returns JSON
        system = (
            "You are a property maintenance triage assistant."
            " Return EXACTLY one JSON object (no surrounding markdown or commentary) with the following keys:"
            " category, priority, confidence, short_reply_to_tenant, recommended_action, need_vendor_search,"
            " vendor_search_query, estimated_time_hours, estimated_cost_range, safety_flags."
            " The 'category' must be one of: gas, electrical, plumbing, hvac, pest, general_repair, other."
            " The 'priority' must be one of: emergency, high, medium, low."
            " 'confidence' should be a float between 0.0 and 1.0."
            " 'recommended_action' should be an object with 'action_type' and optional 'details'."
            " 'estimated_cost_range' should be an object with min and max (or null)."
            " 'vendor_search_query' must be a short plain string (or null), never an object."
            " Do not include any extra text outside the JSON object."
        )

        # Few-shot examples to guide categorization
        examples = [
            {
                "message": "I can smell gas in my kitchen and there's a hissing sound.",
                "category": "gas",
                "priority": "emergency",
                "short": "Evacuate immediately and call emergency services or your gas utility. Manager notified.",
            },
            {
                "message": "My outlet sparks when I plug in the lamp.",
                "category": "electrical",
                "priority": "emergency",
                "short": "This may be dangerous. Turn off power if safe and call emergency services. Manager notified.",
            },
            {
                "message": "There's a leak under the sink and water pooling on the floor.",
                "category": "plumbing",
                "priority": "high",
                "short": "Turn off the nearest water valve if safe; manager will review and dispatch a plumber.",
            },
            {
                "message": "The AC isn't cooling and the apartment is getting hot.",
                "category": "hvac",
                "priority": "high",
                "short": "We received your HVAC report. Manager will review and schedule a technician.",
            },
            {
                "message": "There are rats in the basement and droppings everywhere.",
                "category": "pest",
                "priority": "high",
                "short": "Avoid contact with pests; manager will arrange pest control if necessary.",
            },
            {
                "message": "The bedroom window is cracked and the lock is broken.",
                "category": "general_repair",
                "priority": "medium",
                "short": "We've logged your repair request and a manager will review to determine the correct vendor.",
            },
        ]

        # assemble the final prompt with examples
        example_text = "\n\n".join([f"Message: {e['message']}\nCategory: {e['category']}\nPriority: {e['priority']}\nShortReply: {e['short']}" for e in examples])

        prompt = f"{system}\n\nExamples:\n{example_text}\n\nNow classify and triage the following tenant message into the JSON schema.\nMessage: {payload.tenant_message}\nLocation: {payload.geolocation}\n"

    # Ollama streams NDJSON with incremental `response` fields. Consume the stream and assemble the text.
        text = ""
        try:
            with httpx.stream(
                "POST",
                f"{self.base_url}/api/generate",
                json={"model": self._get_effective_model(), "prompt": prompt},
                timeout=self.timeout_seconds,
            ) as resp:
                resp.raise_for_status()
                # iterate over lines (each line is a JSON object)
                for raw in resp.iter_lines():
                    if not raw:
                        continue
                    try:
                        j = raw.decode() if isinstance(raw, bytes) else raw
                        obj = __import__("json").loads(j)
                    except Exception:
                        # skip unparsable lines
                        continue
                    # accumulate incremental responses
                    if "response" in obj and obj.get("response"):
                        text += obj.get("response")
                    if obj.get("done"):
                        break
        except Exception as e:
            raise RuntimeError(f"Ollama request failed: {e}")
        # Debug logging of raw assembled text
        try:
            if os.getenv("OLLAMA_DEBUG", "0") == "1":
                logging.info("[ollama] assembled output: %s", text)
            else:
                logging.debug("[ollama] assembled preview len=%d head=%r", len(text or ""), (text or "")[:200])
        except Exception:
            pass
        return self._parse_and_build(text)

    def raw_stream(self, prompt: str) -> dict:
        """Return the raw assembled stream and individual NDJSON objects for debugging."""
        assembled = ""
        items = []
        try:
            with httpx.stream(
                "POST",
                f"{self.base_url}/api/generate",
                json={"model": self._get_effective_model(), "prompt": prompt},
                timeout=self.timeout_seconds,
            ) as resp:
                resp.raise_for_status()
                for raw in resp.iter_lines():
                    if not raw:
                        continue
                    try:
                        j = raw.decode() if isinstance(raw, bytes) else raw
                        obj = __import__("json").loads(j)
                    except Exception:
                        continue
                    items.append(obj)
                    if "response" in obj and obj.get("response"):
                        assembled += obj.get("response")
                    if obj.get("done"):
                        break
        except Exception as e:
            return {"error": str(e)}
        # Debug logging of raw assembled text for debug endpoint
        try:
            if os.getenv("OLLAMA_DEBUG", "0") == "1":
                logging.info("[ollama/raw] assembled output: %s", assembled)
            else:
                logging.debug("[ollama/raw] assembled preview len=%d head=%r", len(assembled or ""), (assembled or "")[:200])
        except Exception:
            pass
        return {"assembled": assembled, "items": items}

    def refine_vendor_query(self, payload, triage) -> str:
        """Ask the LLM to produce a concise vendor search query for the given triage/message.

        This sends a short prompt and returns the assembled text (first line) trimmed.
        """
        # Build a short prompt
        prompt = (
            "You are a triage assistant. Given the tenant message and the triage category, produce a short concise search query suitable for a Google Places 'keyword' lookup."
            f"\nMessage: {getattr(payload, 'tenant_message', '')}"
            f"\nCategory: {getattr(triage, 'category', '')}"
            "\nReturn only a short search phrase like 'licensed plumber near me' with no extra text."
        )
        out = self.raw_stream(prompt)
        text = (out.get('assembled') or '').strip()
        # take first line as result
        first = text.splitlines()[0] if text else ''
        # sanitize a bit
        return first.strip().strip('`\"')

    def _parse_and_build(self, text: str) -> TriageOutput:
        import json

        raw = text or ""
        # attempt to extract JSON if model added extra text or code fences
        candidate = raw.strip()
        # strip common markdown fences
        if candidate.startswith("```"):
            try:
                candidate = candidate.strip('`')
                # remove a leading language hint if present
                first_newline = candidate.find("\n")
                if first_newline != -1:
                    candidate = candidate[first_newline + 1 :]
            except Exception:
                pass
        # find the outermost JSON braces
        if "{" in candidate and "}" in candidate:
            try:
                start = candidate.find("{")
                end = candidate.rfind("}") + 1
                candidate = candidate[start:end]
            except Exception:
                candidate = raw

        try:
            parsed = json.loads(candidate)
        except Exception as e:
            raise RuntimeError(f"Failed to parse JSON from Ollama output: {e}; output={raw}")

        rec = parsed.get("recommended_action") or {"action_type": "escalate_to_manager", "details": None}
        cost = parsed.get("estimated_cost_range")
        # coerce vendor_search_query to string or None
        raw_vsq = parsed.get("vendor_search_query")
        if isinstance(raw_vsq, str):
            vsq = raw_vsq.strip() or None
        else:
            vsq = None
        try:
            triage = TriageOutput(
                category=parsed.get("category", "other"),
                priority=parsed.get("priority", "low"),
                confidence=float(parsed.get("confidence", 0.5)),
                short_reply_to_tenant=parsed.get(
                    "short_reply_to_tenant", "Thanks — we received your request and a manager will review it."
                ),
                recommended_action=RecommendedAction(action_type=rec.get("action_type"), details=rec.get("details")),
                need_vendor_search=bool(parsed.get("need_vendor_search", False)),
                vendor_search_query=vsq,
                estimated_time_hours=parsed.get("estimated_time_hours"),
                estimated_cost_range=CostRange(**cost) if cost else None,
                safety_flags=parsed.get("safety_flags", []),
            )
        except Exception as e:
            raise RuntimeError(f"Triage validation error: {e}")

        return triage

        # Very naive parsing: try to parse JSON from the output. In production wrap with robust parsing.
        import json

        try:
            parsed = json.loads(text)
        except Exception as e:
            raise RuntimeError(f"Failed to parse JSON from Ollama output: {e}; output={text}")

        # Map fields into our Pydantic model
        rec = parsed.get("recommended_action") or {"action_type": "escalate_to_manager", "details": None}
        cost = parsed.get("estimated_cost_range")
        try:
            triage = TriageOutput(
                category=parsed.get("category", "other"),
                priority=parsed.get("priority", "low"),
                confidence=float(parsed.get("confidence", 0.5)),
                short_reply_to_tenant=parsed.get(
                    "short_reply_to_tenant", "Thanks — we received your request and a manager will review it."
                ),
                recommended_action=RecommendedAction(action_type=rec.get("action_type"), details=rec.get("details")),
                need_vendor_search=bool(parsed.get("need_vendor_search", False)),
                vendor_search_query=parsed.get("vendor_search_query"),
                estimated_time_hours=parsed.get("estimated_time_hours"),
                estimated_cost_range=CostRange(**cost) if cost else None,
                safety_flags=parsed.get("safety_flags", []),
            )
        except Exception as e:
            raise RuntimeError(f"Triage validation error: {e}")

        return triage
