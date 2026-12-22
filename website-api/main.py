"""Startup file for the web host: the dashboard behind its login, and the website API. Startup file: main.py, entry point: app, app type: ASGI."""
import os
import signal
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOSTED"] = "1"  # turns the login on
os.chdir(HERE)  # host.env and the data folder are found next to this file
sys.path.insert(0, HERE)

from app.main import app  # noqa: E402,F401


def _restart_after_upload():
    """An upload touches tmp/restart.txt; gunicorn then swaps its workers for ones with the new code."""
    def changed():
        return os.path.getmtime("tmp/restart.txt") if os.path.exists("tmp/restart.txt") else 0

    start = changed()
    while changed() == start:
        time.sleep(3)
    os.kill(os.getppid(), signal.SIGHUP)


if "gunicorn" in sys.modules and hasattr(signal, "SIGHUP"):
    threading.Thread(target=_restart_after_upload, daemon=True).start()
