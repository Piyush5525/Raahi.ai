"""Bus speeds are worked out in a process of their own, so that the users of the server do not wait for them."""
import multiprocessing
import os
import sys
import threading
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import live_bus  # noqa: E402


class Enough(Exception):
    pass


def two_rounds_then_die(path, out, every_s):
    out.send({1: os.getpid()})
    out.send(None)  # a round that failed
    os._exit(1)


def silent(path, out, every_s):
    time.sleep(60)


def follow(work, wanted, patience_s=30):
    seen = []

    def use(found):
        seen.append(found)
        if len(seen) >= wanted:
            raise Enough

    with pytest.raises(Enough):
        live_bus.watch(Path("nothing"), use, every_s=0.1, patience_s=patience_s, work=work)
    return seen


def test_speeds_come_from_another_process_and_a_dead_one_is_replaced():
    seen = follow(two_rounds_then_die, 4)
    assert seen[1:3] == [{}, {}], "nothing old is kept after a failure or a crash"
    assert seen[0][1] != os.getpid() and seen[3][1] not in (os.getpid(), seen[0][1])


def test_a_worker_that_hangs_is_not_trusted_for_ever():
    begun = time.monotonic()
    assert follow(silent, 1, patience_s=1) == [{}]
    assert time.monotonic() - begun < 20


def test_the_real_worker_without_a_recorder_file_and_its_end(tmp_path):
    """It sends an empty answer, and ends by itself when nobody listens any more."""
    start = multiprocessing.get_context("spawn")
    here, there = start.Pipe(duplex=False)
    worker = start.Process(target=live_bus.work, args=(tmp_path / "recent.pq", there, 0.1), daemon=True)
    worker.start()
    there.close()
    assert here.poll(30) and here.recv() == {}
    here.close()
    worker.join(10)
    assert worker.exitcode is not None
    assert threading.active_count() < 50
