"""LLM judge for the evaluator (WARN-only). Checks that rationale / findings claims are supported by the row's own
structured fields. Independent of the agent: talks to providers directly with its own small client.
Chain: Gemini (if quota left) -> Groq gpt-oss-20b -> Groq qwen3.8-27b. Cached in code/evaluation/judge_cache/.
"""
from __future__ import annotations

import hashlib
import json
import sys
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
Return JSON: {"cases":[{"case_id":"...","issues":["..."]}]} with an empty list when the narrative is consistent."""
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
    elif "qwen3" in model:
        body["reasoning_effort"] = "none"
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


def _payload(r: dict, row: dict) -> dict:
    return {"case_id": r["case_id"], "budget": r["budget_usd"], "objective": r["objective"],
            "secondary": f"{r['secondary_metric']} {r['secondary_operator']} {r['secondary_limit_pct']}%",
            "allocations": json.loads(row["allocations_json"]), "unallocated": row["unallocated_budget_usd"],
            "metrics": [{k: e.get(k) for k in ("ad_variant_id", "scope", "primary", "secondary")}
                        for e in json.loads(row["decision_metrics_json"])][:8],
            "findings": [c.get("finding") or c.get("decision_rule") for c in json.loads(row["comparisons_json"])],
            "rationale": row["rationale"]}


def judge_cases(reqs: list[dict], out_rows: dict, batch: int = 10, deadline: float | None = None) -> dict[str, list[str]]:
    """Per-case cache (key = system prompt + that case's payload), so unchanged cases are not re-judged."""
    import os
    keys = _keys()
    CACHE.mkdir(exist_ok=True)
    chain = CHAIN + [OLLAMA]
    only = os.environ.get("JUDGE_MODELS")  # e.g. "qwen/qwen3.8-27b" to pre-judge on one pool
    if only:
        chain = [c for c in chain if c[1] in only.split(",")]
    res: dict[str, list[str]] = {}
    todo = []
    for r in reqs:
        if r["case_id"] not in out_rows:
            continue
        pl = _payload(r, out_rows[r["case_id"]])
        cp = CACHE / ("case_" + hashlib.sha256(json.dumps([SYSTEM, pl], sort_keys=True).encode()).hexdigest() + ".json")
        c = json.loads(cp.read_text(encoding="utf-8")) if cp.exists() else None
        if c and only and c["usage"]["model"] not in only.split(","):
            c = None  # verdict from a model outside the requested set (e.g. the 7B writer model): judge again
        if c:
            JUDGED.append(r["case_id"])
            if c.get("issues"):
                res[r["case_id"]] = c["issues"]
            USAGE.append({**c["usage"], "cache_hit": True, "cases": 1})
        else:
            todo.append((r["case_id"], pl, cp))
    for i in range(0, len(todo), batch):
        if deadline and time.time() > deadline:
            break
        chunk = todo[i:i + batch]
        msgs = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": json.dumps([pl for _, pl, _ in chunk], ensure_ascii=False, separators=(",", ":"))}]
        data = None
        for url, model, kname in chain:
            if kname and not keys.get(kname):
                continue
            try:
                if kname is None:
                    data, tin, tout, lat = _call_ollama(model, msgs)
                    prov = "ollama"
                else:
                    for attempt in range(4):  # back off on rate limits instead of skipping the batch
                        try:
                            data, tin, tout, lat = _call(url, model, keys[kname], msgs)
                            break
                        except urllib.error.HTTPError as he:
                            if he.code != 429 or attempt == 3:
                                raise
                            time.sleep(20 * (attempt + 1))
                        except OSError:  # dropped connection / timeout
                            if attempt == 3:
                                raise
                            time.sleep(5 * (attempt + 1))
                    prov = "groq"
                if not isinstance(data, dict) or not isinstance(data.get("cases"), list):
                    raise ValueError("judge output without cases list")
                u = {"provider": prov, "model": model, "tokens_in": tin, "tokens_out": tout, "latency_ms": lat}
                USAGE.append({**u, "cache_hit": False, "cases": len(chunk)})
                break
            except (OSError, ValueError, KeyError):  # OSError covers URLError, timeouts and resets
                data = None
                time.sleep(3)
                continue
        if data is None:
            continue
        got = {c.get("case_id"): c for c in data.get("cases", []) if isinstance(c, dict)}
        share = {"provider": u["provider"], "model": u["model"], "tokens_in": u["tokens_in"] // len(chunk),
                 "tokens_out": u["tokens_out"] // len(chunk), "latency_ms": u["latency_ms"]}
        for cid, _, cp in chunk:
            if cid not in got:  # the model skipped this case: leave it unjudged instead of recording "no issues"
                continue
            issues = [re.sub(r"\s+", " ", str(x))[:160] for x in (got.get(cid, {}).get("issues") or [])[:3]]
            cp.write_text(json.dumps({"issues": issues, "usage": share}), encoding="utf-8", newline="\n")
            JUDGED.append(cid)
            if issues:
                res[cid] = issues
        print(f"judged {len(JUDGED)} cases", file=sys.stderr, flush=True)
    (HERE / "judge_usage.json").write_text(json.dumps(USAGE, indent=1), encoding="utf-8", newline="\n")
    return res
