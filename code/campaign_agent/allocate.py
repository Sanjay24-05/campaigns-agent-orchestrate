"""Deterministic allocation engine (SPEC §3.4–3.5). The LLM never computes any of this."""
from __future__ import annotations

from dataclasses import dataclass, field

from .data import Dataset, fnum, id_num
from .evidence import EvidenceBuilder, PairEvidence, meets

EPS = 1e-9


@dataclass
class Candidate:
    ev: PairEvidence
    excluded_reason: str | None = None
    ad_cap: float | None = None          # dollars, None = no ad-level cap
    ad_cap_sources: list[str] = field(default_factory=list)
    score: float | None = None           # higher is better
    allocation: float = 0.0
    flags: list[str] = field(default_factory=list)
    projection: dict | None = None       # full-budget block projection (status projected)


@dataclass
class Plan:
    candidates: list[Candidate]
    allocations: list[dict]
    unallocated: float
    scope_caps: dict[str, float | None]
    ineligible_scopes: list[str]
    notes: list[str] = field(default_factory=list)
    clearance_details: dict = field(default_factory=dict)


def limit_reason_labels(row: dict, reason_labels: dict[str, list[str]]) -> set[str]:
    from .evidence import mask_text
    return set(reason_labels.get(mask_text(row["reason"]), []) or [])


def ad_cap_for(ds: Dataset, scope_id: str, ad_id: str, as_of: str, ev: PairEvidence,
               reason_labels: dict[str, list[str]]) -> tuple[float | None, list[str], list[str]]:
    """Return (cap_usd or None, cited limit ids, flags). R1-Q5(i), R2-Q2."""
    rows = [r for r in ds.limits_by_scope_ad.get((scope_id, ad_id), [])
            if r["effective_on"] <= as_of and r["reported_on"] <= as_of]
    if not rows:
        return None, [], []
    flags: list[str] = []
    labeled = [(r, limit_reason_labels(r, reason_labels)) for r in rows]
    usable = [(r, l) for r, l in labeled if not (l & {"superseded", "next_window"})]
    if not usable:
        return None, [r["limit_id"] for r in rows], ["only superseded/next-window limits"]
    signed = [(r, l) for r, l in usable if "signed" in l]
    key = lambda rl: (rl[0]["effective_on"], rl[0]["reported_on"], id_num(rl[0]["limit_id"]))
    if signed:
        chosen = max(signed, key=key)[0]
        restrict = []
    else:
        chosen = max(usable, key=key)[0]
        restrict = []
        if reason_labels and "provisional" in limit_reason_labels(chosen, reason_labels):
            flags.append(f"{chosen['limit_id']} provisional; applied as restriction only")
    caps = []
    if chosen["max_spend_usd"] is not None:
        caps.append(chosen["max_spend_usd"])
    if chosen["remaining_capacity"] is not None:
        if ev.outcomes:
            from decimal import ROUND_DOWN, Decimal
            dollars = (Decimal(chosen["remaining_capacity"]) * Decimal(str(ev.spend)) / Decimal(ev.outcomes)) \
                .quantize(Decimal("0.01"), rounding=ROUND_DOWN)
            caps.append(float(dollars))
        else:
            caps.append(0.0)
            flags.append(f"{chosen['limit_id']} capacity cannot be priced: zero historical outcomes")
    caps += restrict
    return (min(caps) if caps else None), [chosen["limit_id"]], flags


def signed_value(slots: dict, ad_id: str, as_of: str):
    """Signed per-ad contribution in force at as_of (latest effective version), or None."""
    sv = slots.get("signed_values") or []
    if isinstance(sv, dict):
        return sv.get(ad_id)
    rows = [x for x in sv if x.get("ad") == ad_id and x.get("usd") is not None
            and (not x.get("effective_on") or x["effective_on"] <= as_of)]
    return max(rows, key=lambda x: x.get("effective_on") or "")["usd"] if rows else None


def current_shared_caps(slots: dict, as_of: str) -> list[dict]:
    """For each ad group keep only the latest cap version effective by as_of."""
    best: dict[frozenset, dict] = {}
    for x in slots.get("shared_caps") or []:
        if x.get("amount") is None or (x.get("effective_on") and x["effective_on"] > as_of):
            continue
        k = frozenset(x.get("ads") or [])
        if k not in best or (x.get("effective_on") or "") >= (best[k].get("effective_on") or ""):
            best[k] = x
    return list(best.values())


def score(ev: PairEvidence, req: dict, slots: dict) -> float | None:
    obj = req["objective"]
    if ev.outcomes is None:
        return None
    if obj == "cost_per_outcome":
        return None if ev.outcomes == 0 else -(ev.spend / ev.outcomes)
    if obj == "max_confirmed_outcomes":
        return ev.outcomes / ev.spend if ev.spend > 0 else None
    if obj == "net_value":
        signed = signed_value(slots, ev.ad_id, req["as_of"])
        value = fnum(signed) if signed is not None else (
            fnum(slots.get("outcome_value")) if slots.get("outcome_value") is not None else fnum(req.get("outcome_value_usd")))
        inc = fnum(slots.get("incentive")) if slots.get("incentive") is not None else fnum(req.get("incentive_cost_usd"))
        if value is None or ev.spend <= 0:
            return None
        net = (value - (inc or 0.0)) * ev.outcomes - ev.spend
        return net / ev.spend
    return None


def build_plan(ds: Dataset, req: dict, slots: dict | None = None,
               def_labels: dict | None = None, reason_labels: dict | None = None,
               clearance: dict[str, bool | None] | None = None) -> Plan:
    slots = slots or {}
    reason_labels = reason_labels or {}
    clearance = clearance or {}
    clear_details = clearance.get("details") if isinstance(clearance.get("details"), dict) else {}
    if "ads" in clearance and isinstance(clearance.get("ads"), dict):
        clearance = dict(clearance["ads"])
        for ad, d in clear_details.items():  # rule CLEAR: a "no" counts only with a verified verbatim quote
            if clearance.get(ad) is False and not d.get("quote_verified"):
                clearance[ad] = None
    # Decision CLEAR (participant, 2026-12-13): a verified "no" excludes; "unknown" is excluded only when
    # another ad in the case is verified "yes"; with no verified ad, unknown ads stay eligible (flagged).
    any_verified = any(v is True for v in clearance.values())
    as_of = req["as_of"]
    budget = float(req["budget_usd"])
    op = req["secondary_operator"]
    limit = float(req["secondary_limit_pct"])
    eb = EvidenceBuilder(ds, def_labels, slots.get("report_overrides") or [])
    scopes = ds.scopes_by_case.get(req["case_id"], [])
    closed_slot = set(slots.get("closed_scopes") or [])
    scope_caps: dict[str, float | None] = {}
    inel = []
    cands: list[Candidate] = []
    min_out = slots.get("min_outcomes")
    for s in sorted(scopes, key=lambda s: id_num(s["scope_id"])):
        sid = s["scope_id"]
        if not s["eligible"]:
            inel.append(sid)
        scope_caps[sid] = s["max_spend_usd"]
        ads = sorted({d["ad_id"] for d in ds.deliveries_by_scope.get(sid, []) if d["delivery_date"] <= as_of},
                     key=id_num)
        for ad in ads:
            ev = eb.pair(ad, sid, req)
            c = Candidate(ev)
            if not s["eligible"]:
                c.excluded_reason = "scope not eligible"
            elif sid in closed_slot or s["max_spend_usd"] == 0:
                c.excluded_reason = "scope closed (cap 0)"
            elif ev.outcome_status != "confirmed":
                c.excluded_reason = f"primary outcome {ev.outcome_status} at cutoff"
            elif ev.sec_status != "confirmed":
                c.excluded_reason = f"secondary {req['secondary_metric']} {ev.sec_status} at cutoff"
            elif not meets(ev.sec_frac, op, req["secondary_limit_pct"]):
                c.excluded_reason = f"secondary {ev.sec_rate:.2f}% fails {op} {limit:g}%"
            elif min_out is not None and (ev.outcomes or 0) < int(min_out):
                c.excluded_reason = f"{ev.outcomes} confirmed outcomes below required minimum {int(min_out)}"
            elif clearance.get(ad) is False:
                c.excluded_reason = "creative clearance not satisfied"
            elif ad in clearance and clearance[ad] is None and any_verified:
                c.excluded_reason = "creative clearance unverified while another ad is verified"
            else:
                c.score = score(ev, req, slots)
                if c.score is None:
                    if req["objective"] == "net_value" and slots.get("signed_values") and signed_value(slots, ad, as_of) is None:
                        c.excluded_reason = "no signed contribution value in force at cutoff"
                    else:
                        c.excluded_reason = "objective metric undefined (zero outcomes or missing value)"
                elif req["objective"] == "net_value" and c.score <= 0:
                    c.excluded_reason = "net value not positive"
            cap, ids, flags = ad_cap_for(ds, sid, ad, as_of, ev, reason_labels)
            if ad in clearance and clearance[ad] is None and not any_verified:
                flags = flags + ["creative clearance unverified (no ad verified); eligible by rule CLEAR"]
            c.ad_cap, c.ad_cap_sources, c.flags = cap, ids, flags
            cands.append(c)

    if slots.get("blocks") and (slots.get("_family") == "full_budget_blocks" or req["objective"] == "net_value"):
        bp = _plan_blocks(cands, req, slots, budget, scope_caps, inel)
        bp.clearance_details = clear_details
        return bp

    # Greedy fill, ranked globally (R1-Q5b). Ties: more outcomes, less spend, numeric ad_id, numeric scope.
    live = [c for c in cands if c.excluded_reason is None]
    live.sort(key=lambda c: (-c.score, -(c.ev.outcomes or 0), c.ev.spend, id_num(c.ev.ad_id), id_num(c.ev.scope_id)))
    remaining = budget
    scope_used: dict[str, float] = {}
    shared = [dict(x, used=0.0) for x in current_shared_caps(slots, as_of)]
    for c in live:
        if remaining <= EPS:
            break
        sid = c.ev.scope_id
        room = remaining
        cap = scope_caps.get(sid)
        if cap is not None:
            room = min(room, cap - scope_used.get(sid, 0.0))
        if c.ad_cap is not None:
            room = min(room, c.ad_cap)
        for sc in shared:
            if c.ev.ad_id in (sc.get("ads") or []):
                room = min(room, float(sc["amount"]) - sc["used"])
        room = round(max(room, 0.0), 2)
        if room <= EPS:
            continue
        c.allocation = room
        remaining = round(remaining - room, 2)
        scope_used[sid] = scope_used.get(sid, 0.0) + room
        for sc in shared:
            if c.ev.ad_id in (sc.get("ads") or []):
                sc["used"] += room
    allocs = [{"ad_variant_id": c.ev.ad_id, "scope": {"scope_id": c.ev.scope_id}, "allocation_usd": num(c.allocation)}
              for c in live if c.allocation > EPS]
    return Plan(cands, allocs, num(round(remaining, 2)), scope_caps, inel, clearance_details=clear_details)


def num(x: float):
    """Render integral floats as ints (matches sample style), else 2-decimal floats."""
    x = round(x, 2)
    return int(x) if abs(x - round(x)) < 1e-9 else x


NET_ONLY = ("net value not positive",)


def _plan_blocks(cands, req, slots, budget, scope_caps, inel) -> Plan:
    """Full-budget alternatives: use at most one block. projected = floor(price * hist outcomes / hist spend);
    net = (signed value - incentive) * projected - price. Pick the highest positive net (SPEC §3.5, case_59 pattern)."""
    import math
    by = {(c.ev.ad_id, c.ev.scope_id): c for c in cands}
    inc = fnum(slots.get("incentive")) if slots.get("incentive") is not None else (fnum(req.get("incentive_cost_usd")) or 0.0)
    best = None
    for b in slots["blocks"]:
        c = by.get((b.get("ad"), b.get("scope")))
        if c is None:
            continue
        price = fnum(b.get("price")) or budget
        if c.excluded_reason and c.excluded_reason not in NET_ONLY:
            continue
        c.excluded_reason = None
        val = signed_value(slots, c.ev.ad_id, req["as_of"])
        if val is None and req.get("outcome_value_usd"):
            val = fnum(req["outcome_value_usd"])
        if val is None or not c.ev.outcomes or c.ev.spend <= 0:
            c.excluded_reason = "block cannot be valued (no signed value or no settled history)"
            continue
        from decimal import Decimal
        D = lambda x: Decimal(str(x))  # noqa: E731
        proj = int((D(price) * c.ev.outcomes / D(c.ev.spend)).to_integral_value(rounding="ROUND_FLOOR"))
        net = float(((D(val) - D(inc)) * proj - D(price)).quantize(Decimal("0.01")))
        c.projection = {"price": price, "projected_outcomes": proj, "value_per_outcome": float(val),
                        "incentive": inc, "projected_net_value": net}
        if price > budget + 1e-9:
            c.excluded_reason = f"block price ${price} exceeds budget"
        elif net <= 0:
            c.excluded_reason = f"projected net value ${net} not positive"
        elif best is None or net > best.projection["projected_net_value"] or (
                net == best.projection["projected_net_value"] and id_num(c.ev.ad_id) < id_num(best.ev.ad_id)):
            best = c
    for c in cands:
        if c.excluded_reason is None and c is not best:
            c.excluded_reason = "alternative block not chosen (lower projected net value)" if c.projection else \
                "not a listed full-budget block"
    allocs = []
    remaining = budget
    if best:
        best.allocation = best.projection["price"]
        remaining = round(budget - best.allocation, 2)
        allocs.append({"ad_variant_id": best.ev.ad_id, "scope": {"scope_id": best.ev.scope_id},
                       "allocation_usd": num(best.allocation)})
    return Plan(cands, allocs, num(remaining), scope_caps, inel, ["full_budget_blocks"])
