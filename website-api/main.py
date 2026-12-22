"""Startup file for the web host. Startup file: main.py, entry point: app, app type: ASGI."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)  # host.env and the data folder are found next to this file
sys.path.insert(0, HERE)

from app.db import init_db  # noqa: E402
from app.public_api import app  # noqa: E402,F401

init_db()  # here as well, because some hosts skip the app's own startup step
