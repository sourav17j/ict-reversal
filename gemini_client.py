"""Gemini client with four configurable model slots and bounded failover."""
from __future__ import annotations
import json, os, time
from dataclasses import dataclass, field
from typing import Callable

@dataclass
class GeminiResult:
    text: str
    model: str
    failures: list = field(default_factory=list)

class GeminiError(RuntimeError): pass
class GeminiAuthError(GeminiError): pass
class GeminiQuotaError(GeminiError): pass

class GeminiClient:
    def __init__(self, api_key=None, models=None, max_retries=2, sleep:Callable[[float],None]=time.sleep, request_fn=None):
        self.api_key=api_key or os.getenv("GEMINI_API_KEY")
        self.models=list(models or ["gemini-3.5-flash-lite","gemini-3.1-flash-lite","gemini-3.8-flash","gemini-3.6-flash"])
        self.max_retries=max(0,int(max_retries)); self.sleep=sleep; self.request_fn=request_fn; self.logs=[]; self.active_model=None
    @staticmethod
    def _classify(exc):
        status=getattr(exc,"status_code",None)
        msg=str(exc).lower()
        if status in (401,403) or "api key" in msg or "permission_denied" in msg: return "auth"
        if status==429 or "resource_exhausted" in msg or "quota" in msg: return "quota"
        if status==503 or status in (500,502,504) or "unavailable" in msg or "timeout" in msg: return "temporary"
        return "other"
    def _request(self,model,prompt,image_bytes=None,mime_type="image/png"):
        if self.request_fn: return self.request_fn(model,prompt,self.api_key)
        if not self.api_key: raise GeminiAuthError("Gemini API key is not configured.")
        try: from google import genai
        except ImportError as e: raise GeminiError("Install google-genai to enable Gemini.") from e
        client=genai.Client(api_key=self.api_key)
        if image_bytes is not None:
            from google.genai import types
            image_part=types.Part.from_bytes(data=image_bytes,mime_type=mime_type)
            response=client.models.generate_content(model=model,contents=[prompt,image_part])
        else:
            response=client.models.generate_content(model=model,contents=prompt)
        return response.text or ""
    def generate(self,prompt,preferred_model=None):
        return self._generate(prompt,preferred_model=preferred_model)

    def generate_image(self,prompt,image_bytes,mime_type="image/png",preferred_model=None):
        if not image_bytes: raise GeminiError("No chart image was supplied.")
        return self._generate(prompt,preferred_model=preferred_model,image_bytes=image_bytes,mime_type=mime_type)

    def _generate(self,prompt,preferred_model=None,image_bytes=None,mime_type="image/png"):
        models=([preferred_model] if preferred_model else [])+[m for m in self.models if m!=preferred_model]
        failures=[]
        for model in models:
            for attempt in range(self.max_retries+1):
                try:
                    out=self._request(model,prompt,image_bytes=image_bytes,mime_type=mime_type)
                    if not isinstance(out,str) or not out.strip(): raise GeminiError("Malformed or empty Gemini response.")
                    self.active_model=model; self.logs.extend(failures)
                    return GeminiResult(out,model,failures)
                except Exception as exc:
                    kind=self._classify(exc); item={"model":model,"attempt":attempt+1,"kind":kind,"error":str(exc)[:240]}; failures.append(item)
                    if kind=="auth": self.logs.extend(failures); raise GeminiAuthError("Gemini key or permission rejected; check key and API access.") from exc
                    if kind=="quota": break # try next model; quota may be model-specific
                    if kind=="temporary" and attempt<self.max_retries:
                        self.sleep(min(8,0.8*(2**attempt))); continue
                    if kind=="other": break
            continue
        self.logs.extend(failures)
        if any(x["kind"]=="quota" for x in failures): raise GeminiQuotaError("Gemini quota exhausted for available configured models. Check AI Studio quotas and model access.")
        raise GeminiError("All configured Gemini models failed. Technical analysis remains available without AI.")

def parse_json_response(text):
    s=text.strip()
    if s.startswith("```"): s=s.split("\n",1)[-1].rsplit("```",1)[0].strip()
    try: return json.loads(s)
    except json.JSONDecodeError as e: raise ValueError("Gemini response was not valid JSON.") from e
