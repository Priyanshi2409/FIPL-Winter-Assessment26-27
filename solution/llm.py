"""LLM client with no third-party dependencies (uses urllib).

Supports Google Gemini (default, free tier works) and any OpenAI-compatible server
(OpenAI, Groq, a local Ollama at http://localhost:11434/v1, ...).

Returns (parsed_json | None, usage_dict). Any failure returns None so the pipeline
falls back to its deterministic path instead of crashing.
"""
import hashlib
import json
import time
import urllib.error
import urllib.request

from . import config

_last_call = 0.0


def available() -> bool:
    if config.LLM_PROVIDER == "none":
        return False
    if config.LLM_PROVIDER == "openai" and config.LLM_BASE_URL.startswith("http://localhost"):
        return True
    return bool(config.LLM_API_KEY)


def model_name() -> str:
    return config.LLM_MODEL if available() else "none (deterministic fallback)"


def wait_for_rate_limit() -> None:
    """Free tiers allow only a few requests per minute. We pause *before* a ticket starts,
    so the pause is not counted in that ticket's latency."""
    global _last_call
    gap = float(__import__("os").getenv("LLM_MIN_INTERVAL_S", "0"))
    if gap > 0 and _last_call:
        sleep_for = gap - (time.time() - _last_call)
        if sleep_for > 0:
            time.sleep(sleep_for)


def _post(url: str, body: dict, headers: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=config.LLM_TIMEOUT_S) as resp:
        return json.loads(resp.read().decode())


def _cache_path(system: str, user: str):
    key = hashlib.sha256(f"{config.LLM_PROVIDER}|{config.LLM_MODEL}|{system}|{user}".encode()).hexdigest()
    return config.CACHE_DIR / f"{key}.json"


def complete_json(system: str, user: str) -> tuple[dict | None, dict]:
    global _last_call
    usage = {"input_tokens": 0, "output_tokens": 0, "error": None, "cached": False}
    if not available():
        usage["error"] = "llm disabled or no API key"
        return None, usage

    if config.USE_CACHE:
        cp = _cache_path(system, user)
        if cp.exists():
            data = json.loads(cp.read_text())
            usage["cached"] = True
            return data, usage

    for attempt in range(2):
        try:
            _last_call = time.time()
            if config.LLM_PROVIDER == "gemini":
                url = (f"https://generativelanguage.googleapis.com/v1beta/models/{config.LLM_MODEL}:generateContent")
                body = {
                    "systemInstruction": {"parts": [{"text": system}]},
                    "contents": [{"role": "user", "parts": [{"text": user}]}],
                    "generationConfig": {"temperature": 0, "responseMimeType": "application/json",
                                         "maxOutputTokens": 1200},
                }
                if "2.5" in config.LLM_MODEL:
                    body["generationConfig"]["thinkingConfig"] = {"thinkingBudget": 0}  # keep latency low
                out = _post(url, body, {"x-goog-api-key": config.LLM_API_KEY})
                text = out["candidates"][0]["content"]["parts"][0]["text"]
                meta = out.get("usageMetadata", {})
                usage["input_tokens"] = int(meta.get("promptTokenCount", 0))
                usage["output_tokens"] = int(meta.get("candidatesTokenCount", 0)) + int(meta.get("thoughtsTokenCount", 0))
            else:  # openai-compatible
                base = (config.LLM_BASE_URL or "https://api.openai.com/v1").rstrip("/")
                body = {"model": config.LLM_MODEL, "temperature": 0,
                        "response_format": {"type": "json_object"},
                        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
                headers = {"Authorization": f"Bearer {config.LLM_API_KEY}"} if config.LLM_API_KEY else {}
                out = _post(base + "/chat/completions", body, headers)
                text = out["choices"][0]["message"]["content"]
                u = out.get("usage", {})
                usage["input_tokens"] = int(u.get("prompt_tokens", 0))
                usage["output_tokens"] = int(u.get("completion_tokens", 0))
            text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            data = json.loads(text)
            if config.USE_CACHE:
                config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
                _cache_path(system, user).write_text(json.dumps(data))
            return data, usage
        except urllib.error.HTTPError as e:
            usage["error"] = f"HTTP {e.code}"
            if e.code == 429 and attempt == 0:
                time.sleep(4)           # short back-off once, then give up (latency budget)
                continue
            break
        except Exception as e:  # network, timeout, bad JSON
            usage["error"] = type(e).__name__
            break
    return None, usage


def cost_usd(usage: dict) -> float:
    if usage.get("cached") or not available():
        return 0.0
    return round(usage["input_tokens"] / 1e6 * config.PRICE_IN_PER_M
                 + usage["output_tokens"] / 1e6 * config.PRICE_OUT_PER_M, 6)
