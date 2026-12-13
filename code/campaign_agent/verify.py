"""Agent-side verifier (SPEC §2 step 5). Returns a list of problems for a row; empty = pass.

The independent evaluator (code/evaluation/main.py) re-implements its checks from raw sqlite instead.
"""
from __future__ import annotations

import json
import re

from .allocate import Plan
from .data import Dataset

ID_RE = re.compile(r"^(case|campaign|scope|ad|delivery|outcome-report|secondary-report|ad-limit|ab-test|arm|video-segment)_\d+$")


def verify_row(ds: Dataset, plan: Plan, req: dict, row: dict) -> list[str]:
    errs: list[str] = []
    parsed = {}
    for k, v in row.items():
        if k.endswith("_json"):
            try:
                x = json.loads(v)
            except json.JSONDecodeError as e:
                errs.append(f"{k}: invalid JSON ({e})")
                continue
            if not isinstance(x, list) or any(not isinstance(i, dict) for i in x):
                errs.append(f"{k}: not an array of objects")
            if "\n" in v:
                errs.append(f"{k}: not single-line")
            parsed[k] = x
    allocs = parsed.get("allocations_json", [])
    budget = float(req["budget_usd"])
    total = 0.0
    scope_sum: dict[str, float] = {}
    cand = {(c.ev.ad_id, c.ev.scope_id): c for c in plan.candidates}
    for a in allocs:
        sid, ad, usd = a["scope"]["scope_id"], a["ad_variant_id"], float(a["allocation_usd"])
        total += usd
        scope_sum[sid] = scope_sum.get(sid, 0.0) + usd
        s = ds.scopes.get(sid)
        if not s or s["case_id"] != req["case_id"]:
            errs.append(f"allocation scope {sid} not in case")
            continue
        if not s["eligible"]:
            errs.append(f"allocation to ineligible scope {sid}")
        c = cand.get((ad, sid))
        if not c or c.excluded_reason:
            errs.append(f"allocation to excluded/unknown pair {ad}/{sid}")
        elif c.ad_cap is not None and usd > c.ad_cap + 0.005:
            errs.append(f"{ad}/{sid} ${usd} exceeds ad limit ${c.ad_cap:.2f}")
        if usd <= 0:
            errs.append(f"non-positive allocation {ad}/{sid}")
    for sid, used in scope_sum.items():
        cap = ds.scopes[sid]["max_spend_usd"] if sid in ds.scopes else None
        if cap is not None and used > cap + 0.005:
            errs.append(f"scope {sid} ${used} exceeds cap ${cap}")
    unalloc = float(row["unallocated_budget_usd"])
    if abs(total + unalloc - budget) > 0.01:
        errs.append(f"budget does not reconcile: {total} + {unalloc} != {budget}")
    if unalloc < -0.005:
        errs.append("negative unallocated")
    for e in parsed.get("decision_metrics_json", []):
        sec = e.get("secondary", {})
        if sec.get("status") != "confirmed" and sec.get("meets_limit") is not None:
            errs.append(f"meets_limit set on non-confirmed secondary for {e.get('ad_variant_id')}")
    # Every cited ID must exist.
    cited = [r.get("source_id") for r in parsed.get("evidence_refs_json", [])]
    for comp in parsed.get("comparisons_json", []):
        if comp.get("comparison_id"):
            cited.append(comp["comparison_id"])
    refs_ids = {r.get("source_id") for r in parsed.get("evidence_refs_json", [])}
    for cr in parsed.get("creative_recommendations_json", []):
        if cr.get("source_id"):
            cited.append(cr["source_id"])
        if not cr.get("reference") or not cr.get("source_id"):
            errs.append(f"creative recommendation without reference/source_id ({cr.get('ad_variant_id')})")
        elif cr["source_id"] not in refs_ids:
            errs.append(f"creative source {cr['source_id']} not in evidence_refs_json")
    for sid in cited:
        if sid not in ds.all_ids and sid != req["case_id"]:
            errs.append(f"cited ID does not exist: {sid}")
    if not row.get("rationale", "").strip():
        errs.append("empty rationale")
    return errs
