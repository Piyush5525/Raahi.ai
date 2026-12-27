"""Put the SIMULATED demo data back: all transfer cases are removed, the fictional hospitals and ambulances reloaded.

    .venv\\Scripts\\python.exe backend\\scripts\\reset_demo.py

Logins, passwords and the old routing data are not touched. The server may stay on. It refuses if there is any case
that is not SIMULATED, unless --also-real is given.
"""
import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from workflow_store import WorkflowStore  # noqa: E402

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("--db", default=str(ROOT / "data" / "app" / "raahi.db"))
parser.add_argument("--also-real", action="store_true")
args = parser.parse_args()
Path(args.db).parent.mkdir(parents=True, exist_ok=True)
store = WorkflowStore(args.db)
cases = store.cases(limit=1_000_000)
real = sum(not c["simulated"] for c in cases) + sum(not r["simulated"] for r in store.step_times())
if real and not args.also_real:
    sys.exit(f"Nothing was changed: {real} record(s) are not SIMULATED. Use --also-real to remove them too.")
store.load_demo(yaml.safe_load((ROOT / "config" / "demo_transfer.yaml").read_text(encoding="utf-8")))
print(f"Removed {len(cases)} case(s). SIMULATED demo data is back: {len(store.hospitals())} hospitals, {len(store.ambulances())} ambulances.")
