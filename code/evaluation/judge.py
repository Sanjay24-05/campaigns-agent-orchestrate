"""LLM judge for the evaluator (WARN-only). Checks that rationale / findings claims are supported by the row's own
structured fields. Independent of the agent: talks to providers directly with its own small client.
Chain: Gemini (if quota left) -> Groq gpt-oss-20b -> Groq qwen3.8-27b. Cached in code/evaluation/judge_cache/.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = HERE / "judge_cache"
UA = "campaign-evaluator/0.1"
CHAIN = [("https://api.groq.com/openai/v1/chat/completions", "openai/gpt-oss-20b", "groq_api_key"),
         ("https://api.groq.com/openai/v1/chat/completions", "openai/gpt-oss-120b", "groq_api_key"),
         ("https://api.groq.com/openai/v1/chat/completions", "qwen/qwen3.8-27b", "groq_api_key")]
SYSTEM = """You audit marketing budget plans. For each case you get the plan's structured fields and its narrative
(rationale, comparison findings). List narrative claims that contradict or are not supported by the structured
fields (wrong amounts, wrong ads/scopes, metric values that differ, a limit said to pass that fails, etc.).
Return {"cases":[{"case_id":"...","issues":["..."]}]} with an empty list when the narrative is consistent."""
USAGE: list[dict] = []


def _keys() -> dict:
    out = {}
    env = HERE.parent / ".env"
    if env.exists():
        for ln in env.read_text(encoding="utf-8").splitlines():
            if "=" in ln and not ln.strip().startswith("#"):
                k, v = ln.split("=", 1)
                out[k.strip().lower()] = v.strip().strip('"').strip("'")
    out.update({k.lower(): v for k, v in os.environ.items() if k.lower().endswith("_api_key")})
    return out


def _call(url, model, key, msgs):
    body = {"model": model, "messages": msgs, "temperature": 0,
            "max_tokens": 900 if "qwen3" in model else 1500,  # qwen3.8 on Groq: 1K output tokens/min
            "response_format": {"type": "json_object"}}
    if "gpt-oss" in model:
        body["reasoning_effort"] = "low"
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={
        "Content-Type": "application/json", "User-Agent": UA, "Authorization": f"Bearer {key}"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=180) as r:
        resp = json.loads(r.read())
    u = resp.get("usage", {})
    txt = resp["choices"][0]["message"]["content"]
    return json.loads(txt[txt.find("{"):txt.rfind("}") + 1]), u.get("prompt_tokens", 0), u.get("completion_tokens", 0), \
        int((time.time() - t0) * 1000)


OLLAMA = ("http://localhost:11434/api/chat", "qwen2.5:7b", None)  # local fallback, no key


def _call_ollama(model, msgs):
    body = {"model": model, "messages": msgs, "stream": False, "format": "json",
            "options": {"temperature": 0, "seed": 42, "num_ctx": 8192}}
    req = urllib.request.Request(OLLAMA[0], data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=600) as r:
        resp = json.loads(r.read())
    return (json.loads(resp["message"]["content"]), int(resp.get("prompt_eval_count", 0)),
            int(resp.get("eval_count", 0)), int((time.time() - t0) * 1000))


JUDGED: list[str] = []


def judge_cases(reqs: list[dict], out_rows: dict, batch: int = 10, deadline: float | None = None) -> dict[str, list[str]]:
    keys = _keys()
    CACHE.mkdir(exist_ok=True)
    res: dict[str, list[str]] = {}
    for i in range(0, len(reqs), batch):
        if deadline and time.time() > deadline:
            break
        chunk = [r for r in reqs[i:i + batch] if r["case_id"] in out_rows]
        payload = []
        for r in chunk:
            row = out_rows[r["case_id"]]
            payload.append({"case_id": r["case_id"], "budget": r["budget_usd"], "objective": r["objective"],
                            "secondary": f"{r['secondary_metric']} {r['secondary_operator']} {r['secondary_limit_pct']}%",
                            "allocations": json.loads(row["allocations_json"]),
                            "unallocated": row["unallocated_budget_usd"],
                            "metrics": [{k: e.get(k) for k in ("ad_variant_id", "scope", "primary", "secondary")}
                                        for e in json.loads(row["decision_metrics_json"])][:8],
                            "findings": [c.get("finding") or c.get("decision_rule") for c in json.loads(row["comparisons_json"])],
                            "rationale": row["rationale"]})
        msgs = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False, separators=(",", ":"))}]
        h = hashlib.sha256(json.dumps(msgs, sort_keys=True).encode()).hexdigest()
        cp = CACHE / f"{h}.json"
        data = None
        if cp.exists():
            c = json.loads(cp.read_text(encoding="utf-8"))
            data = c["data"]
            USAGE.append({**c["usage"], "cache_hit": True})
        else:
            for url, model, kname in CHAIN + [OLLAMA]:
                if kname and not keys.get(kname):
                    continue
                try:
                    if kname is None:
                        data, tin, tout, lat = _call_ollama(model, msgs)
                        prov = "ollama"
                    else:
                        data, tin, tout, lat = _call(url, model, keys[kname], msgs)
                        prov = "groq"
                    if not isinstance(data, dict) or not isinstance(data.get("cases"), list):
                        raise ValueError("judge output without cases list")
                    u = {"provider": prov, "model": model, "tokens_in": tin, "tokens_out": tout, "latency_ms": lat}
                    USAGE.append({**u, "cache_hit": False})
                    cp.write_text(json.dumps({"data": data, "usage": u}), encoding="utf-8", newline="\n")
                    break
                except (urllib.error.URLError, ValueError, KeyError, TimeoutError) as e:
                    time.sleep(5)
                    continue
        if data is not None:
            JUDGED.extend(r["case_id"] for r in chunk)
        for c in (data or {}).get("cases", []):
            if c.get("case_id") in out_rows and c.get("issues"):
                res[c["case_id"]] = [re.sub(r"\s+", " ", str(x))[:160] for x in c["issues"][:3]]
    (HERE / "judge_usage.json").write_text(json.dumps(USAGE, indent=1), encoding="utf-8", newline="\n")
    return res
