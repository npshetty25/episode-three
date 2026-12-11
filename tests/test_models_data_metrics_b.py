"""Offline tests for Model B's loader (models/data_b.py) and classification metrics (models/metrics.py)."""
import math

import numpy as np
import pandas as pd
import pytest

from episode_three.models import data_b, metrics

# --- loader ----------------------------------------------------------------------------------------------------------


def write_features(path, rows):
    pd.DataFrame(rows, columns=["user_key", "anime_id", "split", "label", "user_n_history_log"]).to_parquet(path, index=False)
    return path


ROWS = [("u1", "a1", "train", 0, math.log1p(20)), ("u1", "a2", "train", 1, math.log1p(20)),
        ("u2", "a1", "validation", 0, math.log1p(150)), ("u3", "a3", "test", 1, math.log1p(40))]


def test_loader_refuses_test_without_the_flag(tmp_path):
    path = write_features(tmp_path / "f.parquet", ROWS)
    with pytest.raises(data_b.TestSplitLocked):
        data_b.load_model_b(("train", "validation", "test"), path=path)
    with pytest.raises(data_b.TestSplitLocked):
        data_b.load_model_b(("test",), path=tmp_path / "missing.parquet")        # refused before the file is opened
    with pytest.raises(ValueError):
        data_b.load_model_b(("training",), path=path)


def test_loader_reads_only_the_requested_splits(tmp_path):
    frames = data_b.load_model_b(path=write_features(tmp_path / "f.parquet", ROWS))
    assert set(frames) == {"train", "validation"}
    assert len(frames["train"]) == 2 and len(frames["validation"]) == 1
    assert "u3" not in set(pd.concat(frames.values())["user_key"])
    assert data_b.load_model_b(("test",), allow_test=True, path=tmp_path / "f.parquet")["test"]["user_key"].tolist() == ["u3"]


def test_users_must_be_disjoint_across_splits(tmp_path):
    path = write_features(tmp_path / "f.parquet", ROWS + [("u1", "a9", "validation", 0, math.log1p(20))])
    with pytest.raises(AssertionError, match="u1 is in both"):
        data_b.load_model_b(path=path)


def test_n_history_is_recovered_from_the_log_feature(tmp_path):
    frames = data_b.load_model_b(path=write_features(tmp_path / "f.parquet", ROWS))
    assert data_b.n_history(frames["train"]).tolist() == [20, 20]
    assert data_b.n_history(frames["validation"]).tolist() == [150]


# --- metrics, by hand ----------------------------------------------------------------------------------------------------

Y = [0, 0, 1, 1]
S = [0.1, 0.4, 0.35, 0.8]


def test_roc_auc_by_hand():
    # 4 (drop, completed) pairs: 0.35>0.1 yes, 0.35>0.4 no, 0.8>0.1 yes, 0.8>0.4 yes -> 3/4
    assert metrics.roc_auc(Y, S) == pytest.approx(0.75)
    assert metrics.roc_auc([0, 1], [0.5, 0.5]) == pytest.approx(0.5)          # a tie counts half


def test_pr_auc_by_hand():
    # ranked: 0.8 (drop: precision 1, recall 0.5), 0.4 (no), 0.35 (drop: precision 2/3, recall 1)
    assert metrics.pr_auc(Y, S) == pytest.approx(0.5 * 1 + 0.5 * 2 / 3)


def test_brier_by_hand():
    assert metrics.brier([0, 1], [0.2, 0.7]) == pytest.approx((0.2 ** 2 + 0.3 ** 2) / 2)
    assert metrics.brier([0, 1], [0.2, 0.7], sample_weight=[3, 1]) == pytest.approx((3 * 0.04 + 0.09) / 4)


def test_best_f1_threshold_by_hand():
    # flag >= 0.8: F1 2/3; >= 0.4: 0.5; >= 0.35: P 2/3, R 1, F1 0.8 (best); >= 0.1: P 0.5, R 1, F1 2/3
    threshold, p, r, f1 = metrics.best_f1_threshold(Y, S)
    assert threshold == pytest.approx(0.35) and (p, r, f1) == pytest.approx((2 / 3, 1.0, 0.8))
    assert metrics.precision_recall_f1(Y, S, 0.9) == (0.0, 0.0, 0.0)


def test_weights_equal_copying_rows():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 60)
    s = np.round(rng.random(60), 1)                                   # rounded, so there are ties
    w = rng.integers(0, 4, 60).astype(float)
    copied = np.repeat(np.arange(60), w.astype(int))
    for metric in (metrics.roc_auc, metrics.pr_auc, metrics.brier):
        assert metrics._weighted(metric, y.astype(float), s, w) == pytest.approx(metric(y[copied], s[copied]))


# --- cluster bootstrap -----------------------------------------------------------------------------------------------------

def clustered_data(users=30, rows_per_user=40, seed=1):
    """Every row of a user has the same label and nearly the same score: 30 users' worth of evidence, not 1,200 rows."""
    rng = np.random.default_rng(seed)
    user_label = rng.integers(0, 2, users)
    user_score = np.clip(0.5 * user_label + rng.normal(0.25, 0.25, users), 0, 1)
    groups = np.repeat(np.arange(users), rows_per_user)
    y = user_label[groups].astype(float)
    s = user_score[groups] + rng.normal(0, 0.001, users * rows_per_user)
    return y, s, groups


def test_cluster_bootstrap_is_much_wider_than_the_row_bootstrap_on_clustered_data():
    y, s, groups = clustered_data()
    lo_c, hi_c = metrics.cluster_bootstrap_ci(metrics.roc_auc, y, s, groups, n=300)
    lo_r, hi_r = metrics.cluster_bootstrap_ci(metrics.roc_auc, y, s, np.arange(len(y)), n=300)   # each row its own group
    assert (hi_c - lo_c) > 3 * (hi_r - lo_r)
    assert lo_c <= metrics.roc_auc(y, s) <= hi_c


def test_cluster_bootstrap_is_seeded_and_keeps_users_whole():
    y, s, groups = clustered_data()
    assert metrics.cluster_bootstrap_ci(metrics.pr_auc, y, s, groups, n=50) == metrics.cluster_bootstrap_ci(metrics.pr_auc, y, s, groups, n=50)
    for w in metrics._cluster_weights(groups, 5, 42):
        per_user = pd.Series(w).groupby(groups).nunique()
        assert (per_user == 1).all() and w.sum() == len(y)          # a whole user is in or out; same number of users


def test_paired_bootstrap_uses_the_same_resamples():
    y, s, groups = clustered_data()
    assert metrics.paired_cluster_bootstrap_ci(metrics.roc_auc, y, s, s, groups, n=50) == (0.0, 0.0)
    worse = s + np.random.default_rng(3).normal(0, 0.3, len(s))
    expected = [metrics._weighted(metrics.roc_auc, y, s, w) - metrics._weighted(metrics.roc_auc, y, worse, w)
                for w in metrics._cluster_weights(groups, 50, 42)]
    assert metrics.paired_cluster_bootstrap_ci(metrics.roc_auc, y, s, worse, groups, n=50) == pytest.approx(tuple(np.percentile(expected, [2.5, 97.5])))


def test_roc_and_pr_auc_equal_sklearn_with_ties_and_weights():
    from sklearn.metrics import average_precision_score, roc_auc_score
    rng = np.random.default_rng(7)
    for _ in range(20):
        y = rng.integers(0, 2, 300).astype(float)
        s = np.round(rng.random(300), 2)
        w = rng.integers(0, 4, 300).astype(float)
        assert metrics.roc_auc(y, s) == pytest.approx(roc_auc_score(y, s), abs=1e-12)
        assert metrics.roc_auc(y, s, w) == pytest.approx(roc_auc_score(y, s, sample_weight=w), abs=1e-12)
        assert metrics.pr_auc(y, s) == pytest.approx(average_precision_score(y, s), abs=1e-12)
        assert metrics.pr_auc(y, s, w) == pytest.approx(average_precision_score(y, s, sample_weight=w), abs=1e-12)
    with pytest.raises(ValueError):
        metrics.roc_auc([1, 1], [0.2, 0.3])
