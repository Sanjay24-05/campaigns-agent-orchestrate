"""Golden fixtures (hand-solved) for scored families: compares the engine with tests/golden.json."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from main import load_ctx
from campaign_agent.data import Dataset, load_requests
from campaign_agent.allocate import build_plan
from campaign_agent.testplan import feasibility
D = Path(__file__).resolve().parents[2] / "dataset"
ds, ctx = Dataset.load(D), load_ctx()
R = {r["case_id"]: r for r in load_requests(D / "marketing_requests.csv")}
G = json.loads((Path(__file__).parent / "golden.json").read_text(encoding="utf-8"))
ok = 0
for cid, g in G.items():
    if cid.startswith("_"):
        continue
    r, sl = R[cid], ctx.get("slots", {}).get(cid, {})
    p = build_plan(ds, r, sl, ctx.get("def_labels"), ctx.get("reason_labels"), ctx.get("clearance", {}).get(cid))
    got = sorted([a["ad_variant_id"], a["scope"]["scope_id"], float(a["allocation_usd"])] for a in p.allocations)
    good = got == sorted([a, s, float(v)] for a, s, v in g["allocations"]) and abs(float(p.unallocated) - g["unallocated"]) < 0.01
    if "test" in g:
        f = feasibility(r, sl, p, ds.briefs.get(r["campaign_id"], ""))
        good = good and all(f.get(k) == v for k, v in g["test"].items())
    ok += good
    print(("OK  " if good else "BAD ") + cid, g["family"], "" if good else f"got {got} {p.unallocated}")
print(f"{ok}/{sum(1 for k in G if not k.startswith('_'))} golden ({G['_status'][:40]}...)")
