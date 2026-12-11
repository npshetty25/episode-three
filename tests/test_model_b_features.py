"""Offline tests for episode_three/features/model_b.py, including the leakage rules (no database, no network)."""
import math

import numpy as np
import pandas as pd
import pytest

from episode_three.features import model_b as mb


def show(i, genres=("Action",), episodes=12, fmt="TV", adult=False, status="FINISHED", completed=900, dropped=100):
    return {"_id": f"anilist:{i}", "format": fmt, "is_adult": adult, "status": status, "episodes": episodes,
            "source_material": "MANGA", "genres": list(genres), "average_score": 70, "popularity": 1000,
            "status_distribution": {"COMPLETED": completed, "DROPPED": dropped}, "drop_share": dropped / (completed + dropped)}


SHOW_DOCS = [show(1, ("Action", "Drama")), show(2, ("Comedy",), 24), show(3, ("Action",), None), show(4, ()), show(5, ("Drama",), 13)]
SHOWS = mb.shows_frame(SHOW_DOCS)


def fixture_entries():
    """Three users: u1 and u2 train, u3 test. Each has history and target rows."""
    rows = [
        ("mal_user:1", "train", "anilist:1", "completed", "history"), ("mal_user:1", "train", "anilist:2", "dropped", "history"),
        ("mal_user:1", "train", "anilist:3", "completed", "history"), ("mal_user:1", "train", "anilist:4", "dropped", "target"),
        ("mal_user:1", "train", "anilist:5", "completed", "target"),
        ("mal_user:2", "train", "anilist:1", "dropped", "history"), ("mal_user:2", "train", "anilist:5", "completed", "history"),
        ("mal_user:2", "train", "anilist:2", "completed", "target"),
        ("mal_user:3", "test", "anilist:1", "dropped", "history"), ("mal_user:3", "test", "anilist:2", "dropped", "history"),
        ("mal_user:3", "test", "anilist:3", "completed", "target"),
    ]
    return pd.DataFrame(rows, columns=["user_key", "split", "anime_id", "status", "role"])


def build(entries):
    user_counts = mb.user_history_counts(entries)
    rates, global_rate = mb.show_drop_rates(mb.show_history_counts(entries))
    clip = mb.clip_value(user_counts, set(entries.loc[entries["split"] == "train", "user_key"]))
    return mb.feature_rows(mb.target_rows(entries), entries, user_counts, SHOWS, rates, global_rate, clip)


# --- the arithmetic ------------------------------------------------------------------------------------------------

def test_show_drop_rate_is_smoothed_from_training_history_only():
    rates, global_rate = mb.show_drop_rates(mb.show_history_counts(fixture_entries()))
    # training history: u1 {1 c, 2 d, 3 c}, u2 {1 d, 5 c} -> 2 drops of 5
    assert global_rate == pytest.approx(2 / 5)
    assert rates["anilist:1"] == pytest.approx((1 + 10 * 0.4) / (2 + 10))
    assert rates["anilist:2"] == pytest.approx((1 + 10 * 0.4) / (1 + 10))
    assert "anilist:4" not in rates.index                                     # only ever a target: no count
    features = mb.show_features(SHOWS, rates, global_rate)
    assert features.loc["anilist:4", "show_drop_rate_train"] == pytest.approx(0.4)   # unseen show -> global rate


def test_user_features_by_hand():
    rows = build(fixture_entries()).set_index(["user_key", "anime_id"])
    u1 = rows.loc[("mal_user:1", "anilist:5")]                     # u1 history: 1 c (Action, Drama), 2 d (Comedy), 3 c (Action)
    assert u1["user_drop_rate"] == pytest.approx(1 / 3)
    assert u1["user_n_history_log"] == pytest.approx(math.log1p(3))
    assert u1["user_avg_episodes_completed"] == pytest.approx(12.0)    # show 3 has no episode count
    # show 5 is Drama: u1 has 1 Drama entry, 0 drops -> (0 + 10/3) / (1 + 10)
    assert u1["user_genre_drop_rate"] == pytest.approx((0 + 10 / 3) / 11)
    u1_no_genre = rows.loc[("mal_user:1", "anilist:4")]               # show 4 has no genres -> user_drop_rate
    assert u1_no_genre["user_genre_drop_rate"] == pytest.approx(1 / 3)
    u2 = rows.loc[("mal_user:2", "anilist:2")]                     # Comedy, never watched by u2 -> user_drop_rate
    assert u2["user_genre_drop_rate"] == pytest.approx(1 / 2)
    assert u2["drop_share_n"] == 1000 and u2["popularity_log"] == pytest.approx(math.log1p(1000))


def test_genre_rate_averages_over_the_target_shows_genres():
    entries = fixture_entries()
    entries.loc[(entries["user_key"] == "mal_user:2") & (entries["anime_id"] == "anilist:2"), "anime_id"] = "anilist:1"  # Action + Drama
    rows = build(entries).set_index(["user_key", "anime_id"])
    r = rows.loc[("mal_user:2", "anilist:1")]
    # u2 history: 1 d (Action, Drama), 5 c (Drama); rate 1/2. Action: 1 of 1 dropped; Drama: 1 of 2.
    expected = ((1 + 5) / (1 + 10) + (1 + 5) / (2 + 10)) / 2
    assert r["user_genre_drop_rate"] == pytest.approx(expected)


def test_feature_columns_and_row_count():
    rows = build(fixture_entries())
    assert list(rows.columns) == ["user_key", "anime_id", "split", "label"] + mb.FEATURES
    assert len(rows) == 4 and rows["label"].tolist() == [1, 0, 0, 0]
    assert "format" not in rows.columns


# --- leakage -------------------------------------------------------------------------------------------------------

def test_flipping_any_target_label_changes_none_of_that_rows_features():
    entries = fixture_entries()
    before = build(entries)
    for index in entries.index[entries["role"] == "target"]:
        flipped = entries.copy()
        flipped.loc[index, "status"] = "completed" if flipped.loc[index, "status"] == "dropped" else "dropped"
        after = build(flipped)
        pd.testing.assert_frame_equal(before[mb.FEATURES], after[mb.FEATURES])    # no row's features moved
        assert not before["label"].equals(after["label"])


def test_removing_validation_and_test_users_changes_no_show_rate():
    entries = fixture_entries()
    full, g_full = mb.show_drop_rates(mb.show_history_counts(entries))
    train_only, g_train = mb.show_drop_rates(mb.show_history_counts(entries[entries["split"] == "train"]))
    pd.testing.assert_series_equal(full, train_only)
    assert g_full == g_train


def test_user_features_are_identical_with_or_without_target_entries():
    entries = fixture_entries()
    history_only = entries[entries["role"] == "history"]
    clip = 10.0
    with_targets = mb.user_features(entries, mb.user_history_counts(entries), SHOWS, clip)
    without = mb.user_features(history_only, mb.user_history_counts(history_only), SHOWS, clip)
    pd.testing.assert_frame_equal(with_targets, without)
    pd.testing.assert_frame_equal(mb.genre_counts(entries, SHOWS), mb.genre_counts(history_only, SHOWS))


def test_the_clip_is_applied():
    entries = fixture_entries()
    counts = mb.user_history_counts(entries)
    clip = mb.clip_value(counts, {"mal_user:2"})                     # training maximum = u2's 2 history entries
    assert clip == pytest.approx(math.log1p(2))
    users = mb.user_features(entries, counts, SHOWS, clip)
    assert users.loc["mal_user:1", "user_n_history_log"] == pytest.approx(math.log1p(2))   # 3 > max -> the max
    assert users.loc["mal_user:1", "user_n_history"] == 3                                    # the raw count is kept for reports


# --- MongoDB pipelines vs pandas ------------------------------------------------------------------------------------
# A tiny evaluator for exactly the stages the two pipelines use ($match on equality, $unwind, $group with $sum).
# mongomock is not in the tech stack, so this stands in for the database; the build script also checks the live
# aggregation against pandas on the real data and stops if they differ.

def _get(doc, path):
    for part in path.split("."):
        doc = doc.get(part) if isinstance(doc, dict) else None
    return doc


def _value(doc, expr):
    if isinstance(expr, str) and expr.startswith("$"):
        return _get(doc, expr[1:])
    if isinstance(expr, dict) and "$cond" in expr:
        test, yes, no = expr["$cond"]
        return yes if _value(doc, test) else no
    if isinstance(expr, dict) and "$eq" in expr:
        a, b = expr["$eq"]
        return _value(doc, a) == _value(doc, b)
    return expr


def run_pipeline(docs, pipeline):
    for stage in pipeline:
        (op, arg), = stage.items()
        if op == "$match":
            docs = [d for d in docs if all(_get(d, k) == v for k, v in arg.items())]
        elif op == "$unwind":
            field = arg[1:]
            docs = [{**d, field: item} for d in docs for item in d[field]]
        elif op == "$group":
            groups = {}
            for d in docs:
                key = _value(d, arg["_id"])
                g = groups.setdefault(key, {"_id": key, **{name: 0 for name in arg if name != "_id"}})
                for name, acc in arg.items():
                    if name != "_id":
                        g[name] += _value(d, acc["$sum"])
            docs = list(groups.values())
        else:
            raise NotImplementedError(op)
    return docs


def user_docs(entries):
    docs = []
    for user_key, group in entries.groupby("user_key"):
        docs.append({"_id": user_key, "split": group["split"].iloc[0],
                     "entries": [{"anime_id": a, "status": s, "role": r} for a, s, r in zip(group["anime_id"], group["status"], group["role"])]})
    return docs


def test_aggregation_pipelines_equal_the_pandas_counts():
    entries = fixture_entries()
    docs = user_docs(entries)
    users = mb.counts_from_aggregation(run_pipeline(docs, mb.USER_HISTORY_PIPELINE), "user_key")
    shows = mb.counts_from_aggregation(run_pipeline(docs, mb.SHOW_HISTORY_PIPELINE), "anime_id")
    pd.testing.assert_frame_equal(users, mb.user_history_counts(entries))
    pd.testing.assert_frame_equal(shows, mb.show_history_counts(entries))
    assert users.set_index("user_key").loc["mal_user:3", "n"] == 2        # test users still get their own user counts
    assert shows["n"].sum() == 5                                          # but never count toward show rates


def test_entries_frame_flattens_documents_in_a_stable_order():
    docs = user_docs(fixture_entries())
    a, b = mb.entries_frame(docs), mb.entries_frame(list(reversed(docs)))
    pd.testing.assert_frame_equal(a, b)
    assert len(a) == 11 and list(a.columns) == ["user_key", "split", "anime_id", "status", "role"]


# --- Nirav -------------------------------------------------------------------------------------------------------------

def test_nirav_entries_use_the_training_filter_and_list_missing_shows():
    titles = {f"anilist:{i}": {"format": "TV", "is_adult": False} for i in range(1, 9)}
    titles["anilist:6"] = {"format": "MOVIE", "is_adult": False}
    titles["anilist:7"] = {"format": "TV", "is_adult": True}
    shows = {d["_id"]: d for d in SHOW_DOCS}
    shows["anilist:5"] = show(5, status="RELEASING")
    my = [{"title_id": "anilist:1", "anilist_status": "COMPLETED"}, {"title_id": "anilist:2", "anilist_status": "DROPPED"},
          {"title_id": "anilist:3", "anilist_status": "REPEATING"}, {"title_id": "anilist:4", "anilist_status": "PLANNING"},
          {"title_id": "anilist:5", "anilist_status": "CURRENT"}, {"title_id": "anilist:6", "anilist_status": "PLANNING"},
          {"title_id": "anilist:7", "anilist_status": "PLANNING"}, {"title_id": "anilist:8", "anilist_status": "PLANNING"},
          {"title_id": "anilist:1", "anilist_status": "PAUSED"}]
    history, predict, missing_predict, missing_history = mb.nirav_entries(my, titles, shows)
    assert history[["anime_id", "status"]].values.tolist() == [["anilist:1", "completed"], ["anilist:2", "dropped"], ["anilist:3", "completed"]]
    assert predict[["anime_id", "anilist_status", "is_airing"]].values.tolist() == [["anilist:4", "PLANNING", False], ["anilist:5", "CURRENT", True]]
    assert missing_predict == ["anilist:8"] and missing_history == []        # 6 is a movie, 7 is adult: not candidates


def test_fingerprint_is_order_independent_and_sensitive():
    rows = build(fixture_entries())
    assert mb.data_fingerprint(rows) == mb.data_fingerprint(rows.sample(frac=1, random_state=2))
    changed = rows.copy()
    changed.loc[0, "average_score"] = 71.0
    assert mb.data_fingerprint(changed) != mb.data_fingerprint(rows)


def test_null_rates_count_missing_episodes_and_empty_genres():
    rows = build(fixture_entries())
    rates = mb.null_rates(rows)
    assert rates["genres"] == pytest.approx(1 / 4)          # show 4 has no genres
    assert rates["episodes"] == pytest.approx(1 / 4)        # show 3 has no episode count
    assert rates["user_drop_rate"] == 0.0
