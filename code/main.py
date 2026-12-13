"""Entry point: python code/main.py [--requests dataset/marketing_requests.csv] [--out output.csv]

Reproduces output.csv. LLM steps replay from code/cache when present; with no keys and no cache the
deterministic fallback still writes one valid row per request.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from campaign_agent.config import CODE_DIR  # noqa: E402
from campaign_agent.data import Dataset, load_requests  # noqa: E402
from campaign_agent.pipeline import run_all  # noqa: E402

REPO = CODE_DIR.parent


def load_ctx() -> dict:
    """Load cached LLM artifacts (labels, slots, writer text, clearance) if they exist."""
    ctx = {}
    for key, rel in {"def_labels": "labels/measurement_definitions.json",
                     "reason_labels": "labels/limit_reasons.json",
                     "slots": "cache/slots.json", "writer": "cache/writer.json",
                     "clearance": "cache/clearance.json", "proposed": "cache/proposed.json",
                     "creative": "cache/creative.json"}.items():
        p = CODE_DIR / rel
        if p.exists():
            ctx[key] = json.loads(p.read_text(encoding="utf-8"))
    return ctx


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=str(REPO / "dataset"))
    ap.add_argument("--requests", default=None)
    ap.add_argument("--out", default=str(REPO / "output.csv"))
    ap.add_argument("--deterministic", action="store_true", help="ignore cached LLM artifacts")
    a = ap.parse_args()
    ds = Dataset.load(a.dataset)
    reqs = load_requests(a.requests or Path(a.dataset) / "marketing_requests.csv")
    ctx = {} if a.deterministic else load_ctx()
    res = run_all(ds, reqs, Path(a.out), ctx)
    print(json.dumps({"run_id": res["run_id"], "rows": res["rows"],
                      "verifier_failures": len(res["verifier_failures"])}))
    for cid, errs in list(res["verifier_failures"].items())[:20]:
        print(cid, errs[:3])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
