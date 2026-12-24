"""Drop-in Gemini client hotfix with text and image generation support."""
from __future__ import annotations
import json
import os
import time
from dataclasses import dataclass, field
from typing import Callable

@dataclass
class GeminiResult:
    text: str
    model: str
    failures: list = field(default_factory=list)

class GeminiError(RuntimeError):
    pass

class GeminiAuthError(GeminiError):
    pass

class GeminiQuotaError(GeminiError):
    pass

class GeminiClient:
    def __init__(self, api_key=None, models=None, max_retries=2,
                 sleep: Callable[[float], None] = time.sleep, request_fn=None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.models = list(models or [])
        self.max_retries = max(0, int(max_retries))
        self.sleep = sleep
        self.request_fn = request_fn
        self.logs = []
        self.active_model = None

    @staticmethod
    def _classify(exc):
        status = getattr(exc, "status_code", None)
        msg = str(exc).lower()
        if status in (401, 403) or "api key" in msg or "permission_denied" in msg:
            return "auth"
        if status == 429 or "resource_exhausted" in msg or "quota" in msg:
            return "quota"
        if status in (500, 502, 503, 504) or "unavailable" in msg or "timeout" in msg:
            return "temporary"
        return "other"

    def _request(self, model, prompt, image_bytes=None, mime_type="image/png"):
        if self.request_fn:
            # request_fn supports optional image args while preserving old 3-arg mocks.
            try:
                return self.request_fn(model, prompt, self.api_key,
                                       image_bytes=image_bytes, mime_type=mime_type)
            except TypeError:
                if image_bytes is not None:
                    raise GeminiError("Injected request_fn does not support image input.")
                return self.request_fn(model, prompt, self.api_key)

        if not self.api_key:
            raise GeminiAuthError("Gemini API key is not configured.")
        try:
            from google import genai
        except ImportError as exc:
            raise GeminiError("Install google-genai to enable Gemini.") from exc

        client = genai.Client(api_key=self.api_key)
        if image_bytes is not None:
            from google.genai import types
            part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
            response = client.models.generate_content(model=model, contents=[prompt, part])
        else:
            response = client.models.generate_content(model=model, contents=prompt)
        return response.text or ""

    def generate(self, prompt, preferred_model=None):
        return self._generate(prompt, preferred_model=preferred_model)

    def generate_image(self, prompt, image_bytes, mime_type="image/png", preferred_model=None):
        """Analyze an uploaded image using Gemini vision-capable configured models."""
        if not image_bytes:
            raise GeminiError("No chart image was supplied.")
        return self._generate(prompt, preferred_model=preferred_model,
                              image_bytes=image_bytes, mime_type=mime_type)

    # Compatibility aliases for callers using alternate method naming.
    def generate_vision(self, prompt, image_bytes, mime_type="image/png", preferred_model=None):
        return self.generate_image(prompt, image_bytes, mime_type, preferred_model)

    def analyze_image(self, prompt, image_bytes, mime_type="image/png", preferred_model=None):
        return self.generate_image(prompt, image_bytes, mime_type, preferred_model)

    def _generate(self, prompt, preferred_model=None, image_bytes=None, mime_type="image/png"):
        models = ([preferred_model] if preferred_model else []) + [
            model for model in self.models if model != preferred_model
        ]
        if not models:
            raise GeminiError("No Gemini models are configured.")
        failures = []
        for model in models:
            for attempt in range(self.max_retries + 1):
                try:
                    output = self._request(model, prompt, image_bytes=image_bytes, mime_type=mime_type)
                    if not isinstance(output, str) or not output.strip():
                        raise GeminiError("Malformed or empty Gemini response.")
                    self.active_model = model
                    self.logs.extend(failures)
                    return GeminiResult(output, model, failures)
                except Exception as exc:
                    kind = self._classify(exc)
                    failures.append({
                        "model": model, "attempt": attempt + 1,
                        "kind": kind, "error": str(exc)[:240]
                    })
                    if kind == "auth":
                        self.logs.extend(failures)
                        raise GeminiAuthError(
                            "Gemini key or permission rejected; check key and API access."
                        ) from exc
                    if kind == "quota":
                        break
                    if kind == "temporary" and attempt < self.max_retries:
                        self.sleep(min(8, 0.8 * (2 ** attempt)))
                        continue
                    break
        self.logs.extend(failures)
        if any(item["kind"] == "quota" for item in failures):
            raise GeminiQuotaError(
                "Gemini quota exhausted for configured models. Check AI Studio quotas and model access."
            )
        raise GeminiError(
            "All configured Gemini models failed. Numeric technical analysis remains available without AI."
        )

def parse_json_response(text):
    value = text.strip()
    if value.startswith("```"):
        value = value.split("\\n", 1)[-1].rsplit("```", 1)[0].strip()
    try:
        return json.loads(value)
    except json.JSONDecodeError as exc:
        raise ValueError("Gemini response was not valid JSON.") from exc
