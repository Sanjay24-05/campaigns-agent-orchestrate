"""One-off LLM labelling of masked measurement_definition and ad_limits.reason strings (SPEC §3.2, §3.4).

Writes code/labels/measurement_definitions.json and code/labels/limit_reasons.json ({masked_text: [labels]}).
The files are human-reviewed and committed; the pipeline only reads them.
Run: python -m campaign_agent.labels   (from code/)
"""
from __future__ import annotations

import collections
import json
import sys

from .config import CODE_DIR
from .data import Dataset
from .evidence import mask_text
from .llm import call_chain

LABEL_DIR = CODE_DIR / "labels"

DEF_LABELS = {
    "final_signed": "a final / signed / reconciled count that may be used for decisions",
    "provisional": "review or reconciliation still open; not final",
    "placeholder": "a dashboard placeholder or stand-in that a signed report overrides",
    "non_outcome_export": "counts something other than the qualifying outcome (clicks, sessions, starts, interactions, a planning-deck attribution, an operational export)",
    "partial_window": "the reporting window is incomplete or the final day is partial",
}
REASON_LABELS = {
    "signed": "a signed / current / approved / cleared / updated limit that is in force",
    "provisional": "provisional or earlier limit pending review",
    "superseded": "explicitly replaced by a later signed quote or revision",
    "next_window": "a future allocation window or next release, not usable now",
    "backup_capacity": "local backup capacity for one ad and scope; not transferable",
    "creative_restriction": "restricts what the creative may show (crop, address, caption, market name, required display)",
    "test_terms": "gives prices, fees, slots, recipients, days or dates for a test",
    "cap": "states a spend or capacity ceiling",
}


def _schema(labels: dict) -> dict:
    return {"type": "object", "properties": {"items": {"type": "array", "items": {
        "type": "object", "properties": {"i": {"type": "integer"},
                                         "labels": {"type": "array", "items": {"type": "string", "enum": list(labels)}}},
        "required": ["i", "labels"], "additionalProperties": False}}},
        "required": ["items"], "additionalProperties": False}


def _label_batch(texts: list[str], labels: dict, kind: str, allow_empty: bool) -> dict[str, list[str]]:
    legend = "\n".join(f"- {k}: {v}" for k, v in labels.items())
    numbered = "\n".join(f"{i}. {t}" for i, t in enumerate(texts))
    empty = ("Label an item ONLY when its wording explicitly says so: review/reconciliation pending or 'provisional' "
             "-> provisional; 'placeholder' -> placeholder; partial/incomplete export or window -> partial_window; it counts "
             "clicks, sessions, interactions, starts, a rate numerator/denominator, a planning-deck attribution or an "
             "operational export -> non_outcome_export. A plain description of a qualifying outcome (an order, a booking, "
             "an install, a test drive, a unit) gets an empty list.") if allow_empty else \
        "Give every item at least one label."
    msgs = [{"role": "system", "content": f"You label {kind} strings from a marketing dataset. "
                                          f"Multi-label. Labels:\n{legend}\n{empty} Return JSON only."},
            {"role": "user", "content": f"Label each item by index.\n{numbered}"}]

    def validate(d):
        if not isinstance(d, dict) or not isinstance(d.get("items"), list):
            return "missing items"
        got = {x.get("i") for x in d["items"]}
        if got != set(range(len(texts))):
            return f"indices {sorted(got)} != 0..{len(texts) - 1}"
        bad = [l for x in d["items"] for l in x.get("labels", []) if l not in labels]
        return f"unknown labels {bad}" if bad else None

    r = call_chain("parse", msgs, _schema(labels), max_tokens=1200, validate=validate)
    print(f"  {kind}: {len(texts)} items via {r.provider}/{r.model} cache={r.cache_hit} "
          f"tokens={r.tokens_in}/{r.tokens_out}", file=sys.stderr)
    return {texts[x["i"]]: sorted(set(x["labels"])) for x in r.data["items"]}


def build(batch: int = 20) -> None:
    ds = Dataset.load(CODE_DIR.parent / "dataset")
    defs = sorted({mask_text(r["measurement_definition"]) for r in ds.tables["outcome_reports"]
                   if r["measurement_definition"]})
    reasons = sorted({mask_text(r["reason"]) for r in ds.tables["ad_limits"]})
    LABEL_DIR.mkdir(exist_ok=True)
    for name, texts, labels, kind, allow_empty in [
        ("measurement_definitions.json", defs, DEF_LABELS, "outcome-report measurement_definition", True),
        ("limit_reasons.json", reasons, REASON_LABELS, "ad spend-limit reason", False)]:
        out_path = LABEL_DIR / name
        out = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else {}
        todo = [t for t in texts if t not in out]
        for i in range(0, len(todo), batch):
            out.update(_label_batch(todo[i:i + batch], labels, kind, allow_empty))
            out_path.write_text(json.dumps(out, indent=1, ensure_ascii=False, sort_keys=True), encoding="utf-8")
        c = collections.Counter(l for v in out.values() for l in v)
        print(name, len(out), dict(c))


if __name__ == "__main__":
    build()
