"""Turn the Model B feature rows into model inputs (spec section 7, v1.18 ruling a).

Everything that learns from data (imputation medians, scaling, the source_material categories, the genre vocabulary)
lives inside one sklearn Pipeline, so it is fitted on a fold's TRAINING rows only.

Inputs (build_xy) are the stored feature columns. A stateless first step derives:
- episodes_log = log1p(episodes)
- episodes_vs_user = log1p(episodes) - log1p(user_avg_episodes_completed): is this show longer than the shows this
  user usually finishes? (missing when either side is missing; the imputer then fills it)
- drop_share_n_log = log1p(drop_share_n)
"""
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from episode_three.models.features_a import GenreMultiHot     # vocabulary learned in fit; unseen genres ignored

RAW_NUMERIC = ["user_drop_rate", "user_genre_drop_rate", "user_n_history_log", "user_avg_episodes_completed", "episodes",
               "average_score", "popularity_log", "drop_share", "drop_share_n", "show_drop_rate_train"]
INPUT_COLUMNS = RAW_NUMERIC + ["source_material", "genres"]
NUMERIC = ["user_drop_rate", "user_genre_drop_rate", "user_n_history_log", "user_avg_episodes_completed", "episodes_log",
           "episodes_vs_user", "average_score", "popularity_log", "drop_share", "drop_share_n_log", "show_drop_rate_train"]
CATEGORICAL = ["source_material"]
GENRES = "genres"


def build_xy(df):
    """(X, y): X has INPUT_COLUMNS (same index as df); y is the label (dropped = 1)."""
    X = pd.DataFrame(index=df.index)
    for column in RAW_NUMERIC:
        X[column] = pd.to_numeric(df[column], errors="coerce").astype(float)
    X["source_material"] = df["source_material"].fillna("UNKNOWN").astype(str)
    X[GENRES] = df[GENRES].map(lambda g: list(g) if isinstance(g, (list, tuple, np.ndarray)) else [])
    y = df["label"].astype(int) if "label" in df.columns else None
    return X[INPUT_COLUMNS], y


def derive(X):
    """The stateless step: same output for a row whatever other rows are present."""
    out = X.copy()
    out["episodes_log"] = np.log1p(X["episodes"])
    out["episodes_vs_user"] = out["episodes_log"] - np.log1p(X["user_avg_episodes_completed"])
    out["drop_share_n_log"] = np.log1p(X["drop_share_n"])
    return out


def make_preprocessor(family):
    """derive -> numeric: median imputation + missing indicators (+ scaling for logistic only);
    source_material: one-hot (unseen categories ignored); genres: multi-hot. Dense output."""
    steps = [("impute", SimpleImputer(strategy="median", add_indicator=True))]
    if family == "logistic":
        steps.append(("scale", StandardScaler()))
    columns = ColumnTransformer(
        [("num", Pipeline(steps), NUMERIC),
         ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL),
         ("genres", GenreMultiHot(), [GENRES])],
        sparse_threshold=0)
    return Pipeline([("derive", FunctionTransformer(derive)), ("columns", columns)])
