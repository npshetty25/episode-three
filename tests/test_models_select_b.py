"""Offline tests for episode_three/models/select_b.py (small synthetic data, tiny grids)."""
import pytest

from episode_three.models import select_b
from tests.test_models_baselines_b import make_frame

TRAIN = make_frame("train", 40, rows_per_user=15, seed=1, prefix="t")
VALIDATION = make_frame("validation", 20, rows_per_user=15, seed=2, prefix="v")
GRIDS = {"logistic": {"model__C": [0.1, 1]}, "rf": {"model__min_samples_leaf": [20], "model__n_estimators": [20]},
         "hgb": {"model__max_iter": [20], "model__learning_rate": [0.1]}}
META = {"show_rate_prior": 0.08}


def run():
    return select_b.run_selection(TRAIN, VALIDATION, META, "abc", "fp", {"numpy": "x"}, grids=GRIDS, n_boot=30, progress=lambda _: None)


def test_selection_report_is_deterministic_and_complete():
    first, models = run()
    second, _ = run()
    assert select_b.render(first) == select_b.render(second)
    assert first["test_split_loaded"] is False and set(first["validation"]) == {"B1", "B2", "B3", "logistic", "rf", "hgb"}
    assert set(models) == {"logistic", "rf", "hgb"} and first["chosen"]["family"] in models
    assert first["total_fits"] == {"cv": (2 + 1 + 1) * 5, "final_on_train": 4}
    assert set(first["robustness_validation"]["B2"]["normal"]) == {"roc_auc", "pr_auc"}
    assert first["robustness_validation"]["B2"]["normal"] == first["robustness_validation"]["B2"]["blanked"]
    assert first["nirav_unaired_rule"]["score_unaired_with"] in ("B2", "model")


def test_choose_takes_the_highest_roc_auc_and_needs_a_ci_above_zero():
    table = {"logistic": {"roc_auc": 0.84}, "rf": {"roc_auc": 0.86}, "hgb": {"roc_auc": 0.86}}
    paired = {f: {"roc_auc": {"ci95": [0.001, 0.02]}} for f in table}
    assert select_b.choose(table, paired) == ("rf", True)                    # a tie keeps the declared family order
    paired["rf"]["roc_auc"]["ci95"] = [-0.001, 0.02]
    assert select_b.choose(table, paired) == ("rf", False)


def test_nirav_rule_uses_b2_only_when_the_model_is_clearly_worse():
    import numpy as np
    y = VALIDATION["label"].to_numpy(dtype=float)
    groups = VALIDATION["user_key"].to_numpy()
    b2 = VALIDATION["user_drop_rate"].to_numpy()
    assert select_b.nirav_unaired_rule(y, b2, b2, groups, 30)["score_unaired_with"] == "model"     # equal: keep the model
    rng = np.random.default_rng(0)
    informative = y + rng.normal(0, 0.3, len(y))               # a reference that clearly ranks drops higher
    noise = rng.random(len(y))                                  # a "model" that knows nothing
    assert select_b.nirav_unaired_rule(y, noise, informative, groups, 30)["score_unaired_with"] == "B2"


def test_calibration_bins_are_equal_count_and_ordered():
    import numpy as np
    rng = np.random.default_rng(1)
    score = rng.random(1003)
    y = (rng.random(1003) < score).astype(float)
    bins = select_b.calibration_bins(y, score)
    sizes = [b["rows"] for b in bins]
    assert len(bins) == 10 and sum(sizes) == 1003 and max(sizes) - min(sizes) <= 1
    assert all(a["score_max"] <= b["score_min"] for a, b in zip(bins, bins[1:]))     # bins follow the score order
    assert abs(bins[0]["observed"] - bins[0]["mean_predicted"]) < 0.1                  # calibrated by construction


def test_importance_shuffles_genres_and_source_as_whole_columns():
    report, models = run()
    names = [r["feature"] for r in report["importance_chosen_validation"]]
    assert len(names) == 10 and len(set(names)) == 10
    from episode_three.models import features_b
    assert set(names) <= set(features_b.INPUT_COLUMNS)                           # raw inputs: genres is one group
    assert len(report["calibration_chosen_validation"]) == 10


def test_rf_leaf_extension_reports_the_curve_and_the_boundary(monkeypatch):
    from episode_three.models import select_b as sb
    monkeypatch.setattr(sb, "LEAF_GRID", [20, 50])
    monkeypatch.setattr(sb.train_b, "make_estimator",
                        lambda family: sb.train_b.RandomForestClassifier(n_estimators=10, n_jobs=1, random_state=42))
    ext = sb.extend_rf_leaf(TRAIN, VALIDATION, "abc", n_boot=20, progress=lambda _: None)
    assert list(ext["cv_curve"]) == ["20", "50"] and ext["chosen_leaf"] in (20, 50)
    assert ext["chosen_at_boundary"] is True                                   # with two values, either is a boundary
    assert ext["max_features"] == 0.33 and set(ext["paired_vs_B3_validation"]) == {"roc_auc", "pr_auc"}
    assert ext == sb.extend_rf_leaf(TRAIN, VALIDATION, "abc", n_boot=20, progress=lambda _: None)   # deterministic
