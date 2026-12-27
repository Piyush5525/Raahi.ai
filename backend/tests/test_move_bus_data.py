"""The recordings cannot be downloaded again, so the move is tried on a made-up folder first."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from move_bus_data import move  # noqa: E402


@pytest.mark.skipif(os.name != "nt", reason="the link is a Windows one")
def test_moves_only_when_the_recorder_is_off(tmp_path):
    live = tmp_path / "data" / "delhi_bus" / "live"
    live.mkdir(parents=True)
    (live / "buses.parquet").write_bytes(b"one day")
    (tmp_path / "backend" / "data").mkdir(parents=True)
    new = tmp_path / "backend" / "data" / "delhi_bus"
    subprocess.run(["cmd", "/c", "mklink", "/J", str(new), str(live.parent)], check=True, capture_output=True)
    status = live / "status.json"
    status.write_text(json.dumps({"running": True, "heartbeat": 1000}))
    assert "running" in move(tmp_path, now=1100) and live.exists() and os.path.isjunction(new)
    status.write_text(json.dumps({"running": False, "heartbeat": 1000}))
    assert "Moved" in move(tmp_path, now=1100)
    assert (new / "live" / "buses.parquet").read_bytes() == b"one day" and not os.path.isjunction(new) and not (tmp_path / "data").exists()
    assert "already" in move(tmp_path)


def test_a_real_folder_is_never_replaced(tmp_path):
    for p in ("data/delhi_bus", "backend/data/delhi_bus"):
        (tmp_path / p).mkdir(parents=True)
    assert "Nothing was changed" in move(tmp_path) and (tmp_path / "data" / "delhi_bus").exists()
