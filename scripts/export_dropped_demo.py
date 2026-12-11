"""Export the "Will It Be Dropped?" demo (TASK 023): Model B v1, exactly as locked, on demo profiles. DISPLAY ONLY.

Run from the episode-three folder:
    python -m scripts.export_dropped_demo --dry-run    # the plan: 0 AniList requests (reads Atlas only)
    python -m scripts.export_dropped_demo              # sync -> refresh -> features -> predictions -> writes -> snapshot

Display-only exception (ruling a): this script loads the Model B TEST split, to SHOW four test users' predictions next to
what they did. Every decision was locked before (model, threshold, the selection rule for the users), so this is display,
not evaluation: no metric of any kind is computed (no AUC, no hit/miss counts, no averages), nothing is refitted and the
threshold is the locked one. The run is recorded in sync_runs as "test loaded for display".

Steps and budget (AniList): re-sync the author's list (24 h rule; <= 30 requests), refresh his PLANNING / CURRENT shows into
model_b_anime_current (24 h rule; <= 20). Hard cap 50 for the task (earlier runs count).
Writes: his list's predictions -> Atlas `predictions` (model "B"); test-user and hold-out rows -> app_data/dropped_demo.json
only (git-ignored).
"""
import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
from pymongo import DESCENDING, ReplaceOne, UpdateOne

from episode_three import anilist_sync, app_snapshot, config, db
from episode_three.clients import anilist
from episode_three.collect import model_a_candidates as candidates
from episode_three.collect import model_b_anime as mba
from episode_three.features import model_b as mb
from episode_three.models import data_b
from episode_three.models import demo_b

ARTIFACT = PROJECT_ROOT / "artifacts" / "models" / "model_b_v1.joblib"
LOCK = PROJECT_ROOT / "reports" / "model_b_test_lock.json"
REPORT = PROJECT_ROOT / "reports" / "model_b_v1.json"
SELECTION = PROJECT_ROOT / "reports" / "model_b_selection_v1.json"
APP_DATA = PROJECT_ROOT / "app_data"
JOB = "dropped_demo"
CAPS = {"sync": 30, "anime": 20}
HARD_CAP = 50


# --- plan and budget ---------------------------------------------------------------------------------------------------

def gather_state(database, now):
    """What the plan needs, read from Atlas (no AniList request)."""
    username = config.get_anilist_username()
    last_sync = database["sync_runs"].find_one({"job": "anilist_list", "username": username}, sort=[("finished_at", -1)])
    last_refresh = database["sync_runs"].find_one({"job": mba.REFRESH_JOB, "finished_at": {"$exists": True}},
                                                  sort=[("finished_at", -1)])
    titles = {t["_id"]: t for t in database["titles"].find({}, {"anilist_id": 1, "format": 1, "is_adult": 1})}
    entries = list(database["my_entries"].find({"source": "anilist"}, {"title_id": 1, "anilist_status": 1}))
    hours = lambda run: (now - run["finished_at"]).total_seconds() / 3600 if run else None
    return {"username": username, "sync_hours": hours(last_sync),
            "last_fetched": (last_sync or {}).get("counts", {}).get("fetched", len(entries)),
            "refresh_hours": hours(last_refresh), "prediction_ids": len(mba.prediction_show_ids(entries, titles)),
            "earlier_requests": sum(r.get("requests_used", 0) for r in database["sync_runs"].find({"job": JOB}))}


def plan(state):
    """{"sync": n, "anime": n}: planned requests (0 for a step the 24 h rule skips). A sync needs one request per 500
    entries plus one when the count is an exact multiple (AniList then reports another chunk); a margin of one chunk
    covers entries added since the last sync. The refresh needs one request per 50 shows (+ 1 for shows added)."""
    sync_due = state["sync_hours"] is None or state["sync_hours"] >= anilist_sync.SYNC_MIN_INTERVAL_HOURS
    refresh_due = sync_due or state["refresh_hours"] is None or state["refresh_hours"] >= mba.REFRESH_MIN_HOURS
    return {"sync": (state["last_fetched"] // anilist_sync.PER_CHUNK + 2) if sync_due else 0,
            "anime": (math.ceil(state["prediction_ids"] / mba.PER_PAGE) + 1) if refresh_due else 0}


def dry_run(state):
    planned = plan(state)
    print(f"Sync of {state['username']}'s list: last sync {state['sync_hours']:.1f} h ago -> "
          + (f"due; planned <= {planned['sync']} requests ({state['last_fetched']:,} entries at {anilist_sync.PER_CHUNK} per request, "
             f"+ margin), cap {CAPS['sync']}" if planned["sync"] else "skipped (24 h rule)"))
    print(f"Refresh of the author's {state['prediction_ids']} PLANNING / CURRENT TV shows into {mba.CURRENT_COLLECTION}: "
          + (f"planned <= {planned['anime']} requests ({mba.PER_PAGE} per request, + margin), cap {CAPS['anime']}"
             if planned["anime"] else "skipped (refreshed under 24 h ago)"))
    total = sum(planned.values())
    print(f"Planned requests: {total} (hard cap {HARD_CAP}; earlier runs of this script used {state['earlier_requests']})")
    print("Then (0 requests): features -> predictions with the locked model_b_v1 -> the author's list to `predictions` -> "
          "app_data/dropped_demo.json")
    print("Dry run: 0 requests.")
    return total


class Budget:
    """Requests per step: the step's cap and the hard cap (earlier runs included)."""

    def __init__(self, earlier):
        self.earlier, self.used = earlier, {"sync": 0, "anime": 0}
        self.start = None

    def checker(self, step):
        start = anilist.stats["requests"]

        def check():
            spent = anilist.stats["requests"] - start
            if spent >= CAPS[step] or self.earlier + sum(self.used.values()) + spent >= HARD_CAP:
                raise candidates.RequestBudgetExceeded(f"{step}: the cap ({CAPS[step]} for this step, {HARD_CAP} in all) would be passed")
        return check, start

    def add(self, step, start):
        self.used[step] += anilist.stats["requests"] - start


# --- steps ---------------------------------------------------------------------------------------------------------------

def status_by_title(database):
    return {e["title_id"]: e["anilist_status"] for e in database["my_entries"].find({"source": "anilist"}, {"title_id": 1, "anilist_status": 1})}


def step_sync(database, state, budget):
    if plan(state)["sync"] == 0:
        print(f"sync: skipped (last sync {state['sync_hours']:.1f} h ago; 24 h rule)")
        return None
    before = status_by_title(database)
    check, start = budget.checker("sync")
    try:
        counts = anilist_sync.sync(database, state["username"], fetch=lambda name: anilist_sync.fetch_list(name, check))
    finally:
        budget.add("sync", start)
    changes = anilist_sync.list_changes(before, status_by_title(database))
    print(f"sync: {counts['fetched']:,} entries (inserted {counts['inserted']}, modified {counts['modified']}, deleted "
          f"{counts['deleted']}); {budget.used['sync']} requests")
    return changes


def step_refresh(database, state, budget, forced):
    if not forced and plan(state)["anime"] == 0:
        print("anime refresh: skipped (refreshed under 24 h ago)")
        return
    titles = {t["_id"]: t for t in database["titles"].find({}, {"anilist_id": 1, "format": 1, "is_adult": 1})}
    entries = list(database["my_entries"].find({"source": "anilist"}, {"title_id": 1, "anilist_status": 1}))
    ids = mba.prediction_show_ids(entries, titles)
    check, start = budget.checker("anime")
    started = datetime.now(timezone.utc)
    docs = []
    try:
        for part in mba.chunk(ids):
            fetched_at = datetime.now(timezone.utc)
            docs += [mba.to_current_doc(m, fetched_at) for m in mba.fetch_chunk(part, by_mal_id=False, before_request=check)]
    finally:
        budget.add("anime", start)
    if docs:
        database[mba.CURRENT_COLLECTION].bulk_write([ReplaceOne({"_id": d["_id"]}, d, upsert=True) for d in docs], ordered=False)
    missing_before = len(set(f"anilist:{i}" for i in ids) - {d["_id"] for d in database[mba.COLLECTION].find(
        {"_id": {"$in": [f"anilist:{i}" for i in ids]}}, {"_id": 1})})
    database["sync_runs"].insert_one({"_id": f"{mba.REFRESH_JOB}:{started:%Y-%m-%dT%H:%M:%SZ}", "job": mba.REFRESH_JOB,
                                      "started_at": started, "finished_at": datetime.now(timezone.utc),
                                      "requests_used": budget.used["anime"], "shows": len(ids), "documents": len(docs),
                                      "not_in_model_b_anime": missing_before})
    print(f"anime refresh: {len(docs)} of {len(ids)} shows into {mba.CURRENT_COLLECTION} ({missing_before} of them were "
          f"not in model_b_anime); {budget.used['anime']} requests")


def show_rates_from_training(database, meta):
    """The training show drop rates, recomputed with the same aggregation as the feature build; the prior must match."""
    counts = mb.counts_from_aggregation(database["mal_user_lists"].aggregate(mb.SHOW_HISTORY_PIPELINE), "anime_id")
    rates, global_rate = mb.show_drop_rates(counts)
    if abs(global_rate - meta["show_rate_prior"]) > 1e-12:
        raise config.ConfigError("the training show-rate prior differs from the feature build: training data changed? stop")
    return rates, global_rate


def kaggle_titles():
    """{MAL id: title} from the local Kaggle anime.csv (English name, else Name). Empty if the file is not available."""
    try:
        frame = pd.read_csv(config.get_mal_data_dir() / "anime.csv", usecols=["MAL_ID", "Name", "English name"],
                            na_values=["Unknown"], encoding="utf-8")
    except (config.ConfigError, FileNotFoundError):
        return {}
    return {int(m): (e if isinstance(e, str) else n) for m, n, e in zip(frame["MAL_ID"], frame["Name"], frame["English name"])}


def title_text(doc):
    names = (doc or {}).get("title") or {}
    return names.get("english") or names.get("romaji")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export the Will It Be Dropped? demo (display only).")
    parser.add_argument("--dry-run", action="store_true", help="show the plan; 0 AniList requests")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(errors="backslashreplace")
    now = datetime.now(timezone.utc)

    database = db.get_client()[config.MONGODB_DB]
    print(f"Database: {database.name}")
    anilist_sync.ping_database(database)    # fail fast: before any AniList request
    state = gather_state(database, now)
    if args.dry_run:
        dry_run(state)
        return
    model, model_sha, threshold = demo_b.load_locked_model(ARTIFACT, LOCK)   # fail fast too: before any request
    meta = data_b.load_meta()

    budget = Budget(state["earlier_requests"])
    run_id = f"{JOB}:{now:%Y-%m-%dT%H:%M:%SZ}"
    stopped, changes = None, None
    try:
        changes = step_sync(database, state, budget)
        step_refresh(database, state, budget, forced=changes is not None)
    except candidates.RequestBudgetExceeded as error:
        stopped = str(error)
    requests_used = sum(budget.used.values())
    database["sync_runs"].insert_one({"_id": run_id, "job": JOB, "started_at": now, "requests_used": requests_used,
                                      "requests_by_step": budget.used})
    if stopped:
        print(f"\nSTOPPED: {stopped}. AniList requests used: {requests_used}. Paste this output to the instructor.")
        sys.exit(2)

    # --- features (0 requests) ---
    training_docs = {d["_id"]: d for d in database[mba.COLLECTION].find({})}
    current_docs = {d["_id"]: d for d in database[mba.CURRENT_COLLECTION].find({})}
    titles = {t["_id"]: t for t in database["titles"].find({})}
    my = list(database["my_entries"].find({"source": "anilist"}, {"title_id": 1, "anilist_status": 1}))
    prediction_ids = {f"anilist:{i}" for i in mba.prediction_show_ids(my, titles)}
    shows_by_id = demo_b.combined_shows(training_docs, current_docs, prediction_ids)
    history, predict, missing_predict, missing_history = mb.nirav_entries(my, titles, shows_by_id)
    show_rates, global_rate = show_rates_from_training(database, meta)
    shows = mb.shows_frame(list(shows_by_id.values()))
    clip, train_max = meta["clip"], meta["train_max_n_history"]

    # (b) test users: display only
    test = data_b.load_model_b(("test",), allow_test=True)["test"]
    quartile_by_user, edges = demo_b.user_quartiles(test)
    committed_edges = json.loads(REPORT.read_text(encoding="utf-8"))["sensitivity"]["n_history_quartile_edges"]
    if edges != committed_edges:
        raise config.ConfigError(f"test quartile edges {edges} differ from the committed report {committed_edges}: stop")
    names = kaggle_titles()
    mal_of = {i: d.get("mal_id") for i, d in training_docs.items()}
    title_of_kaggle = lambda anime_id: names.get(mal_of.get(anime_id)) or f"AniList #{anime_id.split(':')[1]}"
    test_users = []
    for label, quartile, user in demo_b.pick_demo_users(quartile_by_user):
        rows = test[test["user_key"] == user].assign(happened=lambda f: f["label"].map(demo_b.outcome))
        shown = demo_b.display_rows(rows, demo_b.predict(model, rows), threshold, title_of_kaggle, extra=("happened",))
        test_users.append({"label": label, "quartile": quartile, "n_history": int(data_b.n_history(rows)[0]), "rows": shown})
    database["sync_runs"].update_one({"_id": run_id}, {"$set": {
        "test_loaded_for_display": True, "note": "test loaded for display (TASK 023 ruling a): no metric computed"}})

    # (c) the author's hold-out
    entries = demo_b.holdout_entries(history)
    holdout = demo_b.holdout_rows(entries, shows, show_rates, global_rate, clip).assign(
        happened=lambda f: f["label"].map(demo_b.outcome))
    title_of_mine = lambda anime_id: title_text(titles.get(anime_id)) or anime_id
    holdout_shown = demo_b.display_rows(holdout, demo_b.predict(model, holdout), threshold, title_of_mine, extra=("happened",))

    # (d) the author's list
    forecasts = {p["title_id"]: p["value"] for p in database["predictions"].find({"model": "A", "role": "forecast"})}
    unaired = {i for i, d in shows_by_id.items() if d.get("status") == "NOT_YET_RELEASED"}
    mine = demo_b.list_rows(predict, history, shows, show_rates, global_rate, clip, forecasts, unaired)
    mine_p = demo_b.predict(model, mine)
    mine_shown = demo_b.display_rows(mine.assign(status=mine["anilist_status"].str.title(), airing=mine["is_airing"]), mine_p,
                                     threshold, title_of_mine, extra=("status", "airing", "unaired", "score_source"))

    # (h) writes: his list -> predictions (a new document only when the inputs change)
    writes = []
    for (_, row), p in zip(mine.iterrows(), mine_p):
        doc = demo_b.prediction_doc(row["anime_id"], p, row["score_source"], row["unaired"], model_sha,
                                    demo_b.inputs_hash(row.to_dict(), model_sha))
        writes.append(UpdateOne({"_id": doc.pop("_id")}, {"$set": doc, "$setOnInsert": {"created_at": now}}, upsert=True))
    if writes:
        database["predictions"].bulk_write(writes, ordered=False)
        database["predictions"].create_index([("model", 1), ("title_id", 1), ("created_at", DESCENDING)])

    n_history = len(history)
    payload = {
        "threshold": threshold, "model_version": demo_b.MODEL_VERSION, "model_sha256": model_sha[:12],
        "selection_rule": {"edges": edges, "seed": demo_b.SELECTION_SEED},
        "test_users": test_users,
        "author": {"history_entries": n_history, "train_max_n_history": train_max, "outside_training_range": n_history > train_max,
                   "holdout_targets": len(holdout), "holdout_history": int((entries["role"] == "history").sum()),
                   "list_rows": len(mine), "unaired": int(mine["unaired"].sum()), "airing": int(mine["is_airing"].sum()),
                   "missing_prediction_shows": len(missing_predict), "missing_history_shows": len(missing_history)},
        "holdout": holdout_shown, "my_list": mine_shown,
        "importance": demo_b.importance_view(json.loads(SELECTION.read_text(encoding="utf-8"))),
    }
    exported_at = now.strftime("%Y-%m-%d %H:%M UTC")
    size = app_snapshot.write_extra_file(APP_DATA, app_snapshot.DEMO_FILE, payload,
                                         "test split (display only), the author's AniList list, model_b_v1, reports", exported_at)
    database["sync_runs"].update_one({"_id": run_id}, {"$set": {"finished_at": datetime.now(timezone.utc), "list_changes": changes and {
        k: len(v) for k, v in changes.items()}, "predictions_written": len(writes)}})

    print(f"\nAniList requests used: {requests_used} (sync {budget.used['sync']}, anime {budget.used['anime']}; "
          f"earlier runs {state['earlier_requests']}; hard cap {HARD_CAP}); HTTP 429s: {anilist.stats['http_429']}")
    if changes is not None:
        print(f"List changes since the previous sync: {len(changes['added'])} added, {len(changes['removed'])} removed, "
              f"{len(changes['status_changed'])} status changes")
    print(f"Model {demo_b.MODEL_VERSION} (file sha256 {model_sha[:12]}...), locked threshold {threshold}")
    print("\nTest users (display only; test split loaded for display):")
    for u in test_users:
        print(f"  {u['label']}: quartile {u['quartile']}, {u['n_history']} history entries, {len(u['rows'])} rows")
    drops = sum(1 for r in holdout_shown if r["happened"] == "dropped")
    print(f"\nAuthor hold-out: {len(holdout_shown)} rows ({drops} dropped), features from {payload['author']['holdout_history']:,} "
          f"history entries; history total {n_history:,} (training maximum {train_max:,})")
    by_source = {s: sum(1 for r in mine_shown if r["score_source"] == s) for s in demo_b.SCORE_SOURCES}
    print(f"Author list: {len(mine_shown)} rows; score source " + ", ".join(f"{k} {v}" for k, v in by_source.items())
          + f"; unaired {payload['author']['unaired']}; airing {payload['author']['airing']}")
    if missing_predict or missing_history:
        print(f"Not in the show data: {len(missing_predict)} prediction shows, {len(missing_history)} history shows (left out)")
    print(f"Predictions written to Atlas: {len(writes)} (new documents only when inputs changed)")
    print(f"Wrote app_data/{app_snapshot.DEMO_FILE} ({size:,} bytes). No metric computed.")


if __name__ == "__main__":
    try:
        main()
    except (config.ConfigError, anilist.AniListError, demo_b.LockMismatch, FileNotFoundError) as error:
        print(f"\nStopped: {error}", file=sys.stderr)
        print(f"AniList requests used: {anilist.stats['requests']}", file=sys.stderr)
        sys.exit(1)
    except Exception as error:
        print("\nStopped: " + db.explain_error(error), file=sys.stderr)
        print(f"AniList requests used: {anilist.stats['requests']}", file=sys.stderr)
        sys.exit(1)
