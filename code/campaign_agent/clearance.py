"""Creative clearance check (SPEC §3.6). Requirements come from the question (placement/language requirement
slots) and from ad_limits reasons labelled creative_restriction. The LLM judges each gated ad against its copy,
CTA and cached media description and must quote its evidence; code verifies the quote verbatim, else null.

Run: python -m campaign_agent.clearance   (from code/; needs cache/slots.json)
Output: code/cache/clearance.json {case_id: {"ads": {ad_id: true|false|null}, "details": {...}}}
"""
from __future__ import annotations

import json
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

from .config import CODE_DIR, atomic_write, read_json_retry
from .data import Dataset, id_num, load_requests
from .evidence import mask_text
from .llm import LLMError, call_chain, rotated
from .writer import media_desc

OUT = CODE_DIR / "cache" / "clearance.json"


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").replace("’", "'").replace("“", '"').replace("”", '"')).strip().lower()


def requirements(ds: Dataset, req: dict, slots: dict, reason_labels: dict) -> dict[str, list[dict]]:
    """{ad_id: [{source, text}]} for gated ads in eligible scopes of this case."""
    q_req = [x for x in (slots.get("placement_requirement"), slots.get("language_requirement")) if x]
    gated: dict[str, list[dict]] = {}
    for s in ds.scopes_by_case.get(req["case_id"], []):
        if not s["eligible"]:
            continue
        ads = sorted({d["ad_id"] for d in ds.deliveries_by_scope.get(s["scope_id"], [])
                      if d["delivery_date"] <= req["as_of"]}, key=id_num)
        for ad in ads:
            items = [{"source": req["case_id"], "text": t} for t in q_req]
            for r in ds.limits_by_scope_ad.get((s["scope_id"], ad), []):
                if r["reported_on"] <= req["as_of"] and "creative_restriction" in reason_labels.get(mask_text(r["reason"]), []) \
                        and "superseded" not in reason_labels.get(mask_text(r["reason"]), []):
                    items.append({"source": r["limit_id"], "text": r["reason"]})
            if items:
                gated.setdefault(ad, [])
                for it in items:
                    if it not in gated[ad]:
                        gated[ad].append(it)
    return gated


def ad_sheet(ds: Dataset, ad: str) -> dict:
    a = ds.ads[ad]
    sheet = {"ad": ad, "copy": a["ad_copy"], "cta": a["cta"], "media": a["media_path"]}
    md = media_desc(ds, ad)
    if md:
        sheet["media_summary"] = md.get("summary")
        sheet["visible_text"] = [{k: t.get(k) for k in ("text", "region", "y_pct", "at", "source") if t.get(k) is not None}
                                 for t in (md.get("visible_text") or [])][:40]
        sheet["places"] = md.get("address_or_place_names")
    return sheet


SCHEMA = {"type": "object", "properties": {"results": {"type": "array", "items": {"type": "object", "properties": {
    "case_id": {"type": "string"}, "ad": {"type": "string"},
    "satisfies": {"type": ["boolean", "null"]}, "quote": {"type": ["string", "null"]},
    "required_display": {"type": ["string", "null"]}, "why": {"type": "string"}},
    "required": ["case_id", "ad", "satisfies", "quote", "why"]}}}, "required": ["results"]}

SYSTEM = """You check whether existing ad creatives meet placement/clearance requirements.
For each (case_id, ad): satisfies=true only if the ad's copy, CTA or media description shows what the requirement
asks; false if it clearly violates it (e.g. names another market, wrong product/finish, missing required element);
null if the evidence given cannot tell. quote = the exact words from the ad's copy/cta/visible_text/media_summary that
prove it (verbatim, no paraphrase), else null. required_display = what must stay visible if funded. Return JSON only."""


def check_batch(items: list[dict], rot: int):
    msgs = [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": "\n\n".join(json.dumps(i, ensure_ascii=False, separators=(",", ":")) for i in items)}]
    want = {(i["case_id"], a["ad"]) for i in items for a in i["ads"]}

    def validate(d):
        if not isinstance(d, dict) or not isinstance(d.get("results"), list):
            return "missing results"
        got = {(x.get("case_id"), x.get("ad")) for x in d["results"]}
        return None if want <= got else f"missing {sorted(want - got)[:4]}"

    return call_chain("parse", msgs, SCHEMA, max_tokens=2500, validate=validate, chain=rotated("parse", rot))


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--video-changed", action="store_true",
                    help="re-check stored cases that gate an ad with video media (after new video descriptions/OCR)")
    ap.add_argument("--batch", type=int, default=3)
    ap.add_argument("--cases", default="", help="comma-separated case ids to limit the run to")
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    ds = Dataset.load(CODE_DIR.parent / "dataset")
    slots_all = json.loads((CODE_DIR / "cache" / "slots.json").read_text(encoding="utf-8"))
    rl = json.loads((CODE_DIR / "labels" / "limit_reasons.json").read_text(encoding="utf-8"))
    reqs = load_requests(CODE_DIR.parent / "dataset" / "marketing_requests.csv")
    store = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    work_items = []
    only = {c for c in a.cases.split(",") if c}
    for r in reqs:
        if only and r["case_id"] not in only:
            continue
        g = requirements(ds, r, slots_all.get(r["case_id"], {}), rl)
        has_video = any(".mp4" in (ds.ads[ad]["media_path"] or "") for ad in g)
        if r["case_id"] in store and not (a.video_changed and has_video):
            continue
        if g:
            work_items.append({"case_id": r["case_id"], "requirements": {ad: [x["text"][:400] for x in v] for ad, v in g.items()},
                               "_sources": {ad: [x["source"] for x in v] for ad, v in g.items()},
                               "ads": [ad_sheet(ds, ad) for ad in sorted(g, key=id_num)]})
    print(f"{len(work_items)} cases with gated ads", file=sys.stderr)
    lock = threading.Lock()

    def work(ic):
        i, chunk = ic
        payload = [{k: v for k, v in it.items() if not k.startswith("_")} for it in chunk]
        try:
            res = check_batch(payload, i)
        except LLMError as e:
            print(f"batch {i} failed: {str(e)[:150]}", file=sys.stderr)
            return
        by = {(x["case_id"], x["ad"]): x for x in res.data["results"]}
        out = {}
        for it in chunk:
            sheets = {a["ad"]: a for a in it["ads"]}
            ads, details = {}, {}
            for ad in sheets:
                x = by.get((it["case_id"], ad), {})
                hay = norm(json.dumps(sheets[ad], ensure_ascii=False))
                quote_ok = bool(x.get("quote")) and norm(x["quote"]) in hay
                sat = x.get("satisfies")
                if sat is True and not quote_ok:
                    sat = None  # unverifiable claim -> not funded (R2-Q3)
                ads[ad] = sat
                details[ad] = {"satisfies": sat, "llm_satisfies": x.get("satisfies"), "quote": x.get("quote"),
                               "quote_verified": quote_ok, "required_display": x.get("required_display"),
                               "why": x.get("why"), "requirement_sources": it["_sources"][ad]}
            out[it["case_id"]] = {"ads": ads, "details": details,
                                  "_meta": {"provider": res.provider, "model": res.model, "tokens_in": res.tokens_in,
                                            "tokens_out": res.tokens_out, "latency_ms": res.latency_ms,
                                            "cache_hit": res.cache_hit, "prompt_hash": res.prompt_hash,
                                            "batch_size": len(chunk)}}
        with lock:
            store.update(out)
            atomic_write(OUT, json.dumps(store, indent=1, ensure_ascii=False))
            print(f"{len(store)} cases checked", file=sys.stderr, flush=True)

    chunks = [work_items[i:i + a.batch] for i in range(0, len(work_items), a.batch)]
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        list(ex.map(work, enumerate(chunks)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
