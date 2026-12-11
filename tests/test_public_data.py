"""Checks on the COMMITTED public snapshot, public_data/ (TASK 024 rulings b, c, e): what the deployed app serves."""
import csv
import json
import re
import subprocess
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


SAMPLE_IDS = ROOT / "data" / "processed" / "sample_user_ids_seed42.csv"      # git-ignored: the 5,000 sampled Kaggle users
# A Kaggle user id written the way this project writes one. Bare numbers are not checked: the sample has small ids
# (e.g. 187) that also occur as ordinary counts.
USER_ID = re.compile(r"mal_user:(\d+)|\buser[ _-]?id\b\D{0,3}(\d+)|\bKaggle user\D{0,3}(\d+)", re.IGNORECASE)


def test_no_real_kaggle_user_id_in_any_tracked_file():
    """TASK 024 fix-up: no id from the Kaggle sample in a tracked file (source, docs, devlogs, public_data). Needs the
    local sample, so it is skipped where the data folder is absent (for example a fresh clone)."""
    if not SAMPLE_IDS.exists():
        pytest.skip("Kaggle sample ids not present (data/ is git-ignored)")
    with SAMPLE_IDS.open(encoding="utf-8") as handle:
        real = {int(row["user_id"]) for row in csv.DictReader(handle)}
    assert len(real) == 5000
    names = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    found = []
    for name in names:
        data = (ROOT / name).read_bytes() if (ROOT / name).is_file() else b""
        if b"\0" in data:
            continue
        for number, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
            for m in USER_ID.finditer(line):
                if int(next(g for g in m.groups() if g)) in real:
                    found.append(f"{name}:{number}")
    assert not found, f"real Kaggle user ids in: {found}"


def test_the_user_id_pattern_reads_the_project_formats():
    ids = [int(next(g for g in m.groups() if g)) for m in USER_ID.finditer("mal_user:12345, user_id=77, Kaggle user 9")]
    assert ids == [12345, 77, 9]
