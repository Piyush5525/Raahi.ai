"""One command: install and build the screens if needed, then serve on 127.0.0.1.

    .venv\\Scripts\\python.exe start.py             # live operation
    .venv\\Scripts\\python.exe start.py --demo      # SIMULATED ambulances, beds and patients

Both read the hospitals from the database: backend\\scripts\\dev.ps1 services starts it. Stop with Ctrl+C.
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
APPS, BACKEND = ROOT / "frontend" / "apps", ROOT / "backend" / "src"


def stale():
    """True when the built screens are missing or older than their source."""
    built = APPS / "apps" / "dashboard" / "dist" / "index.html"
    folders = (APPS / "apps" / "dashboard" / "src", APPS / "apps" / "dashboard" / "public", APPS / "packages" / "shared" / "src")
    sources = [p for folder in folders for p in folder.rglob("*") if p.is_file()] + [p for p in (APPS / ".env", APPS / "package-lock.json") if p.exists()]
    return not built.exists() or max(p.stat().st_mtime for p in sources) > built.stat().st_mtime


def run_apart(command):
    """Run a build step on a console of its own and show what it said."""
    sys.path.insert(0, str(BACKEND))
    import isolate

    with isolate.children():
        done = subprocess.run(command, cwd=APPS, capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(done.stdout + done.stderr, flush=True)
    done.check_returncode()


def main():
    npm = shutil.which("npm")
    if stale():
        if not npm:
            sys.exit("npm was not found: install Node.js, then run this again")
        if not (APPS / "node_modules").exists():  # --ignore-scripts: the phone and desktop parts need no build here
            run_apart([npm, "ci", "--ignore-scripts", "--no-audit", "--no-fund"])
        run_apart([npm, "run", "build", "-w", "@raahi/dashboard"])
    sys.path.insert(0, str(BACKEND))
    import api_run

    print("Loading the road map (about half a minute; the very first time about three)...", flush=True)
    api_run.main()


if __name__ == "__main__":
    main()
