"""Independent evaluator (SPEC §7). Re-implements the checks from raw sqlite; does NOT import campaign_agent.

Usage (from repo root):
  python code/evaluation/main.py --output output.csv [--requests dataset/marketing_requests.csv]
         [--samples] [--judge N]
Writes code/evaluation/evaluation.md with one verdict per case grouped Evidence / Reasoning / Decision.
Verdicts: PASS (all deterministic checks pass), WARN (soft issues or LLM-judge concerns), FAIL (hard violation).
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sqlite3
import sys
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
INVALID_DEF = re.compile(r"placeholder|review still open|reconciliation pending|operational dashboard export|"
                         r"planning deck|provisional", re.I)


def rows(db: Path, table: str) -> list[dict]:
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in con.execute(f"SELECT * FROM {table}")]
    finally:
        con.close()


class Raw:
    def __init__(self, d: Path):
        self.scopes = {r["scope_id"]: r for r in rows(d / "case_scopes.sqlite", "case_scopes")}
        self.dels = {r["delivery_id"]: r for r in rows(d / "delivery_report.sqlite", "delivery_report")}
        self.out = defaultdict(list)
        for r in rows(d / "outcome_reports.sqlite", "outcome_reports"):
            self.out[r["delivery_id"]].append(r)
        self.sec = defaultdict(list)
        for r in rows(d / "secondary_reports.sqlite", "secondary_reports"):
            self.sec[r["delivery_id"]].append(r)
        self.limits = defaultdict(list)
        for r in rows(d / "ad_limits.sqlite", "ad_limits"):
            self.limits[(r["scope_id"], r["ad_id"])].append(r)
        self.ab = defaultdict(list)
        for r in rows(d / "ab_tests.sqlite", "ab_tests"):
            self.ab[r["comparison_id"]].append(r)
        self.ids = set(self.scopes) | set(self.dels) | {r["report_id"] for v in self.out.values() for r in v} | \
            {r["report_id"] for v in self.sec.values() for r in v} | {r["limit_id"] for v in self.limits.values() for r in v} | \
            set(self.ab) | {r["arm_id"] for v in self.ab.values() for r in v} | \
            {r["ad_id"] for r in rows(d / "ads.sqlite", "ads")} | \
            {r["segment_report_id"] for r in rows(d / "video_segment_metrics.sqlite", "video_segment_metrics")}
        for p in (d / "campaign_briefs").glob("*.md"):
            m = re.search(r"`(campaign_\d+)`", p.read_text(encoding="utf-8"))
            if m:
                self.ids.add(m.group(1))

    def pair_metrics(self, ad, scope, req):
        """Independent recomputation: per delivery, latest outcome report for the event reported by as_of whose
        definition is not flagged; pool settled deliveries; secondary pooled when every delivery is settled."""
        as_of = req["as_of"]
        spend = outc = num = den = 0
        settled = sec_ok = 0
        n = 0
        sec_pending = False
        for d in self.dels.values():
            if d["ad_id"] != ad or d["scope_id"] != scope or d["delivery_date"] > as_of:
                continue
            n += 1
            cands = [r for r in self.out[d["delivery_id"]] if r["event"] == req["success_event"]
                     and r["reported_on"] <= as_of and not INVALID_DEF.search(r["measurement_definition"] or "")]
            if cands:
                r = max(cands, key=lambda x: x["reported_on"])
                if r["count"] is not None and not (r["settles_on"] and r["settles_on"] > as_of):
                    spend += d["spend_usd"]
                    outc += r["count"]
                    settled += 1
            sc = [r for r in self.sec[d["delivery_id"]] if r["metric"] == req["secondary_metric"] and r["reported_on"] <= as_of]
            if sc:
                r = max(sc, key=lambda x: x["reported_on"])
                if r["numerator"] is not None and not (r["settles_on"] and r["settles_on"] > as_of):
                    num += r["numerator"]
                    den += r["denominator"] or 0
                    sec_ok += 1
                else:
                    sec_pending = True
            else:
                sec_pending = True
        cpo = spend / outc if settled and outc else None
        rate = Fraction(100 * num, den) if den and not sec_pending else None  # exact
        return {"deliveries": n, "spend": spend if settled else None, "outcomes": outc if settled else None,
                "cpo": cpo, "rate": rate}


def ok_limit(v, op, lim):
    """Exact comparison: v is a Fraction (or a reported decimal), lim the request's limit string/number."""
    v = v if isinstance(v, Fraction) else Fraction(str(v))
    lim = Fraction(str(lim))
    return {"<=": v <= lim, "<": v < lim, ">=": v >= lim, ">": v > lim}[op.strip()]


def evaluate_case(raw: Raw, req: dict, row: dict, trace: list[dict] | None) -> dict:
    ev, rs, dc = [], [], []   # (severity, message)
    case_scopes = {s for s, r in raw.scopes.items() if r["case_id"] == req["case_id"]}
    J = {}
    for k in ("allocations_json", "decision_metrics_json", "creative_recommendations_json", "comparisons_json",
              "evidence_refs_json"):
        try:
            J[k] = json.loads(row[k])
            if not isinstance(J[k], list):
                dc.append(("FAIL", f"{k} not an array"))
        except Exception as e:  # noqa: BLE001
            dc.append(("FAIL", f"{k} invalid JSON: {e}"))
            J[k] = []
    # ---------------- Evidence
    cited = [r.get("source_id") for r in J["evidence_refs_json"]]
    missing = [c for c in cited if c not in raw.ids and c not in (req["case_id"], req["campaign_id"])]
    if missing:
        ev.append(("FAIL", f"cited IDs not found: {missing[:5]}"))
    for c in cited:
        if c and c.startswith("scope_") and c in raw.scopes and raw.scopes[c]["case_id"] not in (req["case_id"], None):
            ev.append(("FAIL", f"cites another case's scope {c}"))
    post = [c for c in cited if c and c.startswith(("outcome-report_", "secondary-report_"))
            and any(r["report_id"] == c and r["reported_on"] > req["as_of"]
                    for v in (raw.out, raw.sec) for rr in v.values() for r in rr if r["report_id"] == c)]
    used_post = [c for c in post if not any(r["source_id"] == c and re.search(r"not used|post_cutoff|pending", r.get("detail", ""))
                                            for r in J["evidence_refs_json"])]
    if used_post:
        ev.append(("FAIL", f"post-cutoff reports cited as used: {used_post[:4]}"))
    if trace is None:
        ev.append(("WARN", "no agent trace for case"))
    else:
        steps = [t["step"] for t in trace]
        if "retrieve" not in steps:
            ev.append(("FAIL", "trace has no retrieval step"))
        retrieved = set(next((t.get("source_ids_retrieved", []) for t in trace if t["step"] == "retrieve"), []))
        rep = [c for c in cited if c and c.startswith(("outcome-report_", "secondary-report_", "delivery_"))]
        if rep and not set(rep) <= retrieved | {x for t in trace for x in [y.get("report_id") for y in t.get("tagged", [])]}:
            ev.append(("WARN", "some cited records not in the trace's retrieval list"))
    if not any(c == req["campaign_id"] for c in cited):
        ev.append(("WARN", "brief not cited"))
    # ---------------- Decision
    budget = float(req["budget_usd"])
    total = 0.0
    per_scope = defaultdict(float)
    op, lim = req["secondary_operator"], req["secondary_limit_pct"]
    for a in J["allocations_json"]:
        sid, ad, usd = a["scope"]["scope_id"], a["ad_variant_id"], float(a["allocation_usd"])
        total += usd
        per_scope[sid] += usd
        if sid not in case_scopes:
            dc.append(("FAIL", f"{ad} funded outside case scopes ({sid})"))
            continue
        if not raw.scopes[sid]["eligible"]:
            dc.append(("FAIL", f"{ad} funded in ineligible {sid}"))
        m = raw.pair_metrics(ad, sid, req)
        if m["rate"] is None:
            dc.append(("FAIL", f"{ad}/{sid} funded without a settled {req['secondary_metric']}"))
        elif not ok_limit(m["rate"], op, lim):
            dc.append(("FAIL", f"{ad}/{sid} funded with {float(m['rate']):.2f}% failing {op} {lim}%"))
        lims = [r for r in raw.limits[(sid, ad)] if r["effective_on"] <= req["as_of"] and r["reported_on"] <= req["as_of"]
                and r["max_spend_usd"] is not None]
        if lims and usd > max(r["max_spend_usd"] for r in lims) + 0.005:
            dc.append(("FAIL", f"{ad}/{sid} ${usd} above every applicable ad limit"))
        elif lims and usd > max(lims, key=lambda r: (r["effective_on"], r["reported_on"]))["max_spend_usd"] + 0.005:
            dc.append(("WARN", f"{ad}/{sid} ${usd} above the latest ad limit row (check signed vs superseded)"))
    for sid, used in per_scope.items():
        cap = raw.scopes.get(sid, {}).get("max_spend_usd")
        if cap is not None and used > cap + 0.005:
            dc.append(("FAIL", f"{sid} ${used} exceeds scope cap ${cap}"))
    try:
        unal = float(row["unallocated_budget_usd"])
        if abs(total + unal - budget) > 0.01:
            dc.append(("FAIL", f"budget does not reconcile ({total} + {unal} != {budget})"))
    except ValueError:
        dc.append(("FAIL", "unallocated_budget_usd not numeric"))
    if total > budget + 0.01:
        dc.append(("FAIL", "allocations exceed budget"))
    # ---------------- Reasoning
    for e in J["decision_metrics_json"]:
        ad, sid = e.get("ad_variant_id"), (e.get("scope") or {}).get("scope_id")
        if sid not in raw.scopes:
            rs.append(("FAIL", f"metric for unknown scope {sid}"))
            continue
        m = raw.pair_metrics(ad, sid, req)
        p, s = e.get("primary", {}), e.get("secondary", {})
        if p.get("name") == "cost_per_outcome" and p.get("status") == "confirmed" and m["cpo"] is not None \
                and p.get("value") is not None and abs(p["value"] - m["cpo"]) > 0.011:
            rs.append(("WARN", f"{ad}/{sid} CPO {p['value']} vs recomputed {m['cpo']:.2f}"))
        if s.get("status") == "confirmed" and m["rate"] is not None and s.get("value") is not None \
                and abs(s["value"] - float(m["rate"])) > 0.011:
            rs.append(("WARN", f"{ad}/{sid} secondary {s['value']} vs recomputed {float(m['rate']):.2f}"))
        if s.get("status") == "confirmed" and s.get("meets_limit") is not None and m["rate"] is not None \
                and s["meets_limit"] != ok_limit(m["rate"], op, lim):
            rs.append(("FAIL", f"{ad}/{sid} meets_limit inconsistent with value"))
        if s.get("status") in ("pending", "unavailable") and s.get("meets_limit") is not None:
            rs.append(("FAIL", f"{ad}/{sid} meets_limit set while secondary {s['status']}"))
    for c in J["comparisons_json"]:
        if c.get("status") == "analyzed":
            cid = c.get("comparison_id")
            if cid not in raw.ab:
                rs.append(("FAIL", f"analyzed comparison {cid} not in ab_tests"))
            elif set(c.get("arms", [])) != {r["arm_id"] for r in raw.ab[cid]}:
                rs.append(("FAIL", f"{cid} arms do not match ab_tests"))
            if not c.get("finding"):
                rs.append(("WARN", f"{cid} has no finding"))
        elif c.get("status") == "proposed":
            for k in ("arms", "varied", "held_fixed", "decision_rule"):
                if not c.get(k):
                    rs.append(("WARN", f"proposed test missing {k}"))
            if c.get("estimated_cost_usd") is not None:
                cb = c.get("cost_breakdown") or {}
                exp = 2 * float(cb.get("per_arm_usd", 0)) + sum(float(f["usd"]) for f in cb.get("one_time_fees", []))
                if abs(exp - float(c["estimated_cost_usd"])) > 0.01:
                    rs.append(("FAIL", f"test cost {c['estimated_cost_usd']} != 2 arms + fees {exp}"))
                avail = budget - total
                if abs(float(c.get("available_for_test_usd", -1)) - avail) > 0.01:
                    rs.append(("FAIL", f"available_for_test_usd {c.get('available_for_test_usd')} != budget - rollout {avail:.2f}"))
                if c.get("fits_budget") is True and float(c["estimated_cost_usd"]) > avail + 0.01:
                    rs.append(("FAIL", "fits_budget true but cost exceeds available"))
    q_tests = re.sub(r"test[- ](drive|drives|mode)\b", "", req["question"], flags=re.I)
    if re.search(r"\b(test|comparison|a/b)\b", q_tests, re.I) and not J["comparisons_json"]:
        rs.append(("WARN", "question mentions a test/comparison but none reported"))
    if not (row.get("rationale") or "").strip():
        rs.append(("FAIL", "empty rationale"))
    return {"Evidence": ev, "Reasoning": rs, "Decision": dc}


def verdict(res: dict) -> str:
    sev = [s for v in res.values() for s, _ in v]
    return "FAIL" if "FAIL" in sev else "WARN" if "WARN" in sev else "PASS"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=str(REPO / "dataset"))
    ap.add_argument("--output", default=str(REPO / "output.csv"))
    ap.add_argument("--requests", default=None)
    ap.add_argument("--traces", default=str(HERE / "traces"))
    ap.add_argument("--report", default=str(HERE / "evaluation.md"))
    ap.add_argument("--samples", action="store_true", help="also compare against sample_output.csv")
    ap.add_argument("--judge", type=int, default=0, help="LLM-judge up to N cases (WARN-only)")
    ap.add_argument("--judge-minutes", type=float, default=0, help="stop judging after this many minutes (0 = no limit)")
    a = ap.parse_args()
    d = Path(a.dataset)
    raw = Raw(d)
    reqs = {r["case_id"]: r for r in csv.DictReader(open(a.requests or d / "marketing_requests.csv", encoding="utf-8"))}
    out = {r["case_id"]: r for r in csv.DictReader(open(a.output, encoding="utf-8", newline=""))}
    results = {}
    for cid, req in reqs.items():
        tp = Path(a.traces) / f"{cid}.jsonl"
        trace = [json.loads(x) for x in tp.read_text(encoding="utf-8").splitlines()] if tp.exists() else None
        if cid not in out:
            results[cid] = {"Evidence": [], "Reasoning": [], "Decision": [("FAIL", "no output row")]}
            continue
        results[cid] = evaluate_case(raw, req, out[cid], trace)
    sample_lines = []
    if a.samples:
        sreq = {r["case_id"]: r for r in csv.DictReader(open(d / "sample_marketing_requests.csv", encoding="utf-8"))}
        exp = {r["case_id"]: r for r in csv.DictReader(open(d / "sample_output.csv", encoding="utf-8"))}
        sys.path.insert(0, str(HERE.parent))
        sample_lines.append(f"Sample allocation agreement is checked by `code/tests/check_samples.py` ({len(sreq)} cases).")
    if a.judge:
        sys.path.insert(0, str(HERE))
        from judge import judge_cases  # noqa: E402  (LLM judge, WARN-only)
        import time as _t
        dl = _t.time() + 60 * a.judge_minutes if a.judge_minutes else None
        for cid, notes in judge_cases(list(reqs.values())[:a.judge], out, deadline=dl).items():
            for n in notes:
                results[cid]["Reasoning"].append(("WARN", f"LLM judge: {n}"))
    judge_line = "LLM judge: not run."
    if a.judge:
        from judge import JUDGED, USAGE
        models = sorted({f"{u['provider']}/{u['model']}" for u in USAGE})
        judge_line = (f"LLM judge (WARN-only): {len(set(JUDGED))} of {len(results)} cases judged"
                      f" ({', '.join(models) or 'no model reached'}); flagged claims appear as Reasoning WARN.")
    counts = defaultdict(int)
    for r in results.values():
        counts[verdict(r)] += 1
    group_fail = {g: sum(1 for r in results.values() if any(s == "FAIL" for s, _ in r[g])) for g in ("Evidence", "Reasoning", "Decision")}
    lines = ["# Evaluation report", "",
             f"Output: `{Path(a.output).name}` · cases: {len(results)} · PASS {counts['PASS']} · WARN {counts['WARN']} · FAIL {counts['FAIL']}",
             "", "Checks are an independent re-implementation from the raw sqlite files (no agent code imported).",
             "- **Evidence**: cited IDs exist, scopes belong to the case, no post-cutoff report cited as used, "
             "trace shows a retrieval step covering cited records, brief cited.",
             "- **Reasoning**: CPO and secondary rates recomputed from raw reports match, meets_limit consistent, "
             "analyzed comparisons match ab_tests arms, proposed-test cost = 2 arms + fees and available = budget − rollout.",
             "- **Decision**: funded scopes eligible and in-case, secondary settled and within limit (recomputed), "
             "scope caps and ad limits respected, budget reconciles.",
             "", judge_line, "", "**What this evaluator cannot verify**",
             "- Prose quality beyond the checks above: it confirms that rationale numbers and IDs are consistent with the "
             "structured fields (and the optional LLM judge flags unsupported claims, WARN-only), not that the "
             "explanation is the clearest or most persuasive one.",
             "- Interpretation of the request: rule slots the agent's LLM extracted (minimum outcomes, signed values, "
             "shared caps, test terms, overrides) are taken as given; a misread question that still yields a "
             "self-consistent plan passes.",
             "- Creative judgments: clearance verdicts and creative suggestions are checked for a verbatim quote or a "
             "checkable reference, not for whether the creative actually meets the requirement or would perform better.",
             "- Untested assumptions shared with the agent, which no raw-data check can confirm: a null `max_spend_usd` "
             "means no scope cap (not zero); `max_confirmed_outcomes` ranks by outcomes per dollar; settled deliveries "
             "of an ad × scope are pooled while pending ones are excluded (and any pending secondary makes the pair pending); "
             "ad-limit capacity in units is priced at the pooled historical cost per outcome.",
             "- Media evidence: 12 of 28 videos have OCR text but no scene description, so requirements about non-text "
             "visuals in those videos cannot be confirmed either way.",
             "", f"Cases with a FAIL by group: {group_fail}", *sample_lines, "",
             "| case_id | verdict | Evidence | Reasoning | Decision |", "|---|---|---|---|---|"]

    def cell(items):
        if not items:
            return "ok"
        return "<br>".join(f"{s}: {m}".replace("|", "/") for s, m in items[:4])

    for cid in sorted(results, key=lambda c: int(re.sub(r"\D", "", c) or 0)):
        r = results[cid]
        lines.append(f"| {cid} | {verdict(r)} | {cell(r['Evidence'])} | {cell(r['Reasoning'])} | {cell(r['Decision'])} |")
    Path(a.report).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"cases": len(results), **counts, "fail_by_group": group_fail}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
