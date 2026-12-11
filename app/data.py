"""Load the dashboard snapshot (app_data/). The app reads ONLY these files: it never connects to MongoDB.

Create or refresh the snapshot with:  python -m scripts.export_app_snapshot
The folder can be moved with the EPISODE_THREE_APP_DATA environment variable (the tests use this).
"""
import json
import os
import sys
from pathlib import Path

import streamlit as st

APP_DIR = Path(__file__).resolve().parent
DEFAULT_DIR = APP_DIR.parent / "app_data"
MISSING_MESSAGE = ("The dashboard's data snapshot is missing. Create it from the episode-three folder with:\n\n"
                   "`python -m scripts.export_app_snapshot`")


def snapshot_dir():
    return Path(os.environ.get("EPISODE_THREE_APP_DATA", DEFAULT_DIR))


@st.cache_data
def _read(path, modified):
    """Cached by path and modification time, so a fresh export is picked up without restarting the app."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load(name, missing_message=MISSING_MESSAGE):
    """One snapshot file as a dict. If it is missing, show how to create it and stop the page."""
    path = snapshot_dir() / name
    if not path.exists():
        st.error(missing_message)
        st.stop()
    return _read(str(path), path.stat().st_mtime)


def data_as_of():
    """The caption every page ends with."""
    manifest = load("manifest.json")
    st.caption(f"Data as of {manifest['exported_at']}: a snapshot exported from the project's database and committed "
               "reports. The pages do not query anything live.")


def pct(x, digits=1):
    return f"{100 * x:.{digits}f}%"
