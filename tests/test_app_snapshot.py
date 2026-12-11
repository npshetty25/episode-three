"""Offline tests for episode_three/app_snapshot.py (built from the committed reports; no database)."""
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from episode_three import app_snapshot as snap

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"
NIRAV = {"history_entries": 4181, "history_dropped": 126, "prediction_rows": 252, "airing": 59}


FORECAST_RUN = {"season": "FALL", "season_year": 2026, "model_version": "model_a_v1", "model_sha256": "ab" * 32,
                "listing_done_at": datetime(2026, 12, 11, 8, 0, tzinfo=timezone.utc),
                "predicted_at": datetime(2026, 12, 11, 8, 5, tzinfo=timezone.utc)}


def forecast_doc(show_id, status, predicted, ep3, actual=None, reasons=(), eligible=True):
    title = {"romaji": f"Show {show_id}", "english": None if show_id == 3 else f"English {show_id}"}
    doc = {"_id": f"anilist:{show_id}", "title": title, "status": status, "episodes": 12, "episodes_aired": 12 if status == "FINISHED" else 9,
           "cover_url": f"https://img.example/{show_id}.jpg", "eligible": eligible,
           "exclusion_reasons": [] if eligible else list(reasons), "forecast_reasons": list(reasons) if eligible else []}
    if predicted is not None:
        doc.update(forecast_status="forecast", predicted_finale=predicted, ep3={"score": ep3}, actual_finale=actual)
    return doc


FORECAST_DOCS = [
    forecast_doc(1, "RELEASING", 81.04, 80),
    forecast_doc(2, "FINISHED", 74.46, 73, actual={"score": 77, "settled": True}),
    forecast_doc(3, "FINISHED", 66.0, 66, actual={"score": 70, "settled": False}),
    forecast_doc(4, "RELEASING", 90.2, 89),
    forecast_doc(5, "RELEASING", None, None, reasons=["episodes_unknown"], eligible=False),
    forecast_doc(6, "RELEASING", None, None, reasons=["episodes_unknown", "duration_unknown"], eligible=False),
    forecast_doc(7, "RELEASING", None, None, reasons=["ep3_popularity_low"]),
]


def build_files():
    read = lambda name: (REPORTS / name).read_text(encoding="utf-8")
    home = snap.home_view([{"anilist_status": "COMPLETED", "username": "demo"}] * 3 + [{"anilist_status": "DROPPED", "username": "demo"},
                          {"anilist_status": "PLANNING", "username": "demo"}], "2026-10-10 14:09 UTC")
    a = snap.model_a_view(json.loads(read("model_a_v1.json")), read("model_a_data_funnel.md"), "c3067c0")
    b = snap.model_b_view(json.loads(read("model_b_v1.json")), read("model_b_data_funnel.md"), NIRAV, 2750, "1ea8cd8")
    forecast = snap.forecast_view(FORECAST_RUN, FORECAST_DOCS)
    return {"home.json": (home, "fixture"), "model_a_report.json": (a, "fixture"), "model_b_report.json": (b, "fixture"),
            "forecast.json": (forecast, "fixture")}


def demo_row(title, probability, happened=None, **extra):
    row = {"title": title, "probability": probability, "flagged": probability >= 0.200832, **extra}
    return row if happened is None else {**row, "happened": happened}


def demo_fixture():
    """A made-up dropped_demo.json (the real one is git-ignored): rows deliberately out of order, so the page must sort.
    The importance chart uses the real committed selection report."""
    from episode_three.models import demo_b
    users = [{"label": f"Test user {c}", "quartile": f"Q{i + 1}", "n_history": 20 * (i + 1),
              "rows": [demo_row(f"{c} low", 0.05, "completed"), demo_row(f"{c} high", 0.31, "dropped")]}
             for i, c in enumerate("ABCD")]
    my_list = [demo_row("Unaired show", 0.12, status="Planning", airing=False, unaired=True, score_source="none"),
               demo_row("Forecast show", 0.25, status="Current", airing=True, unaired=False, score_source="forecast"),
               demo_row("Community show", 0.08, status="Planning", airing=False, unaired=False, score_source="current community")]
    return {"threshold": 0.200832, "model_version": "model_b_v1", "model_sha256": "c83afc81c05c",
            "selection_rule": {"edges": [16, 48, 92, 173, 724], "seed": 42}, "test_users": users,
            "author": {"history_entries": 4181, "train_max_n_history": 2750, "outside_training_range": True,
                       "holdout_targets": 2, "holdout_history": 8, "list_rows": 3, "unaired": 1, "airing": 1,
                       "missing_prediction_shows": 0, "missing_history_shows": 0},
            "holdout": [demo_row("Kept", 0.1, "completed"), demo_row("Dropped one", 0.4, "dropped")],
            "my_list": my_list,
            "importance": demo_b.importance_view(json.loads((REPORTS / "model_b_selection_v1.json").read_text(encoding="utf-8")))}


def write_fixture(directory, exported_at="2026-12-11 00:00 UTC", public=False):
    """A small snapshot for the app tests: real committed model reports, a made-up home list and demo predictions.
    public=True writes it the way `export_app_snapshot --public` does (no Kaggle test users)."""
    if public:
        files = {**build_files(), snap.DEMO_FILE: (snap.public_demo(demo_fixture()), "fixture")}
        return snap.write_snapshot(directory, files, exported_at, public=True)
    manifest = snap.write_snapshot(directory, build_files(), exported_at)
    snap.write_extra_file(directory, snap.DEMO_FILE, demo_fixture(), "fixture", exported_at)
    return manifest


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


def test_forecast_view_lists_each_show_and_counts_exclusions():
    view = build_files()["forecast.json"][0]
    assert [r["title_id"] for r in view["rows"]] == ["anilist:4", "anilist:1", "anilist:2", "anilist:3"]   # by predicted finale
    assert [r["predicted_finale"] for r in view["rows"]] == [90.2, 81.0, 74.5, 66.0]
    finished = {r["title_id"]: (r["actual_finale"], r["actual_not_settled"]) for r in view["rows"] if r["status"] == "FINISHED"}
    assert finished == {"anilist:2": (77, False), "anilist:3": (None, True)}   # an unsettled label is not shown as a score
    assert view["counts"] == {"listed": 7, "eligible": 5, "forecast": 4, "finished": 2}
    assert view["exclusions"] == {"episodes_unknown": 2, "ep3_popularity_low": 1}
    assert view["listed_at"] == "2026-12-11 08:00 UTC" and view["model_sha256"] == "ab" * 6
    assert set(view) == {"season", "season_year", "model_version", "model_sha256", "listed_at", "predicted_at", "counts",
                         "exclusions", "rows"}   # per-show values and counts only: no metric over the forecast shows
    assert snap.forecast_view(None, [])["season"] is None


def test_snapshot_is_deterministic_apart_from_the_export_time(tmp_path):
    write_fixture(tmp_path / "one", "2026-12-11 00:00 UTC")
    write_fixture(tmp_path / "two", "2026-12-12 09:30 UTC")
    for name in snap.SNAPSHOT_FILES:
        one, two = (json.loads((tmp_path / d / name).read_text(encoding="utf-8")) for d in ("one", "two"))
        assert one.pop("_meta")["exported_at"] != two.pop("_meta")["exported_at"]
        assert one == two
    manifest = json.loads((tmp_path / "one" / "manifest.json").read_text(encoding="utf-8"))
    assert [f["name"] for f in manifest["files"]] == list(snap.SNAPSHOT_FILES) + [snap.DEMO_FILE] and all(f["source"] for f in manifest["files"])


# --- Public snapshot (TASK 024 ruling b) --------------------------------------------------------------------------------

def test_public_demo_keeps_the_author_and_drops_every_kaggle_test_user():
    demo = demo_fixture()
    public = snap.public_demo({**demo, "_meta": {"source": "x"}})
    assert set(public) == set(demo) - {"test_users", "selection_rule"}
    assert public["holdout"] == demo["holdout"] and public["my_list"] == demo["my_list"] and public["importance"]


def test_kaggle_user_rows_finds_rows_and_markers():
    assert snap.kaggle_user_rows({"a.json": ({"rows": [1]}, "fixture")}) == []
    found = snap.kaggle_user_rows({"d.json": ({"test_users": [{"label": "Test user A"}]}, "fixture"),
                                   "b.json": ({"x": "mal_user:123"}, "fixture")})
    assert "d.json: test user Test user A" in found and "b.json: contains 'mal_user'" in found


def test_public_write_refuses_kaggle_user_rows(tmp_path):
    files = {**build_files(), snap.DEMO_FILE: (demo_fixture(), "fixture")}           # the local demo, with test users
    with pytest.raises(ValueError, match="Kaggle user rows"):
        snap.write_snapshot(tmp_path / "public", files, "2026-12-11 00:00 UTC", public=True)
    assert not (tmp_path / "public").exists()                                         # nothing written


def test_public_fixture_has_no_kaggle_user_data_anywhere(tmp_path):
    manifest = write_fixture(tmp_path, public=True)
    assert manifest["public"] is True
    assert [f["name"] for f in manifest["files"]] == list(snap.SNAPSHOT_FILES) + [snap.DEMO_FILE]
    for path in tmp_path.iterdir():
        text = path.read_text(encoding="utf-8")
        assert not any(marker in text for marker in snap.KAGGLE_USER_MARKERS), path.name
    assert json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))["public"] is True
