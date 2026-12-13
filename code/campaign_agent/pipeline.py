"""Per-case pipeline: parse -> retrieve/tag -> decide -> write -> verify (SPEC §2), with JSONL traces."""
from __future__ import annotations

import csv
import hashlib
import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .allocate import build_plan
from .config import CODE_DIR
from .data import Dataset
from .rows import HEADER, build_row
from .testplan import feasibility, wants_test
from .verify import verify_row
from .writer import best_segment, facts, facts_hash, ungrounded_numbers, well_formed

TRACE_DIR = CODE_DIR / "evaluation" / "traces"


class Tracer:
    def __init__(self, run_id: str, case_id: str):
        self.run_id, self.case_id = run_id, case_id
        self.lines: list[dict] = []

    def log(self, step: str, **kw) -> None:
        self.lines.append({"run_id": self.run_id, "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                           "case_id": self.case_id, "step": step, **kw})

    def log_llm(self, step: str, r, **kw) -> None:
        for a in r.attempts:
            self.log(step + ":fallthrough", provider=a["provider"], model=a["model"], reason=a["error"],
                     tokens_in=a.get("tokens_in", 0), tokens_out=a.get("tokens_out", 0))
        self.log(step, provider=r.provider, model=r.model, tokens_in=r.tokens_in, tokens_out=r.tokens_out,
                 latency_ms=r.latency_ms, cache_hit=r.cache_hit, prompt_hash=r.prompt_hash, **kw)

    def write(self) -> None:
        TRACE_DIR.mkdir(parents=True, exist_ok=True)
        with open(TRACE_DIR / f"{self.case_id}.jsonl", "w", encoding="utf-8", newline="\n") as f:
            for ln in self.lines:
                f.write(json.dumps(ln, ensure_ascii=False) + "\n")


def run_case(ds: Dataset, req: dict, run_id: str, ctx: dict) -> tuple[dict, list[str]]:
    tr = Tracer(run_id, req["case_id"])
    t0 = time.time()
    inputs_hash = hashlib.sha256(json.dumps(req, sort_keys=True).encode()).hexdigest()[:16]
    slots = ctx.get("slots", {}).get(req["case_id"], {})
    pm = slots.get("_meta") or {}
    tr.log("parse", inputs_hash=inputs_hash, source="llm" if pm.get("model") else "none", family=slots.get("_family"),
           llm={k: pm.get(k) for k in ("provider", "model", "tokens_in", "tokens_out", "latency_ms", "cache_hit",
                                       "prompt_hash", "batch_size", "attempts")} if pm else None,
           slots={k: v for k, v in slots.items() if not k.startswith("_") and v not in (None, [], {})})
    plan = build_plan(ds, req, slots, ctx.get("def_labels"), ctx.get("reason_labels"),
                      ctx.get("clearance", {}).get(req["case_id"]))
    retrieved = sorted({x for c in plan.candidates for x in c.ev.deliveries + c.ev.outcome_reports
                        + c.ev.secondary_reports + c.ad_cap_sources})
    tr.log("retrieve", scopes=sorted(plan.scope_caps), ineligible=plan.ineligible_scopes,
           source_ids_retrieved=retrieved, tagged=[t for c in plan.candidates for t in c.ev.tagged])
    tr.log("decide", allocations=plan.allocations, unallocated=plan.unallocated,
           excluded={f"{c.ev.ad_id}/{c.ev.scope_id}": c.excluded_reason for c in plan.candidates if c.excluded_reason},
           flags=[f for c in plan.candidates for f in c.flags])
    w = ctx.get("writer", {}).get(req["case_id"]) or {}
    wf = facts(ds, plan, req, slots, ctx.get("clearance", {}).get(req["case_id"]))
    stale = bool(w) and w.get("_facts_hash") != facts_hash(wf)
    if stale:  # plan changed since the text was written: fall back to templated text rather than mismatch
        tr.log("write:stale", reason="writer facts hash differs from current plan; using template text")
        w = {}
    elif w and well_formed(w):
        tr.log("write:malformed", reason=well_formed(w) + "; using template text")
        w = {}
    elif w and ungrounded_numbers(w.get("rationale"), wf):
        tr.log("write:ungrounded", numbers=ungrounded_numbers(w.get("rationale"), wf),
               reason="rationale states numbers absent from the engine facts; using template text")
        w = {}
    llm_text = {"rationale": w.get("rationale"),
                "comparisons": {f.get("comparison_id"): {"finding": f.get("finding")}
                                for f in (w.get("comparison_findings") or []) if f.get("finding")}}
    proposed = []
    if wants_test(req, slots):
        pt = w.get("proposed_test") if isinstance(w.get("proposed_test"), dict) else {}
        fz = feasibility(req, slots, plan, ds.briefs.get(req["campaign_id"], ""))
        proposed.append({
            "status": "proposed", "comparison_id": None,
            "arms": pt.get("arms") or ["current creative", "edited creative"],
            "varied": pt.get("varied") or ["one creative element"],
            "held_fixed": pt.get("held_fixed") or ["audience", "placement", "offer", "CTA", "spend per arm"],
            "decision_rule": pt.get("decision_rule") or (
                f"Switch only if the edited arm improves {req['objective'].replace('_', ' ')} and keeps "
                f"{req['secondary_metric']} {req['secondary_operator']} {req['secondary_limit_pct']}% after both arms settle."),
            **fz})
    creative = []
    seg = best_segment(ds, [a["ad_variant_id"] for a in plan.allocations], set(plan.scope_caps), req["as_of"])
    cr = w.get("creative") if isinstance(w.get("creative"), dict) else {}
    if cr.get("proposed_change") and cr.get("ad_variant_id") in ds.ads:
        rec = {"ad_variant_id": cr["ad_variant_id"], "element": cr.get("element") or "creative",
               "proposed_change": cr["proposed_change"], "reason": cr.get("reason")}
        if seg and seg["ad_id"] == cr["ad_variant_id"]:
            rec["reference"] = seg["window"]
            rec["source_id"] = seg["segment_id"]
        creative.append(rec)
    elif seg:
        creative.append({"ad_variant_id": seg["ad_id"], "element": "video segment",
                         "proposed_change": f"Keep the {seg['window']} segment and test opening with it.",
                         "reference": seg["window"], "source_id": seg["segment_id"],
                         "reason": f"{seg['cta_clicks']} CTA clicks from {seg['playbacks_at_start']} playbacks, the best CTA rate among this ad's measured segments."})
    row = build_row(ds, plan, req, llm_text, proposed, creative)
    tr.log("write", source="llm" if w else "template",
           llm={k: w["_meta"].get(k) for k in ("provider", "model", "tokens_in", "tokens_out", "latency_ms",
                                              "cache_hit", "prompt_hash", "batch_size")} if w.get("_meta") else None)
    errs = verify_row(ds, plan, req, row)
    cited = [r["source_id"] for r in json.loads(row["evidence_refs_json"])]
    tr.log("verify", ok=not errs, errors=errs, source_ids_cited=cited, elapsed_ms=int((time.time() - t0) * 1000))
    tr.write()
    return row, errs


def run_all(ds: Dataset, requests: list[dict], out_path: Path, ctx: dict | None = None) -> dict:
    ctx = ctx or {}
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:6]
    rows, failures = [], {}
    for req in requests:
        row, errs = run_case(ds, req, run_id, ctx)
        rows.append(row)
        if errs:
            failures[req["case_id"]] = errs
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=HEADER, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return {"run_id": run_id, "rows": len(rows), "verifier_failures": failures}
