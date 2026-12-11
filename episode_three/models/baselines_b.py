"""Model B baselines (spec section 7). Each returns a drop probability per row.

B1: the show's drop rate among training users' history (show_drop_rate_train). Knows the show, not the person.
B2: the user's own history drop rate (user_drop_rate). Knows the person, not the show.
B3: logistic regression on both rates, fitted on TRAIN rows only.
"""
import numpy as np
from sklearn.linear_model import LogisticRegression

B3_FEATURES = ["show_drop_rate_train", "user_drop_rate"]
NAMES = {"B1": "B1 show drop rate", "B2": "B2 user drop rate", "B3": "B3 logistic on both"}


def b1(frame):
    return frame["show_drop_rate_train"].to_numpy(dtype=float)


def b2(frame):
    return frame["user_drop_rate"].to_numpy(dtype=float)


def fit_b3(train, allowed_splits=("train",)):
    """LogisticRegression(random_state=42) on the two rates. Refuses rows from any other split than allowed_splits
    (train only, except the final refit on train + validation in TASK 020)."""
    if "split" in train.columns and not set(train["split"]) <= set(allowed_splits):
        raise ValueError(f"B3 is fitted on {' + '.join(allowed_splits)} rows only, got splits {sorted(set(train['split']))}")
    return LogisticRegression(random_state=42).fit(train[B3_FEATURES].to_numpy(dtype=float), train["label"].to_numpy())


def b3(model, frame):
    return model.predict_proba(frame[B3_FEATURES].to_numpy(dtype=float))[:, 1]


def all_scores(model, frame):
    """{"B1": scores, "B2": scores, "B3": scores} for the rows of `frame`."""
    return {"B1": b1(frame), "B2": b2(frame), "B3": b3(model, frame)}


def coefficients(model):
    """B3's fitted intercept and one coefficient per rate (on the log-odds scale)."""
    return {"intercept": float(model.intercept_[0]), **{name: float(c) for name, c in zip(B3_FEATURES, model.coef_[0])}}
