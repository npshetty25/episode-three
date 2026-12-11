"""Forecast the current season's finale scores with the locked Model A v1 (TASK 022).

Run from the episode-three folder:
    python -m scripts.forecast_season --dry-run                  # the plan: 0 requests (no AniList, no database)
    python -m scripts.forecast_season                            # run; a re-run skips finished work (0 requests)
    python -m scripts.forecast_season --season FALL --year 2026  # a named season (only seasons after Model A's data)

Stages: listing -> markers -> w1 trends -> features + prediction (written to `predictions`) -> finale labels of
FINISHED shows (requested AFTER the prediction). Budget: listing <= 4, markers <= 12, w1 <= 50, labels <= 15,
hard cap 100 over all runs of the season (progress and request counts in sync_runs, job "season_forecast").
"""
import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

# Lets "python scripts\forecast_season.py" find the episode_three package.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from pymongo import DESCENDING, UpdateOne

from episode_three import anilist_sync, config, db
from episode_three.clients import anilist
from episode_three.collect import airing_markers as markers
from episode_three.collect import model_a_candidates as candidates
from episode_three.collect import score_trends as trends
from episode_three.collect import season_forecast as sf

ARTIFACT = PROJECT_ROOT / "artifacts" / "models" / "model_a_v1.joblib"
LOCK = PROJECT_ROOT / "reports" / "model_a_test_lock.json"


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Forecast a season's finale scores with the locked Model A v1.")
    parser.add_argument("--dry-run", action="store_true", help="show the plan; 0 requests (no AniList, no database)")
    parser.add_argument("--season", choices=candidates.SEASONS, help="default: the current season (today, JST)")
    parser.add_argument("--year", type=int, help="default: the current season's year")
    args = parser.parse_args(argv)
    if (args.season is None) != (args.year is None):
        parser.error("give --season and --year together, or neither")
    return args


def resolve_season(args, now_utc):
    if args.season:
        season, year, how = args.season, args.year, "from --season/--year"
    else:
        (season, year), how = sf.current_season(now_utc), f"the current season by today's JST date ({now_utc.astimezone(sf.JST):%Y-%m-%d})"
    sf.check_season_after_training(season, year)
    return season, year, how


def dry_run(season, year, how):
    print(f"Season: {season} {year} ({how})")
    print("Stages: listing -> markers -> w1 trends -> features + prediction -> finale labels (FINISHED shows only)")
    print(f"Planned requests: {sf.planned_requests_text()}")
    print("Work already done for this season is skipped on a real run (0 requests for it).")
    print("Dry run: 0 requests (no AniList, no database).")


class Spender:
    """One stage's requests: enforces the stage cap and the hard cap (earlier runs included) and records what was
    spent in sync_runs after every batch, so a crash never loses the count."""

    def __init__(self, database, rid, state, stage):
        self.database, self.rid, self.state, self.stage = database, rid, state, stage
        self.left = sf.stage_budget_left(stage, state["stage_requests"])
        self.start = self.mark = anilist.stats["requests"]

    def check(self):
        if anilist.stats["requests"] - self.start >= self.left:
            raise candidates.RequestBudgetExceeded(
                f"{self.stage}: the next request would pass the cap ({sf.STAGE_CAPS[self.stage]} for this stage, "
                f"{sf.HARD_CAP} in all)")

    def record(self):
        used = anilist.stats["requests"] - self.mark
        if used:
            self.database["sync_runs"].update_one({"_id": self.rid}, {"$inc": {f"stage_requests.{self.stage}": used}})
            self.state["stage_requests"][self.stage] = self.state["stage_requests"].get(self.stage, 0) + used
            self.mark += used

    @property
    def used(self):
        return anilist.stats["requests"] - self.start


def season_query(season, year, **extra):
    return {"season": season, "season_year": year, **extra}


# --- stages -------------------------------------------------------------------------------------------------------

def stage_listing(database, rid, state, season, year):
    if state.get("listing_done_at"):
        print("listing: done earlier, 0 requests")
        return
    spender = Spender(database, rid, state, "listing")
    try:
        shows, _ = candidates.list_season(season, year, spender.start, request_cap=spender.left,
                                          query=candidates.FORECAST_SEASON_QUERY)
    finally:
        spender.record()
    listed_at = datetime.now(timezone.utc)
    docs = [sf.to_forecast_doc(media, listed_at) for media in shows]
    if docs:
        database[sf.CANDIDATES].bulk_write([UpdateOne({"_id": d["_id"]}, {"$set": {k: v for k, v in d.items() if k != "_id"}},
                                                      upsert=True) for d in docs], ordered=False)
    eligible = sum(d["eligible"] for d in docs)
    database["sync_runs"].update_one({"_id": rid}, {"$set": {"listing_done_at": listed_at,
                                                             "counts.listed": len(docs), "counts.eligible": eligible}})
    state["listing_done_at"] = listed_at
    print(f"listing: {len(docs)} shows listed, {eligible} eligible; {spender.used} requests")


def stage_markers(database, rid, state, season, year, today):
    todo = list(database[sf.CANDIDATES].find(season_query(season, year, eligible=True,
                                                          markers_fetched_at={"$exists": False})))
    if not todo:
        print("markers: done earlier, 0 requests")
        return
    batches = markers.make_forecast_batches(todo)
    spender = Spender(database, rid, state, "markers")
    print(f"markers: {len(todo)} shows in {len(batches)} batches (one request each expected)")
    try:
        for n_episodes, group in batches:
            ids, episodes = [markers.anilist_id(d) for d in group], markers.batch_episodes(n_episodes)
            rows = anilist.collect_pages(markers.MARKER_QUERY, {"ids": ids, "eps": episodes},
                                         lambda data: data["Page"]["airingSchedules"], 50, max_pages=4,
                                         before_request=spender.check,
                                         is_complete=lambda found: markers.covers_every_pair(found, ids, episodes))
            by_show, fetched_at = markers.group_rows_by_show(rows), datetime.now(timezone.utc)
            database[sf.CANDIDATES].bulk_write([UpdateOne({"_id": d["_id"]}, {"$set": sf.marker_update(
                d, by_show.get(markers.anilist_id(d), []), n_episodes, today, fetched_at)}) for d in group], ordered=False)
            spender.record()
    finally:
        spender.record()
    print(f"markers: {spender.used} requests")


def stage_w1(database, rid, state, season, year, today):
    docs = list(database[sf.CANDIDATES].find(season_query(season, year, eligible=True, markers_fetched_at={"$exists": True},
                                                          w1_status={"$exists": False})))
    later = [d for d in docs if sf.episode_4_in_future(d, today)]
    no_window = [d for d in docs if d not in later and not (d.get("trend_windows") or {}).get("w1")]
    if no_window:
        database[sf.CANDIDATES].update_many({"_id": {"$in": [d["_id"] for d in no_window]}}, {"$set": {"w1_status": "no_window"}})
    todo = [d for d in docs if d not in later and d not in no_window]
    if later:
        print(f"w1: {len(later)} shows have not aired episode 4 yet: not requested")
    if not todo:
        print("w1: nothing to collect, 0 requests")
        return
    batches = trends.make_w1_batches(todo)
    predicted = sum(trends.predicted_requests(trends.predict_batch_records(b)) for b in batches)
    spender = Spender(database, rid, state, "w1")
    print(f"w1: {len(todo)} shows in {len(batches)} batches; predicted requests {predicted} (left {spender.left})")
    try:
        for batch in batches:
            rows = trends.fetch_trends([markers.anilist_id(d) for d in batch], trends.union_window(batch), spender.check)
            by_show, _ = trends.parse_trend_rows(rows)
            collected_at = datetime.now(timezone.utc)
            pairs = [(d, trends.build_updates(d, by_show.get(markers.anilist_id(d), []), collected_at, "w1")) for d in batch]
            # trends first, the candidate's status LAST: a crash in between just redoes the batch
            database[sf.TRENDS].bulk_write([UpdateOne({"_id": d["_id"]}, {"$set": {**fields, "role": candidates.FORECAST_ROLE}},
                                                      upsert=True) for d, (fields, _) in pairs], ordered=False)
            database[sf.CANDIDATES].bulk_write([UpdateOne({"_id": d["_id"]}, {"$set": cand}) for d, (_, cand) in pairs],
                                               ordered=False)
            spender.record()
    finally:
        spender.record()
    print(f"w1: {spender.used} requests")


def prequel_labels(database, docs):
    """{id: (finale score, finale day)} of the forecast shows' prequels that have a Model A label: the prequel feature,
    built exactly as for training rows. Only the prequels' own label fields are read, nothing else."""
    wanted = sorted({r["id"] for d in docs for r in d.get("relations") or [] if r.get("type") == "PREQUEL"})
    found = database["model_a_snapshots"].find({"_id": {"$in": wanted}, "label": {"$ne": None}},
                                               {"label.score": 1, "finale_day": 1})
    return {d["_id"]: (d["label"]["score"], d["finale_day"]) for d in found}


def stage_predict(database, rid, season, year, today):
    docs = list(database[sf.CANDIDATES].find(season_query(season, year)))
    eligible = [d for d in docs if d.get("eligible")]
    w1 = {t["_id"]: t.get("snapshots_w1", []) for t in database[sf.TRENDS].find(
        {"_id": {"$in": [d["_id"] for d in eligible]}}, {"snapshots_w1": 1})}
    results = sf.build_forecasts(eligible, w1, prequel_labels(database, eligible), today)
    bundle, sha = sf.load_locked_model(ARTIFACT, LOCK)
    ready = [r for r in results if "features" in r]
    values = dict(zip([r["_id"] for r in ready], sf.predict(bundle, [r["features"] for r in ready])))
    now = datetime.now(timezone.utc)
    database[sf.CANDIDATES].bulk_write([UpdateOne({"_id": r["_id"]}, {"$set": {
        "forecast_status": "forecast" if r["_id"] in values else "excluded", "forecast_reasons": r["reasons"],
        "forecast_subreasons": r["subreasons"], "ep3": r.get("ep3"), "predicted_finale": values.get(r["_id"])}})
        for r in results], ordered=False)
    writes = []
    for r in ready:
        doc = sf.prediction_doc(r["_id"], values[r["_id"]], season, year, r["ep3"]["score"], sha)
        writes.append(UpdateOne({"_id": doc.pop("_id")}, {"$set": doc, "$setOnInsert": {"created_at": now}}, upsert=True))
    if writes:
        database[sf.PREDICTIONS].bulk_write(writes, ordered=False)
    database["sync_runs"].update_one({"_id": rid}, {"$set": {
        "counts.forecast": len(values), "model_version": sf.MODEL_VERSION, "model_sha256": sha,
        "predicted_at": now}})
    print(f"features + prediction: {len(values)} forecasts from {sf.MODEL_VERSION} (file sha256 {sha[:12]}...), 0 requests")


def stage_labels(database, rid, state, season, year):
    todo = sf.label_todo(database[sf.CANDIDATES].find(season_query(season, year)))
    if not todo:
        print("labels: nothing to collect, 0 requests")
        return
    batches = trends.make_w2_batches(todo)
    spender = Spender(database, rid, state, "labels")
    print(f"labels: {len(todo)} finished shows in {len(batches)} batches (left {spender.left})")
    try:
        for batch in batches:
            rows = trends.fetch_trends([markers.anilist_id(d) for d in batch], trends.union_window(batch, "w2"),
                                       spender.check, query=trends.TREND_QUERY_W2)
            by_show, _ = trends.parse_trend_rows(rows)
            collected_at = datetime.now(timezone.utc)
            pairs = [(d, trends.build_updates(d, by_show.get(markers.anilist_id(d), []), collected_at, "w2")) for d in batch]
            database[sf.TRENDS].bulk_write([UpdateOne({"_id": d["_id"]}, {"$set": {**fields, "role": candidates.FORECAST_ROLE}},
                                                      upsert=True) for d, (fields, _) in pairs], ordered=False)
            database[sf.CANDIDATES].bulk_write([UpdateOne({"_id": d["_id"]}, {"$set": {
                **cand, "actual_finale": sf.actual_finale(fields["snapshots_w2"], d.get("episodes"))}})
                for d, (fields, cand) in pairs], ordered=False)
            spender.record()
    finally:
        spender.record()
    print(f"labels: {spender.used} requests")


# --- summary -------------------------------------------------------------------------------------------------------

def title(doc):
    names = doc.get("title") or {}
    return names.get("english") or names.get("romaji") or doc["_id"]


def print_summary(database, rid, season, year, used_this_run):
    run = database["sync_runs"].find_one({"_id": rid}) or {}
    docs = list(database[sf.CANDIDATES].find(season_query(season, year)))
    forecasts = sorted((d for d in docs if d.get("forecast_status") == "forecast"), key=lambda d: -d["predicted_finale"])
    stage_requests = run.get("stage_requests", {})
    print(f"\nAniList requests this run: {used_this_run}; all runs for {season} {year}: {sum(stage_requests.values())} "
          f"of {sf.HARD_CAP} ({', '.join(f'{k} {stage_requests.get(k, 0)}' for k in sf.STAGE_CAPS)}); "
          f"HTTP 429s: {anilist.stats['http_429']}; retries: {anilist.stats['retries']}")
    finished = [d for d in forecasts if d.get("status") == "FINISHED"]
    print(f"Listed {len(docs)} / eligible {sum(bool(d.get('eligible')) for d in docs)} / forecast {len(forecasts)} "
          f"(finished {len(finished)}, airing {len(forecasts) - len(finished)})")
    print("Excluded, by first reason: " + (", ".join(f"{k} {v}" for k, v in sf.exclusion_counts(docs).items()) or "none"))
    if forecasts:
        print("\nHighest predicted finale:")
        for d in forecasts[:5]:
            print(f"  {d['predicted_finale']:5.1f}  (ep3 {d['ep3']['score']})  {title(d)}")
        print("Lowest predicted finale:")
        for d in forecasts[-5:]:
            print(f"  {d['predicted_finale']:5.1f}  (ep3 {d['ep3']['score']})  {title(d)}")
    if finished:
        print("\nFinished shows: prediction vs actual finale score (per show; no average is computed):")
        for d in finished:
            actual = d.get("actual_finale")
            shown = (f"{actual['score']}" + ("" if actual["settled"] else " (not settled yet)")) if actual else "no label yet"
            print(f"  predicted {d['predicted_finale']:5.1f}  actual {shown:<20} {title(d)}")


def main(argv=None):
    args = parse_args(argv)
    sys.stdout.reconfigure(errors="backslashreplace")
    now = datetime.now(timezone.utc)
    season, year, how = resolve_season(args, now)
    if args.dry_run:
        dry_run(season, year, how)
        return

    database = db.get_client()[config.MONGODB_DB]
    print(f"Database: {database.name}")
    anilist_sync.ping_database(database)   # fail fast: before any AniList request
    print(f"Season: {season} {year} ({how})")
    sf.load_locked_model(ARTIFACT, LOCK)    # fail fast too: no request is spent if the model file is missing
    rid, today = sf.run_id(season, year), sf.today_jst(now)
    database["sync_runs"].update_one({"_id": rid}, {"$set": {"job": sf.JOB, "season": season, "season_year": year,
                                                             "last_run_started_at": now, "today_jst": today}}, upsert=True)
    run = database["sync_runs"].find_one({"_id": rid})
    state = {"stage_requests": dict(run.get("stage_requests", {})), "listing_done_at": run.get("listing_done_at")}
    database[sf.CANDIDATES].create_index([("season_year", 1), ("season", 1)])
    database[sf.PREDICTIONS].create_index([("model", 1), ("title_id", 1), ("created_at", DESCENDING)])

    started = anilist.stats["requests"]
    stopped = None
    try:
        stage_listing(database, rid, state, season, year)
        stage_markers(database, rid, state, season, year, today)
        stage_w1(database, rid, state, season, year, today)
        stage_predict(database, rid, season, year, today)
        stage_labels(database, rid, state, season, year)
    except candidates.RequestBudgetExceeded as error:
        stopped = str(error)
    database["sync_runs"].update_one({"_id": rid}, {"$set": {"last_run_finished_at": datetime.now(timezone.utc),
                                                             "exclusion_counts": sf.exclusion_counts(
                                                                 database[sf.CANDIDATES].find(season_query(season, year)))}})
    print_summary(database, rid, season, year, anilist.stats["requests"] - started)
    if stopped:
        print(f"\nSTOPPED: {stopped}. Paste this output to the instructor; a re-run continues where it stopped.")
        sys.exit(2)


if __name__ == "__main__":
    try:
        main()
    except (config.ConfigError, anilist.AniListError, sf.SeasonNotAllowed, sf.LockMismatch, FileNotFoundError) as error:
        print(f"\nStopped: {error}", file=sys.stderr)
        print(f"AniList requests used: {anilist.stats['requests']}", file=sys.stderr)
        sys.exit(1)
    except Exception as error:
        print("\nStopped: " + db.explain_error(error), file=sys.stderr)
        print(f"AniList requests used: {anilist.stats['requests']}", file=sys.stderr)
        sys.exit(1)
