"""Programs started inside `with children():` get a console of their own, so nothing they send from it (Ctrl+C,
Ctrl+Break) can reach this terminal or any other program's. Used for the web build and the browser tests."""
import contextlib
import os
import subprocess


@contextlib.contextmanager
def children():
    original = subprocess.Popen.__init__

    def apart(self, *args, **kwargs):
        if os.name == "nt":
            kwargs["creationflags"] = kwargs.get("creationflags", 0) | subprocess.CREATE_NO_WINDOW
        else:
            kwargs["start_new_session"] = True
        original(self, *args, **kwargs)

    subprocess.Popen.__init__ = apart
    try:
        yield
    finally:
        subprocess.Popen.__init__ = original
