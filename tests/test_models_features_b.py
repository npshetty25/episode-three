"""Offline tests for episode_three/models/features_b.py."""
import math

import numpy as np
import pandas as pd
import pytest

from episode_three.models import features_b


def frame(n=6, **overrides):
    data = {"user_key": [f"u{i % 3}" for i in range(n)], "anime_id": [f"anilist:{i}" for i in range(n)], "split": ["train"] * n,
            "label": [i % 2 for i in range(n)], "user_drop_rate": [0.1] * n, "user_genre_drop_rate": [0.12] * n,
            "user_n_history_log": [4.0] * n, "user_avg_episodes_completed": [20.0] * n, "episodes": [12.0 + i for i in range(n)],
            "source_material": ["MANGA"] * n, "genres": [["Action", "Drama"]] * n, "average_score": [70.0 + i for i in range(n)],
            "popularity_log": [10.0] * n, "drop_share": [0.05] * n, "drop_share_n": [1000] * n, "show_drop_rate_train": [0.08] * n}
    data.update(overrides)
    return pd.DataFrame(data)


def test_build_xy_keeps_the_index_and_the_inputs():
    df = frame().set_index(pd.Index([10, 11, 12, 13, 14, 15]))
    X, y = features_b.build_xy(df)
    assert list(X.columns) == features_b.INPUT_COLUMNS and list(X.index) == list(df.index)
    assert y.tolist() == [0, 1, 0, 1, 0, 1]


def test_derived_columns():
    X, _ = features_b.build_xy(frame())
    d = features_b.derive(X)
    assert d["episodes_log"].iloc[0] == pytest.approx(math.log1p(12))
    assert d["episodes_vs_user"].iloc[0] == pytest.approx(math.log1p(12) - math.log1p(20))
    assert d["drop_share_n_log"].iloc[0] == pytest.approx(math.log1p(1000))


def test_episodes_vs_user_handles_a_missing_average():
    X, _ = features_b.build_xy(frame(user_avg_episodes_completed=[None, 20.0, 20.0, 20.0, 20.0, 20.0], episodes=[12.0, None, 13, 14, 15, 16]))
    d = features_b.derive(X)
    assert np.isnan(d["episodes_vs_user"].iloc[0]) and np.isnan(d["episodes_vs_user"].iloc[1])
    out = features_b.make_preprocessor("hgb").fit_transform(X)
    assert not np.isnan(out).any()                                            # the imputer fills it, with an indicator


def test_the_derive_step_is_stateless():
    X, _ = features_b.build_xy(frame())
    assert features_b.derive(X.iloc[[2]]).equals(features_b.derive(X).iloc[[2]])


def test_genre_vocabulary_comes_from_fit_rows_and_ignores_unseen_genres():
    fit_rows, _ = features_b.build_xy(frame())
    other, _ = features_b.build_xy(frame(2, genres=[["Horror"], ["Action"]], source_material=["NOVEL", "MANGA"]))
    prep = features_b.make_preprocessor("rf").fit(fit_rows)
    names = list(prep[-1].get_feature_names_out())
    assert "genres__genre_Horror" not in names and "cat__source_material_NOVEL" not in names
    out = prep.transform(other)
    action = names.index("genres__genre_Action")
    assert out[0, action] == 0 and out[1, action] == 1 and out.shape[1] == len(names)
    assert not out[0, [i for i, n in enumerate(names) if n.startswith("cat__")]].any()     # unseen source: all zeros


def test_only_logistic_is_scaled():
    X, _ = features_b.build_xy(frame(8, user_drop_rate=[0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7]))
    scaled = features_b.make_preprocessor("logistic").fit_transform(X)
    plain = features_b.make_preprocessor("rf").fit_transform(X)
    assert abs(scaled[:, 0].mean()) < 1e-9 and plain[:, 0].mean() == pytest.approx(0.35)
