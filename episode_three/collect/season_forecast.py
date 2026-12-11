"""Season forecast (TASK 022): the locked Model A v1, applied to the current season's shows.

Stages (scripts/forecast_season.py runs them; each is resumable and its progress is in sync_runs, job "season_forecast"):
  listing -> markers -> w1 trends -> features + prediction -> finale labels of FINISHED shows
The prediction is made BEFORE any finale data is requested, so it can never see the answer.

Keeping inference data out of training (ruling a): forecast data lives in its own collections (forecast_candidates,
forecast_trends) and every document carries role "forecast". Model A's feature builder and data loader refuse such
documents, no training or evaluation module names these collections, and a season Model A was trained or tested on
cannot be forecast (all tested in tests/test_season_forecast.py).

Everything here is pure except load_locked_model (reads the git-ignored model file).
"""
import hashlib
import json
import math
from collections import Counter
from datetime import datetime, timedelta, timezone

import joblib
import pandas as pd

from episode_three.collect import airing_markers as markers
from episode_three.collect import model_a_candidates as candidates
from episode_three.collect import score_trends as trends
from episode_three.features import model_a
from episode_three.models import features_a, train_a

CANDIDATES = "forecast_candidates"
TRENDS = "forecast_trends"
PREDICTIONS = "predictions"
TRAINING_COLLECTIONS = ("model_a_candidates", "score_trends", "model_a_snapshots", "model_a_features")
JOB = "season_forecast"
MODEL = "A"
MODEL_VERSION = "model_a_v1"
LABEL = "finale_score"
STAGE_CAPS = {"listing": 4, "markers": 12, "w1": 50, "labels": 15}   # the task's request budget per stage
HARD_CAP = 100                                                       # all stages, all runs
QUARTER_SEASONS = {1: "WINTER", 2: "SPRING", 3: "SUMMER", 4: "FALL"}  # Jan-Mar, Apr-Jun, Jul-Sep, Oct-Dec
JST = markers.JST
DAY = timedelta(days=1)

assert CANDIDATES not in TRAINING_COLLECTIONS and TRENDS not in TRAINING_COLLECTIONS


# --- Which season ---------------------------------------------------------------------------------------------

def current_season(now_utc):
    """(season, year) of the broadcast quarter of today's JST date: Oct-Dec is FALL, Jan-Mar is WINTER, and so on.
    (Anime seasons are quarters; a show that starts in October is a Fall show.)"""
    today = now_utc.astimezone(JST)
    return QUARTER_SEASONS[(today.month - 1) // 3 + 1], today.year


class SeasonNotAllowed(ValueError):
    """The season is unknown, or inside Model A's training / validation / test data."""


def check_season_after_training(season, year):
    """Refuse a season Model A was trained, validated or tested on (Fall 2018 through Summer 2026)."""
    if season not in candidates.SEASONS:
        raise SeasonNotAllowed(f"unknown season {season!r}; choose from {candidates.SEASONS}")
    last = (candidates.LAST_YEAR, candidates.SEASONS.index(candidates.LAST_SEASON))
    if (year, candidates.SEASONS.index(season)) <= last:
        raise SeasonNotAllowed(f"{season} {year} is inside Model A's data (up to {candidates.LAST_SEASON} "
                         f"{candidates.LAST_YEAR}); a forecast is only made for later seasons")


def run_id(season, year):
    return f"{JOB}:{season}:{year}"


# --- Listing ------------------------------------------------------------------------------------------------------

def episodes_aired(media):
    """FINISHED: all episodes. RELEASING: the episode before the next one to air (at listing time)."""
    if media.get("status") == "FINISHED":
        return media.get("episodes")
    upcoming = media.get("nextAiringEpisode") or {}
    return upcoming["episode"] - 1 if upcoming.get("episode") else None


def to_forecast_doc(media, listed_at):
    """One AniList media -> one forecast_candidates document: the Model A candidate fields with forecast eligibility
    (RELEASING allowed), plus the forecast tag, cover and episodes aired."""
    doc = candidates.to_candidate_doc(media, listed_at, candidates.FORECAST_STATUSES)
    return {**doc, "role": candidates.FORECAST_ROLE,
            "cover_url": (media.get("coverImage") or {}).get("large"),
            "episodes_aired": episodes_aired(media)}


# --- Markers ------------------------------------------------------------------------------------------------------

def marker_update(doc, rows, n_episodes, today_jst, fetched_at):
    """The forecast's marker fields: the same markers and trend windows as Model A's collector. Model A's
    training "collection status" is left out: it does not apply to a forecast."""
    update = markers.candidate_update(doc, rows, n_episodes, today_jst, fetched_at)
    update.pop("collection_status")
    update.pop("collection_reasons")
    return update


def episode_4_in_future(doc, today_jst):
    """True when the schedule says episode 4 airs after today. The ep3 snapshot is taken in the days before M(4),
    so such a show cannot have one yet: its w1 trends are not requested on this run (checked again on every run)."""
    ep4 = ((doc.get("markers") or {}).get("schedule") or {}).get("ep4")
    return ep4 is not None and ep4 > today_jst


# --- Features and prediction ----------------------------------------------------------------------------------------

def forecast_ledger(doc, result, today_jst):
    """(reasons, subreasons) for one eligible show; no reasons = it gets a forecast.

    episode_4_not_aired first (M(4), from the schedule or the trends, is after today), then the Model A ledger with
    the same order and codes, without the label rule.
    """
    m4 = result["markers"][4]["day"]
    if episode_4_in_future(doc, today_jst) or (m4 is not None and m4 > today_jst):
        return ["episode_4_not_aired"], {}
    reasons, sub = model_a.ledger(doc.get("w1_status"), result, trends.is_binge(doc), label=None)
    return [r for r in reasons if r != "no_primary_label"], sub


def build_forecasts(docs, w1_by_id, finale_by_id, today_jst):
    """One result per eligible show: its ledger and, when it passes, the Model A feature row.

    finale_by_id: {anilist id: (finale score, finale day)} of earlier shows, for the prequel feature, built the same
    way as for training rows (a prequel's score counts only if its finale was before this show's ep3 snapshot).
    """
    out = []
    for doc in sorted((d for d in docs if d.get("eligible")), key=lambda d: d["_id"]):
        result = model_a.snapshot_result(doc["markers"]["schedule"], w1_by_id.get(doc["_id"], [])) \
            if doc.get("markers") else None
        if result is None:
            out.append({"_id": doc["_id"], "reasons": ["no_markers"], "subreasons": {}})
            continue
        reasons, sub = forecast_ledger(doc, result, today_jst)
        entry = {"_id": doc["_id"], "reasons": reasons, "subreasons": sub, "ep3": result["ep3"]}
        if not reasons:
            prequel = model_a.prequel_features(doc.get("relations"), finale_by_id, result["ep3"]["date"])
            entry["features"] = {
                **model_a.score_features(result),
                "is_sequel": prequel["is_sequel"], "prequel_finale_score": prequel["prequel_finale_score"],
                "prequel_score_known": prequel["prequel_score_known"],
                "episodes_planned": doc.get("episodes"), "format": doc.get("format"),
                "source_material": doc.get("source_material"), "genres": doc.get("genres") or []}
        out.append(entry)
    return out


class LockMismatch(Exception):
    """The model file is not the model the pre-registration lock describes."""


def file_sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_bundle(bundle, lock):
    """The saved model must be exactly the locked configuration: family, alpha, popularity variant, train + validation."""
    expected = {"family": lock["family"], "alpha": lock["alpha"], "popularity_variant": lock["popularity_variant"],
                "fit_on": "train + validation"}
    found = {key: bundle.get(key) for key in expected}
    if found != expected:
        raise LockMismatch(f"model file {found} differs from the lock {expected}")


def load_locked_model(artifact_path, lock_path):
    """(bundle, sha256) of artifacts/models/model_a_v1.joblib after checking it against reports/model_a_test_lock.json.
    No refit and no test data: the file is the model the final evaluation fitted and scored (ruling c)."""
    if not artifact_path.exists():
        raise FileNotFoundError(f"{artifact_path} is missing (it is git-ignored; it is written by the final evaluation)")
    bundle = joblib.load(artifact_path)
    check_bundle(bundle, json.loads(lock_path.read_text(encoding="utf-8")))
    return bundle, file_sha256(artifact_path)


def predict(bundle, feature_rows):
    """Predicted finale scores, in the order of feature_rows, from the locked pipeline (ep3 score + predicted change)."""
    if not feature_rows:
        return []
    frame = pd.DataFrame([{**row, "y": math.nan} for row in feature_rows])
    X, _, _ = features_a.build_xy(frame, bundle["popularity_variant"])
    return [float(v) for v in train_a.predict_finale(bundle["model"], X)]


def prediction_doc(show_id, value, season, year, ep3_score, artifact_sha256):
    """The predictions document (spec section 5 fields, plus the season and the model file's hash). created_at is set
    on insert only, so re-running the forecast does not create a second prediction."""
    return {"_id": f"{MODEL_VERSION}:{show_id}", "model": MODEL, "model_version": MODEL_VERSION, "title_id": show_id,
            "value": round(value, 4), "label": LABEL, "role": candidates.FORECAST_ROLE,
            "season": season, "season_year": year, "ep3_score": ep3_score, "model_sha256": artifact_sha256}


# --- Finale labels (FINISHED shows only, after the prediction) ---------------------------------------------------------

def label_todo(docs):
    """Forecast shows that have finished and whose finale day is known: they get a w2 request."""
    return [d for d in docs if d.get("forecast_status") == "forecast" and d.get("status") == "FINISHED"
            and (d.get("trend_windows") or {}).get("w2") and "w2_status" not in d]


def actual_finale(snapshots_w2, episodes):
    """The primary label (the last scored releasing record), or None. settled = the records already switch from
    releasing to not releasing inside the window, so the finale record is confirmed."""
    found = trends.find_primary_label(snapshots_w2)
    if found is None:
        return None
    flags = trends.finale_flags(snapshots_w2, episodes)
    return {"score": found[0], "date": found[1], "settled": not flags["no_transition"]}


# --- Counting and budget ------------------------------------------------------------------------------------------------

def exclusion_counts(docs):
    """{reason: shows} by FIRST reason: listing rules first, then the forecast ledger. Each show is counted once."""
    counts = Counter()
    for doc in docs:
        reasons = doc.get("exclusion_reasons") or doc.get("forecast_reasons") or []
        if reasons:
            counts[reasons[0]] += 1
    return dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))


def stage_budget_left(stage, stage_requests):
    """Requests still allowed for a stage: its own cap and the hard cap, counting every earlier run."""
    used_total = sum(stage_requests.values())
    return max(0, min(STAGE_CAPS[stage] - stage_requests.get(stage, 0), HARD_CAP - used_total))


def planned_requests_text():
    caps = " + ".join(f"{stage} <= {cap}" for stage, cap in STAGE_CAPS.items())
    return f"{caps} = at most {sum(STAGE_CAPS.values())} (hard cap {HARD_CAP})"


def today_jst(now_utc=None):
    """00:00 JST of today, in the same day convention as the markers."""
    return markers.jst_day((now_utc or datetime.now(timezone.utc)).timestamp())
