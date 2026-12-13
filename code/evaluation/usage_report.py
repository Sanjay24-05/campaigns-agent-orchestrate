"""Build evaluation/usage_report.md for the run that produced output.csv.

Counts every model call behind the submitted output once (by prompt hash), whether served live or replayed from
cache in the final run: labels, parse, clearance, writer (from code/cache/llm), media (traces/_media.jsonl) and the
evaluator's LLM judge (judge_usage.json). Failed fallthrough attempts are listed separately when they reported tokens.
Cost: actual $0 (free tiers + local). A list-price-equivalent estimate is shown for reference.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODE = HERE.parent
# USD per 1M tokens (input, output): reference list prices used only for the "equivalent" estimate.
LIST_PRICE = {
    "openai/gpt-oss-20b": (0.10, 0.50), "openai/gpt-oss-120b": (0.15, 0.75), "qwen/qwen3.8-27b": (0.29, 0.59),
    "openai/gpt-4o-mini": (0.15, 0.60), "gemini-4-hydrogen": (0.10, 0.40), "qwen2.5:7b": (0.0, 0.0),
    "qwen2.5vl:7b": (0.0, 0.0),
}


def main(n_requests: int = 500, run_id: str | None = None) -> int:
    calls: dict[str, dict] = {}       # prompt_hash -> call
    step_of: dict[str, str] = {}
    failed = []

    def add(step, meta):
        h = meta.get("prompt_hash")
        if h and h not in calls:
            calls[h] = {"provider": meta.get("provider"), "model": meta.get("model"),
                        "tokens_in": meta.get("tokens_in", 0), "tokens_out": meta.get("tokens_out", 0)}
            step_of[h] = step
        for a in meta.get("attempts") or []:
            failed.append({"step": step, **a})

    for name, step in (("slots.json", "parse"), ("writer.json", "write"), ("clearance.json", "clearance")):
        p = CODE / "cache" / name
        if p.exists():
            for v in json.loads(p.read_text(encoding="utf-8")).values():
                if isinstance(v, dict) and v.get("_meta"):
                    add(step, v["_meta"])
    # Label calls: cache files whose system prompt is the labeller's.
    for f in (CODE / "cache" / "llm").glob("*.json"):
        c = json.loads(f.read_text(encoding="utf-8"))
        sysmsg = c["messages"][0]["content"] if c.get("messages") else ""
        if sysmsg.startswith("You label "):
            add("labels", {"prompt_hash": f.stem, "provider": c["provider"], "model": c["model"],
                           "tokens_in": c["tokens_in"], "tokens_out": c["tokens_out"]})
    mt = HERE / "traces" / "_media.jsonl"
    if mt.exists():
        for i, ln in enumerate(mt.read_text(encoding="utf-8").splitlines()):
            m = json.loads(ln)
            if m.get("step") == "ocr" or not m.get("model"):
                continue  # local OCR lines: no model call
            add("media", {"prompt_hash": f"media-{i}", **m})
    # Judge: per-case cache files carry that case's share of its batch call; one batch = one latency value.
    groups = defaultdict(lambda: {"tokens_in": 0, "tokens_out": 0})
    for f in (HERE / "judge_cache").glob("case_*.json"):
        u = json.loads(f.read_text(encoding="utf-8")).get("usage") or {}
        g = groups[(u.get("provider"), u.get("model"), u.get("latency_ms"))]
        g["tokens_in"] += u.get("tokens_in", 0)
        g["tokens_out"] += u.get("tokens_out", 0)
    for i, ((prov, model, _), g) in enumerate(sorted(groups.items(), key=str)):
        if not model:
            continue
        add("judge (evaluator)", {"prompt_hash": f"judge-{i}", "provider": prov, "model": model, **g})

    lp = CODE / "cache" / "quota_usage.json"
    ledger = json.loads(lp.read_text(encoding="utf-8")) if lp.exists() else {}
    agg = defaultdict(lambda: {"calls": 0, "in": 0, "out": 0})
    for h, c in calls.items():
        for key in ((step_of[h], c["provider"], c["model"]), ("ALL", c["provider"], c["model"])):
            agg[key]["calls"] += 1
            agg[key]["in"] += c["tokens_in"] or 0
            agg[key]["out"] += c["tokens_out"] or 0
    tot_in = sum(v["in"] for k, v in agg.items() if k[0] == "ALL")
    tot_out = sum(v["out"] for k, v in agg.items() if k[0] == "ALL")
    tot_calls = sum(v["calls"] for k, v in agg.items() if k[0] == "ALL")

    def eq(model, i, o):
        pi, po = LIST_PRICE.get(model, (0, 0))
        return i / 1e6 * pi + o / 1e6 * po

    eq_total = sum(eq(k[2], v["in"], v["out"]) for k, v in agg.items() if k[0] == "ALL")
    L = ["# Token usage and cost report", "",
         f"Run: {run_id or 'final full-dataset run'} · requests: {n_requests}", "",
         "All calls ran on free tiers (Groq, Gemini) or locally (Ollama): **actual cost $0.00**.",
         "The list-price-equivalent column uses public pay-as-you-go prices for reference only.", "",
         "## Per model", "", "| provider | model | calls | input tokens | output tokens | total tokens | list-price equiv. USD |",
         "|---|---|---|---|---|---|---|"]
    for k, v in sorted(agg.items(), key=lambda kv: tuple(str(x) for x in kv[0])):
        if k[0] == "ALL":
            L.append(f"| {k[1]} | {k[2]} | {v['calls']} | {v['in']:,} | {v['out']:,} | {v['in'] + v['out']:,} | {eq(k[2], v['in'], v['out']):.4f} |")
    L += [f"| **total** | | **{tot_calls}** | **{tot_in:,}** | **{tot_out:,}** | **{tot_in + tot_out:,}** | **{eq_total:.4f}** |", "",
          "## Per pipeline step", "", "| step | provider | model | calls | input | output |", "|---|---|---|---|---|---|"]
    for k, v in sorted(agg.items(), key=lambda kv: tuple(str(x) for x in kv[0])):
        if k[0] != "ALL":
            L.append(f"| {k[0]} | {k[1]} | {k[2]} | {v['calls']} | {v['in']:,} | {v['out']:,} |")
    L += ["", "## Averages", "",
          f"- Total tokens: {tot_in + tot_out:,} ({tot_in:,} input, {tot_out:,} output) over {tot_calls} model calls.",
          f"- Average tokens per request: {(tot_in + tot_out) / n_requests:,.1f}; calls per request: {tot_calls / n_requests:.2f}.",
          f"- Estimated total cost: $0.00 actual; list-price equivalent ${eq_total:.4f}.",
          f"- Estimated cost per request: $0.00 actual; list-price equivalent ${eq_total / n_requests:.6f}.", "",
          "## All attempts today (client quota ledger)", "",
          "The tables above count the calls whose outputs the submitted run uses. The client's own ledger "
          "(`code/cache/quota_usage.json`, every request it sent, including superseded writer passes, retries and "
          "refused requests) shows the full spend:", "",
          "| provider | model | requests | tokens (estimated in + actual out) |", "|---|---|---|---|",
          *[f"| {k.split('|')[0]} | {k.split('|')[1]} | {v.get('requests', 0)} | {v.get('tokens', 0):,} |"
            for day in sorted(ledger) for k, v in sorted(ledger[day].items()) if v.get("requests")],
          "", "The ledger covers the agent's client; the evaluator's judge calls are counted from `evaluation/judge_cache/`. "
          "OCR (`campaign_agent/ocr.py`, RapidOCR on CPU, 28 videos) makes no model-API calls and is not counted as tokens.", "",
          "## Notes", "",
          "- Batched calls (parse 5 cases, writer 1–5, clearance 1–3, media 5–6 assets, judge 10) are counted once.",
          "- Reruns replay the prompt-hash cache in `code/cache/llm/` at $0; tokens above are the original live counts.",
          f"- Fallthrough attempts (429s, validation failures, unreachable providers): {len(failed)}; their token use is "
          "included only when the provider returned a response (validation failures).",
          "- The evaluator's deterministic checks use no model calls; its LLM judge is listed as its own step."]
    (HERE / "usage_report.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
    print(f"calls={tot_calls} tokens={tot_in + tot_out} equiv=${eq_total:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 500, sys.argv[2] if len(sys.argv) > 2 else None))
