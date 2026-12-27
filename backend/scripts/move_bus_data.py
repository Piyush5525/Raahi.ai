"""Once, after the bus recorder is stopped: move the recordings from data/delhi_bus to backend/data/delhi_bus.

    .venv\\Scripts\\python.exe backend\\scripts\\move_bus_data.py

Until then backend/data/delhi_bus is only a link to them. Nothing is deleted except that link and the empty old folder.
"""
import json
import os
import sys
import time
from pathlib import Path

OLD_NEW = ("data/delhi_bus", "backend/data/delhi_bus")


def move(root, now=None):
    old, new = (Path(root) / p for p in OLD_NEW)
    if not old.exists():
        return "Nothing to do: the recordings were moved already."
    try:
        said = json.loads((old / "live" / "status.json").read_text(encoding="utf-8"))
        busy = said["running"] and (now or time.time()) - said["heartbeat"] < 300
    except (OSError, ValueError, KeyError):
        busy = False
    if busy:
        return "The bus recorder is running. Stop it first (Ctrl+C twice in its window), then run this again."
    if new.exists():
        if not os.path.isjunction(new):
            return f"{new} is a real folder, not the link. Nothing was changed."
        os.rmdir(new)  # takes away the link only, not what it points to
    os.rename(old, new)
    if not any(old.parent.iterdir()):
        old.parent.rmdir()
    return f"Moved to {new}"


if __name__ == "__main__":
    print(move(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]))
