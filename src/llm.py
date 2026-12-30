"""Shared LLM router (Gemini -> OpenRouter :free -> optional Groq), .env loader, and RSS fetcher."""
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, List, Optional, Type

import feedparser
from pydantic import BaseModel

# Zero-dependency .env loader (os.environ always takes precedence)
def load_env(env_path: Optional[Path] = None) -> None:
    path = env_path or (Path(__file__).resolve().parent.parent / ".env")
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v

load_env()

USER_AGENT = "Mozilla/5.0 (compatible; BESS-Market-Hub/2.0; +https://github.com)"

# Active free-tier Gemini models (AI Studio)
GEMINI_MODELS = [
    m.strip()
    for m in os.environ.get("GEMINI_MODELS", "gemini-3.8-flash,gemini-3.5-flash-lite").split(",")
    if m.strip()
]

# IMPORTANT: Keep ONLY :free slugs (or openrouter/free) here so fallback never bills paid credits.
# Check https://openrouter.ai/collections/free-models periodically if a slug rotates out.
DEFAULT_OPENROUTER_FREE = (
    "nvidia/nemotron-3.5-super-vl:free,"
    "google/gemma-4-26b-a4b-it:free,"
    "recursive/flint-v1.1:free,"
    "z-ai/glm-5.3:free,"
    "openrouter/free"
)
OPENROUTER_FREE_MODELS = [
    m.strip()
    for m in os.environ.get("OPENROUTER_FREE_MODELS", DEFAULT_OPENROUTER_FREE).split(",")
    if m.strip()
]
for _slug in OPENROUTER_FREE_MODELS:
    if _slug != "openrouter/free" and not _slug.endswith(":free"):
        raise ValueError(
            f"Refusing non-free OpenRouter slug '{_slug}' in OPENROUTER_FREE_MODELS. "
            "Use ':free' slugs only to prevent accidental paid fallback billing."
        )

# Optional Groq fallback — OFF by default. Enable with ENABLE_GROQ=1 + GROQ_API_KEY.
GROQ_MODELS = [
    m.strip()
    for m in os.environ.get(
        "GROQ_MODELS", "openai/gpt-oss-120b,openai/gpt-oss-20b,qwen/qwen3.8-27b"
    ).split(",")
    if m.strip()
]

OPENROUTER_SLEEP = float(os.environ.get("OPENROUTER_SLEEP", "3.2"))  # respects 20 RPM
GROQ_SLEEP = float(os.environ.get("GROQ_SLEEP", "6.5"))              # respects 10 RPM (Dec 2026)

def fetch_feed(url: str, timeout: int = 20):
    """Fetch an RSS/Atom feed with a real socket timeout so CI never hangs."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
        return feedparser.parse(raw)
    except Exception as err:
        print(f"WARNING: feed fetch failed for {url[:120]}: {err}")
        return feedparser.parse(b"")

def check_openrouter_quota(timeout: int = 20) -> Optional[dict]:
    """Return remaining OpenRouter key metadata/limits, or None if no key set."""
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not key:
        return None
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/key",
        headers={"Authorization": f"Bearer {key}", "User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as err:
        print(f"WARNING: OpenRouter quota check failed: {err}")
        return None

def _extract_json_text(raw: str) -> str:
    """Strip markdown code fences and isolate a parseable JSON object or array."""
    text = (raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
        text = re.sub(r"\s*```$", "", text)
    text = text.strip()
    if text and text[0] in "[{":
        try:
            json.loads(text)
            return text
        except Exception:
            pass
    for m in re.finditer(r"```(?:json)?\s*([\[{].*?[\]}])\s*```", text, flags=re.I | re.S):
        cand = m.group(1).strip()
        try:
            json.loads(cand)
            return cand
        except Exception:
            continue
    # Prefer objects before arrays to avoid matching citation markers like "[1]"
    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        start = text.find(open_ch)
        end = text.rfind(close_ch)
        if start != -1 and end > start:
            cand = text[start : end + 1]
            try:
                json.loads(cand)
                return cand
            except Exception:
                continue
    return text

def _http_json_post(url: str, body: dict, api_key: str, timeout: int = 120) -> str:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
    }
    if "openrouter.ai" in url:
        headers["X-Title"] = "BESS Market Hub"
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        err_body = err.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"HTTP {err.code}: {err_body}") from err
    choices = payload.get("choices") or []
    if not choices:
        raise RuntimeError(f"Empty choices in response: {str(payload)[:300]}")
    content = (choices[0].get("message") or {}).get("content")
    if not content:
        raise RuntimeError("Blank message content returned.")
    return content

def _call_gemini(prompt: str, schema: Optional[Type[BaseModel]] = None, is_list: bool = True):
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("GEMINI_API_KEY not set")
    from google import genai  # local import so OpenRouter-only tests don't require it

    client = genai.Client(api_key=key)
    last_err = None
    for model in GEMINI_MODELS:
        try:
            config = {}
            if schema is not None:
                config = {
                    "response_mime_type": "application/json",
                    "response_schema": list[schema] if is_list else schema,
                }
            res = client.models.generate_content(
                model=model,
                contents=prompt,
                config=config or None,
            )
            if schema is not None:
                parsed = res.parsed
                if parsed is None:
                    raise RuntimeError(f"{model} returned unparsed JSON")
                return parsed
            if not res.text:
                raise RuntimeError(f"{model} returned empty text")
            return res.text
        except Exception as err:
            last_err = err
            print(f"WARNING: Gemini {model} failed: {err}")
            time.sleep(5)
    raise RuntimeError(f"All Gemini models failed: {last_err}")

def _call_openrouter(prompt: str, want_json: bool = False, timeout: int = 180) -> str:
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY not set")
    url = "https://openrouter.ai/api/v1/chat/completions"
    body: dict[str, Any] = {
        # OpenRouter takes at most 3 fallbacks; keep the router last
        "models": OPENROUTER_FREE_MODELS if len(OPENROUTER_FREE_MODELS) <= 3 else OPENROUTER_FREE_MODELS[:2] + ["openrouter/free"],
        "messages": [{"role": "user", "content": prompt}],
    }
    if want_json:
        body["response_format"] = {"type": "json_object"}
    try:
        text = _http_json_post(url, body, key, timeout=timeout)
    except RuntimeError as err:
        # Some free models reject response_format="json_object"; retry once without it.
        if want_json and ("400" in str(err) or "response_format" in str(err).lower()):
            body.pop("response_format", None)
            time.sleep(OPENROUTER_SLEEP)
            text = _http_json_post(url, body, key, timeout=timeout)
        else:
            raise
    time.sleep(OPENROUTER_SLEEP)
    return text

def _call_groq(prompt: str, want_json: bool = False, timeout: int = 90) -> str:
    if os.environ.get("ENABLE_GROQ", "1").strip() in ("0", "false", "False", "no"):
        raise RuntimeError("Groq disabled (ENABLE_GROQ=0)")
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if not key:
        raise RuntimeError("GROQ_API_KEY not set")
    url = "https://api.groq.com/openai/v1/chat/completions"
    last_err = None
    for model in GROQ_MODELS:
        body: dict[str, Any] = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
        }
        if want_json:
            body["response_format"] = {"type": "json_object"}
        try:
            text = _http_json_post(url, body, key, timeout=timeout)
            time.sleep(GROQ_SLEEP)
            return text
        except Exception as err:
            last_err = err
            print(f"WARNING: Groq {model} failed: {err}")
            time.sleep(GROQ_SLEEP)
    raise RuntimeError(f"All Groq models failed: {last_err}")

def _parse_schema(raw: str, schema: Type[BaseModel], is_list: bool = True):
    data = json.loads(_extract_json_text(raw))
    if is_list:
        if isinstance(data, dict):
            # Unwrap {"items": [...]} / {"projects": [...]} envelopes returned by json_object mode
            for key in ("items", "projects", "results", "data", "events", "deals"):
                if isinstance(data.get(key), list):
                    data = data[key]
                    break
            else:
                # If a single dict matches, wrap it; otherwise fail loudly
                list_vals = [v for v in data.values() if isinstance(v, list)]
                data = list_vals[0] if list_vals else [data]
        cleaned = [_coerce_item(item, schema) for item in data if isinstance(item, dict)]
        out = []
        for item in cleaned:
            try:
                out.append(schema.model_validate(item))
            except Exception as err:
                print(f"WARNING: dropping invalid item in JSON batch: {err}")
        return out
    return schema.model_validate(_coerce_item(data, schema))

def _coerce_item(item: dict, schema: Type[BaseModel]) -> dict:
    if not isinstance(item, dict):
        return item
    out = dict(item)
    for fname in ("mw", "mwh", "duration_hrs"):
        if fname in out and isinstance(out[fname], str):
            s = out[fname].strip().replace(",", "")
            if s.lower() in ("", "null", "none", "n/a", "unknown"):
                out[fname] = None
            else:
                m = re.match(r"^(-?\d+(?:\.\d+)?)", s)
                out[fname] = float(m.group(1)) if m else None
    if "article_id" in out and isinstance(out["article_id"], str) and out["article_id"].strip().isdigit():
        out["article_id"] = int(out["article_id"].strip())
    if "id" in out and isinstance(out["id"], str) and out["id"].strip().isdigit():
        out["id"] = int(out["id"].strip())
    for k, v in list(out.items()):
        if isinstance(v, str) and v.strip().lower() in ("null", "none", "n/a", "unknown"):
            if k in getattr(schema, "model_fields", {}) and not schema.model_fields[k].is_required():
                out[k] = None
    return out

def generate_text(prompt: str, timeout: int = 180) -> str:
    """Try Gemini -> OpenRouter (:free) -> optional Groq for plain text/Markdown generation."""
    errors = []
    for name, fn in (
        ("Gemini", lambda: _call_gemini(prompt)),
        ("OpenRouter", lambda: _call_openrouter(prompt, want_json=False, timeout=timeout)),
        ("Groq", lambda: _call_groq(prompt, want_json=False, timeout=timeout)),
    ):
        try:
            return fn()
        except Exception as err:
            errors.append(f"{name}: {err}")
            print(f"WARNING: {name} skipped/failed: {err}")
    raise RuntimeError("All LLM providers failed -> " + " | ".join(errors))

LAST_PROVIDER = ""  # which provider answered the last generate_json call
PROVIDERS = {"Groq": "GROQ_API_KEY", "OpenRouter": "OPENROUTER_API_KEY", "Gemini": "GEMINI_API_KEY"}

def available_providers():
    off = os.environ.get("ENABLE_GROQ", "1").strip() in ("0", "false", "False", "no")
    return [n for n, k in PROVIDERS.items() if os.environ.get(k, "").strip() and not (n == "Groq" and off)]

def ask_json(provider: str, prompt: str, schema: Type[BaseModel]):
    """Ask one named provider for a single JSON object (used for cross-checking)."""
    if provider == "Gemini":
        return _call_gemini(prompt, schema=schema, is_list=False)
    hint = f"{prompt}\n\nReturn ONLY a JSON object matching this schema:\n{json.dumps(schema.model_json_schema())}"
    call = _call_groq if provider == "Groq" else _call_openrouter
    return _parse_schema(call(hint, want_json=True), schema=schema, is_list=False)

def generate_json(prompt: str, schema: Type[BaseModel], is_list: bool = True, timeout: int = 180):
    """Try Gemini -> OpenRouter (:free) -> optional Groq with Pydantic validation."""
    global LAST_PROVIDER
    errors = []
    # 1. Gemini (native structured outputs)
    try:
        out = _call_gemini(prompt, schema=schema, is_list=is_list)
        LAST_PROVIDER = "Gemini"
        return out
    except Exception as err:
        errors.append(f"Gemini: {err}")
        print(f"WARNING: Gemini skipped/failed: {err}")

    # Instruct OpenAI-compatible fallback models explicitly on schema & JSON shape
    schema_hint = json.dumps(schema.model_json_schema())
    shape_desc = 'a JSON object {"items": [ ... ]}' if is_list else "a single JSON object"
    fb_prompt = (
        f"{prompt}\n\n"
        f"CRITICAL OUTPUT FORMAT: Return ONLY valid JSON ({shape_desc}), no markdown fences or prose. "
        f"Each item MUST match this JSON schema:\n{schema_hint}"
    )

    for name, fn in (
        ("OpenRouter", lambda: _call_openrouter(fb_prompt, want_json=True, timeout=timeout)),
        ("Groq", lambda: _call_groq(fb_prompt, want_json=True, timeout=timeout)),
    ):
        try:
            raw = fn()
            out = _parse_schema(raw, schema=schema, is_list=is_list)
            LAST_PROVIDER = name
            return out
        except Exception as err:
            errors.append(f"{name}: {err}")
            print(f"WARNING: {name} skipped/failed: {err}")
    raise RuntimeError("All LLM providers failed -> " + " | ".join(errors))
