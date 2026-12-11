"""Export the dashboard snapshot to app_data/ (git-ignored). Reads Atlas and the committed reports. 0 AniList requests.

Run from the episode-three folder:
    python -m scripts.export_app_snapshot             local snapshot, app_data/ (git-ignored)
    python -m scripts.export_app_snapshot --public    public snapshot, public_data/ (COMMITTED, TASK 024 ruling b):
        the same files plus the author's part of dropped_demo.json (hold-out, planning & watching list, importance),
        read from app_data/. Every Kaggle test-user row is left out, and the export stops if any would be written.
        The deployed app reads public_data/ whenever app_data/ is absent.

The app reads only these files and never connects to MongoDB, so it works with Atlas unreachable. Each file records
its source and the export time ("data as of" on the pages). Re-running changes nothing but the export time unless the
data changed.
"""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd

from episode_three import anilist_sync, app_snapshot, config, db
from episode_three.collect import model_b_anime as mba
from episode_three.features import model_b as mb
from episode_three.models import demo_b

APP_DATA = PROJECT_ROOT / "app_data"
PUBLIC_DATA = PROJECT_ROOT / "public_data"
REPORTS = PROJECT_ROOT / "reports"


def last_commit(path):
    done = subprocess.run(["git", "log", "-1", "--format=%h", "--", path], cwd=PROJECT_ROOT, capture_output=True, text=True, check=True)
    return done.stdout.strip()


def iso(value):
    return value.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC") if value else None


def nirav_counts(database):
    """The author's counts for the Model B report, from the same show documents as the dropped-demo export."""
    fields = {"format": 1, "is_adult": 1, "status": 1}
    titles = {t["_id"]: t for t in database["titles"].find({}, {"anilist_id": 1, "format": 1, "is_adult": 1})}
    training = {d["_id"]: d for d in database[mba.COLLECTION].find({}, fields)}
    current = {d["_id"]: d for d in database[mba.CURRENT_COLLECTION].find({}, fields)}
    my = list(database["my_entries"].find({"source": "anilist"}, {"title_id": 1, "anilist_status": 1}))
    history, predict, _, _ = mb.nirav_entries(my, titles, demo_b.author_shows(my, titles, training, current))
    return {"history_entries": int(len(history)), "history_dropped": int((history["status"] == "dropped").sum()),
            "prediction_rows": int(len(predict)), "airing": int(predict["is_airing"].sum())}


def public_demo_file():
    """(payload, source) for public_data/dropped_demo.json, from the local demo export (never re-runs it)."""
    path = APP_DATA / app_snapshot.DEMO_FILE
    if not path.exists():
        raise SystemExit(f"Stopped: {path.relative_to(PROJECT_ROOT)} is missing. Run python -m scripts.export_dropped_demo first.")
    demo = json.loads(path.read_text(encoding="utf-8"))
    return (app_snapshot.public_demo(demo),
            f"app_data/{app_snapshot.DEMO_FILE} (exported {demo['_meta']['exported_at']}) without the Kaggle test users: "
            "the author's hold-out and planning & watching list, and the importance chart")


def main():
    parser = argparse.ArgumentParser(description="Export the dashboard snapshot (0 AniList requests).")
    parser.add_argument("--public", action="store_true", help="write the committed public snapshot to public_data/")
    public = parser.parse_args().public
    out = PUBLIC_DATA if public else APP_DATA
    sys.stdout.reconfigure(errors="backslashreplace")
    database = db.get_client()[config.MONGODB_DB]
    print(f"Database: {database.name}")
    anilist_sync.ping_database(database)
    exported_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    entries = list(database["my_entries"].find({"source": "anilist"}, {"anilist_status": 1, "username": 1}))
    last = database["sync_runs"].find_one({"job": "anilist_list", "finished_at": {"$ne": None}}, sort=[("finished_at", -1)])
    home = app_snapshot.home_view(entries, iso(last["finished_at"]) if last else None)

    read = lambda name: (REPORTS / name).read_text(encoding="utf-8")
    model_a = app_snapshot.model_a_view(json.loads(read("model_a_v1.json")), read("model_a_data_funnel.md"),
                                        last_commit("reports/model_a_test_lock.json"))
    meta = json.loads((PROJECT_ROOT / "data" / "processed" / "model_b_features_v1.meta.json").read_text(encoding="utf-8"))
    model_b = app_snapshot.model_b_view(json.loads(read("model_b_v1.json")), read("model_b_data_funnel.md"), nirav_counts(database),
                                        meta["train_max_n_history"], last_commit("reports/model_b_test_lock.json"))

    run = database["sync_runs"].find_one({"job": "season_forecast", "predicted_at": {"$exists": True}},
                                         sort=[("predicted_at", -1)])   # the most recent forecast
    docs = list(database["forecast_candidates"].find({"season": run["season"], "season_year": run["season_year"]})) if run else []
    forecast = app_snapshot.forecast_view(run, docs)

    files = {
        "home.json": (home, "MongoDB my_entries + sync_runs (read-only copy of Nirav's AniList list)"),
        "model_a_report.json": (model_a, "reports/model_a_v1.json, reports/model_a_data_funnel.md (committed)"),
        "model_b_report.json": (model_b, "reports/model_b_v1.json, reports/model_b_data_funnel.md (committed); Nirav's counts from MongoDB"),
        "forecast.json": (forecast, "MongoDB forecast_candidates + sync_runs (scripts/forecast_season.py, model_a_v1)"),
    }
    if public:
        files[app_snapshot.DEMO_FILE] = public_demo_file()
    manifest = app_snapshot.write_snapshot(out, files, exported_at, public=public)
    print(f"\nWrote {out.relative_to(PROJECT_ROOT)}/ (data as of {exported_at}{', public' if public else ''}):")
    for f in manifest["files"]:
        print(f"  {f['name']:<22}{f['bytes']:>8,} bytes   source: {f['source']}")
    print(f"  {'manifest.json':<22}{(out / 'manifest.json').stat().st_size:>8,} bytes")
    if public:
        print(f"{len(app_snapshot.kaggle_user_rows(files))} Kaggle user rows (checked before writing).")
    print(f"\nNirav: {home['total']:,} entries {json.dumps(home['status_counts'])}; last synced {home['last_synced_at']}.")
    if forecast["season"]:
        print(f"Forecast: {forecast['season']} {forecast['season_year']}, {forecast['counts']['forecast']} shows.")
    else:
        print("Forecast: none yet (run python -m scripts.forecast_season first).")
    print("0 AniList requests used.")


if __name__ == "__main__":
    try:
        main()
    except config.ConfigError as error:
        print(f"\nStopped: {error}", file=sys.stderr)
        sys.exit(1)
    except Exception as error:
        print("\nStopped: " + db.explain_error(error), file=sys.stderr)
        sys.exit(1)
