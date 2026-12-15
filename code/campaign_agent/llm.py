"""Provider-agnostic LLM client with JSON-schema output, prompt-hash cache, quota tracking and fallthrough.

- Groq, GitHub Models and Gemini via their OpenAI-compatible chat endpoints.
- Ollama via native /api/chat with a JSON-schema `format` (temperature 0, seed 42, num_ctx 8192).
- Cache: code/cache/llm/<sha256>.json holds the full request/response; cache hits keep original token counts.
- Keys are read from config.load_keys() and never written to cache, traces or logs.
"""
from __future__ import annotations

import hashlib
import re
import threading
import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .config import CODE_DIR, load_keys, atomic_write, read_json_retry

CACHE_DIR = CODE_DIR / "cache" / "llm"
USAGE_FILE = CODE_DIR / "cache" / "quota_usage.json"
UA = "campaign-agent/0.1"
OLLAMA_URL = "http://localhost:11434"

PROVIDERS = {
    "groq": {"url": "https://api.groq.com/openai/v1/chat/completions", "key": "groq_api_key"},
    "github": {"url": "https://models.github.ai/inference/chat/completions", "key": "github_api_key"},
    "gemini": {"url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", "key": "gemini_api_key"},
    "ollama": {"url": OLLAMA_URL + "/api/chat", "key": None},
}

# Daily caps from SPEC §5 (requests/day, tokens/day). Leave a small safety margin.
LIMITS = {
    ("groq", "openai/gpt-oss-20b"): {"rpd": 100, "tpd": 200_000, "rpm": 30, "tpm": 8_000},
    ("groq", "openai/gpt-oss-120b"): {"rpd": 100, "tpd": 200_000, "rpm": 30, "tpm": 8_000},
    ("groq", "qwen/qwen3.8-27b"): {"rpd": 100, "tpd": 200_000, "rpm": 30, "tpm": 8_000},
    ("gemini", "gemini-4-hydrogen"): {"rpd": 20, "tpd": None, "rpm": 5, "tpm": 250_000},
    ("github", "openai/gpt-4o-mini"): {"rpd": 150, "tpd": None, "rpm": 15, "tpm": None},
}
SAFETY = 0.92

CHAINS = {
    "parse": [("groq", "openai/gpt-oss-20b"), ("groq", "openai/gpt-oss-120b"), ("groq", "qwen/qwen3.8-27b"),
              ("github", "openai/gpt-4o-mini"), ("ollama", "qwen2.5:7b")],
    "write": [("groq", "openai/gpt-oss-120b"), ("groq", "qwen/qwen3.8-27b"), ("groq", "openai/gpt-oss-20b"),
              ("github", "openai/gpt-4o-mini"),
              ("ollama", "qwen2.5:7b")],
    "judge": [("gemini", "gemini-4-hydrogen"), ("groq", "openai/gpt-oss-20b"), ("groq", "qwen/qwen3.8-27b"),
              ("ollama", "qwen2.5:7b")],
    "media": [("ollama", "qwen2.5vl:7b"), ("github", "openai/gpt-4o-mini")],
}


class LLMError(Exception):
    pass


EXHAUSTED: set[tuple[str, str]] = set()  # models that hit a daily cap in this process

@dataclass
class LLMResult:
    data: dict | list | None
    text: str
    provider: str
    model: str
    tokens_in: int
    tokens_out: int
    latency_ms: int
    cache_hit: bool
    prompt_hash: str
    attempts: list[dict]


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


class Quota:
    """Per-model daily usage (UTC day), persisted so separate runs share the budget."""

    def __init__(self, path: Path = USAGE_FILE):
        self.path = path
        self.data = read_json_retry(path, {})
        self._recent: dict[str, list[tuple[float, int]]] = {}
        self.lock = threading.RLock()

    def _bucket(self, p, m):
        day = self.data.setdefault(_today(), {})
        return day.setdefault(f"{p}|{m}", {"requests": 0, "tokens": 0})

    def allows(self, p, m, est_tokens: int) -> bool:
        lim = LIMITS.get((p, m))
        if not lim:
            return True
        b = self._bucket(p, m)
        if b["requests"] + 1 > lim["rpd"] * SAFETY:
            return False
        if lim["tpd"] and b["tokens"] + est_tokens > lim["tpd"] * SAFETY:
            return False
        return True

    def pace(self, p, m, est_tokens: int) -> None:
        """Sleep just enough to respect RPM/TPM over a sliding 60 s window; reserves the slot."""
        lim = LIMITS.get((p, m))
        if not lim:
            return
        key = f"{p}|{m}"
        while True:
            with self.lock:
                now = time.time()
                win = [(t, n) for t, n in self._recent.get(key, []) if now - t < 60]
                self._recent[key] = win
                over_r = lim["rpm"] and len(win) + 1 > lim["rpm"]
                over_t = lim["tpm"] and sum(n for _, n in win) + est_tokens > lim["tpm"]
                if not (over_r or over_t) or not win:
                    win.append((now, est_tokens))  # reservation; replaced by actual on record()
                    return
                wait = max(0.5, 60 - (now - win[0][0]) + 0.2)
            time.sleep(wait)

    def record(self, p, m, tokens: int) -> None:
        with self.lock:
            try:  # merge with other processes' counts before writing
                disk = read_json_retry(self.path, {})
                mine = self.data.get(_today(), {})
                theirs = disk.get(_today(), {})
                for k, v in theirs.items():
                    cur = mine.setdefault(k, {"requests": 0, "tokens": 0})
                    cur["requests"] = max(cur["requests"], v["requests"])
                    cur["tokens"] = max(cur["tokens"], v["tokens"])
                self.data[_today()] = mine
            except (OSError, ValueError):
                pass
            b = self._bucket(p, m)
            b["requests"] += 1
            b["tokens"] += tokens
            self.path.parent.mkdir(parents=True, exist_ok=True)
            atomic_write(self.path, json.dumps(self.data, indent=1))


QUOTA = Quota()


def prompt_hash(provider: str, model: str, messages: list[dict], schema: dict | None) -> str:
    blob = json.dumps({"p": provider, "m": model, "msg": messages, "s": schema}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _post(url: str, body: dict, headers: dict, timeout: int = 180) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json", "User-Agent": UA, **headers})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            raise LLMError(f"non-JSON response ({r.headers.get('Content-Type')}): {raw[:40]!r}") from None


def _est_tokens(messages, max_tokens) -> int:
    chars = sum(len(m["content"]) if isinstance(m["content"], str) else 2000 for m in messages)
    return chars // 4 + min(max_tokens, 600)  # realistic; 429s are still backed off


def _call_openai(provider, model, messages, schema, max_tokens):
    keys = load_keys()
    key = keys.get(PROVIDERS[provider]["key"])
    if not key:
        raise LLMError(f"no key for {provider}")
    if "qwen3" in model:  # Groq counts max_tokens toward its per-request size check on this model
        max_tokens = min(max_tokens, 950)  # qwen3.8 on_demand: 1000 output tokens per minute
    body = {"model": model, "messages": messages, "temperature": 0, "max_tokens": max_tokens}
    if provider != "gemini":  # Gemini's OpenAI endpoint rejects `seed`
        body["seed"] = 42
    if schema:
        body["response_format"] = {"type": "json_schema",
                                   "json_schema": {"name": "out", "schema": schema, "strict": False}}
    if provider == "groq" and "gpt-oss" in model:
        body["reasoning_effort"] = "low"
    if provider == "groq" and "qwen" in model:
        body["reasoning_effort"] = "none"
    if provider == "gemini" and all(isinstance(m["content"], str) for m in messages):
        body["reasoning_effort"] = "low"  # text-only calls: unbounded reasoning ate the output limit / timed out
    try:
        r = _post(PROVIDERS[provider]["url"], body, {"Authorization": f"Bearer {key}"})
    except urllib.error.HTTPError as e:
        msg = e.read()[:400].decode("utf-8", "replace")
        if e.code == 400 and schema and ("response_format" in msg or "json_schema" in msg or "reasoning" in msg):
            body["response_format"] = {"type": "json_object"}
            body.pop("reasoning_effort", None)
            body.pop("seed", None)
            r = _post(PROVIDERS[provider]["url"], body, {"Authorization": f"Bearer {key}"})
        else:
            raise LLMError(f"HTTP {e.code}: {msg}") from None
    if not isinstance(r, dict) or "choices" not in r:
        raise LLMError(f"{provider}: unexpected non-API response")
    text = r["choices"][0]["message"].get("content") or ""
    u = r.get("usage") or {}
    return text, int(u.get("prompt_tokens", 0)), int(u.get("completion_tokens", 0))


def _call_ollama(model, messages, schema, max_tokens):
    body = {"model": model, "messages": messages, "stream": False,
            "options": {"temperature": 0, "seed": 42, "num_ctx": 8192, "num_predict": max_tokens}}
    if schema:
        body["format"] = schema
    try:
        r = _post(PROVIDERS["ollama"]["url"], body, {}, timeout=600)
    except urllib.error.URLError as e:
        raise LLMError(f"ollama unreachable: {e}") from None
    return r["message"]["content"], int(r.get("prompt_eval_count", 0)), int(r.get("eval_count", 0))


_last_ollama_model: str | None = None


def unload_ollama(model: str) -> None:
    try:
        _post(OLLAMA_URL + "/api/generate", {"model": model, "keep_alive": 0}, {}, timeout=60)
    except Exception:
        pass


def parse_json(text: str):
    t = text.strip()
    if t.startswith("```"):
        t = t.strip("`")
        t = t[t.find("\n") + 1:] if "\n" in t else t
    start = min([i for i in (t.find("{"), t.find("[")) if i >= 0], default=-1)
    if start < 0:
        raise ValueError("no JSON found")
    return json.loads(t[start:t.rfind("}" if t[start] == "{" else "]") + 1])


def call_one(provider: str, model: str, messages: list[dict], schema: dict | None = None,
             max_tokens: int = 1500, use_cache: bool = True) -> LLMResult:
    global _last_ollama_model
    h = prompt_hash(provider, model, messages, schema)
    cpath = CACHE_DIR / f"{h}.json"
    if use_cache and cpath.exists():
        c = json.loads(cpath.read_text(encoding="utf-8"))
        return LLMResult(c["data"], c["text"], provider, model, c["tokens_in"], c["tokens_out"],
                         c["latency_ms"], True, h, [])
    est = _est_tokens(messages, max_tokens)
    if (provider, model) in EXHAUSTED:
        raise LLMError("model exhausted for today (daily cap hit)")
    if not QUOTA.allows(provider, model, est):
        raise LLMError("daily quota guard")
    QUOTA.pace(provider, model, est)
    t0 = time.time()
    if provider == "ollama":
        if _last_ollama_model and _last_ollama_model != model:
            unload_ollama(_last_ollama_model)
        _last_ollama_model = model
        text, tin, tout = _call_ollama(model, messages, schema, max_tokens)
    else:
        text, tin, tout = _call_openai(provider, model, messages, schema, max_tokens)
    lat = int((time.time() - t0) * 1000)
    QUOTA.record(provider, model, tin + tout)
    data = parse_json(text) if schema else None
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cpath.write_text(json.dumps({"provider": provider, "model": model, "messages": messages, "schema": schema,
                                 "text": text, "data": data, "tokens_in": tin, "tokens_out": tout,
                                 "latency_ms": lat, "created": datetime.now(timezone.utc).isoformat()},
                                ensure_ascii=False), encoding="utf-8")
    return LLMResult(data, text, provider, model, tin, tout, lat, False, h, [])


def rotated(step: str, k: int) -> list[tuple[str, str]]:
    """Rotate the leading Groq models of a chain so parallel workers use separate quota pools.
    qwen3.8 (1K output tokens/min) only leads for short outputs, so parse/write keep it last."""
    ch = CHAINS[step]
    g = [x for x in ch if x[0] == "groq" and "qwen3" not in x[1]]
    q = [x for x in ch if x[0] == "groq" and "qwen3" in x[1]]
    rest = [x for x in ch if x[0] != "groq"]
    k %= max(len(g), 1)
    return g[k:] + g[:k] + q + rest


def call_chain(step: str, messages: list[dict], schema: dict | None = None, max_tokens: int = 1500,
               validate=None, chain: list[tuple[str, str]] | None = None) -> LLMResult:
    """Try each (provider, model) in the chain; fall through on errors, 429s, quota or validation failure.

    `validate(data) -> str | None` returns an error message to trigger fallthrough. Every attempt is
    recorded in result.attempts (for traces). Cached results for any chain member are reused first.
    """
    chain = chain or CHAINS[step]
    attempts: list[dict] = []
    # Prefer any cached answer in the chain (reproducible reruns at $0).
    for p, m in chain:
        cpath = CACHE_DIR / f"{prompt_hash(p, m, messages, schema)}.json"
        if cpath.exists():
            r = call_one(p, m, messages, schema, max_tokens)
            if not validate or not validate(r.data):
                r.attempts = attempts
                return r
    for p, m in chain:
        for retry in range(3):
            try:
                r = call_one(p, m, messages, schema, max_tokens, use_cache=False)
            except LLMError as e:
                msg = str(e)
                attempts.append({"provider": p, "model": m, "error": msg[:200]})
                if "429" in msg and re.search(r"per day|\(TPD\)|\(RPD\)", msg):
                    EXHAUSTED.add((p, m))
                    break
                if "429" in msg and "too large" not in msg and retry < 2:
                    time.sleep(8 * (retry + 1))
                    continue
                break
            except (ValueError, json.JSONDecodeError, urllib.error.URLError, TimeoutError, KeyError) as e:
                attempts.append({"provider": p, "model": m, "error": f"{type(e).__name__}: {str(e)[:150]}"})
                break
            err = validate(r.data) if validate else None
            if err:
                attempts.append({"provider": p, "model": m, "error": f"validation: {err[:200]}",
                                 "tokens_in": r.tokens_in, "tokens_out": r.tokens_out})
                break
            r.attempts = attempts
            return r
    raise LLMError(f"all providers failed for {step}: {attempts[-3:]}")
