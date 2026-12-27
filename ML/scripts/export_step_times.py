"""Write the saved step times of finished cases to ML/data/ml/step_times.csv (see ML/STEP_DELAY_PLAN.md).

    .venv\\Scripts\\python.exe ML\\scripts\\export_step_times.py
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT.parent / "backend" / "src"))
from workflow import PARTS  # noqa: E402
from workflow_store import WorkflowStore  # noqa: E402

rows = WorkflowStore(ROOT.parent / "backend" / "data" / "app" / "raahi.db").step_times()
out = ROOT / "data" / "ml" / "step_times.csv"
out.parent.mkdir(parents=True, exist_ok=True)
parts = [p[0] for p in PARTS] + ["total"]
plain = ["case_ref", "simulated", "month", "weekday", "hour", "priority", "ambulance_type", "sending", "receiving", "hospitals_asked",
         "ambulances_used", "eta_at_departure_min", "confirmation"]
with out.open("w", newline="", encoding="utf-8") as handle:
    table = csv.writer(handle)
    table.writerow([*plain, "needs", *parts])
    for r in rows:
        table.writerow([*(r[k] for k in plain), " ".join(r["needs"]), *(r["minutes"].get(p, "") for p in parts)])
print(f"{len(rows)} finished case(s), {sum(not r['simulated'] for r in rows)} of them real -> {out.relative_to(ROOT)}")
