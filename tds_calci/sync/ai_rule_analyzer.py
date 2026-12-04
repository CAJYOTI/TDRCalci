"""AI-powered rule analyzer supporting both cloud and local OpenAI-compatible endpoints."""

from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

import httpx

from tds_calci.rules.store import RuleStore, get_default_store

DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-mini"


@dataclass
class AIConnectionState:
    base_url: str = DEFAULT_BASE_URL
    api_key: str = ""
    model: str = ""
    confirmed: bool = False


_STATE = AIConnectionState()

# Local model pehli baar disk se load hota hai, jo minutes le sakta hai; cloud ke liye chhota limit.
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0"}
LOCAL_TIMEOUT_SECONDS = 300.0


def request_timeout(base_url: str, cloud_seconds: float) -> float:
    return LOCAL_TIMEOUT_SECONDS if urlsplit(base_url).hostname in LOCAL_HOSTS else cloud_seconds


def validate_change(path: str, old: Any, new: Any) -> None:
    """Raise ValueError agar naya value rule table ko tod sakta hai. Model ka output bharose layak nahi."""
    parts = path.split(".")
    key = parts[-1]
    if key == "code" or isinstance(old, (dict, list)):
        raise ValueError("Only single rule values can change, not identifiers or whole blocks.")
    if isinstance(old, bool):
        if not isinstance(new, bool):
            raise ValueError("Expected true or false.")
        return
    if isinstance(old, (int, float)) or (old is None and key.startswith("threshold")):
        if isinstance(new, bool) or not isinstance(new, (int, float)) or not math.isfinite(new) or new < 0:
            raise ValueError("Expected a number of zero or more.")
        is_percent = "pct" in key or "percent" in path or "rates" in parts[:-1]
        if is_percent and new > 100:
            raise ValueError("A percentage cannot exceed 100.")
        return
    if isinstance(old, str):
        if not isinstance(new, str) or not new.strip():
            raise ValueError("Expected non-empty text.")
        return
    raise ValueError("This field cannot be changed automatically.")


# Server start par hone wale connection test ka nateeja.
_STARTUP: dict[str, str] = {"state": "not_run", "detail": ""}
_STARTUP_MODELS: list[str] = []
NON_CHAT_HINTS = ("embed", "whisper", "tts", "dall-e", "moderation", "image", "audio", "realtime", "transcribe")


def _describe(exc: Exception) -> str:
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        hint = " Check the API key." if code in (401, 403) else ""
        return f"The endpoint answered HTTP {code}.{hint}"
    if isinstance(exc, httpx.TimeoutException):
        return "The endpoint did not answer in time."
    if isinstance(exc, httpx.HTTPError):
        return "The endpoint could not be reached. Check the base URL and your connection."
    return str(exc)[:200]


def _pick_model(models: list[str], wanted: str) -> str:
    if wanted:
        for name in models:
            if name in (wanted, f"models/{wanted}"):
                return name
        raise ValueError(f"Model {wanted!r} is not offered by this endpoint.")
    if DEFAULT_MODEL in models:
        return DEFAULT_MODEL
    chat = [m for m in models if not any(h in m.lower() for h in NON_CHAT_HINTS)]
    if not chat:
        raise ValueError("The endpoint lists no chat model.")
    return chat[0]


def startup_check(*, transport: httpx.BaseTransport | None = None) -> dict[str, str]:
    """Environment mein key ya base URL ho to models fetch karo, ek chuno aur ping karo."""
    key = os.environ.get("LLM_API_KEY", "").strip()
    base = os.environ.get("LLM_BASE_URL", "").strip()
    if not key and not base:
        _STARTUP.update(state="not_configured", detail="No API key or base URL in .env.")
        return dict(_STARTUP)
    base = (base or DEFAULT_BASE_URL).rstrip("/")
    _STARTUP.update(state="testing", detail=f"Testing {base}")
    _STARTUP_MODELS.clear()
    try:
        models = fetch_ai_models(base, key, transport=transport)["models"]
        _STARTUP_MODELS[:] = models
        model = _pick_model(models, os.environ.get("LLM_MODEL", "").strip())
        ping_and_confirm_model(base, model, key, transport=transport)
        _STARTUP.update(state="ok", detail=f"{len(models)} models found; {model} answered.")
    except Exception as exc:  # startup test fail ho to bhi calculator chalta rahe
        _STARTUP.update(state="failed", detail=_describe(exc))
    return dict(_STARTUP)


def get_ai_status() -> dict[str, Any]:
    """Connection status, startup test aur uske fetch kiye models. API key kabhi nahi."""
    status = _connection_status()
    status["startup"] = dict(_STARTUP)
    status["models"] = list(_STARTUP_MODELS)
    if _STARTUP["state"] not in ("not_run", "not_configured") and not _STATE.confirmed:
        status["base_url"] = _env_base_url()
    return status


def _connection_status() -> dict[str, Any]:
    """Return non-sensitive AI connection status (never exposes the API key)."""
    env_key = os.environ.get("LLM_API_KEY", "").strip()
    if _STATE.confirmed:
        return {
            "confirmed": True,
            "base_url": _STATE.base_url,
            "model": _STATE.model,
            "api_key_set": bool(_STATE.api_key),
            "source": "session",
        }
    # Startup test chala ho to bina test pass kiye "confirmed" nahi kehte.
    if env_key and _STARTUP["state"] == "not_run":
        return {
            "confirmed": True,
            "base_url": os.environ.get("LLM_BASE_URL", DEFAULT_BASE_URL).rstrip("/"),
            "model": os.environ.get("LLM_MODEL", DEFAULT_MODEL),
            "api_key_set": True,
            "source": "env",
        }
    return {
        "confirmed": False,
        "base_url": _STATE.base_url,
        "model": _STATE.model,
        "api_key_set": bool(_STATE.api_key),
        "source": "none",
    }


def is_ai_configured() -> bool:
    """Return True if an AI model is confirmed in session or configured via LLM_API_KEY."""
    return bool(get_ai_status()["confirmed"])


def reset_ai_connection() -> None:
    """Reset runtime AI connection state (useful in tests or switching providers)."""
    _STATE.base_url = DEFAULT_BASE_URL
    _STATE.api_key = ""
    _STATE.model = ""
    _STATE.confirmed = False
    _STARTUP.update(state="not_run", detail="")
    _STARTUP_MODELS.clear()


def _auth_headers(api_key: str) -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if api_key.strip():
        headers["Authorization"] = f"Bearer {api_key.strip()}"
    return headers


def _env_base_url() -> str:
    return os.environ.get("LLM_BASE_URL", "").strip().rstrip("/") or DEFAULT_BASE_URL


def _key_for(base_url: str, typed_key: str) -> str:
    """Screen par likhi key; warna wahi saved key jo isi base URL ki hai. Doosre host ko kabhi nahi."""
    if typed_key.strip():
        return typed_key.strip()
    if base_url == _STATE.base_url and _STATE.api_key:
        return _STATE.api_key
    if base_url == _env_base_url():
        return os.environ.get("LLM_API_KEY", "").strip()
    return ""


def fetch_ai_models(
    base_url: str,
    api_key: str = "",
    *,
    transport: httpx.BaseTransport | None = None,
    timeout_seconds: float = 10.0,
) -> dict[str, Any]:
    """Check if a cloud or local OpenAI-compatible endpoint is live and fetch its model list."""
    clean_url = (base_url or "").strip().rstrip("/")
    if not clean_url:
        raise ValueError("Base URL is required (e.g. https://api.openai.com/v1 or http://localhost:11434/v1).")

    # Changing endpoint/key invalidates any previous confirmation until pinged again
    key = _key_for(clean_url, api_key or "")
    _STATE.base_url = clean_url
    _STATE.api_key = key
    _STATE.model = ""
    _STATE.confirmed = False

    with httpx.Client(timeout=timeout_seconds, transport=transport) as client:
        resp = client.get(f"{clean_url}/models", headers=_auth_headers(_STATE.api_key))
        resp.raise_for_status()
        payload = resp.json()

    raw_list = payload.get("data") if isinstance(payload, dict) else payload
    if not isinstance(raw_list, list):
        raise ValueError("Unexpected /models response format from endpoint.")

    models = sorted(
        {
            str(m.get("id") or m.get("name"))
            for m in raw_list
            if isinstance(m, dict) and (m.get("id") or m.get("name"))
        }
    )
    if not models:
        raise ValueError("Endpoint is live but returned an empty model list.")

    return {"live": True, "base_url": clean_url, "models": models}


def ping_and_confirm_model(
    base_url: str,
    model: str,
    api_key: str = "",
    *,
    transport: httpx.BaseTransport | None = None,
    timeout_seconds: float | None = None,
) -> dict[str, Any]:
    """Ping the selected model with a minimal chat completion and mark it confirmed on success."""
    clean_url = (base_url or "").strip().rstrip("/")
    clean_model = (model or "").strip()
    if not clean_url or not clean_model:
        raise ValueError("Both base_url and model are required to ping.")

    effective_key = _key_for(clean_url, api_key or "")
    body = {
        "model": clean_model,
        "messages": [{"role": "user", "content": "Reply with OK"}],
        "max_tokens": 8,
        "temperature": 0.0,
    }
    limit = timeout_seconds or request_timeout(clean_url, 30.0)
    with httpx.Client(timeout=limit, transport=transport) as client:
        resp = client.post(
            f"{clean_url}/chat/completions",
            headers=_auth_headers(effective_key),
            json=body,
        )
        resp.raise_for_status()
        data = resp.json()

    reply = str(data["choices"][0]["message"]["content"]).strip()
    _STATE.base_url = clean_url
    _STATE.api_key = effective_key
    _STATE.model = clean_model
    _STATE.confirmed = True

    return {
        "confirmed": True,
        "base_url": clean_url,
        "model": clean_model,
        "reply": reply,
    }


def _get_nested(root: dict[str, Any], dotted_path: str) -> Any:
    """Resolve a dotted path (supports list index or section code lookup like sections[code=393(1)-6(i)].rates.default)."""
    cur: Any = root
    for part in dotted_path.split("."):
        if "[" in part and part.endswith("]"):
            key, expr = part[:-1].split("[", 1)
            cur = cur[key]
            if "=" in expr:
                field, val = expr.split("=", 1)
                matched = [item for item in cur if str(item.get(field)) == val]
                if not matched:
                    raise KeyError(f"No item with {field}={val} in {key}")
                cur = matched[0]
            else:
                cur = cur[int(expr)]
        else:
            cur = cur[part]
    return cur


def _build_prompt(rule_snapshot: dict[str, Any], source_text: str, source_url: str) -> list[dict[str, str]]:
    compact_sections = [
        {
            "code": s["code"],
            "act_section": s["act_section"],
            "legacy_section": s["legacy_section"],
            "rates": s["rates"],
            "threshold_annual": s.get("threshold_annual"),
            "threshold_single": s.get("threshold_single"),
            "threshold_monthly": s.get("threshold_monthly"),
        }
        for s in rule_snapshot["sections"]
    ]
    schema_summary = {
        "compliance_rules": rule_snapshot["compliance_rules"],
        "no_pan_rule": rule_snapshot["no_pan_rule"],
        "sections": compact_sections,
    }
    system_msg = (
        "You are an Indian Income-tax Act, 2025 compliance analyst. "
        "Compare the provided official notification/text against the current TDS rule JSON. "
        "Return ONLY valid JSON with key 'proposed_changes' (a list). "
        "Each item must have: 'path' (dotted path into the JSON; for sections use "
        "sections[code=393(1)-6(i)].rates.default or sections[code=...].threshold_annual), "
        "'new_value' (number/string/boolean), 'reason' (short citation), and 'confidence' (0-1). "
        "If no rule values changed, return {\"proposed_changes\": []}."
    )
    user_msg = (
        f"Source URL: {source_url}\n\n"
        f"Current Rules Summary:\n{json.dumps(schema_summary, indent=2)}\n\n"
        f"Official Text:\n{source_text[:12000]}"
    )
    return [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": user_msg},
    ]


def analyze_rule_text_with_ai(
    source_text: str,
    source_url: str = "manual-input",
    *,
    store: RuleStore | None = None,
    transport: httpx.BaseTransport | None = None,
    timeout_seconds: float | None = None,
) -> dict[str, Any]:
    """Use the confirmed cloud or local AI model to extract validated rule diffs from official text."""
    if _STATE.confirmed:
        base_url = _STATE.base_url
        api_key = _STATE.api_key
        model = _STATE.model
    else:
        api_key = os.environ.get("LLM_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError(
                "AI connection is not confirmed. Enter Base URL (cloud or local), fetch models, select one, and ping to confirm."
            )
        base_url = os.environ.get("LLM_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
        model = os.environ.get("LLM_MODEL", DEFAULT_MODEL)

    active_store = store or get_default_store()
    messages = _build_prompt(active_store.raw, source_text, source_url)
    body = {
        "model": model,
        "messages": messages,
        "temperature": 0.0,
        "response_format": {"type": "json_object"},
    }

    limit = timeout_seconds or request_timeout(base_url, 90.0)
    with httpx.Client(timeout=limit, transport=transport) as client:
        resp = client.post(f"{base_url}/chat/completions", headers=_auth_headers(api_key), json=body)
        if resp.status_code in (400, 422):
            body.pop("response_format")
            resp = client.post(f"{base_url}/chat/completions", headers=_auth_headers(api_key), json=body)
        resp.raise_for_status()
        data = resp.json()

    content = str(data["choices"][0]["message"]["content"] or "").strip()
    if content.startswith("```"):
        content = content.strip("`").removeprefix("json").strip()
    try:
        parsed = json.loads(content)
        raw_changes = list(parsed.get("proposed_changes", []))
    except (ValueError, AttributeError, TypeError) as exc:
        raise ValueError(
            f"Model {model} did not return the expected JSON. Nothing was staged; try another model."
        ) from exc

    validated_changes: list[dict[str, Any]] = []
    rejected_changes: list[dict[str, Any]] = []

    for item in raw_changes:
        if not isinstance(item, dict):
            rejected_changes.append({"path": "", "new_value": item, "error": "Not a change object."})
            continue
        path = str(item.get("path", "")).strip()
        new_val = item.get("new_value")
        try:
            old_val = _get_nested(active_store.raw, path)
            validate_change(path, old_val, new_val)
            if old_val != new_val:
                validated_changes.append(
                    {
                        "path": path,
                        "old_value": old_val,
                        "new_value": new_val,
                        "source_url": source_url,
                        "reason": str(item.get("reason", "AI-extracted rule adjustment.")),
                        "confidence": float(item.get("confidence", 0.8)),
                        "analyzer": f"ai:{model}",
                    }
                )
        except Exception as exc:
            rejected_changes.append({"path": path, "new_value": new_val, "error": str(exc)})

    return {
        "model": model,
        "base_url": base_url,
        "proposed_changes": validated_changes,
        "rejected_changes": rejected_changes,
    }
