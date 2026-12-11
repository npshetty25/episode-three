"""Model B features: one row per (user, anime) to predict. Pure functions on DataFrames: no database, no network.

Leakage rules (spec section 7, v1.16):
- A user's features come from that user's HISTORY entries only; target entries are filtered out here, whatever is passed in.
- The show drop rate (show_drop_rate_train, also baseline B1) comes from TRAINING users' HISTORY entries only.
  If training targets were counted, each training row's own label would sit inside its own feature.
- Small counts are smoothed toward a wider rate: (drops + k * prior) / (n + k), k = 10.

Inputs:
- entries: DataFrame(user_key, split, anime_id, status, role), status "completed" | "dropped", role "history" | "target".
- shows: DataFrame of model_b_anime documents (anime_id = the document _id "anilist:<id>").
"""
import hashlib
import json
import math

import numpy as np
import pandas as pd

K = 10                                   # smoothing strength for both smoothed rates
FEATURES = ["user_drop_rate", "user_n_history_log", "user_genre_drop_rate", "user_avg_episodes_completed",
            "episodes", "source_material", "genres", "average_score", "popularity_log", "drop_share", "drop_share_n",
            "show_drop_rate_train"]
NUMERIC_FEATURES = [f for f in FEATURES if f not in ("source_material", "genres")]


def smoothed(drops, n, prior, k=K):
    """(drops + k * prior) / (n + k): with few entries the rate stays near the prior; with many it is the raw rate."""
    return (drops + k * prior) / (n + k)


# --- Counts (the MongoDB pipelines and their pandas twins) ---------------------------------------------------------

_DROPS = {"$sum": {"$cond": [{"$eq": ["$entries.status", "dropped"]}, 1, 0]}}

# Per user: how many history entries and how many of them are drops.
USER_HISTORY_PIPELINE = [
    {"$unwind": "$entries"},
    {"$match": {"entries.role": "history"}},
    {"$group": {"_id": "$_id", "n": {"$sum": 1}, "drops": _DROPS}},
]

# Per show: history entries of TRAINING users only (ruling a).
SHOW_HISTORY_PIPELINE = [
    {"$match": {"split": "train"}},
    {"$unwind": "$entries"},
    {"$match": {"entries.role": "history"}},
    {"$group": {"_id": "$entries.anime_id", "n": {"$sum": 1}, "drops": _DROPS}},
]


def counts_from_aggregation(results, key):
    """Aggregation output [{"_id", "n", "drops"}] -> DataFrame(key, n, drops), sorted by key."""
    df = pd.DataFrame(list(results), columns=["_id", "n", "drops"]).rename(columns={"_id": key})
    return df.astype({"n": "int64", "drops": "int64"}).sort_values(key).reset_index(drop=True)


def _counts(df, key):
    out = df.assign(drop=(df["status"] == "dropped").astype("int64")).groupby(key).agg(n=("drop", "size"), drops=("drop", "sum"))
    return out.reset_index().astype({"n": "int64", "drops": "int64"}).sort_values(key).reset_index(drop=True)


def user_history_counts(entries):
    """pandas twin of USER_HISTORY_PIPELINE: DataFrame(user_key, n, drops) from history entries only."""
    return _counts(entries[entries["role"] == "history"], "user_key")


def show_history_counts(entries):
    """pandas twin of SHOW_HISTORY_PIPELINE: DataFrame(anime_id, n, drops) from training users' history only."""
    return _counts(entries[(entries["split"] == "train") & (entries["role"] == "history")], "anime_id")


# --- Show features ------------------------------------------------------------------------------------------------

def show_drop_rates(show_counts):
    """(Series anime_id -> smoothed drop rate, global rate). global = all drops / all entries in show_counts.

    A show with no training history gets the global rate (n = 0 in the formula).
    """
    global_rate = show_counts["drops"].sum() / show_counts["n"].sum()
    rates = smoothed(show_counts["drops"], show_counts["n"], global_rate)
    return pd.Series(rates.to_numpy(), index=show_counts["anime_id"].to_numpy()), float(global_rate)


def shows_frame(docs):
    """model_b_anime documents -> DataFrame indexed by anime_id with the raw fields the features need."""
    rows = []
    for d in docs:
        dist = d.get("status_distribution") or {}
        rows.append({"anime_id": d["_id"], "episodes": d.get("episodes"), "source_material": d.get("source_material"),
                     "genres": list(d.get("genres") or []), "average_score": d.get("average_score"),
                     "popularity": d.get("popularity"), "drop_share": d.get("drop_share"),
                     "drop_share_n": dist.get("COMPLETED", 0) + dist.get("DROPPED", 0), "status": d.get("status"),
                     "format": d.get("format"), "is_adult": d.get("is_adult")})
    return pd.DataFrame(rows).set_index("anime_id").sort_index()


def show_features(shows, rates, global_rate):
    """The show columns of a feature row (ruling c). format is not a feature: every kept show is TV."""
    out = pd.DataFrame(index=shows.index)
    out["episodes"] = pd.to_numeric(shows["episodes"], errors="coerce").astype(float)
    out["source_material"] = shows["source_material"]
    out["genres"] = shows["genres"]
    out["average_score"] = pd.to_numeric(shows["average_score"], errors="coerce").astype(float)
    out["popularity_log"] = np.log1p(pd.to_numeric(shows["popularity"], errors="coerce").astype(float))
    out["drop_share"] = pd.to_numeric(shows["drop_share"], errors="coerce").astype(float)
    out["drop_share_n"] = shows["drop_share_n"].astype("int64")
    out["show_drop_rate_train"] = rates.reindex(shows.index).fillna(global_rate).astype(float)
    return out


# --- User features ----------------------------------------------------------------------------------------------------

def clip_value(user_counts, train_users):
    """The training maximum of log1p(n_history): no user's count feature may go above it."""
    return float(np.log1p(user_counts.loc[user_counts["user_key"].isin(train_users), "n"].max()))


def user_features(entries, user_counts, shows, clip):
    """DataFrame indexed by user_key: user_drop_rate, user_n_history (unclipped, for reports), user_n_history_log
    (clipped at `clip`), user_avg_episodes_completed (mean episodes of completed history shows with a known count)."""
    history = entries[entries["role"] == "history"]
    users = user_counts.set_index("user_key")
    out = pd.DataFrame(index=users.index)
    out["user_drop_rate"] = (users["drops"] / users["n"]).astype(float)
    out["user_n_history"] = users["n"].astype("int64")
    out["user_n_history_log"] = np.minimum(np.log1p(users["n"].astype(float)), clip)
    completed = history[history["status"] == "completed"]
    episodes = pd.to_numeric(shows["episodes"], errors="coerce").reindex(completed["anime_id"]).to_numpy()
    avg = pd.Series(episodes, index=completed["user_key"].to_numpy()).groupby(level=0).mean()
    out["user_avg_episodes_completed"] = avg.reindex(out.index).astype(float)
    return out


def genre_counts(entries, shows):
    """DataFrame(user_key, genre, n, drops) from history entries only (a show counts once in each of its genres)."""
    history = entries[entries["role"] == "history"][["user_key", "anime_id", "status"]]
    exploded = history.assign(genre=shows["genres"].reindex(history["anime_id"]).to_numpy()).explode("genre").dropna(subset=["genre"])
    return _counts(exploded, ["user_key", "genre"])


def user_genre_drop_rate(rows, genres_table, user_rate, shows):
    """For each row: mean over the row show's genres of (user drops in g + K * user_drop_rate) / (user entries in g + K).

    A genre the user never watched has n = drops = 0, so it contributes user_drop_rate. No genres -> user_drop_rate.
    """
    base = user_rate.reindex(rows["user_key"]).to_numpy()
    frame = pd.DataFrame({"row": np.arange(len(rows)), "user_key": rows["user_key"].to_numpy(),
                          "genre": shows["genres"].reindex(rows["anime_id"]).to_numpy(), "prior": base})
    frame = frame.explode("genre").dropna(subset=["genre"])
    frame = frame.merge(genres_table, on=["user_key", "genre"], how="left").fillna({"n": 0, "drops": 0})
    frame["rate"] = smoothed(frame["drops"], frame["n"], frame["prior"])
    per_row = frame.groupby("row")["rate"].mean()
    result = pd.Series(base, index=np.arange(len(rows)), dtype=float)       # rows without genres keep user_drop_rate
    result.loc[per_row.index] = per_row.to_numpy()
    return result.to_numpy()


# --- Rows ----------------------------------------------------------------------------------------------------------------

def feature_rows(rows, entries, user_counts, shows, show_rates, global_rate, clip):
    """One feature row per entry of `rows` (DataFrame with user_key, anime_id and any extra columns, e.g. split, label).

    User features use only history entries from `entries`; show features come from `shows` and `show_rates`.
    The result is sorted by (user_key, anime_id).
    """
    rows = rows.sort_values(["user_key", "anime_id"]).reset_index(drop=True)
    users = user_features(entries, user_counts, shows, clip)
    show_cols = show_features(shows, show_rates, global_rate)
    out = rows.copy()
    for col in ("user_drop_rate", "user_n_history_log", "user_avg_episodes_completed"):
        out[col] = users[col].reindex(out["user_key"]).to_numpy()
    out["user_genre_drop_rate"] = user_genre_drop_rate(out, genre_counts(entries, shows), users["user_drop_rate"], shows)
    for col in show_cols.columns:
        out[col] = show_cols[col].reindex(out["anime_id"]).to_numpy()
    return out[list(rows.columns) + FEATURES]


def target_rows(entries):
    """The rows Model B learns from and is scored on: every target entry, label dropped = 1."""
    t = entries[entries["role"] == "target"]
    return pd.DataFrame({"user_key": t["user_key"].to_numpy(), "anime_id": t["anime_id"].to_numpy(),
                         "split": t["split"].to_numpy(), "label": (t["status"] == "dropped").astype("int64").to_numpy()})


def entries_frame(user_docs):
    """mal_user_lists documents -> the long entries DataFrame (sorted, so the result never depends on read order)."""
    rows = [(d["_id"], d["split"], e["anime_id"], e["status"], e["role"]) for d in user_docs for e in d["entries"]]
    df = pd.DataFrame(rows, columns=["user_key", "split", "anime_id", "status", "role"])
    return df.sort_values(["user_key", "anime_id"]).reset_index(drop=True)


# --- Nirav (ruling f) ----------------------------------------------------------------------------------------------

HISTORY_STATUS = {"COMPLETED": "completed", "REPEATING": "completed", "DROPPED": "dropped"}
PREDICTION_STATUSES = ("PLANNING", "CURRENT")
NIRAV_KEY = "nirav"


def is_training_show(show):
    """The training filter: AniList format TV and not adult."""
    return show is not None and show.get("format") == "TV" and not show.get("is_adult")


def nirav_entries(my_entries, titles_by_id, shows_by_id):
    """(history entries DataFrame, prediction rows DataFrame, missing prediction shows, missing history shows).

    Candidates are chosen with the `titles` document (AniList TV, non-adult); the show must also be in model_b_anime
    and pass the same filter there. A candidate missing from model_b_anime is listed (prediction ones stop the build).
    """
    history, predict, missing_predict, missing_history = [], [], [], []
    for e in my_entries:
        status = e.get("anilist_status")
        title = titles_by_id.get(e["title_id"])
        if status not in HISTORY_STATUS and status not in PREDICTION_STATUSES:
            continue
        if not is_training_show(title):
            continue
        show = shows_by_id.get(e["title_id"])
        if show is None:
            (missing_history if status in HISTORY_STATUS else missing_predict).append(e["title_id"])
            continue
        if not is_training_show(show):
            continue
        if status in HISTORY_STATUS:
            history.append((NIRAV_KEY, "nirav", e["title_id"], HISTORY_STATUS[status], "history"))
        else:
            predict.append((NIRAV_KEY, e["title_id"], status, show.get("status") == "RELEASING"))
    history_df = pd.DataFrame(history, columns=["user_key", "split", "anime_id", "status", "role"]).sort_values("anime_id").reset_index(drop=True)
    predict_df = pd.DataFrame(predict, columns=["user_key", "anime_id", "anilist_status", "is_airing"]).sort_values("anime_id").reset_index(drop=True)
    return history_df, predict_df, sorted(missing_predict), sorted(missing_history)


# --- Fingerprint and summaries ----------------------------------------------------------------------------------------

def _plain(value):
    if isinstance(value, (list, tuple, np.ndarray)):
        return [_plain(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        return None if math.isnan(value) else float(value)
    if value is None or value is pd.NA:
        return None
    return value


def data_fingerprint(df):
    """sha256 of the rows sorted by (user_key, anime_id), one JSON line per row (NaN -> null)."""
    h = hashlib.sha256()
    ordered = df.sort_values(["user_key", "anime_id"])
    columns = list(ordered.columns)
    for values in ordered.itertuples(index=False, name=None):
        h.update(json.dumps(dict(zip(columns, (_plain(v) for v in values))), sort_keys=True).encode("utf-8"))
        h.update(b"\n")
    return h.hexdigest()


def null_rates(df):
    """{feature: share of rows with no value} (an empty genre list counts as missing)."""
    out = {}
    for f in FEATURES:
        if f == "genres":
            out[f] = float(df[f].map(lambda g: g is None or len(g) == 0).mean()) if len(df) else 0.0
        else:
            out[f] = float(df[f].isna().mean()) if len(df) else 0.0
    return out


def describe(df):
    """{numeric feature: {"mean", "median", "min", "max"}} ignoring missing values."""
    out = {}
    for f in NUMERIC_FEATURES:
        v = df[f].astype(float).dropna()
        out[f] = {"mean": float(v.mean()), "median": float(v.median()), "min": float(v.min()), "max": float(v.max())} if len(v) else None
    return out
