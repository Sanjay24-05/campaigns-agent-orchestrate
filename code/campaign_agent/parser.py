"""LLM parse step (SPEC §4): family + shared nullable slots, grounded in the question and the case's limit reasons.

Batched (~5 cases per call) over the parse chain. Output cached to code/cache/slots.json.
Run: python -m campaign_agent.parser [--limit N] [--cases case_1,case_2]   (from code/)
"""
from __future__ import annotations

import argparse
import json
import time
import re
import sys

from .config import CODE_DIR
from .data import Dataset, id_num, load_requests
from .evidence import mask_text
from .llm import LLMError, call_chain, rotated
import threading
from concurrent.futures import ThreadPoolExecutor

SLOTS_FILE = CODE_DIR / "cache" / "slots.json"

FAMILIES = [
    "peer_benchmark", "efficient_breakdown", "commit_min_outcomes", "creative_next_dollar", "deck_misattribution",
    "additional_spend", "credited_edit_ab", "revise_after_launch", "placement_review", "full_budget_blocks",
    "shared_cap", "ab_report_review", "split_draft_test", "test_slot_feasibility", "funnel_vs_outcome",
    "audited_floor", "per_ad_signed_values", "creative_clearance", "experiment_validity", "test_pricing_deadline",
    "generic",
]

# Verbatim template openings -> family. Code match overrides the LLM's family (R1-Q3).
TEMPLATES = [
    (r"full-budget alternatives", "full_budget_blocks"),
    (r"^Where would the next spend be backed by the most efficient", "efficient_breakdown"),
    (r"^A past campaign report looks stronger", "peer_benchmark"),
    (r"^Can we use .{2,40} to set an engagement target", "peer_benchmark"),
    (r"^The account team credits a single creative edit", "credited_edit_ab"),
    (r"^The client asks whether to revise the next creative after a disappointing launch", "revise_after_launch"),
    (r"^Which existing ad can we fund under the placement review", "placement_review"),
    (r"^The client has \$[\d.,]+ left\. How many dollars can go into next week", "shared_cap"),
    (r"^Which creative earns the next \$", "creative_next_dollar"),
    (r"^How should we split \$[\d.,]+ across the two approved markets", "split_draft_test"),
    (r"^Can we commit the last \$", "commit_min_outcomes"),
    (r"^The latest performance deck credits one creative", "deck_misattribution"),
    (r"^Which additional spend can we actually use", "additional_spend"),
    (r"^We can run one more \$[\d.,]+ block", "per_ad_signed_values"),
    (r"^Review the A/B report", "ab_report_review"),
    (r"^The client asks why .{3,120} disagree", "funnel_vs_outcome"),
]

REQUIRED = {  # slots each family must fill (validated); others optional
    "commit_min_outcomes": ["min_outcomes"],
    "shared_cap": ["shared_caps"],
    "per_ad_signed_values": ["signed_values"],
    "peer_benchmark": ["reference_delivery"],
    "placement_review": ["placement_requirement"],
}

NUM = {"type": ["number", "null"]}
STR = {"type": ["string", "null"]}
SLOT_PROPS = {
    "min_outcomes": {"type": ["integer", "null"]},
    "shared_caps": {"type": ["array", "null"], "items": {"type": "object", "properties": {
        "ads": {"type": "array", "items": {"type": "string"}}, "amount": NUM, "effective_on": STR}}},
    "floor": {"type": ["object", "null"], "properties": {"metric": STR, "operator": STR, "value": NUM}},
    "test_terms": {"type": ["object", "null"], "properties": {
        "per_arm": NUM, "fees": {"type": "array", "items": {"type": "object", "properties": {"name": STR, "usd": NUM}}},
        "recipients": NUM, "per_day": NUM, "per_day_basis": {"type": ["string", "null"], "enum": ["per_arm", "total", None]},
        "available": NUM, "review_days": NUM, "start": STR}},
    "result_deadline": STR,
    "blocks": {"type": ["array", "null"], "items": {"type": "object", "properties": {
        "ad": STR, "scope": STR, "price": NUM}}},
    "signed_values": {"type": ["array", "null"], "items": {"type": "object", "properties": {
        "ad": STR, "usd": NUM, "effective_on": STR}}},
    "outcome_value": NUM, "incentive": NUM,
    "placement_requirement": STR, "language_requirement": STR,
    "reference_delivery": STR,
    "report_overrides": {"type": ["array", "null"], "items": {"type": "object", "properties": {"target": STR, "rule": STR}}},
    "followup_condition": STR,
    "focus_ads": {"type": ["array", "null"], "items": {"type": "string"}},
    "closed_scopes": {"type": ["array", "null"], "items": {"type": "string"}},
}
SCHEMA = {"type": "object", "properties": {"cases": {"type": "array", "items": {
    "type": "object", "properties": {"case_id": {"type": "string"}, "family": {"type": "string", "enum": FAMILIES},
                                     **SLOT_PROPS},
    "required": ["case_id", "family"]}}}, "required": ["cases"]}

SYSTEM = """You extract decision rules from marketing budget requests into JSON slots. Copy values; never compute.
Rules:
- Use null for anything not stated. Never invent numbers, dates or IDs; every number and date you output must appear in the text given for that case.
- family: pick the closest from the enum (a hint is given when known).
- min_outcomes: minimum confirmed outcomes required before funding an option.
- shared_caps: a cap covering several ads together, one entry per dated version (amount, effective_on YYYY-MM-DD).
- floor: an extra audited/secondary threshold in the question (metric name, operator like >= or <=, value in percent).
- test_terms: test pricing/timing (per_arm media cost, one-time fees list, recipients needed per arm, per_day assignment and whether per_arm or total, available recipients per arm, review_days after delivery, start date YYYY-MM-DD). May come from the limit notes.
- result_deadline: the date by which the TEST result must be available (not the decision deadline).
- blocks: full-budget alternatives (ad, scope, reservation price).
- signed_values: signed contribution per qualifying outcome for each ad (usd) with effective_on date; often only in the limit notes ("Signed ... terms ... Contribution is $X per qualifying order"). Include unapproved revisions too, with their own effective date.
- blocks: for full-budget alternatives/reservations, one entry per ad with its scope and reservation price (the booking amount).
- outcome_value / incentive: per-outcome value and incentive cost if stated once for all ads.
- placement_requirement: ONLY when the text says placement approval/clearance requires the creative to show or use something; quote that requirement. A draft test question is NOT a requirement.
- language_requirement: only when a required ad language is stated.
- reference_delivery: a delivery_N named as the reference/benchmark extract.
- report_overrides: e.g. {"target":"outcome","rule":"latest_published_even_if_pending"} when the text says to use the latest published snapshot even if review is pending.
- followup_condition: condition under which to recommend a follow-up test, quoted.
- focus_ads / closed_scopes: ad_N / scope_N the text singles out, or scopes it says are closed.
Return {"cases":[...]} with one object per case, same case_id."""


def required_slots(fam: str | None, req: dict) -> list[str]:
    need = list(REQUIRED.get(fam or "", []))
    if req["objective"] == "net_value" and re.search(r"signed contribution", req["question"], re.I):
        need.append("signed_values")
    if fam == "full_budget_blocks":
        need.append("blocks")
    return sorted(set(need))


def template_family(q: str) -> str | None:
    for pat, fam in TEMPLATES:
        if re.search(pat, q):
            return fam
    return None


def case_context(ds: Dataset, req: dict, reason_labels: dict) -> tuple[str, set[str], str]:
    """Compact per-case text for the prompt, the case's valid IDs and the grounding source text."""
    scopes = ds.scopes_by_case.get(req["case_id"], [])
    ads = sorted({d["ad_id"] for s in scopes for d in ds.deliveries_by_scope.get(s["scope_id"], [])}, key=id_num)
    notes = []
    for s in scopes:
        for ad in ads:
            for r in ds.limits_by_scope_ad.get((s["scope_id"], ad), []):
                labs = set(reason_labels.get(mask_text(r["reason"]), []))
                if labs & {"test_terms", "creative_restriction"} or re.search(r"contribution|per arm|slot|start", r["reason"], re.I):
                    notes.append(f"[{r['limit_id']} {ad} {s['scope_id']} eff {r['effective_on']}] {r['reason']}")
    notes = notes[:6]
    ids = set(ads) | {s["scope_id"] for s in scopes} | set(re.findall(r"\b(?:delivery|ad|scope)_\d+\b", req["question"]))
    hint = template_family(req["question"])
    text = (f"case_id: {req['case_id']}\n" + (f"family_hint: {hint}\n" if hint else "") +
            f"objective: {req['objective']}; success_event: {req['success_event']}; budget: {req['budget_usd']}; "
            f"as_of: {req['as_of']}\nads: {', '.join(ads)}\nscopes: {', '.join(s['scope_id'] for s in scopes)}\n"
            f"question: {req['question']}\n" + ("limit notes:\n" + "\n".join(notes) if notes else ""))
    return text, ids, req["question"] + " " + " ".join(notes)


_MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                        "september", "october", "november", "december"], 1)}


def _numbers_in(text: str) -> set[float]:
    out = {float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}
    words = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
             "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20}
    out |= {float(v) for k, v in words.items() if re.search(rf"\b{k}\b", text, re.I)}
    return out


def _dates_ok(d: str, text: str) -> bool:
    if d in text:
        return True
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})$", d or "")
    if not m:
        return False
    mon = [k for k, v in _MONTHS.items() if v == int(m.group(2))][0]
    return bool(re.search(rf"{mon}\s+0?{int(m.group(3))}\b", text, re.I))


def ground(slots: dict, ids: set[str], source: str) -> list[str]:
    """Grounding check in code: every number/date in the slots appears in the source; every ID exists."""
    errs = []
    nums = _numbers_in(source)

    def walk(v, path):
        if isinstance(v, dict):
            for k, x in v.items():
                walk(x, f"{path}.{k}")
        elif isinstance(v, list):
            for i, x in enumerate(v):
                walk(x, f"{path}[{i}]")
        elif isinstance(v, bool) or v is None:
            return
        elif isinstance(v, (int, float)):
            if float(v) not in nums:
                errs.append(f"{path}={v} not in text")
        elif isinstance(v, str):
            if re.fullmatch(r"(ad|scope|delivery)_\d+", v) and v not in ids:
                errs.append(f"{path}={v} unknown id")
            elif re.fullmatch(r"\d{4}-\d{2}-\d{2}", v) and not _dates_ok(v, source):
                errs.append(f"{path}={v} date not in text")

    for k, v in slots.items():
        if k in SLOT_PROPS and not k.endswith("_requirement") and k != "followup_condition":
            walk(v, k)
    return errs


def parse_batch(batch: list[tuple[dict, str, set, str]], rot: int = 0) -> tuple[dict, object]:
    user = "\n\n---\n\n".join(t for _, t, _, _ in batch)
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
    by_id = {r["case_id"]: (r, ids, src) for r, _, ids, src in batch}

    def validate(d):
        if not isinstance(d, dict) or not isinstance(d.get("cases"), list):
            return "missing cases"
        got = {c.get("case_id") for c in d["cases"]}
        if got != set(by_id):
            return f"case ids {sorted(got)} != {sorted(by_id)}"
        errs = []
        for c in d["cases"]:
            r, ids, src = by_id[c["case_id"]]
            if c.get("family") not in FAMILIES:
                errs.append(f"{c['case_id']}: family {c.get('family')!r} not in enum")
            fam = template_family(r["question"]) or c.get("family")
            for k in required_slots(fam, r):
                if c.get(k) in (None, [], {}):
                    errs.append(f"{c['case_id']}: required {k} missing")
            errs += [f"{c['case_id']}: {e}" for e in ground(c, ids, src)]
        return "; ".join(errs[:8]) or None

    r = call_chain("parse", msgs, SCHEMA, max_tokens=2500, validate=validate, chain=rotated("parse", rot))
    return {c["case_id"]: c for c in r.data["cases"]}, r


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--requests", default=str(CODE_DIR.parent / "dataset" / "marketing_requests.csv"))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--cases", default="")
    ap.add_argument("--batch", type=int, default=5)
    ap.add_argument("--force", action="store_true", help="re-parse the given --cases even if already stored")
    a = ap.parse_args()
    ds = Dataset.load(CODE_DIR.parent / "dataset")
    reason_labels = json.loads((CODE_DIR / "labels" / "limit_reasons.json").read_text(encoding="utf-8"))
    reqs = load_requests(a.requests)
    if a.cases:
        want = set(a.cases.split(","))
        reqs = [r for r in reqs if r["case_id"] in want]
    if a.limit:
        reqs = reqs[:a.limit]
    store = json.loads(SLOTS_FILE.read_text(encoding="utf-8")) if SLOTS_FILE.exists() else {}
    todo = [r for r in reqs if r["case_id"] not in store or (a.force and a.cases)]
    stats = {"ok": 0, "fallback": 0}
    lock = threading.Lock()
    chunks = [todo[i:i + a.batch] for i in range(0, len(todo), a.batch)]

    def meta_of(res, n):
        return {"provider": res.provider, "model": res.model, "tokens_in": res.tokens_in, "tokens_out": res.tokens_out,
                "latency_ms": res.latency_ms, "cache_hit": res.cache_hit, "prompt_hash": res.prompt_hash,
                "attempts": res.attempts, "batch_size": n}

    def finish(r, c):
        tf = template_family(r["question"])
        c["_family_llm"] = c.get("family")
        c["_family"] = tf or (c.get("family") if c.get("family") in FAMILIES else "generic")
        c["_family_conflict"] = bool(tf and c["_family_llm"] and tf != c["_family_llm"])
        c.pop("case_id", None)
        c.pop("family", None)
        return c

    def work(idx_chunk):
        idx, chunk = idx_chunk
        out = {}
        try:
            got, res = parse_batch([(r, *case_context(ds, r, reason_labels)) for r in chunk], rot=idx)
            for r in chunk:
                out[r["case_id"]] = finish(r, dict(got[r["case_id"]], _meta=meta_of(res, len(chunk))))
        except LLMError:
            for r in chunk:  # one by one, then defaults + flag
                try:
                    got, res = parse_batch([(r, *case_context(ds, r, reason_labels))], rot=idx + 1)
                    out[r["case_id"]] = finish(r, dict(got[r["case_id"]], _meta=meta_of(res, 1)))
                except LLMError as e2:
                    out[r["case_id"]] = finish(r, {"_meta": {"error": str(e2)[:300]}, "_parse_failed": True})
        with lock:
            store.update(out)
            for c in out.values():
                stats["fallback" if c.get("_parse_failed") else "ok"] += 1
            SLOTS_FILE.parent.mkdir(parents=True, exist_ok=True)
            SLOTS_FILE.write_text(json.dumps(store, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
            print(f"{time.strftime('%H:%M:%S')} {stats['ok'] + stats['fallback']}/{len(todo)} {stats}", file=sys.stderr, flush=True)

    with ThreadPoolExecutor(max_workers=3) as ex:
        list(ex.map(work, enumerate(chunks)))
    print(json.dumps(stats))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
