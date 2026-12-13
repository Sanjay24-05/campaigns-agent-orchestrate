"""Compare engine allocations to the 37 worked samples (SPEC success criterion)."""
import csv, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from campaign_agent.data import Dataset, load_requests
from campaign_agent.allocate import build_plan

D = Path(__file__).resolve().parents[2] / "dataset"
ds = Dataset.load(D)
reqs = {r["case_id"]: r for r in load_requests(D / "sample_marketing_requests.csv")}
ok = 0
for row in csv.DictReader(open(D / "sample_output.csv", encoding="utf-8")):
    r = reqs[row["case_id"]]
    p = build_plan(ds, r)
    want = sorted((a["ad_variant_id"], a["scope"]["scope_id"], float(a["allocation_usd"])) for a in json.loads(row["allocations_json"]))
    got = sorted((a["ad_variant_id"], a["scope"]["scope_id"], float(a["allocation_usd"])) for a in p.allocations)
    good = want == got and abs(float(row["unallocated_budget_usd"]) - float(p.unallocated)) < 0.01
    ok += good
    if not good or "-v" in sys.argv:
        print(("OK  " if good else "BAD ") + row["case_id"], r["objective"], "want", want, row["unallocated_budget_usd"], "got", got, p.unallocated)
print(f"{ok}/37")
