"""Format check for output.csv against the published contract (header, coverage, JSON cells, UTF-8, LF)."""
import csv, json, sys
from pathlib import Path
R = Path(__file__).resolve().parents[2]
out = Path(sys.argv[1]) if len(sys.argv) > 1 else R / "output.csv"
raw = out.read_bytes()
raw.decode("utf-8")
problems = []
if b"\r\n" in raw: problems.append("CRLF line endings")
want_header = (R / "dataset" / "output.csv").read_text(encoding="utf-8").splitlines()[0]
if raw.decode("utf-8").splitlines()[0] != want_header: problems.append("header mismatch")
rows = list(csv.DictReader(open(out, encoding="utf-8", newline="")))
ids = [r["case_id"] for r in csv.DictReader(open(R / "dataset" / "marketing_requests.csv", encoding="utf-8"))]
if len(rows) != len(ids): problems.append(f"row count {len(rows)} != {len(ids)}")
if sorted(r["case_id"] for r in rows) != sorted(ids): problems.append("case_id coverage mismatch")
if len({r["case_id"] for r in rows}) != len(rows): problems.append("duplicate case_id")
for r in rows:
    for k, v in r.items():
        if k.endswith("_json"):
            x = json.loads(v)
            if not isinstance(x, list) or any(not isinstance(i, dict) for i in x) or "\n" in v:
                problems.append(f"{r['case_id']} {k} bad")
    float(r["unallocated_budget_usd"])
print(f"{out.name}: {len(rows)} rows;", "OK" if not problems else problems[:10])
sys.exit(1 if problems else 0)
