"""Offline tests for episode_three/app_snapshot.py (built from the committed reports; no database)."""
import json
from pathlib import Path

import pytest

from episode_three import app_snapshot as snap

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"
NIRAV = {"history_entries": 4181, "history_dropped": 126, "prediction_rows": 252, "airing": 59}


def build_files():
    read = lambda name: (REPORTS / name).read_text(encoding="utf-8")
    home = snap.home_view([{"anilist_status": "COMPLETED", "username": "demo"}] * 3 + [{"anilist_status": "DROPPED", "username": "demo"},
                          {"anilist_status": "PLANNING", "username": "demo"}], "2026-10-10 14:09 UTC")
    a = snap.model_a_view(json.loads(read("model_a_v1.json")), read("model_a_data_funnel.md"), "c3067c0")
    b = snap.model_b_view(json.loads(read("model_b_v1.json")), read("model_b_data_funnel.md"), NIRAV, 2750, "1ea8cd8")
    return {"home.json": (home, "fixture"), "model_a_report.json": (a, "fixture"), "model_b_report.json": (b, "fixture")}


def write_fixture(directory, exported_at="2026-12-11 00:00 UTC"):
    """A small snapshot for the app tests: real committed model reports, a made-up home list."""
    return snap.write_snapshot(directory, build_files(), exported_at)


def test_markdown_helpers():
    md = "intro\n\n| Step | Removed | Left |\n|---|---:|---:|\n| a | 1 | 9 |\n| b |  | 8 |\n\nafter\n**Eligible: 1,431**\n- Listed by X: **1,665**\n"
    assert snap.parse_md_table(md, "Step") == [["a", "1", "9"], ["b", "", "8"]]
    assert snap.bold_number(md, "Eligible") == 1431 and snap.bold_number(md, "Listed by X") == 1665
    with pytest.raises(ValueError):
        snap.parse_md_table(md, "Missing")


def test_home_view_counts_statuses_in_a_fixed_order():
    home = build_files()["home.json"][0]
    assert home["status_counts"] == {"PLANNING": 1, "COMPLETED": 3, "DROPPED": 1} and home["total"] == 5
    assert list(home["status_counts"]) == ["PLANNING", "COMPLETED", "DROPPED"] and home["username"] == "demo"


def test_model_views_copy_the_committed_results():
    files = build_files()
    a, b = files["model_a_report.json"][0], files["model_b_report.json"][0]
    assert a["criterion"]["result"] == "PASS" and b["criterion"]["result"] == "FAIL"
    assert [f["shows"] for f in a["funnel"]] == [1665, 1431, 1210, 873, 337]
    assert b["funnel"][-1]["rows_left"] == "813,739" and [s["split"] for s in b["splits"]] == ["train", "validation", "test"]
    assert b["nirav"]["train_max_n_history"] == 2750 and b["nirav"]["test_max_n_history"] == 724
    assert len(b["calibration"]) == 10 and b["run_count"] == 1 and a["run_count"] == 1


def test_snapshot_is_deterministic_apart_from_the_export_time(tmp_path):
    write_fixture(tmp_path / "one", "2026-12-11 00:00 UTC")
    write_fixture(tmp_path / "two", "2026-12-12 09:30 UTC")
    for name in ("home.json", "model_a_report.json", "model_b_report.json"):
        one, two = (json.loads((tmp_path / d / name).read_text(encoding="utf-8")) for d in ("one", "two"))
        assert one.pop("_meta")["exported_at"] != two.pop("_meta")["exported_at"]
        assert one == two
    manifest = json.loads((tmp_path / "one" / "manifest.json").read_text(encoding="utf-8"))
    assert [f["name"] for f in manifest["files"]] == list(snap.SNAPSHOT_FILES) and all(f["source"] for f in manifest["files"])
