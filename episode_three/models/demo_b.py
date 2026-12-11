"""Will It Be Dropped? (TASK 023): the locked Model B v1 shown on demo profiles. DISPLAY ONLY.

Every row is shown on its own, next to what happened; nothing here measures the model (ruling a: no metric of any kind,
no count of hits or misses, no average over rows). Pure functions except load_locked_model (reads the git-ignored file).

Profiles:
- Test users A-D (ruling b): one held-out Kaggle test user per n_history quartile, drawn by a rule fixed in advance.
- The author's hold-out (ruling c): his labelled AniList TV entries split 80/20 with the training rule; his user
  features come from the 80% only, and the 20% are predicted.
- The author's list (ruling d): PLANNING / CURRENT shows, user features from his full history; for an airing show with a
  season forecast, Model A's predicted finale replaces the community average score.
"""
import hashlib
import json
import math

import joblib
import numpy as np
import pandas as pd

from episode_three.collect import kaggle_import as ki
from episode_three.collect import model_b_anime as mba
from episode_three.features import model_b as mb
from episode_three.models import data_b, features_b, train_b

QUARTILES = ("Q1", "Q2", "Q3", "Q4")
DEMO_LABELS = ("Test user A", "Test user B", "Test user C", "Test user D")
SELECTION_SEED = 42
HOLDOUT_USER_ID = 0                   # the hold-out split's generator is default_rng([42, 0]), the training rule's seeding
MODEL_VERSION = "model_b_v1"
SCORE_SOURCES = ("forecast", "current community", "none")


class LockMismatch(Exception):
    """The model file is not the model the pre-registration lock describes."""


# --- Test users (ruling b) -----------------------------------------------------------------------------------------

def user_quartiles(frame):
    """({user_key: "Q1".."Q4"}, edges) for the users of `frame`: the test report's rule (pd.qcut of each user's history
    count into 4 groups)."""
    n_hist = pd.Series(data_b.n_history(frame), index=frame.index)
    per_user = n_hist.groupby(frame["user_key"]).first().sort_index()
    quartile, edges = pd.qcut(per_user, 4, labels=list(QUARTILES), retbins=True)
    return {user: str(q) for user, q in quartile.items()}, [int(round(e)) for e in edges]


def kaggle_number(user_key):
    """'mal_user:12345' -> 12345 (a made-up example id)."""
    return int(user_key.split(":")[1])


def pick_demo_users(quartile_by_user, seed=SELECTION_SEED):
    """[(label, quartile, user_key)]: one user per quartile, Q1 to Q4 in order, each drawn by ONE generator
    numpy.random.default_rng(seed) from that quartile's user ids sorted by number. Fixed before looking at any row."""
    rng = np.random.default_rng(seed)
    picks = []
    for label, quartile in zip(DEMO_LABELS, QUARTILES):
        users = sorted((u for u, q in quartile_by_user.items() if q == quartile), key=kaggle_number)
        picks.append((label, quartile, users[int(rng.integers(len(users)))]))
    return picks


# --- The author's hold-out (ruling c) -------------------------------------------------------------------------------

def holdout_entries(history):
    """His history entries with roles from the training rule: anime ids sorted, permuted by default_rng([42, 0]),
    max(1, floor(0.2 n)) of them become targets. Returns a copy with role "history" or "target"."""
    ids = [int(a.split(":")[1]) for a in history["anime_id"]]
    roles = ki.split_history_target(ids, HOLDOUT_USER_ID, seed=ki.SEED)
    out = history.copy()
    out["role"] = [roles[i] for i in ids]
    return out


def holdout_rows(entries, shows, show_rates, global_rate, clip):
    """Feature rows for the hold-out targets. User features come from the history-role entries ONLY (mb.feature_rows
    filters on role), so no target row is ever inside its own features."""
    counts = mb.user_history_counts(entries)
    return mb.feature_rows(mb.target_rows(entries), entries, counts, shows, show_rates, global_rate, clip)


# --- The author's list (ruling d) --------------------------------------------------------------------------------------

def combined_shows(training_docs, current_docs, prediction_ids):
    """{anime_id: document}: the training documents (model_b_anime, unchanged), with the refreshed document used for
    each CURRENT prediction show. A show he has since finished keeps its training document."""
    shows = dict(training_docs)
    shows.update({i: current_docs[i] for i in prediction_ids if i in current_docs})
    return shows


def author_shows(my_entries, titles_by_id, training_docs, current_docs):
    """The show documents both exports pass to nirav_entries: training documents, with the refreshed one for each of the
    author's PLANNING / CURRENT TV shows. One definition, so the snapshot's counts and the page's rows agree (TASK 023
    fix-up: the snapshot export used the training documents only and would have counted 250 rows, not 253)."""
    prediction_ids = {f"anilist:{i}" for i in mba.prediction_show_ids(my_entries, titles_by_id)}
    return combined_shows(training_docs, current_docs, prediction_ids)


def apply_score_source(rows, forecasts):
    """Set average_score and score_source per row (ruling d).

    forecast:          an airing show with a season forecast: Model A's predicted finale replaces the community score
    current community: the AniList average score as refreshed
    none:              no score at all (most unaired shows)
    """
    out = rows.copy()
    sources = []
    for i, (anime_id, airing, score) in enumerate(zip(out["anime_id"], out["is_airing"], out["average_score"])):
        if airing and anime_id in forecasts:
            out.iloc[i, out.columns.get_loc("average_score")] = float(forecasts[anime_id])
            sources.append("forecast")
        elif score is not None and not (isinstance(score, float) and math.isnan(score)):
            sources.append("current community")
        else:
            sources.append("none")
    out["score_source"] = sources
    return out


def list_rows(predict, history, shows_frame, show_rates, global_rate, clip, forecasts, unaired_ids):
    """Feature rows for his PLANNING / CURRENT shows from his FULL history, with the score source and unaired flag."""
    counts = mb.user_history_counts(history)
    rows = mb.feature_rows(predict, history, counts, shows_frame, show_rates, global_rate, clip)
    rows = apply_score_source(rows, forecasts)
    rows["unaired"] = rows["anime_id"].isin(unaired_ids)
    return rows


# --- The locked model --------------------------------------------------------------------------------------------------

def check_model(model, lock):
    """The saved pipeline must have exactly the locked parameters."""
    params = model.get_params()
    expected = {"model__max_features": lock["params"]["model__max_features"],
                "model__min_samples_leaf": lock["params"]["model__min_samples_leaf"],
                "model__n_estimators": lock["params"]["n_estimators"], "model__random_state": lock["params"]["random_state"],
                "model__class_weight": lock["params"]["class_weight"]}
    found = {k: params.get(k) for k in expected}
    if found != expected:
        raise LockMismatch(f"model file {found} differs from the lock {expected}")


def load_locked_model(artifact_path, lock_path):
    """(pipeline, sha256, threshold): the file the final evaluation fitted on train + validation, checked against the
    lock; the threshold is the locked one (0.2008). No refit, no threshold change."""
    if not artifact_path.exists():
        raise FileNotFoundError(f"{artifact_path} is missing (git-ignored; written by the final evaluation)")
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    model = joblib.load(artifact_path)
    check_model(model, lock)
    return model, hashlib.sha256(artifact_path.read_bytes()).hexdigest(), float(lock["thresholds"]["rf"])


def predict(model, frame):
    """Predicted drop probability per row, in frame order."""
    if len(frame) == 0:
        return np.array([])
    X, _ = features_b.build_xy(frame)
    return train_b.predict_proba_drop(model, X)


# --- Display rows -------------------------------------------------------------------------------------------------------

def display_rows(frame, probabilities, threshold, title_of, extra=()):
    """One dict per row, sorted by probability (highest first, then title): title, probability, flagged, plus the
    columns named in `extra` (e.g. what happened, score source). Per row only."""
    rows = []
    for (_, row), p in zip(frame.iterrows(), probabilities):
        item = {"title": title_of(row["anime_id"]), "probability": round(float(p), 4), "flagged": bool(p >= threshold)}
        item.update({name: _plain(row[name]) for name in extra})
        rows.append(item)
    return sorted(rows, key=lambda r: (-r["probability"], r["title"]))


def outcome(label):
    return "dropped" if int(label) == 1 else "completed"


def _plain(value):
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        return None if math.isnan(value) else float(value)
    return value


def inputs_hash(row, model_sha256):
    """A short hash of one prediction's inputs and the model file: the same inputs give the same predictions _id."""
    payload = json.dumps({k: _plain(v) if not isinstance(v, (list, np.ndarray)) else [str(x) for x in v]
                          for k, v in row.items()}, sort_keys=True, default=str)
    return hashlib.sha256((payload + model_sha256).encode("utf-8")).hexdigest()[:12]


def prediction_doc(title_id, value, score_source, unaired, model_sha256, digest):
    """The predictions document (spec section 5 fields + the score source, unaired flag and model file hash). created_at is
    set on insert only; a new document is written only when the inputs change."""
    return {"_id": f"{MODEL_VERSION}:{title_id}:{digest}", "model": "B", "model_version": MODEL_VERSION,
            "title_id": title_id, "value": round(float(value), 4), "label": "drop_probability", "role": "inference",
            "score_source": score_source, "unaired": bool(unaired), "model_sha256": model_sha256}


def importance_view(selection_report):
    """The committed permutation importance (ruling g), labelled with what it was computed on. Not recomputed."""
    chosen = selection_report["chosen"]
    params = ", ".join(f"{k} {v}" for k, v in sorted(chosen["params"].items()))
    return {"computed_on": "validation set (Phase 8 model selection)",
            "model": f"selection candidate: random forest ({params}), fitted on train only",
            "metric": "drop in ROC-AUC when the input is shuffled",
            "rows": [{"feature": r["feature"], "importance": r["mean_drop_roc_auc"]} for r in
                     selection_report["importance_chosen_validation"]]}
