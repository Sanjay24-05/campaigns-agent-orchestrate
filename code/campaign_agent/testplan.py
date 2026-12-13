"""Proposed-test arithmetic (SPEC §3.7). All numbers here; the LLM only names arms and writes the decision rule."""
from __future__ import annotations

import math
from datetime import date, timedelta

from .allocate import Plan, num
from .data import fnum

TEST_FAMILIES = {"split_draft_test", "shared_cap", "revise_after_launch", "credited_edit_ab", "test_slot_feasibility",
                 "test_pricing_deadline", "experiment_validity", "ab_report_review", "placement_review",
                 "creative_clearance", "deck_misattribution", "creative_next_dollar"}


def testing_allowance(brief: str) -> float | None:
    import re
    m = re.search(r"Testing allowance\*\*\s*Up to USD\s*([\d,.]+)", brief or "")
    return float(m.group(1).replace(",", "")) if m else None


def wants_test(req: dict, slots: dict) -> bool:
    import re
    q = req["question"].lower()
    asked = re.search(r"\b(propose|recommend|design|assess|specify|suggest|plan|give)\b[^.?]*\b(a/b test|test|comparison|experiment)\b", q)
    return bool(asked) or bool(slots.get("test_terms")) or (
        slots.get("_family") in TEST_FAMILIES and any(w in q for w in ("test", "comparison", "a/b", "experiment")))


def feasibility(req: dict, slots: dict, plan: Plan, brief: str) -> dict:
    """Cost, budget fit and (if a test deadline is given) timing for a two-arm test."""
    tt = slots.get("test_terms") or {}
    out: dict = {}
    per_arm = fnum(tt.get("per_arm"))
    fees = [f for f in (tt.get("fees") or []) if f.get("usd") is not None]
    rollout = sum(float(a["allocation_usd"]) for a in plan.allocations)
    available = round(float(req["budget_usd"]) - rollout, 2)
    allowance = testing_allowance(brief)
    if per_arm is not None:
        cost = round(2 * per_arm + sum(float(f["usd"]) for f in fees), 2)
        out["estimated_cost_usd"] = num(cost)
        out["cost_breakdown"] = {"per_arm_usd": num(per_arm), "arms": 2,
                                 "one_time_fees": [{"name": f.get("name") or "fee", "usd": num(float(f["usd"]))} for f in fees]}
        out["available_for_test_usd"] = num(available)
        fits = cost <= available + 1e-9
        if allowance is not None:
            out["testing_allowance_usd"] = num(allowance)
            fits = fits and cost <= allowance + 1e-9
        out["fits_budget"] = fits
    else:
        out["available_for_test_usd"] = num(available)
        if allowance is not None:
            out["testing_allowance_usd"] = num(allowance)
    rec, per_day, avail = fnum(tt.get("recipients")), fnum(tt.get("per_day")), fnum(tt.get("available"))
    if rec is not None and avail is not None:
        out["sample_supply_ok"] = avail >= rec
        out["recipients_per_arm_required"] = num(rec)
        out["recipients_per_arm_available"] = num(avail)
        if avail < rec:
            out["fits_budget"] = False if "fits_budget" in out else None
            out["infeasible_reason"] = f"only {num(avail)} eligible recipients per arm, {num(rec)} required"
    deadline = slots.get("result_deadline")
    if rec is not None and per_day:
        per_arm_day = per_day if (tt.get("per_day_basis") or "per_arm") == "per_arm" else per_day / 2
        delivery_days = math.ceil(rec / per_arm_day)
        review = int(fnum(tt.get("review_days")) or 0)
        start = tt.get("start") or req["as_of"]
        try:
            d0 = date.fromisoformat(start)
            result = d0 + timedelta(days=delivery_days + review)
            out["timing"] = {"start": start, "start_is_day_zero": True, "delivery_days": delivery_days,
                             "review_days": review, "result_date": result.isoformat(),
                             "start_assumed_as_of": not tt.get("start")}
            if deadline:
                out["result_deadline"] = deadline
                out["fits_deadline"] = result.isoformat() <= deadline
        except ValueError:
            pass
    return out
