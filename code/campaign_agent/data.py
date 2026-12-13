"""Data access layer: loads the kickoff sqlite tables and CSVs into memory (they are small)."""
from __future__ import annotations

import csv
import re
import sqlite3
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

TABLES = {
    "ab_tests": "ab_tests.sqlite",
    "ad_limits": "ad_limits.sqlite",
    "ads": "ads.sqlite",
    "case_scopes": "case_scopes.sqlite",
    "delivery_report": "delivery_report.sqlite",
    "outcome_reports": "outcome_reports.sqlite",
    "secondary_reports": "secondary_reports.sqlite",
    "video_segment_metrics": "video_segment_metrics.sqlite",
}


def id_num(x: str) -> int:
    """Numeric part of an ID like 'ad_12' -> 12 (for numeric tie-breaks)."""
    m = re.search(r"(\d+)$", x or "")
    return int(m.group(1)) if m else 0


def _rows(path: Path, table: str) -> list[dict]:
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in con.execute(f"SELECT * FROM {table}")]
    finally:
        con.close()


@dataclass
class Dataset:
    root: Path
    tables: dict[str, list[dict]] = field(default_factory=dict)
    briefs: dict[str, str] = field(default_factory=dict)  # campaign_id -> markdown

    # indexes
    ads: dict[str, dict] = field(default_factory=dict)
    scopes: dict[str, dict] = field(default_factory=dict)
    scopes_by_case: dict[str, list[dict]] = field(default_factory=lambda: defaultdict(list))
    deliveries: dict[str, dict] = field(default_factory=dict)
    deliveries_by_scope: dict[str, list[dict]] = field(default_factory=lambda: defaultdict(list))
    outcomes_by_delivery: dict[str, list[dict]] = field(default_factory=lambda: defaultdict(list))
    secondary_by_delivery: dict[str, list[dict]] = field(default_factory=lambda: defaultdict(list))
    limits_by_scope_ad: dict[tuple, list[dict]] = field(default_factory=lambda: defaultdict(list))
    ab_by_comparison: dict[str, list[dict]] = field(default_factory=lambda: defaultdict(list))
    ab_by_delivery: dict[str, list[dict]] = field(default_factory=lambda: defaultdict(list))
    segments_by_delivery: dict[str, list[dict]] = field(default_factory=lambda: defaultdict(list))
    all_ids: set[str] = field(default_factory=set)

    @classmethod
    def load(cls, root: str | Path) -> "Dataset":
        root = Path(root)
        ds = cls(root=root)
        for name, fn in TABLES.items():
            ds.tables[name] = _rows(root / fn, name)
        for p in (root / "campaign_briefs").glob("*.md"):
            text = p.read_text(encoding="utf-8")
            m = re.search(r"`(campaign_\d+)`", text)
            if m:
                ds.briefs[m.group(1)] = text
        ds._index()
        return ds

    def _index(self) -> None:
        t = self.tables
        for a in t["ads"]:
            self.ads[a["ad_id"]] = a
        for s in t["case_scopes"]:
            self.scopes[s["scope_id"]] = s
            if s["case_id"]:
                self.scopes_by_case[s["case_id"]].append(s)
        for d in t["delivery_report"]:
            self.deliveries[d["delivery_id"]] = d
            self.deliveries_by_scope[d["scope_id"]].append(d)
        for r in t["outcome_reports"]:
            self.outcomes_by_delivery[r["delivery_id"]].append(r)
        for r in t["secondary_reports"]:
            self.secondary_by_delivery[r["delivery_id"]].append(r)
        for r in t["ad_limits"]:
            self.limits_by_scope_ad[(r["scope_id"], r["ad_id"])].append(r)
        for r in t["ab_tests"]:
            self.ab_by_comparison[r["comparison_id"]].append(r)
            self.ab_by_delivery[r["delivery_id"]].append(r)
        for r in t["video_segment_metrics"]:
            self.segments_by_delivery[r["delivery_id"]].append(r)
        id_cols = {
            "ab_tests": ["comparison_id", "arm_id"], "ad_limits": ["limit_id"], "ads": ["ad_id"],
            "case_scopes": ["scope_id"], "delivery_report": ["delivery_id"], "outcome_reports": ["report_id"],
            "secondary_reports": ["report_id"], "video_segment_metrics": ["segment_report_id"],
        }
        for tn, cols in id_cols.items():
            for r in t[tn]:
                for c in cols:
                    self.all_ids.add(r[c])
        self.all_ids.update(self.briefs)


def load_requests(path: str | Path) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def fnum(x) -> float | None:
    if x is None or x == "":
        return None
    return float(x)
