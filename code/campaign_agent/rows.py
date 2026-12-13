"""Assemble output.csv rows from engine facts (code-owned fields) + optional LLM text (SPEC §2 field ownership)."""
from __future__ import annotations

import json

from .allocate import Plan, num
from .data import Dataset, id_num
from .evidence import EvidenceBuilder, meets, round2

HEADER = ["case_id", "allocations_json", "unallocated_budget_usd", "decision_metrics_json",
          "creative_recommendations_json", "comparisons_json", "evidence_refs_json", "rationale"]


def cj(x) -> str:
    """Compact single-line JSON."""
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def decision_metrics(plan: Plan, req: dict) -> list[dict]:
    out = []
    lim = float(req["secondary_limit_pct"])
    op = req["secondary_operator"]
    for c in plan.candidates:
        if c.excluded_reason == "scope not eligible":
            continue
        ev = c.ev
        p_status = ev.outcome_status
        if req["objective"] == "max_confirmed_outcomes":
            pname, pval, punit = "confirmed_outcomes", ev.outcomes if p_status == "confirmed" else None, "count"
        elif req["objective"] == "net_value":
            pname, punit = "net_value_per_dollar", "ratio"
            pval = round2(c.score) if c.score is not None else None
        else:
            pname, punit = "cost_per_outcome", "USD"
            pval = round2(ev.cpo) if p_status == "confirmed" else None
        if p_status == "confirmed" and pval is None:
            p_status = "unavailable"
        s_status = ev.sec_status
        sval = round2(ev.sec_rate) if s_status == "confirmed" else None
        e = {
            "ad_variant_id": ev.ad_id,
            "scope": {"scope_id": ev.scope_id},
            "spend_usd": round2(ev.spend),
            "qualifying_outcomes": ev.outcomes if ev.outcome_status == "confirmed" else None,
            "primary": {"name": pname, "value": pval, "unit": punit, "status": p_status},
            "secondary": {"name": req["secondary_metric"], "value": sval, "unit": "percent", "status": s_status,
                          "operator": op, "limit": num(lim),
                          "meets_limit": meets(ev.sec_frac, op, req["secondary_limit_pct"]) if s_status == "confirmed" else None},
        }
        if c.projection:
            e["projection"] = c.projection
            e["primary"] = {"name": "projected_net_value", "value": c.projection["projected_net_value"],
                            "unit": "USD", "status": "projected"}
        if plan.scope_caps.get(ev.scope_id) is None:
            e["scope_cap"] = None
        if c.allocation <= 0:
            e["excluded_reason"] = c.excluded_reason or "not reached: budget, scope cap or ad limit exhausted"
        out.append(e)
    return out


def analyzed_comparisons(ds: Dataset, plan: Plan, req: dict) -> list[dict]:
    """Completed A/B tests touching this case's deliveries, reported by as_of. Numbers only; text is templated
    here and may be replaced by the LLM writer."""
    case_dels = {d for c in plan.candidates for d in c.ev.deliveries}
    comps = sorted({r["comparison_id"] for d in case_dels for r in ds.ab_by_delivery.get(d, [])}, key=id_num)
    eb = EvidenceBuilder(ds)
    out = []
    lim, op = float(req["secondary_limit_pct"]), req["secondary_operator"]
    for cid in comps:
        rows = [r for r in ds.ab_by_comparison[cid]]
        if not rows or min(r["reported_on"] for r in rows) > req["as_of"]:
            continue
        arms = sorted({r["arm_id"] for r in rows}, key=id_num)
        arm_res = []
        for a in arms:
            dels = [r["delivery_id"] for r in rows if r["arm_id"] == a]
            spend = sum(ds.deliveries[d]["spend_usd"] for d in dels)
            outc, pend, num_, den = 0, [], 0, 0
            sec_pend = False
            for d in dels:
                o = eb.pick_outcome(d, req["success_event"], req["as_of"])
                if o.status in ("confirmed", "partial_window"):
                    outc += o.report["count"]
                else:
                    pend.append(d)
                s = eb.pick_secondary(d, req["secondary_metric"], req["as_of"])
                if s.status == "confirmed":
                    num_ += s.report["numerator"]
                    den += s.report["denominator"]
                else:
                    sec_pend = True
            from fractions import Fraction
            rate_f = Fraction(100 * num_, den) if den and not sec_pend else None
            rate = float(rate_f) if rate_f is not None else None
            arm_res.append({
                "arm_id": a, "deliveries": dels, "ad_ids": sorted({ds.deliveries[d]["ad_id"] for d in dels}, key=id_num),
                "spend_usd": round2(spend), "qualifying_outcomes": None if pend else outc,
                "cost_per_outcome": round2(spend / outc) if outc and not pend else None,
                "secondary_rate_pct": round2(rate),
                "meets_limit": meets(rate_f, op, req["secondary_limit_pct"]) if rate_f is not None else None,
                "pending_deliveries": pend,
            })
        parts = []
        for ar in arm_res:
            cpo = f"${ar['cost_per_outcome']:.2f} per outcome" if ar["cost_per_outcome"] is not None else "primary pending/undefined"
            sec = f"{ar['secondary_rate_pct']:.2f}% {req['secondary_metric']}" if ar["secondary_rate_pct"] is not None else "secondary pending"
            parts.append(f"{ar['arm_id']} ({', '.join(ar['ad_ids'])}): {cpo}, {sec}")
        out.append({
            "status": "analyzed", "comparison_id": cid, "arms": arms,
            "varied": [rows[0]["changed_element"]], "held_fixed": [rows[0]["held_fixed"]],
            "arm_results": arm_res,
            "finding": "; ".join(parts) + f". Limit {op} {num(lim)}%.",
        })
    return out


def evidence_refs(ds: Dataset, plan: Plan, req: dict, comparisons: list[dict], creative: list[dict] | None = None) -> list[dict]:
    refs = [{"source_id": req["case_id"],
             "detail": f"Budget ${num(float(req['budget_usd']))}, objective {req['objective']}, cutoff {req['as_of']}, "
                       f"{req['secondary_metric']} {req['secondary_operator']} {req['secondary_limit_pct']}%."},
            {"source_id": req["campaign_id"], "detail": "Campaign brief: goal, qualifying outcome, budget and testing allowance."}]
    seen = {r["source_id"] for r in refs}

    def add(sid, detail):
        if sid and sid not in seen:
            seen.add(sid)
            refs.append({"source_id": sid, "detail": detail})

    for sid in sorted(plan.scope_caps, key=id_num):
        s = ds.scopes[sid]
        cap = "no scope-level cap" if s["max_spend_usd"] is None else f"cap ${num(s['max_spend_usd'])}"
        add(sid, f"{s['region'] or s['country']}, {s['audience']}: {'eligible' if s['eligible'] else 'not eligible'}, {cap}.")
    for c in plan.candidates:
        if c.excluded_reason == "scope not eligible":
            continue
        ev = c.ev
        for rid in ev.outcome_reports:
            add(rid, f"{ev.ad_id} in {ev.scope_id}: {req['success_event']} report used ({ev.outcome_status}).")
        for rid in ev.secondary_reports:
            add(rid, f"{ev.ad_id} in {ev.scope_id}: {req['secondary_metric']} report ({ev.sec_status}).")
        for t in ev.tagged:
            add(t["report_id"], f"{ev.ad_id} in {ev.scope_id}: not used ({', '.join(t['tags'])}).")
        for lid in c.ad_cap_sources:
            add(lid, f"{ev.ad_id} in {ev.scope_id}: ad limit ${num(c.ad_cap) if c.ad_cap is not None else 'n/a'}.")
    for ad, d in sorted((plan.clearance_details or {}).items(), key=lambda kv: id_num(kv[0])):
        sat = d.get("satisfies")
        if sat is False and not d.get("quote_verified"):
            sat = None
        verdict = {True: "satisfies", False: "fails", None: "could not be verified against"}[sat]
        q = f" Visible: \"{d['quote'][:120]}\"." if d.get("quote_verified") and d.get("quote") else ""
        add(ad, f"{ad} creative {verdict} the placement requirement.{q}")
        for src in d.get("requirement_sources") or []:
            if src != req["case_id"] and src in ds.all_ids:
                add(src, f"Placement requirement applied to {ad}.")
    for comp in comparisons:
        if comp.get("comparison_id"):
            add(comp["comparison_id"], f"Completed comparison of {', '.join(comp['arms'])}.")
            for ar in comp.get("arm_results", []):
                for d in ar["deliveries"]:
                    add(d, f"{ar['arm_id']} delivery ({', '.join(ar['ad_ids'])}).")
    for cr in creative or []:
        if cr.get("source_id"):
            kind = "video segment" if str(cr["source_id"]).startswith("video-segment") else "creative"
            add(cr["source_id"], f"{cr.get('ad_variant_id') or 'new creative'} {cr.get('element', '')}: {kind} detail "
                                 f"\"{str(cr.get('reference', ''))[:140]}\".".strip())
    return refs


def template_rationale(plan: Plan, req: dict) -> str:
    funded = ", ".join(f"{a['ad_variant_id']} in {a['scope']['scope_id']} ${a['allocation_usd']}" for a in plan.allocations)
    if funded:
        s = f"Fund {funded}, ranked by {req['objective']} among ads whose {req['secondary_metric']} is confirmed {req['secondary_operator']} {req['secondary_limit_pct']}% at the {req['as_of']} cutoff."
    else:
        s = f"No ad qualifies at the {req['as_of']} cutoff under the {req['secondary_metric']} limit and objective, so nothing is funded."
    if plan.unallocated:
        s += f" ${plan.unallocated} stays unallocated because caps, ad limits or evidence do not support more spend."
    return s


def build_row(ds: Dataset, plan: Plan, req: dict, llm_text: dict | None = None,
              extra_comparisons: list[dict] | None = None, creative_recs: list[dict] | None = None) -> dict:
    comps = analyzed_comparisons(ds, plan, req) + (extra_comparisons or [])
    llm_text = llm_text or {}
    for comp in comps:
        t = (llm_text.get("comparisons") or {}).get(comp.get("comparison_id") or comp.get("key", ""))
        if t:
            comp.update({k: v for k, v in t.items() if k in ("finding", "decision_rule")})
        comp.pop("key", None)
    return {
        "case_id": req["case_id"],
        "allocations_json": cj(plan.allocations),
        "unallocated_budget_usd": str(plan.unallocated),
        "decision_metrics_json": cj(decision_metrics(plan, req)),
        "creative_recommendations_json": cj(creative_recs or []),
        "comparisons_json": cj(comps),
        "evidence_refs_json": cj(evidence_refs(ds, plan, req, comps, creative_recs)),
        "rationale": llm_text.get("rationale") or template_rationale(plan, req),
    }
