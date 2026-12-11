"""Checks on the COMMITTED public snapshot, public_data/ (TASK 024 rulings b, c, e): what the deployed app serves."""
import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from episode_three import app_snapshot as snap
from tests.test_app import PAGES, PUBLIC_LINE, visible_text

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "public_data"


def test_public_data_is_marked_public_and_lists_exactly_its_files():
    manifest = json.loads((PUBLIC / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["public"] is True
    listed = [f["name"] for f in manifest["files"]]
    assert listed == list(snap.SNAPSHOT_FILES) + [snap.DEMO_FILE]
    assert sorted(p.name for p in PUBLIC.iterdir()) == sorted(listed + ["manifest.json"])   # JSON only: no model files


def test_public_data_has_no_kaggle_user_level_data():
    for path in PUBLIC.iterdir():
        text = path.read_text(encoding="utf-8")
        for marker in snap.KAGGLE_USER_MARKERS:
            assert marker not in text, f"{path.name} contains {marker!r}"
    demo = json.loads((PUBLIC / snap.DEMO_FILE).read_text(encoding="utf-8"))
    assert not set(snap.PUBLIC_EXCLUDED_KEYS) & set(demo)
    assert demo["holdout"] and demo["my_list"] and demo["importance"]["rows"]


@pytest.mark.parametrize("page", PAGES)
def test_every_page_runs_from_the_committed_public_data(tmp_path, monkeypatch, page):
    monkeypatch.delenv("EPISODE_THREE_APP_DATA", raising=False)
    monkeypatch.delenv("EPISODE_THREE_PUBLIC_DATA", raising=False)
    monkeypatch.setenv("EPISODE_THREE_LOCAL_DATA", str(tmp_path / "no_app_data"))      # app_data/ absent
    at = AppTest.from_file(str(ROOT / "app" / page), default_timeout=60).run()
    assert not at.exception
    errors = [e.value for e in at.error]
    assert errors == [] or (page.endswith("Model_Report.py") and len(errors) == 1 and errors[0].startswith("**FAIL**"))
    assert any("the public snapshot" in c.value for c in at.caption)
    assert "Test user" not in visible_text(at)
    if page.endswith("Will_It_Be_Dropped.py"):
        assert PUBLIC_LINE in [i.value for i in at.info]
        for profile in at.selectbox[0].options:
            at.selectbox[0].set_value(profile).run()
            assert not at.exception and len(at.dataframe[0].value) > 0
