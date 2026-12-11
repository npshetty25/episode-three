"""Load the dashboard snapshot. The app reads ONLY these files: it never connects to MongoDB.

Which folder (TASK 024 ruling c): app_data/ when it exists (the local snapshot, git-ignored), otherwise public_data/
(the public snapshot committed to the repo, which the deployed app uses; it has no Kaggle test-user rows).
Create or refresh them with:  python -m scripts.export_app_snapshot  [--public]
EPISODE_THREE_APP_DATA forces one folder; EPISODE_THREE_LOCAL_DATA / EPISODE_THREE_PUBLIC_DATA move the two defaults
(the tests use these).
"""
import json
import os
import sys
from pathlib import Path

import streamlit as st

APP_DIR = Path(__file__).resolve().parent
LOCAL_DIR = APP_DIR.parent / "app_data"
PUBLIC_DIR = APP_DIR.parent / "public_data"
MISSING_MESSAGE = ("The dashboard's data snapshot is missing. Create it from the episode-three folder with:\n\n"
                   "`python -m scripts.export_app_snapshot`")


def snapshot_dir():
    forced = os.environ.get("EPISODE_THREE_APP_DATA")
    if forced:
        return Path(forced)
    local = Path(os.environ.get("EPISODE_THREE_LOCAL_DATA", LOCAL_DIR))
    return local if (local / "manifest.json").exists() else Path(os.environ.get("EPISODE_THREE_PUBLIC_DATA", PUBLIC_DIR))


def is_public():
    """True when the pages read the public snapshot (its manifest says so)."""
    return bool(load("manifest.json").get("public"))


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
    kind = "the public snapshot" if manifest.get("public") else "a snapshot"
    st.caption(f"Data as of {manifest['exported_at']}: {kind} exported from the project's database and committed "
               "reports. The pages do not query anything live.")


def pct(x, digits=1):
    return f"{100 * x:.{digits}f}%"
