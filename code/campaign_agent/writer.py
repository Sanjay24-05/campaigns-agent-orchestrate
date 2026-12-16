"""LLM write step (SPEC §2 step 4): rationale, comparison text, proposed-test design text and creative edit text,
written ONLY from engine facts. Code keeps every number; cited IDs come from code.

Run: python -m campaign_agent.writer [--limit N] [--cases a,b]   (from code/)
Output: code/cache/writer.json  {case_id: {...}}
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

from .allocate import Plan, build_plan
from .config import CODE_DIR, atomic_write, read_json_retry
from .data import Dataset, id_num, load_requests
from .evidence import round2
from .llm import LLMError, call_chain, rotated
from .rows import analyzed_comparisons
from .testplan import wants_test

WRITER_FILE = CODE_DIR / "cache" / "writer.json"
OCR_DIR = CODE_DIR / "media_ocr"
MEDIA_DIR = CODE_DIR / "media_desc"


def ms(x: int) -> str:
    s = x // 1000
    return f"{s // 60:02d}:{s % 60:02d}"


def best_segment(ds: Dataset, ad_ids: list[str], scope_ids: set[str], as_of: str) -> dict | None:
    """Video segment with the highest CTA clicks per playback for the given ads (in-case deliveries, by as_of)."""
    best = None
    for d in ds.tables["delivery_report"]:
        if d["ad_id"] not in ad_ids or d["scope_id"] not in scope_ids:
            continue
        for sg in ds.segments_by_delivery.get(d["delivery_id"], []):
            if sg["reported_on"] > as_of or not sg["playbacks_at_start"]:
                continue
            rate = (sg["cta_clicks"] or 0) / sg["playbacks_at_start"]
            if best is None or rate > best["rate"]:
                best = {"rate": rate, "segment_id": sg["segment_report_id"], "delivery_id": d["delivery_id"],
                        "ad_id": d["ad_id"], "window": f"{ms(sg['segment_start_ms'])}–{ms(sg['segment_end_ms'])}",
                        "cta_clicks": sg["cta_clicks"], "playbacks_at_start": sg["playbacks_at_start"],
                        "playbacks_at_end": sg["playbacks_at_end"]}
    return best


def media_desc(ds: Dataset, ad_id: str) -> dict | None:
    """Merged cached description(s) of an ad's asset(s): VLM description (media_desc/) plus OCR on-screen text
    (media_ocr/), each visible_text line tagged source=vlm|ocr. None when neither exists yet.
    The summary stays the VLM summary; an OCR-only asset gets a summary built from its first text lines."""
    a = ds.ads.get(ad_id)
    if not a or not a["media_path"]:
        return None
    descs = []
    for mp in [x.strip() for x in a["media_path"].splitlines() if x.strip()]:
        name = mp.replace("/", "__") + ".json"
        p, q = MEDIA_DIR / name, OCR_DIR / name
        d = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
        o = json.loads(q.read_text(encoding="utf-8")) if q.exists() else None
        if d is None and o is None:
            continue
        if d is None:
            lines = [t["text"] for t in o.get("visible_text") or []]
            d = {"summary": ("On-screen text (OCR): " + " | ".join(lines[:6]))[:300] if lines else "", "frames": []}
        d = dict(d, visible_text=[dict(t, source="vlm") for t in (d.get("visible_text") or [])]
                 + [dict(t) for t in ((o or {}).get("visible_text") or [])])
        descs.append(d)
    if not descs:
        return None
    if len(descs) == 1:
        return descs[0]
    return {"summary": " / ".join(d.get("summary", "") for d in descs),
            "visible_text": [t for d in descs for t in (d.get("visible_text") or [])],
            "address_or_place_names": [x for d in descs for x in (d.get("address_or_place_names") or [])],
            "frames": [f for d in descs for f in (d.get("frames") or [])]}


CREATIVE_ASK = re.compile(r"suggest one idea|what should .{0,60}(stay|see|say|show)|which still|(draft|write|sketch) .{0,40}"
                          r"(line|sentence|copy|brief)|testable sentence|new (still|image|ad|creative)|brief for|"
                          r"creative (idea|change|edit)|borrow|peer creative|(opening|copy|creative) (edit|experiment)|"
                          r"sketch the|cta clicks per 100", re.I)


def creative_ok(w: dict) -> bool:
    c = w.get("creative")
    return isinstance(c, dict) and bool(c.get("proposed_change")) and bool(c.get("element"))


def wants_creative(req: dict, slots: dict) -> bool:
    """The request asks for a creative suggestion (samples carry one only when asked)."""
    return slots.get("_family") in ("peer_benchmark", "creative_next_dollar") or bool(CREATIVE_ASK.search(req["question"]))


def peer_info(ds: Dataset, req: dict, delivery_id: str) -> dict:
    """Peer reference delivery and a code-side comparability check (goal, audience, measurement window)."""
    d = next((x for x in ds.tables["delivery_report"] if x["delivery_id"] == delivery_id), None)
    if not d:
        return {"delivery_id": delivery_id, "found": False, "benchmark_ok": False}
    ad = ds.ads.get(d["ad_id"], {})
    sc = ds.scopes.get(d["scope_id"], {})
    events = {o["event"]: o for o in ds.outcomes_by_delivery.get(delivery_id, [])}
    same_goal = req["success_event"] in events
    case_scopes = ds.scopes_by_case.get(req["case_id"], [])
    same_aud = any(s["audience"] == sc.get("audience") and s["country"] == sc.get("country") for s in case_scopes)
    o = events.get(req["success_event"])
    same_window = bool(o) and o["reported_on"] <= req["as_of"] and o.get("count") is not None
    md = media_desc(ds, d["ad_id"]) or {}
    return {"delivery_id": delivery_id, "peer_ad": d["ad_id"], "brand": ad.get("brand"),
            "copy": (ad.get("ad_copy") or "")[:220], "cta": ad.get("cta"), "visible": (md.get("summary") or "")[:200],
            "on_image_text": [t["text"] for t in (md.get("visible_text") or [])][:6],
            "audience": sc.get("audience"), "peer_events": sorted(events),
            "same_goal": same_goal, "same_audience": same_aud, "same_window": same_window,
            "benchmark_ok": same_goal and same_aud and same_window}


def facts(ds: Dataset, plan: Plan, req: dict, slots: dict, clear: dict | None = None) -> dict:
    """Compact, number-complete fact sheet the writer may use (nothing else)."""
    cands = []
    for c in plan.candidates:
        if c.excluded_reason == "scope not eligible":
            continue
        ev = c.ev
        f = {"ad": ev.ad_id, "scope": ev.scope_id, "spend": round2(ev.spend), "outcomes": ev.outcomes,
             "cpo": round2(ev.cpo), "secondary_pct": round2(ev.sec_rate), "secondary_status": ev.sec_status,
             "funded_usd": round2(c.allocation) or 0}
        if c.excluded_reason:
            f["excluded"] = c.excluded_reason
        if c.projection:
            f["projection"] = c.projection
        if c.flags:
            f["notes"] = c.flags
        cands.append(f)
    ads = sorted({c["ad"] for c in cands}, key=id_num)
    copy = {}
    for ad in ads:
        a = ds.ads.get(ad, {})
        copy[ad] = {"copy": (a.get("ad_copy") or "")[:220], "cta": a.get("cta"), "media": a.get("media_path")}
        md = media_desc(ds, ad)
        if md:
            copy[ad]["visible"] = md.get("summary", "")[:200]
        d = ((clear or {}).get("details") or {}).get(ad)
        if d:
            sat = d.get("satisfies")
            if sat is False and not d.get("quote_verified"):
                sat = None
            copy[ad]["clearance"] = {"verdict": {True: "satisfies", False: "fails", None: "unverified"}[sat],
                                     "evidence_quote": d.get("quote") if d.get("quote_verified") else None,
                                     "sources": d.get("requirement_sources")}
    comps = []
    for cp in analyzed_comparisons(ds, plan, req):
        comps.append({"comparison_id": cp["comparison_id"], "varied": cp["varied"][0][:200],
                      "arms": [{k: ar[k] for k in ("arm_id", "ad_ids", "spend_usd", "qualifying_outcomes",
                                                  "cost_per_outcome", "secondary_rate_pct", "meets_limit")}
                               for ar in cp["arm_results"]]})
    extra = {}
    ref = slots.get("reference_delivery")
    if ref and slots.get("_family") == "peer_benchmark":
        extra["peer"] = peer_info(ds, req, ref)
    if re.search(r"\bnew (still|still-image|image|video|ad|creative)\b|\bbrief for\b", req["question"], re.I):
        extra["wants_new_creative"] = True
    if wants_creative(req, slots):
        extra["wants_creative"] = True
    seg = best_segment(ds, [a["ad_variant_id"] for a in plan.allocations] or ads,
                       set(plan.scope_caps), req["as_of"])
    return {
        "case_id": req["case_id"], "question": req["question"][:700],
        "objective": req["objective"], "budget": float(req["budget_usd"]), "as_of": req["as_of"],
        "secondary": f"{req['secondary_metric']} {req['secondary_operator']} {req['secondary_limit_pct']}%",
        "allocations": plan.allocations, "unallocated": plan.unallocated,
        "candidates": cands, "ads": copy, "completed_tests": comps,
        "best_video_segment": seg, "needs_test_design": wants_test(req, slots), **extra,
    }


def well_formed(c) -> str | None:
    """Type check of one writer case; None when usable."""
    if not isinstance(c, dict) or not isinstance(c.get("rationale"), str):
        return "rationale not a string"
    cf = c.get("comparison_findings")
    if cf is not None and not (isinstance(cf, list) and all(isinstance(x, dict) for x in cf)):
        return "comparison_findings not a list of objects"
    for k in ("proposed_test", "creative"):
        if c.get(k) is not None and not isinstance(c.get(k), dict):
            return f"{k} not an object"
    return None


def facts_hash(f: dict) -> str:
    import hashlib
    f = {k: v for k, v in f.items() if k != "wants_creative"}  # adding the ask keeps earlier text valid
    return hashlib.sha256(json.dumps(f, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


SCHEMA = {"type": "object", "properties": {"cases": {"type": "array", "items": {"type": "object", "properties": {
    "case_id": {"type": "string"},
    "rationale": {"type": "string"},
    "comparison_findings": {"type": "array", "items": {"type": "object", "properties": {
        "comparison_id": {"type": "string"}, "finding": {"type": "string"}}}},
    "proposed_test": {"type": ["object", "null"], "properties": {
        "arms": {"type": "array", "items": {"type": "string"}}, "varied": {"type": "array", "items": {"type": "string"}},
        "held_fixed": {"type": "array", "items": {"type": "string"}}, "decision_rule": {"type": "string"}}},
    "creative": {"type": ["object", "null"], "properties": {
        "ad_variant_id": {"type": ["string", "null"]}, "element": {"type": "string"}, "proposed_change": {"type": "string"},
        "reference": {"type": ["string", "null"]}, "source_id": {"type": ["string", "null"]},
        "reason": {"type": "string"}}}},
    "required": ["case_id", "rationale"]}}}, "required": ["cases"]}

SYSTEM = """You write the narrative fields of a marketing budget plan from a FACTS sheet. The plan is already decided.
Rules:
- Use only numbers, IDs and quotes present in FACTS. Never change or recompute allocations.
- rationale: 2-4 plain sentences: what is funded where and why (objective metric + secondary limit), what is left unallocated and why, and what pending or excluded evidence could change the plan.
- comparison_findings: one per completed test: what changed, both arms' primary and secondary results, which met the limit, what is pending, and whether it changes the recommendation. Give a specific element credit only if only that element changed.
- proposed_test: only when needs_test_design is true. Two descriptive arm names (e.g. "current opening", "product demo first"), what varies (one element), what stays fixed (audience, placement, offer, CTA, spend per arm), and decision_rule as one sentence: "Switch if <arm> lowers/raises <primary metric> and <secondary metric> stays <op> <limit>% after both arms settle."
- creative: one keep/edit/make suggestion. element = the part kept or changed ("video opening", "headline", "CTA", "image"). reference = the exact detail it rests on: a best_video_segment window (source_id = its segment_id), a verbatim copy/CTA line or on-image text line from FACTS (source_id = that ad), or an image detail from an ad's "visible" summary (source_id = that ad). Segment metrics only choose what to TEST; only qualifying outcomes justify FUNDING, so never say a segment result earns budget.
- If FACTS has wants_creative, the creative object is REQUIRED and complete: ad_variant_id (or null for a new creative), element, proposed_change, reference, source_id, reason.
- If FACTS has wants_new_creative, set ad_variant_id null and write proposed_change as a brief: "Scene: ...; Headline: ...; CTA: ..." with reference/source_id naming the detail that inspired it.
- If FACTS has peer: use the peer ad as a benchmark only when peer.benchmark_ok is true; otherwise say it is not comparable (name the failing check: goal, audience or window) and borrow it as an idea only, citing the peer detail (source_id = peer ad).
Return {"cases":[...]} with one object per case_id."""


FORCE_CHAIN: list[tuple[str, str]] | None = None
MAX_TOKENS = 2200


def write_batch(fs: list[dict], rot: int, feedback: dict | None = None) -> tuple[dict, object]:
    note = ""
    if feedback:  # verifier feedback from a previous attempt (changes the prompt, so the cache is not reused)
        note = "\n\nVERIFIER FEEDBACK on your previous text (fix every point; use only FACTS numbers; compare numbers correctly):\n" + "\n".join(
            f"{cid}: {'; '.join(v)}" for cid, v in feedback.items())
    msgs = [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": "\n\n".join("FACTS " + json.dumps(f, ensure_ascii=False, separators=(",", ":"))
                                                    for f in fs) + note}]
    want = {f["case_id"] for f in fs}

    def validate(d):
        if not isinstance(d, dict) or not isinstance(d.get("cases"), list):
            return "missing cases"
        got = {c.get("case_id") for c in d["cases"]}
        if got != want:
            return f"case ids {sorted(got)} != {sorted(want)}"
        need = {f["case_id"] for f in fs if f.get("wants_creative")}
        shape = [f"{c.get('case_id')}: {well_formed(c)}" for c in d["cases"] if well_formed(c)]
        shape += [f"{c.get('case_id')}: creative required (proposed_change, element, reference, source_id)"
                  for c in d["cases"] if c.get("case_id") in need
                  and not (isinstance(c.get("creative"), dict) and c["creative"].get("proposed_change"))]
        if shape:
            return "malformed " + "; ".join(shape)
        bad = [c["case_id"] for c in d["cases"] if len((c.get("rationale") or "").strip()) < 40]
        return f"empty rationale {bad}" if bad else None

    r = call_chain("write", msgs, SCHEMA, max_tokens=MAX_TOKENS, validate=validate,
                   chain=FORCE_CHAIN or rotated("write", rot))
    return {c["case_id"]: c for c in r.data["cases"]}, r


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--requests", default=str(CODE_DIR.parent / "dataset" / "marketing_requests.csv"))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--cases", default="")
    ap.add_argument("--batch", type=int, default=5)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--only-parsed", action="store_true", help="skip cases without parsed slots yet")
    ap.add_argument("--reverse", action="store_true", help="process cases from the end")
    ap.add_argument("--local", action="store_true", help="write with local Ollama qwen2.5:7b only")
    ap.add_argument("--feedback-file", default="", help="JSON {case_id: [reviewer notes]} -> rewrite those cases once")
    ap.add_argument("--chain", default="", help="provider:model,... to force a chain (e.g. groq:qwen/qwen3.8-27b)")
    ap.add_argument("--max-tokens", type=int, default=2200, help="output limit (raise it for reasoning models)")
    ap.add_argument("--shard", default="", help="i/n: process only cases whose index mod n == i")
    a = ap.parse_args()
    global FORCE_CHAIN, MAX_TOKENS
    MAX_TOKENS = a.max_tokens
    if a.local:
        FORCE_CHAIN = [("ollama", "qwen2.5:7b")]
    elif a.chain:
        FORCE_CHAIN = [tuple(x.split(":", 1)) for x in a.chain.split(",")]
    sys.path.insert(0, str(CODE_DIR))
    from main import load_ctx
    ds = Dataset.load(CODE_DIR.parent / "dataset")
    ctx = load_ctx()
    reqs = load_requests(a.requests)
    if a.cases:
        reqs = [r for r in reqs if r["case_id"] in set(a.cases.split(","))]
    if a.limit:
        reqs = reqs[:a.limit]
    if a.shard:
        i, n = map(int, a.shard.split("/"))
        reqs = [r for k, r in enumerate(reqs) if k % n == i]
    if a.only_parsed:
        reqs = [r for r in reqs if r["case_id"] in ctx.get("slots", {})]
    if a.reverse:
        reqs = reqs[::-1]
    store = read_json_retry(WRITER_FILE, {})
    fmap = {}
    for r in reqs:
        slots = ctx.get("slots", {}).get(r["case_id"], {})
        plan = build_plan(ds, r, slots, ctx.get("def_labels"), ctx.get("reason_labels"),
                          ctx.get("clearance", {}).get(r["case_id"]))
        fmap[r["case_id"]] = facts(ds, plan, r, slots, ctx.get("clearance", {}).get(r["case_id"]))
    ungrounded = {r["case_id"]: ungrounded_numbers(store[r["case_id"]].get("rationale"), fmap[r["case_id"]])
                  for r in reqs if r["case_id"] in store and not well_formed(store[r["case_id"]])
                  and store[r["case_id"]].get("_facts_hash") == facts_hash(fmap[r["case_id"]])
                  and not store[r["case_id"]].get("_retried")}
    ungrounded = {k: ["numbers not in FACTS: " + ", ".join(v)] for k, v in ungrounded.items() if v}
    judge_fb, fb_hash = {}, {}
    if a.feedback_file:  # LLM-judge notes on the current text (evaluator WARN) -> one rewrite each
        for cid, issues in json.loads(Path(a.feedback_file).read_text(encoding="utf-8")).items():
            e = store.get(cid, {})
            h = hashlib.sha256(json.dumps(issues).encode()).hexdigest()[:16]  # one rewrite per distinct set of notes
            if issues and cid in fmap and e.get("_judge_fb") != h and e.get("_facts_hash") == facts_hash(fmap[cid]):
                fb_hash[cid] = h
                judge_fb[cid] = ["reviewer: " + x for x in issues]
    for cid, v in judge_fb.items():
        ungrounded[cid] = ungrounded.get(cid, []) + v
    todo = [r for r in reqs if store.get(r["case_id"], {}).get("_facts_hash") != facts_hash(fmap[r["case_id"]])
            or well_formed(store[r["case_id"]]) or r["case_id"] in ungrounded
            or (fmap[r["case_id"]].get("wants_creative") and not creative_ok(store[r["case_id"]]))]
    lock = threading.Lock()
    stats = {"ok": 0, "failed": 0}

    def work(ic):
        i, chunk = ic
        with lock:  # another writer process may have finished these meanwhile
            try:
                disk = read_json_retry(WRITER_FILE, {})
            except ValueError:
                disk = {}
        def needs(r):
            e = disk.get(r["case_id"], {})
            return (e.get("_facts_hash") != facts_hash(fmap[r["case_id"]]) or bool(well_formed(e))
                    or (r["case_id"] in ungrounded and not e.get("_retried") and r["case_id"] not in judge_fb)
                    or (r["case_id"] in judge_fb and e.get("_judge_fb") != fb_hash[r["case_id"]])
                    or (fmap[r["case_id"]].get("wants_creative") and not creative_ok(e)))
        chunk = [r for r in chunk if needs(r)]
        if not chunk:
            return
        fs = [fmap[r["case_id"]] for r in chunk]
        try:
            fb = {r["case_id"]: ungrounded[r["case_id"]] for r in chunk if r["case_id"] in ungrounded}
            got, res = write_batch(fs, i, fb or None)
            meta = {"provider": res.provider, "model": res.model, "tokens_in": res.tokens_in,
                    "tokens_out": res.tokens_out, "latency_ms": res.latency_ms, "cache_hit": res.cache_hit,
                    "prompt_hash": res.prompt_hash, "attempts": res.attempts, "batch_size": len(chunk)}
            out = {cid: dict(v, _meta=meta, _facts_hash=facts_hash(fmap[cid]), **({"_retried": True} if cid in fb else {}),
                                **({"_judge_fb": fb_hash[cid]} if cid in judge_fb else {}))
                   for cid, v in got.items()}
        except LLMError as e:
            out = {}
            print(f"batch {i} failed: {str(e)[:200]}", file=sys.stderr)
        with lock:
            if WRITER_FILE.exists():
                try:
                    disk = read_json_retry(WRITER_FILE, {})
                    store.update({k: v for k, v in disk.items() if k not in out})
                except ValueError:
                    pass
            store.update(out)
            stats["ok"] += len(out)
            stats["failed"] += len(chunk) - len(out)
            atomic_write(WRITER_FILE, json.dumps(store, indent=1, ensure_ascii=False))
            print(f"{stats['ok'] + stats['failed']}/{len(todo)} {stats}", file=sys.stderr, flush=True)

    chunks = [todo[i:i + a.batch] for i in range(0, len(todo), a.batch)]
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        list(ex.map(work, enumerate(chunks)))
    print(json.dumps(stats))
    return 0




def ungrounded_numbers(text: str, f: dict) -> list[str]:
    """Numbers in writer text that do not equal any number in its facts (or a simple percent of a fraction)."""
    import re
    from decimal import Decimal, InvalidOperation

    def vals(t):
        out = []
        for x in re.findall(r"\d[\d,]*(?:\.\d+)?", t):
            try:
                out.append((x, Decimal(x.replace(",", ""))))
            except InvalidOperation:
                pass
        return out
    known = {v.normalize() for _, v in vals(json.dumps(f, ensure_ascii=False))}
    known |= {(v * 100).normalize() for v in list(known) if v < 1}
    allocs = [Decimal(str(a.get("allocation_usd", 0))) for a in f.get("allocations") or []]
    known.add(sum(allocs, Decimal(0)).normalize())
    return [x for x, v in vals(text or "") if v.normalize() not in known
            and v.quantize(Decimal("0.01")).normalize() not in {k.quantize(Decimal("0.01")).normalize() for k in known if k < 10**9}]


if __name__ == "__main__":
    raise SystemExit(main())
