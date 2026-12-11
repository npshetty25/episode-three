"""Offline tests for episode_three/models/train_b.py (small synthetic data)."""
import numpy as np
import pandas as pd
import pytest

from episode_three.models import train_b
from tests.test_models_baselines_b import make_frame


TRAIN = make_frame("train", 40, rows_per_user=15, seed=1, prefix="t")
VALIDATION = make_frame("validation", 10, rows_per_user=15, seed=2, prefix="v")


def test_no_user_is_in_both_parts_of_any_fold():
    folds = train_b.user_folds(TRAIN)
    users = TRAIN["user_key"].to_numpy()
    assert len(folds) == 5
    for fit, score in folds:
        assert set(users[fit]).isdisjoint(users[score])
    scored = np.sort(np.concatenate([score for _, score in folds]))
    assert np.array_equal(scored, np.arange(len(TRAIN)))                      # every row is scored exactly once
    assert [s.tolist() for _, s in train_b.user_folds(TRAIN)] == [s.tolist() for _, s in folds]   # deterministic


def test_the_search_refuses_validation_rows_and_only_sees_train_rows(monkeypatch):
    with pytest.raises(ValueError, match="train split only"):
        train_b.tune_family("logistic", pd.concat([TRAIN, VALIDATION]))
    seen = {}

    class SpySearch(train_b.GridSearchCV):
        def fit(self, X, y=None, **kwargs):
            seen["index"], seen["cv"] = X.index, self.cv
            return super().fit(X, y, **kwargs)

    monkeypatch.setattr(train_b, "GridSearchCV", SpySearch)
    result = train_b.tune_family("logistic", TRAIN, grid={"model__C": [0.1, 1]})
    assert seen["index"].equals(TRAIN.index)                                  # exactly the train rows, nothing else
    assert max(int(max(f.max(), s.max())) for f, s in seen["cv"]) < len(TRAIN)
    assert result["fits"] == 2 * 5 and len(result["results"]) == 2
    r = result["results"][0]
    assert len(r["per_fold"]) == 5 and r["std_roc_auc"] == pytest.approx(np.std(r["per_fold"]))


def test_grids_are_small_and_declared():
    assert {f: train_b.n_configurations(f) for f in train_b.FAMILIES} == {"logistic": 4, "rf": 6, "hgb": 8}
    for family in train_b.FAMILIES:
        params = train_b.make_estimator(family).get_params()
        assert params.get("class_weight") is None                              # no class weights anywhere


def test_fit_and_predict_probabilities():
    model = train_b.fit_family("hgb", {"model__max_iter": 20}, TRAIN)
    from episode_three.models import features_b
    X, _ = features_b.build_xy(VALIDATION)
    p = train_b.predict_proba_drop(model, X)
    assert p.shape == (len(VALIDATION),) and ((p >= 0) & (p <= 1)).all()
