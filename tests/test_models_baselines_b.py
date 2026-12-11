"""Offline tests for Model B baselines and the baseline report (synthetic data, no files, no network)."""
import numpy as np
import pandas as pd
import pytest

from episode_three.models import baselines_b, report_b


def make_frame(split, users, rows_per_user=30, seed=0, prefix="u"):
    rng = np.random.default_rng(seed)
    rows = []
    for u in range(users):
        user_rate = rng.beta(1, 10)
        n = int(rows_per_user + rng.integers(0, 20))
        for i in range(n):
            show_rate = rng.beta(1, 12)
            p = min(0.95, 0.5 * user_rate + 0.5 * show_rate + 0.02)
            rows.append({"user_key": f"{prefix}{u}", "anime_id": f"anilist:{i}", "split": split, "label": int(rng.random() < p),
                         "user_drop_rate": user_rate, "user_n_history_log": np.log1p(n * 4), "user_genre_drop_rate": user_rate,
                         "user_avg_episodes_completed": 20.0, "episodes": 12.0, "source_material": "MANGA", "genres": ["Action"],
                         "average_score": 70.0, "popularity_log": 10.0, "drop_share": show_rate, "drop_share_n": 1000,
                         "show_drop_rate_train": show_rate})
    return pd.DataFrame(rows)


TRAIN = make_frame("train", 60, seed=1, prefix="t")
VALIDATION = make_frame("validation", 30, seed=2, prefix="v")
META = {"show_rate_prior": 0.08}


def test_b1_and_b2_read_only_their_own_column():
    scrambled = TRAIN.copy()
    for column in scrambled.columns:
        if column not in ("show_drop_rate_train",):
            scrambled[column] = scrambled[column].sample(frac=1, random_state=4).to_numpy()
    assert np.array_equal(baselines_b.b1(scrambled), baselines_b.b1(TRAIN))
    only_user = TRAIN[["user_drop_rate"]]
    assert np.array_equal(baselines_b.b2(only_user), TRAIN["user_drop_rate"].to_numpy())
    with pytest.raises(KeyError):
        baselines_b.b1(only_user)


def test_b3_is_fitted_on_train_rows_only():
    with pytest.raises(ValueError, match="train rows only"):
        baselines_b.fit_b3(pd.concat([TRAIN, VALIDATION]))
    with pytest.raises(ValueError):
        baselines_b.fit_b3(VALIDATION)
    a = baselines_b.fit_b3(TRAIN)
    changed_validation = VALIDATION.assign(label=1 - VALIDATION["label"])
    report_one, model_one, _ = report_b.build_report(TRAIN, VALIDATION, META, "c", "f", {}, n_boot=20)
    report_two, model_two, _ = report_b.build_report(TRAIN, changed_validation, META, "c", "f", {}, n_boot=20)
    assert report_one["b3_coefficients"] == report_two["b3_coefficients"] == {k: round(v, 6) for k, v in baselines_b.coefficients(a).items()}


def test_thresholds_are_chosen_on_validation_only():
    base, _, _ = report_b.build_report(TRAIN, VALIDATION, META, "c", "f", {}, n_boot=20)
    flipped_train_labels = TRAIN.assign(label=np.roll(TRAIN["label"].to_numpy(), 7))
    # B1 and B2 do not depend on train at all, so their thresholds must not move when train labels change
    other, _, _ = report_b.build_report(flipped_train_labels, VALIDATION, META, "c", "f", {}, n_boot=20)
    for m in ("B1", "B2"):
        assert base["metrics"]["validation"][m]["threshold"] == other["metrics"]["validation"][m]["threshold"]
        assert base["metrics"]["train"][m]["threshold"] == base["metrics"]["validation"][m]["threshold"]   # reused on train
    shifted_validation = VALIDATION.assign(label=np.roll(VALIDATION["label"].to_numpy(), 11))
    moved, _, _ = report_b.build_report(TRAIN, shifted_validation, META, "c", "f", {}, n_boot=20)
    assert any(moved["metrics"]["validation"][m]["threshold"] != base["metrics"]["validation"][m]["threshold"] for m in ("B1", "B2", "B3"))


def test_report_is_deterministic_and_has_no_test_split():
    one = report_b.render(report_b.build_report(TRAIN, VALIDATION, META, "abc", "fp", {"numpy": "x"}, n_boot=30)[0])
    two = report_b.render(report_b.build_report(TRAIN, VALIDATION, META, "abc", "fp", {"numpy": "x"}, n_boot=30)[0])
    assert one == two
    report = report_b.build_report(TRAIN, VALIDATION, META, "abc", "fp", {}, n_boot=30)[0]
    assert report["test_split_loaded"] is False and "test" not in report["metrics"] and "test" not in report["rows"]
    for m in ("B1", "B2", "B3"):
        s = report["metrics"]["validation"][m]
        assert s["roc_auc_ci95"][0] <= s["roc_auc"] <= s["roc_auc_ci95"][1]
    assert set(report["paired_validation"]) == {"B3-B1 roc_auc", "B3-B1 pr_auc", "B3-B2 roc_auc", "B3-B2 pr_auc"}
