"""One command for the whole demo: install and build the screens if needed, then serve on 127.0.0.1.

    .venv\\Scripts\\python.exe start.py [--port 8000]

The ambulance in the driver app is SIMULATED. Stop with Ctrl+C.
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEB, BACKEND = ROOT / "frontend" / "web", ROOT / "backend" / "src"
APPS = ROOT / "frontend" / "apps"  # the main screens; the ones in WEB are kept beside them


def stale():
    """True when the built screens are missing or older than their source."""
    built = WEB / "dist" / "drive" / "index.html"
    sources = [p for p in (WEB / "src").rglob("*") if p.is_file()]
    sources += [WEB / name for name in ("index.html", "ops/index.html", "drive/index.html", "gurugram/index.html", "package.json",
                                        "vite.config.ts")]
    return not built.exists() or max(p.stat().st_mtime for p in sources) > built.stat().st_mtime


def stale_apps():
    built = APPS / "apps" / "dashboard" / "dist" / "index.html"
    folders = (APPS / "apps" / "dashboard" / "src", APPS / "packages" / "shared" / "src")
    sources = [p for folder in folders for p in folder.rglob("*") if p.is_file()] + [p for p in (APPS / ".env", APPS / "package-lock.json") if p.exists()]
    return not built.exists() or max(p.stat().st_mtime for p in sources) > built.stat().st_mtime


def run_apart(command, folder=WEB):
    """Run a build step on a console of its own and show what it said."""
    sys.path.insert(0, str(BACKEND))
    import isolate

    with isolate.children():
        done = subprocess.run(command, cwd=folder, capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(done.stdout + done.stderr, flush=True)
    done.check_returncode()


def main():
    npm = shutil.which("npm")
    if stale():
        if not npm:
            sys.exit("npm was not found: install Node.js, then run this again")
        if not (WEB / "node_modules").exists():
            run_apart([npm, "ci"])
        run_apart([npm, "run", "build"])
    if stale_apps():
        if not npm:
            sys.exit("npm was not found: install Node.js, then run this again")
        if not (APPS / "node_modules").exists():  # --ignore-scripts: the phone and desktop parts need no build here
            run_apart([npm, "ci", "--ignore-scripts", "--no-audit", "--no-fund"], APPS)
        run_apart([npm, "run", "build", "-w", "@raahi/dashboard"], APPS)
    sys.path.insert(0, str(BACKEND))
    import api_run

    print("Loading the road map (about half a minute; the very first time about three)...", flush=True)
    api_run.main()


if __name__ == "__main__":
    main()
