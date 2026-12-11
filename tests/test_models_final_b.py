"""Offline tests for the Model B final evaluation (models/final_b.py): lock, run-once guard, refit, scoring."""
import json

import numpy as np
import pandas as pd
import pytest

from episode_three.models import final_b, metrics, report_b
from tests.test_models_baselines_b import make_frame

TRAIN = make_frame("train", 30, rows_per_user=15, seed=1, prefix="t")
VALIDATION = make_frame("validation", 10, rows_per_user=15, seed=2, prefix="v")
TEST = make_frame("test", 12, rows_per_user=15, seed=3, prefix="x")
FIT = pd.concat([TRAIN, VALIDATION], ignore_index=True)


def lock(**thresholds):
    t = {"B1": 0.14, "B2": 0.16, "B3": 0.14, "rf": 0.2} | thresholds
    return {"params": {"model__max_features": 0.33, "model__min_samples_leaf": 20, "n_estimators": 300, "random_state": 42},
            "thresholds": t, "final_fit": {"rows": {"total": len(FIT)}, "users": {"total": FIT["user_key"].nunique()}}}


@pytest.fixture(scope="module")
def fitted():
    return final_b.refit(FIT, lock())


def blanked_scores(fitted_models):
    return final_b.scores(fitted_models, report_b.blank_show_features(TEST, 0.08))


# --- the lock -----------------------------------------------------------------------------------------------------------

def test_lock_check_refuses_a_missing_or_uncommitted_lock(tmp_path):
    with pytest.raises(final_b.LockError, match="does not exist"):
        final_b.check_lock(tmp_path / "model_b_test_lock.json")
    path = final_b.PROJECT_ROOT / "reports" / "model_b_test_lock.json"
    if not path.exists():
        pytest.skip("the real lock is not written yet")
    with pytest.raises(final_b.LockError, match="not committed"):
        final_b.check_lock(path, git=lambda *args: (1, ""))
    with pytest.raises(final_b.LockError, match="uncommitted changes"):
        final_b.check_lock(path, git=lambda *args: (0, " M reports/model_b_test_lock.json") if args[0] == "status" else (0, ""))


def test_build_lock_takes_the_extension_leaf_and_the_validation_thresholds():
    selection = {"chosen": {"family": "rf"}, "rf_leaf_extension": {"chosen_leaf": 200, "grid": [20, 400], "cv_curve": {}, "chosen_at_boundary": False,
                                                                    "rule": "r", "validation": {"threshold": 0.2008}}}
    baselines = {"metrics": {"validation": {m: {"threshold": t} for m, t in (("B1", 0.142), ("B2", 0.156), ("B3", 0.137))}}}
    built = final_b.build_lock(selection, baselines, "fp", {"total": 136694}, {"total": 4239}, "abc")
    assert built["params"]["model__min_samples_leaf"] == 200 and built["thresholds"] == {"B1": 0.142, "B2": 0.156, "B3": 0.137, "rf": 0.2008}
    assert built["test_split"].startswith("not loaded") and "timestamp" not in json.dumps(built)
    with pytest.raises(final_b.LockError):
        final_b.build_lock({"chosen": {"family": "hgb"}}, baselines, "fp", {}, {}, "abc")


def test_run_once_guard_refuses_a_second_run_without_a_reason(tmp_path):
    report = tmp_path / "model_b_v1.json"
    assert final_b.check_run_once(report) == (1, [])
    report.write_text(json.dumps({"run_count": 1}), encoding="utf-8")
    with pytest.raises(final_b.AlreadyEvaluated, match="--rerun-reason"):
        final_b.check_run_once(report)
    assert final_b.check_run_once(report, "bug fix") == (2, ["bug fix"])


# --- refit and scoring ----------------------------------------------------------------------------------------------

def test_refit_uses_exactly_the_locked_rows_and_users(fitted):
    assert fitted["n_fit"] == len(TRAIN) + len(VALIDATION) and fitted["users_fit"] == 40
    with pytest.raises(final_b.LockError, match="the lock says"):
        final_b.refit(TRAIN, lock())                                        # train alone is not train + validation


def test_thresholds_are_read_from_the_lock_not_recomputed(fitted):
    pred = final_b.scores(fitted, TEST)
    y = TEST["label"].to_numpy(dtype=float)
    result = final_b.evaluate(TEST, pred, blanked_scores(fitted), lock(rf=0.5))
    row = result["primary"]["rf"]
    assert row["threshold"] == 0.5
    assert (row["precision"], row["recall"], row["f1"]) == pytest.approx(metrics.precision_recall_f1(y, pred["rf"], 0.5), abs=1e-6)
    assert row["threshold"] != round(metrics.best_f1_threshold(y, pred["rf"])[0], 6)


def test_evaluation_is_deterministic_and_states_pass_or_fail(fitted):
    pred, blank = final_b.scores(fitted, TEST), blanked_scores(fitted)
    one, two = final_b.evaluate(TEST, pred, blank, lock()), final_b.evaluate(TEST, pred, blank, lock())
    assert final_b.render(one) == final_b.render(two)
    c = one["criterion"]
    assert c["result"] == ("PASS" if c["rf_minus_b3_roc_auc"] >= 0.03 else "FAIL") and c["result"] in c["statement"]
    assert len(one["sensitivity"]["calibration_rf"]) == 10
    assert one["sensitivity"]["robustness"]["B2"]["blanked"] == one["sensitivity"]["robustness"]["B2"]["normal"]
    assert set(one["sensitivity"]["by_user_volume"]) == {"Q1", "Q2", "Q3", "Q4", "top_1pct_users"}


def test_the_script_refuses_a_second_run_without_a_reason(monkeypatch, tmp_path):
    import sys
    from scripts import evaluate_model_b_final as script
    existing = tmp_path / "model_b_v1.json"
    existing.write_text(json.dumps({"run_count": 1}), encoding="utf-8")
    monkeypatch.setattr(final_b, "REPORT_JSON", existing)
    monkeypatch.setattr(final_b, "check_lock", lambda *a, **k: {"thresholds": {}})
    loaded = []
    monkeypatch.setattr(script.data_b, "load_model_b", lambda *a, **k: loaded.append(1))
    monkeypatch.setattr(sys, "argv", ["evaluate_model_b_final"])
    with pytest.raises(final_b.AlreadyEvaluated, match="--rerun-reason"):
        script.main()
    assert loaded == []                                                       # refused BEFORE the test split is loaded


def test_lock_hash_is_of_the_model_b_lock_not_model_a():
    from episode_three.models import final_a
    if not final_b.LOCK_PATH.exists():
        pytest.skip("the real lock is not written yet")
    assert final_b.lock_sha256() == final_a.lock_sha256(final_b.LOCK_PATH)
    assert final_b.lock_sha256() != final_a.lock_sha256()                 # Model A's default path is a different file
