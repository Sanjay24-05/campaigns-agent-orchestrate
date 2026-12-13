"""Evidence retrieval and tagging (SPEC §3.1–3.4). Tag, don't drop."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from .data import Dataset, fnum, id_num

INVALID_DEF_LABELS = {"placeholder", "non_outcome_export", "provisional"}


def mask_text(s: str | None) -> str:
    """Mask dates and numbers so near-identical definition/reason strings dedupe (R1-Q4)."""
    if not s:
        return ""
    s = re.sub(r"\d{4}-\d{2}-\d{2}", "<DATE>", s)
    s = re.sub(r"\$?\d+(?:[.,]\d+)*%?", "<N>", s)
    return s.strip()


@dataclass
class ReportPick:
    report: dict | None           # chosen report (None = no usable report)
    status: str                   # confirmed | pending | unavailable | partial_window
    tagged: list[dict] = field(default_factory=list)  # [{report_id, tags:[...]}] for citation


@dataclass
class PairEvidence:
    ad_id: str
    scope_id: str
    deliveries: list[str]
    spend: float = 0.0
    outcomes: int | None = None
    outcome_status: str = "unavailable"
    sec_num: int | None = None
    sec_den: int | None = None
    sec_status: str = "unavailable"
    sec_window_days: int | None = None
    outcome_reports: list[str] = field(default_factory=list)
    secondary_reports: list[str] = field(default_factory=list)
    tagged: list[dict] = field(default_factory=list)
    pending_deliveries: list[str] = field(default_factory=list)

    @property
    def cpo(self) -> float | None:
        if self.outcomes is None or self.outcomes == 0:
            return None
        return self.spend / self.outcomes

    @property
    def sec_frac(self):
        """Exact secondary rate in percent as a Fraction (for limit checks)."""
        from fractions import Fraction
        if self.sec_num is None or not self.sec_den:
            return None
        return Fraction(100 * self.sec_num, self.sec_den)

    @property
    def sec_rate(self) -> float | None:
        if self.sec_num is None or not self.sec_den:
            return None
        return 100.0 * self.sec_num / self.sec_den


class EvidenceBuilder:
    def __init__(self, ds: Dataset, def_labels: dict[str, list[str]] | None = None,
                 overrides: list[dict] | None = None):
        self.ds = ds
        self.def_labels = def_labels or {}
        self.overrides = overrides or []

    def _def_tags(self, r: dict) -> set[str]:
        return set(self.def_labels.get(mask_text(r.get("measurement_definition")), []) or [])

    def pick_outcome(self, delivery_id: str, event: str, as_of: str) -> ReportPick:
        cands = [r for r in self.ds.outcomes_by_delivery.get(delivery_id, []) if r["event"] == event]
        tagged = []
        usable = []
        allow_pending_latest = any(o.get("rule") == "latest_published_even_if_pending" and
                                   o.get("target") in ("outcome", "primary", event) for o in self.overrides)
        for r in cands:
            tags = []
            if r["reported_on"] > as_of:
                tags.append("post_cutoff")
            dt = self._def_tags(r)
            bad = dt & INVALID_DEF_LABELS
            if bad and not allow_pending_latest:
                tags.extend(sorted(bad))
            if tags:
                tagged.append({"report_id": r["report_id"], "tags": tags})
                continue
            usable.append(r)
        if not usable:
            return ReportPick(None, "pending" if cands else "unavailable", tagged)
        r = max(usable, key=lambda x: (x["reported_on"], id_num(x["report_id"])))
        if r["count"] is None or (r["settles_on"] and r["settles_on"] > as_of):
            status = "pending"
        elif "partial_window" in self._def_tags(r):
            status = "partial_window"
        else:
            status = "confirmed"
        return ReportPick(r, status, tagged)

    def pick_secondary(self, delivery_id: str, metric: str, as_of: str) -> ReportPick:
        cands = [r for r in self.ds.secondary_by_delivery.get(delivery_id, []) if r["metric"] == metric]
        tagged = [{"report_id": r["report_id"], "tags": ["post_cutoff"]} for r in cands if r["reported_on"] > as_of]
        usable = [r for r in cands if r["reported_on"] <= as_of]
        if not usable:
            return ReportPick(None, "pending" if cands else "unavailable", tagged)
        r = max(usable, key=lambda x: (x["reported_on"], id_num(x["report_id"])))
        if r["numerator"] is None or (r["settles_on"] and r["settles_on"] > as_of):
            status = "pending"
        elif not r["denominator"]:
            status = "unavailable"
        else:
            status = "confirmed"
        return ReportPick(r, status, tagged)

    def pair(self, ad_id: str, scope_id: str, req: dict) -> PairEvidence:
        as_of = req["as_of"]
        dels = [d for d in self.ds.deliveries_by_scope.get(scope_id, [])
                if d["ad_id"] == ad_id and d["delivery_date"] <= as_of]
        dels.sort(key=lambda d: id_num(d["delivery_id"]))
        pe = PairEvidence(ad_id, scope_id, [d["delivery_id"] for d in dels])
        settled_spend, settled_out, any_pending = 0.0, 0, False
        n_settled = 0
        num = den = 0
        n_sec = 0
        sec_pending = False
        windows = []
        for d in dels:
            op = self.pick_outcome(d["delivery_id"], req["success_event"], as_of)
            pe.tagged += op.tagged
            if op.report:
                pe.outcome_reports.append(op.report["report_id"])
            if op.status in ("confirmed", "partial_window"):
                settled_spend += d["spend_usd"]
                settled_out += op.report["count"]
                n_settled += 1
            elif op.status == "pending":
                any_pending = True
                pe.pending_deliveries.append(d["delivery_id"])
            sp = self.pick_secondary(d["delivery_id"], req["secondary_metric"], as_of)
            pe.tagged += sp.tagged
            if sp.report:
                pe.secondary_reports.append(sp.report["report_id"])
                windows.append(sp.report["window_days"])
            if sp.status == "confirmed":
                num += sp.report["numerator"]
                den += sp.report["denominator"]
                n_sec += 1
            elif sp.status == "pending":
                sec_pending = True
        if n_settled:
            pe.spend = settled_spend
            pe.outcomes = settled_out
            pe.outcome_status = "confirmed"
        else:
            pe.spend = sum(d["spend_usd"] for d in dels)
            pe.outcome_status = "pending" if any_pending else "unavailable"
        if sec_pending and n_sec == 0:
            pe.sec_status = "pending"
        elif n_sec:
            pe.sec_num, pe.sec_den = num, den
            pe.sec_status = "confirmed" if den else "unavailable"
            if sec_pending:
                pe.sec_status = "pending"  # a settled pool cannot hide a pending part of the same pair
        pe.sec_window_days = min(windows) if windows else None
        return pe


def meets(value, op: str, limit) -> bool | None:
    """Exact limit check. `value` should be a Fraction (e.g. 100*num/den); floats are converted via their
    decimal string, and the limit via its string form, so 60/600 = 10% passes `<= 10` exactly."""
    from fractions import Fraction
    if value is None:
        return None
    v = value if isinstance(value, Fraction) else Fraction(str(value))
    l = Fraction(str(limit))
    return {"<=": v <= l, "<": v < l, ">=": v >= l, ">": v > l}.get(op.strip(), None)


def round2(x: float | None) -> float | None:
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(x, 2)
