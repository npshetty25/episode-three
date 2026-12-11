"""TASK 023: the Will It Be Dropped? demo export. Display only: the demo-user rule, the author's hold-out split and its
leakage guarantee, the score source per row, the locked-model check, the dry run, and the no-metric rule."""
import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from episode_three import app_snapshot as snap
from episode_three.clients import anilist
from episode_three.collect import kaggle_import as ki
from episode_three.features import model_b as mb
from episode_three.models import demo_b
from scripts import export_dropped_demo as export

ROOT = Path(__file__).resolve().parent.parent


# --- no metric anywhere in the display code (ruling a) ------------------------------------------------------------------

METRIC_CALL = re.compile(r"\b(roc_auc|pr_auc|auc|brier|precision_recall|f1_score|accuracy|log_loss|average_precision|"
                         r"mean_absolute_error|confusion_matrix|cluster_bootstrap|paired_cluster)\w*\s*\(", re.IGNORECASE)
METRIC_IMPORT = re.compile(r"^\s*(from|import)\s+(sklearn\.metrics|episode_three\.models\.(metrics|report_b|select_b|baselines_b))"
                           r"|import\s+(metrics|report_b|select_b|baselines_b)\b", re.MULTILINE)
DISPLAY_CODE = [ROOT / "scripts" / "export_dropped_demo.py", ROOT / "episode_three" / "models" / "demo_b.py"]


@pytest.mark.parametrize("path", DISPLAY_CODE, ids=lambda p: p.name)
def test_display_code_imports_and_calls_no_metric(path):
    source = path.read_text(encoding="utf-8")
    assert not METRIC_IMPORT.search(source), f"{path.name} imports metric code"
    assert not METRIC_CALL.search(source), f"{path.name} calls a metric"
    assert ".mean(" not in source and "np.mean" not in source, f"{path.name} averages over rows"


def test_display_script_does_not_refit_or_move_the_threshold():
    source = (ROOT / "scripts" / "export_dropped_demo.py").read_text(encoding="utf-8")
    assert ".fit(" not in source and "fit_family" not in source and "best_f1_threshold" not in source
    assert "threshold = " not in source.replace("model, model_sha, threshold = demo_b.load_locked_model", "")
    assert '"test_loaded_for_display": True' in source


# --- demo users (ruling b) ----------------------------------------------------------------------------------------------------

def users_frame(n_users=40):
    rows = []
    for u in range(n_users):
        n = 10 + 7 * u                                      # distinct history counts, so the quartiles are clean
        rows += [{"user_key": f"mal_user:{1000 - u}", "user_n_history_log": math.log1p(n), "anime_id": f"anilist:{k}"}
                 for k in range(2)]
    return pd.DataFrame(rows)


def test_demo_users_one_per_quartile_and_reproducible():
    quartiles, edges = demo_b.user_quartiles(users_frame())
    picks = demo_b.pick_demo_users(quartiles)
    assert [p[:2] for p in picks] == list(zip(demo_b.DEMO_LABELS, demo_b.QUARTILES))
    assert [quartiles[p[2]] for p in picks] == ["Q1", "Q2", "Q3", "Q4"]
    assert picks == demo_b.pick_demo_users(quartiles) and len(edges) == 5
    rng = np.random.default_rng(42)          # the rule spelled out: one generator, Q1..Q4, ids sorted by number
    for _, quartile, user in picks:
        ids = sorted((u for u, q in quartiles.items() if q == quartile), key=demo_b.kaggle_number)
        assert user == ids[int(rng.integers(len(ids)))]


# --- the author's hold-out (ruling c) ------------------------------------------------------------------------------------------

def history_frame(n=50):
    return pd.DataFrame({"user_key": "nirav", "split": "nirav", "anime_id": [f"anilist:{i}" for i in range(100, 100 + n)],
                         "status": ["dropped" if i % 9 == 0 else "completed" for i in range(n)], "role": "history"})


def test_holdout_split_follows_the_training_rule():
    for n in (1, 4, 5, 49, 4181):
        entries = demo_b.holdout_entries(history_frame(n))
        assert (entries["role"] == "target").sum() == max(1, math.floor(0.2 * n)) == ki.target_count(n)
    entries = demo_b.holdout_entries(history_frame())
    ids = [int(a.split(":")[1]) for a in entries["anime_id"]]
    assert dict(zip(ids, entries["role"])) == ki.split_history_target(ids, 0, seed=42)   # default_rng([42, 0])


def shows_for(ids):
    return pd.DataFrame([{"anime_id": i, "episodes": 12, "source_material": "MANGA", "genres": ["Drama"], "average_score": 70,
                          "popularity": 1000, "drop_share": 0.1, "drop_share_n": 50, "status": "FINISHED", "format": "TV",
                          "is_adult": False} for i in ids]).set_index("anime_id")


def test_holdout_features_never_see_the_target_rows():
    history = history_frame()
    entries = demo_b.holdout_entries(history)
    entries.loc[entries["role"] == "target", "status"] = "dropped"        # every target dropped ...
    entries.loc[entries["role"] == "history", "status"] = "completed"     # ... every history entry completed
    rows = demo_b.holdout_rows(entries, shows_for(history["anime_id"]), pd.Series(dtype=float), 0.08, math.log1p(2750))
    assert len(rows) == 10 and set(rows["label"]) == {1}
    assert (rows["user_drop_rate"] == 0).all()                            # targets are not in the user's features
    assert (rows["user_n_history_log"] == math.log1p(40)).all()           # 40 history entries, not 50


# --- the author's list (ruling d) ------------------------------------------------------------------------------------------------

def test_score_source_per_row():
    rows = pd.DataFrame({"anime_id": ["anilist:1", "anilist:2", "anilist:3", "anilist:4", "anilist:5"],
                         "is_airing": [True, True, False, True, False],
                         "average_score": [64.0, 70.0, 80.0, np.nan, np.nan]})
    out = demo_b.apply_score_source(rows, {"anilist:1": 77.3, "anilist:3": 50.0, "anilist:5": 60.0})
    assert list(out["score_source"]) == ["forecast", "current community", "current community", "none", "none"]
    assert out["average_score"].iloc[0] == 77.3 and out["average_score"].iloc[2] == 80.0   # only airing shows take a forecast
    assert set(out["score_source"]) <= set(demo_b.SCORE_SOURCES)


def test_list_uses_refreshed_documents_only_for_current_prediction_shows():
    training = {"anilist:1": {"v": "training"}, "anilist:2": {"v": "training"}}
    current = {"anilist:2": {"v": "current"}, "anilist:3": {"v": "current"}, "anilist:9": {"v": "current"}}
    shows = demo_b.combined_shows(training, current, {"anilist:2", "anilist:3"})
    assert shows == {"anilist:1": {"v": "training"}, "anilist:2": {"v": "current"}, "anilist:3": {"v": "current"}}


# --- the locked model and the rows ------------------------------------------------------------------------------------------------

class FakeModel:
    def __init__(self, **params):
        self.params = params

    def get_params(self):
        return self.params


def test_model_must_match_the_lock():
    lock = json.loads((ROOT / "reports" / "model_b_test_lock.json").read_text(encoding="utf-8"))
    good = {"model__max_features": 0.33, "model__min_samples_leaf": 200, "model__n_estimators": 300,
            "model__random_state": 42, "model__class_weight": None}
    demo_b.check_model(FakeModel(**good), lock)
    with pytest.raises(demo_b.LockMismatch):
        demo_b.check_model(FakeModel(**{**good, "model__min_samples_leaf": 100}), lock)
    assert lock["thresholds"]["rf"] == pytest.approx(0.200832)


def test_display_rows_are_sorted_and_flagged_at_the_locked_threshold():
    frame = pd.DataFrame({"anime_id": ["a", "b", "c"], "happened": ["completed", "dropped", "completed"]})
    rows = demo_b.display_rows(frame, [0.1, 0.200832, 0.5], 0.200832, str.upper, extra=("happened",))
    assert [(r["title"], r["flagged"], r["happened"]) for r in rows] == [("C", True, "completed"), ("B", True, "dropped"),
                                                                         ("A", False, "completed")]


def test_prediction_document_and_inputs_hash():
    row = {"anime_id": "anilist:7", "genres": np.array(["Drama"]), "average_score": float("nan"), "episodes": 12.0}
    digest = demo_b.inputs_hash(row, "ab" * 32)
    assert digest == demo_b.inputs_hash(dict(row), "ab" * 32) != demo_b.inputs_hash({**row, "episodes": 13.0}, "ab" * 32)
    doc = demo_b.prediction_doc("anilist:7", 0.123456, "none", True, "ab" * 32, digest)
    assert {k: doc[k] for k in ("model", "model_version", "title_id", "value", "label")} == \
        {"model": "B", "model_version": "model_b_v1", "title_id": "anilist:7", "value": 0.1235, "label": "drop_probability"}
    assert doc["_id"] == f"model_b_v1:anilist:7:{digest}" and "created_at" not in doc


def test_importance_comes_from_the_committed_selection_report():
    report = json.loads((ROOT / "reports" / "model_b_selection_v1.json").read_text(encoding="utf-8"))
    view = demo_b.importance_view(report)
    assert view["rows"][0] == {"feature": "user_genre_drop_rate", "importance": 0.07219}
    assert "validation" in view["computed_on"] and "min_samples_leaf 100" in view["model"]


# --- dry run and budget ----------------------------------------------------------------------------------------------------------

STATE = {"username": "someone", "sync_hours": 1485.7, "last_fetched": 12735, "refresh_hours": None, "prediction_ids": 252,
         "earlier_requests": 0}


def test_plan_follows_the_24_hour_rule_and_stays_under_the_caps():
    assert export.plan(STATE) == {"sync": 27, "anime": 7}
    assert export.plan(STATE)["sync"] <= export.CAPS["sync"] and sum(export.plan(STATE).values()) <= export.HARD_CAP
    assert export.plan({**STATE, "sync_hours": 3.0, "refresh_hours": 2.0}) == {"sync": 0, "anime": 0}
    assert export.plan({**STATE, "sync_hours": 3.0, "refresh_hours": 30.0}) == {"sync": 0, "anime": 7}


def test_dry_run_makes_zero_requests(capsys):
    before = anilist.stats["requests"]
    assert export.dry_run(STATE) == 34
    out = capsys.readouterr().out
    assert anilist.stats["requests"] == before and "Dry run: 0 requests." in out and "hard cap 50" in out


# --- the snapshot file -----------------------------------------------------------------------------------------------------------

def test_demo_file_keeps_its_manifest_entry(tmp_path):
    snap.write_extra_file(tmp_path, snap.DEMO_FILE, {"rows": []}, "demo", "2026-12-11 00:00 UTC")
    from tests.test_app_snapshot import write_fixture
    manifest = write_fixture(tmp_path)
    assert [f["name"] for f in manifest["files"]] == list(snap.SNAPSHOT_FILES) + [snap.DEMO_FILE]
    (tmp_path / snap.DEMO_FILE).unlink()
    assert [f["name"] for f in write_fixture(tmp_path)["files"]] == list(snap.SNAPSHOT_FILES)


def test_author_shows_use_the_refreshed_format_for_prediction_shows_only():
    """TASK 023 fix-up (252 vs 253): AniList changed formats after model_b_anime was collected. 3 planned shows had no
    format in model_b_anime and are TV now; 2 were TV and are ONA now. Both exports must use the refreshed documents for
    the prediction shows, while history shows keep their training document (training data unchanged)."""
    from episode_three.features import model_b as mb
    title = lambda n, fmt: {"_id": f"anilist:{n}", "anilist_id": n, "format": fmt, "is_adult": False}
    doc = lambda n, fmt, status="NOT_YET_RELEASED": {"_id": f"anilist:{n}", "format": fmt, "is_adult": False, "status": status}
    titles = {t["_id"]: t for t in [title(1, "TV"), title(2, "ONA"), title(3, "TV"), title(4, "TV")]}
    my = [{"title_id": "anilist:1", "anilist_status": "PLANNING"},   # format None -> TV since collection: now in
          {"title_id": "anilist:2", "anilist_status": "PLANNING"},   # TV -> ONA: now out (titles filter)
          {"title_id": "anilist:3", "anilist_status": "CURRENT"},
          {"title_id": "anilist:4", "anilist_status": "COMPLETED"}]  # history: keeps the training document
    training = {d["_id"]: d for d in [doc(1, None), doc(2, "TV"), doc(3, "TV", "RELEASING"), doc(4, "TV", "FINISHED")]}
    current = {d["_id"]: d for d in [doc(1, "TV"), doc(3, "TV", "RELEASING"), doc(4, "ONA")]}

    shows = demo_b.author_shows(my, titles, training, current)
    assert shows["anilist:1"]["format"] == "TV" and shows["anilist:4"]["format"] == "TV"      # 4: training doc kept
    history, predict, _, _ = mb.nirav_entries(my, titles, shows)
    assert list(predict["anime_id"]) == ["anilist:1", "anilist:3"] and list(history["anime_id"]) == ["anilist:4"]
    _, old_way, _, _ = mb.nirav_entries(my, titles, training)                                  # the v1.20 count
    assert list(old_way["anime_id"]) == ["anilist:3"]
    assert training["anilist:1"]["format"] is None                                             # not modified


def test_both_exports_build_the_author_shows_the_same_way():
    for script in ("export_dropped_demo.py", "export_app_snapshot.py"):
        source = (ROOT / "scripts" / script).read_text(encoding="utf-8")
        assert "demo_b.author_shows(" in source, script
