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
from .writer import best_segment, facts, facts_hash, media_desc, ungrounded_numbers, well_formed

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


def _norm(t: str) -> str:
    import re
    return re.sub(r"[^a-z0-9%$.]+", " ", (t or "").lower()).strip()


def _ref_ok(ds: Dataset, ref: str | None, sid: str | None, seg: dict | None, wf: dict) -> bool:
    """A creative reference must be checkable against its cited source (SPEC 3.10)."""
    if not ref or not sid or sid not in ds.all_ids:
        return False
    if seg and sid == seg["segment_id"]:
        return _norm(ref) == _norm(seg["window"])
    peer = wf.get("peer") or {}
    texts = []
    if sid in ds.ads:
        a = ds.ads[sid]
        md = media_desc(ds, sid) or {}
        texts = [a.get("ad_copy") or "", a.get("cta") or "", md.get("summary") or ""] + \
                [t.get("text") or "" for t in md.get("visible_text") or []]
    elif sid == peer.get("delivery_id"):
        texts = [peer.get("copy") or "", peer.get("cta") or "", peer.get("visible") or ""] + peer.get("on_image_text", [])
    r = _norm(ref)
    if any(r and r in _norm(t) for t in texts):
        return True  # verbatim copy / CTA / on-image text
    words = {w for w in r.split() if len(w) > 3}
    pool = set(" ".join(_norm(t) for t in texts).split())
    return bool(words) and len(words & pool) / len(words) >= 0.6  # image detail paraphrasing the description


def creative_rec(ds: Dataset, plan, cr: dict, seg: dict | None, wf: dict) -> dict | None:
    """Writer's keep/edit/make suggestion with a verified reference; code falls back to a checkable one."""
    case_ads = set(wf.get("ads") or {})
    if cr.get("ad_variant_id") is None and not wf.get("wants_new_creative") and cr.get("source_id") in case_ads:
        cr = dict(cr, ad_variant_id=cr["source_id"])  # edit of an existing case ad mislabelled as new
    if cr.get("ad_variant_id") is not None and cr.get("ad_variant_id") not in case_ads and cr.get("ad_variant_id") in ds.ads \
            and ds.ads[cr["ad_variant_id"]].get("ad_source") == "peer":
        cr = dict(cr, ad_variant_id=None) if wf.get("wants_new_creative") else cr
    new_idea = cr.get("ad_variant_id") is None and wf.get("wants_new_creative") and cr.get("proposed_change")
    if not (cr.get("proposed_change") and (cr.get("ad_variant_id") in ds.ads or new_idea)):
        if not seg:
            return None
        return {"ad_variant_id": seg["ad_id"], "element": "video segment",
                "proposed_change": f"Keep the {seg['window']} segment and test opening with it.",
                "reference": seg["window"], "source_id": seg["segment_id"],
                "reason": f"{seg['cta_clicks']} CTA clicks from {seg['playbacks_at_start']} playbacks, the best CTA rate "
                          f"among this ad's measured segments; a test decides whether it earns budget."}
    rec = {"ad_variant_id": cr.get("ad_variant_id"), "element": cr.get("element") or "creative",
           "proposed_change": cr["proposed_change"], "reason": cr.get("reason")}
    ref, sid = cr.get("reference"), cr.get("source_id")
    if sid == wf.get("peer", {}).get("peer_ad"):
        sid = sid  # peer ad id is a valid ads-table id
    if _ref_ok(ds, ref, sid, seg, wf):
        rec["reference"], rec["source_id"] = ref, sid
        return rec
    rec["_ref_fallback"] = True
    ad = rec["ad_variant_id"]
    el = (rec["element"] or "").lower()
    if seg and (ad is None or seg["ad_id"] == ad) and any(k in el for k in ("video", "opening", "segment", "shot", "scene")):
        rec["reference"], rec["source_id"] = seg["window"], seg["segment_id"]
    elif ad in ds.ads and "cta" in el and ds.ads[ad].get("cta"):
        rec["reference"], rec["source_id"] = ds.ads[ad]["cta"], ad
    elif ad in ds.ads and ds.ads[ad].get("ad_copy"):
        import re
        first = re.split(r"(?<=[.!?])\s+", ds.ads[ad]["ad_copy"].strip())[0]
        rec["reference"], rec["source_id"] = first, ad
    elif seg:
        rec["reference"], rec["source_id"] = seg["window"], seg["segment_id"]
    elif wf.get("peer", {}).get("peer_ad"):
        p = wf["peer"]
        rec["reference"], rec["source_id"] = (p.get("copy") or "").split(". ")[0], p["peer_ad"]
    else:  # new idea with nothing else checkable: cite the first case ad's opening copy line
        import re
        for cad in sorted(wf.get("ads") or {}, key=lambda x: int(re.sub(r"\D", "", x) or 0)):
            if ds.ads.get(cad, {}).get("ad_copy"):
                rec["reference"] = re.split(r"(?<=[.!?])\s+", ds.ads[cad]["ad_copy"].strip())[0]
                rec["source_id"] = cad
                break
    if not rec.get("reference") or not rec.get("source_id"):
        return None
    return rec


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
    creative = []
    # Samples carry a creative recommendation only when the request asks for one (SPEC 3.10).
    rec = creative_rec(ds, plan, cr, seg, wf) if (wf.get("wants_creative") or wf.get("wants_new_creative")) else None
    if rec:
        creative.append(rec)
        if rec.pop("_ref_fallback", None):
            tr.log("write:creative_ref", reason="writer reference not verifiable against its source; code chose the reference",
                   reference=rec.get("reference"), source_id=rec.get("source_id"))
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
