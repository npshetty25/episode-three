"""Build the dashboard's snapshot files (app_data/, or the committed public_data/) from the database and the committed
reports. Pure functions.

The app reads ONLY these files, never MongoDB: a database outage or an IP change cannot break a demo. Every file
carries `_meta` = {source, exported_at}; apart from exported_at the content is deterministic.
"""
import json
import re
from pathlib import Path

from episode_three.collect.season_forecast import exclusion_counts

SNAPSHOT_FILES = ("home.json", "model_a_report.json", "model_b_report.json", "forecast.json")
DEMO_FILE = "dropped_demo.json"   # written by scripts/export_dropped_demo.py, not by the main export (TASK 023)
# The public snapshot (TASK 024 ruling b) never contains Kaggle user-level rows: MAL-scraped per-user data is not
# republished (spec §4.6). These keys of dropped_demo.json describe the Kaggle test users and are left out.
PUBLIC_EXCLUDED_KEYS = ("test_users", "selection_rule")
KAGGLE_USER_MARKERS = ("mal_user", "user_key", "Test user", "test_users")
STATUS_ORDER = ("CURRENT", "PLANNING", "COMPLETED", "DROPPED", "PAUSED", "REPEATING")


def with_meta(payload, source, exported_at):
    return {**payload, "_meta": {"source": source, "exported_at": exported_at}}


def _int(text):
    return int(text.replace(",", ""))


# --- Markdown helpers (the committed reports are the official record) ---------------------------------------------

def parse_md_table(markdown, first_header):
    """The rows of the first Markdown table whose header row starts with `| first_header |`, as lists of cell strings."""
    lines = markdown.splitlines()
    for i, line in enumerate(lines):
        if line.startswith(f"| {first_header} |"):
            rows = []
            for row in lines[i + 2:]:                      # skip the header and the |---| line
                if not row.startswith("|"):
                    break
                rows.append([cell.strip() for cell in row.strip().strip("|").split("|")])
            return rows
    raise ValueError(f"no table starting with '| {first_header} |'")


def bold_number(markdown, label_pattern):
    """The bold number after a label, e.g. 'Eligible: 1,431' in '**Eligible: 1,431**'."""
    match = re.search(label_pattern + r"[^*\n]*\*\*([\d,]+)\*\*|\*\*" + label_pattern + r":\s*([\d,]+)\*\*", markdown)
    if not match:
        raise ValueError(f"no bold number for {label_pattern!r}")
    return _int(match.group(1) or match.group(2))


# --- home.json ---------------------------------------------------------------------------------------------------

def home_view(entries, last_sync):
    """Status counts of Nirav's synced AniList list and the last sync time."""
    counts = {}
    for e in entries:
        status = e.get("anilist_status") or "UNKNOWN"
        counts[status] = counts.get(status, 0) + 1
    ordered = {s: counts[s] for s in STATUS_ORDER if s in counts} | {s: n for s, n in sorted(counts.items()) if s not in STATUS_ORDER}
    usernames = sorted({e.get("username") for e in entries if e.get("username")})
    return {"username": usernames[0] if usernames else None, "status_counts": ordered, "total": sum(counts.values()),
            "last_synced_at": last_sync}


# --- model_a_report.json ---------------------------------------------------------------------------------------------

def model_a_view(report, funnel_md, lock_commit):
    """Only what the Model Report page shows, copied from reports/model_a_v1.json and model_a_data_funnel.md."""
    s = report["sensitivity"]
    return {
        "model": "Model A: season finale score after episode 3",
        "final_model": f"Ridge regression (alpha {report['alpha']}) on the change from the episode-3 score to the finale score",
        "metric": "MAE (mean absolute error): the average miss in score points on AniList's 0-100 scale; lower is better",
        "primary": report["primary"], "paired": report["paired"], "criterion": report["criterion"],
        "rows": report["rows"], "data_window": report["data_window"], "run_count": report["run_count"],
        "lock_commit": lock_commit,
        "funnel": [{"step": "Listed by AniList (TV/ONA, Japan, non-adult, popularity >= 2,000)", "shows": bold_number(funnel_md, "Listed by AniList")},
                   {"step": "Eligible (length, episode count, finished)", "shows": bold_number(funnel_md, "Eligible")},
                   {"step": "Trainable (score history around episode 3 and a finale label)", "shows": bold_number(funnel_md, "Trainable")},
                   {"step": "Used to fit the final model (train + validation)", "shows": report["rows"]["fit"]},
                   {"step": "Held out as the test set", "shows": report["rows"]["evaluated"]}],
        "sensitivity": {"per_season": s["per_season"], "by_format": s["by_format"], "by_sequel": s["by_sequel"]},
    }


# --- model_b_report.json ---------------------------------------------------------------------------------------------

def model_b_view(report, funnel_md, nirav, train_max_n_history, lock_commit):
    """Only what the Model Report page shows, from reports/model_b_v1.json, model_b_data_funnel.md and Nirav's counts."""
    s = report["sensitivity"]
    steps = parse_md_table(funnel_md, "Step")
    splits = parse_md_table(funnel_md, "Split")
    return {
        "model": "Model B: will a viewer finish or drop a show",
        "final_model": (f"Random forest ({report['config']['params']['n_estimators']} trees, min_samples_leaf "
                        f"{report['config']['params']['model__min_samples_leaf']}), refitted on {report['fit']['rows']:,} rows "
                        f"from {report['fit']['users']:,} users"),
        "metric": ("ROC-AUC: the chance that a show the viewer dropped gets a higher drop probability than a show they "
                   "finished; 0.5 is a coin flip, 1.0 is perfect"),
        "primary": report["primary"], "paired": report["paired"], "criterion": report["criterion"],
        "rows": report["rows"], "users": report["users"], "test_drop_rate": report["test_drop_rate"],
        "run_count": report["run_count"], "lock_commit": lock_commit, "corrections": report.get("corrections", []),
        "funnel": [{"step": r[0], "rows_removed": r[1] or "", "rows_left": r[2]} for r in steps],
        "splits": [{"split": r[0], "users": r[1], "target_rows": r[3]} for r in splits],
        "calibration": s["calibration_rf"], "by_user_volume": s["by_user_volume"],
        "n_history_quartile_edges": s["n_history_quartile_edges"], "robustness": s["robustness"],
        "nirav": {**nirav, "train_max_n_history": train_max_n_history, "test_max_n_history": s["n_history_quartile_edges"][-1],
                  "unaired_rf_blanked_roc_auc": s["robustness"]["rf"]["blanked"]["roc_auc"],
                  "b2_roc_auc": s["robustness"]["B2"]["normal"]["roc_auc"],
                  "rf_blanked_minus_b2": s["robustness"]["rf_blanked_minus_B2"]["roc_auc"]},
    }


# --- Season forecast (TASK 022) ------------------------------------------------------------------------------------------

def utc_text(value):
    return value.strftime("%Y-%m-%d %H:%M UTC") if value else None


def forecast_view(run, docs):
    """forecast.json: the latest season forecast, one row per forecast show, sorted by predicted finale.

    Per-show values only. The actual finale of a finished show is copied next to its prediction when the label is
    settled; nothing is computed across shows (ruling e: no aggregate metric on forecast shows).
    """
    if run is None:
        return {"season": None, "season_year": None, "counts": {}, "exclusions": {}, "rows": []}
    rows = []
    for doc in docs:
        if doc.get("forecast_status") != "forecast":
            continue
        actual = doc.get("actual_finale")
        title = doc.get("title") or {}
        rows.append({"title_id": doc["_id"], "title_romaji": title.get("romaji"), "title_english": title.get("english"),
                     "cover_url": doc.get("cover_url"), "status": doc["status"], "episodes": doc.get("episodes"),
                     "episodes_aired": doc.get("episodes_aired"), "ep3_score": doc["ep3"]["score"],
                     "predicted_finale": round(doc["predicted_finale"], 1),
                     "actual_finale": actual["score"] if actual and actual["settled"] else None,
                     "actual_not_settled": doc["status"] == "FINISHED" and not (actual and actual["settled"])})
    rows.sort(key=lambda r: (-r["predicted_finale"], r["title_id"]))
    return {"season": run["season"], "season_year": run["season_year"], "model_version": run.get("model_version"),
            "model_sha256": (run.get("model_sha256") or "")[:12], "listed_at": utc_text(run.get("listing_done_at")),
            "predicted_at": utc_text(run.get("predicted_at")),
            "counts": {"listed": len(docs), "eligible": sum(1 for d in docs if d.get("eligible")), "forecast": len(rows),
                       "finished": sum(1 for r in rows if r["status"] == "FINISHED")},
            "exclusions": exclusion_counts(docs), "rows": rows}


# --- writing ---------------------------------------------------------------------------------------------------------

def _write_json(path, content):
    path.write_text(json.dumps(content, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def _manifest_entries(directory):
    path = Path(directory) / "manifest.json"
    return json.loads(path.read_text(encoding="utf-8"))["files"] if path.exists() else []


def public_demo(demo):
    """dropped_demo.json for the public snapshot: the author's hold-out and list and the importance chart; every Kaggle
    test-user row (and the rule that picked them) left out."""
    return {k: v for k, v in demo.items() if k not in PUBLIC_EXCLUDED_KEYS and k != "_meta"}


def kaggle_user_rows(files):
    """What in {name: (payload, source)} would publish Kaggle user-level data: test-user rows, plus any file whose text
    contains a Kaggle user marker. The public export writes nothing unless this is empty."""
    found = []
    for name, (payload, source) in files.items():
        found += [f"{name}: test user {u.get('label')}" for u in payload.get("test_users", [])]
        text = json.dumps(payload) + source
        found += [f"{name}: contains '{marker}'" for marker in KAGGLE_USER_MARKERS if marker in text]
    return found


def write_snapshot(directory, files, exported_at, public=False):
    """files: {name: (payload, source)}. Writes each file with _meta and a manifest.json. Returns the manifest.
    Local: a file written by another export (dropped_demo.json) keeps its manifest entry while the file exists.
    Public (public_data/, committed): the manifest says "public": true and lists only the files written here; it refuses
    to write anything if a file would contain Kaggle user-level rows."""
    directory = Path(directory)
    if public:
        problems = kaggle_user_rows(files)
        if problems:
            raise ValueError("public snapshot would contain Kaggle user rows: " + "; ".join(problems))
    directory.mkdir(parents=True, exist_ok=True)
    kept = [] if public else [f for f in _manifest_entries(directory) if f["name"] not in files and (directory / f["name"]).exists()]
    manifest = {"exported_at": exported_at, "files": [], "public": public}
    for name, (payload, source) in files.items():
        path = directory / name
        _write_json(path, with_meta(payload, source, exported_at))
        manifest["files"].append({"name": name, "source": source, "bytes": path.stat().st_size})
    manifest["files"] += kept
    _write_json(directory / "manifest.json", manifest)
    return manifest


def write_extra_file(directory, name, payload, source, exported_at):
    """Write one snapshot file from a separate export and add or replace its manifest entry. Returns its size in bytes."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    _write_json(path, with_meta(payload, source, exported_at))
    manifest_path = directory / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {"exported_at": exported_at, "files": []}
    manifest["files"] = [f for f in manifest["files"] if f["name"] != name] + [{"name": name, "source": source, "bytes": path.stat().st_size}]
    _write_json(manifest_path, manifest)
    return path.stat().st_size
