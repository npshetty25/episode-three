"""The season forecast (TASK 022): season choice, the forecast ledger and features, the locked-model checks, labels,
the request budget, the dry run, and the guarantees that forecast data never reaches Model A's training data."""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest

from episode_three.clients import anilist
from episode_three.collect import airing_markers as markers
from episode_three.collect import model_a_candidates as candidates
from episode_three.collect import season_forecast as sf
from scripts import forecast_season

ROOT = Path(__file__).resolve().parent.parent
DAY = timedelta(days=1)


def jst(month, day, year=2026):
    return markers.day_from_fuzzy({"year": year, "month": month, "day": day})


# --- season --------------------------------------------------------------------------------------------------------

def test_current_season_is_the_broadcast_quarter_in_jst():
    assert sf.current_season(datetime(2026, 12, 11, 3, tzinfo=timezone.utc)) == ("FALL", 2026)
    assert sf.current_season(datetime(2026, 12, 31, 16, tzinfo=timezone.utc)) == ("WINTER", 2027)   # 1 Jan in Japan
    assert sf.current_season(datetime(2026, 9, 30, 15, 30, tzinfo=timezone.utc)) == ("FALL", 2026)   # 1 Oct in Japan
    assert sf.current_season(datetime(2026, 9, 30, 14, 30, tzinfo=timezone.utc)) == ("SUMMER", 2026)


def test_seasons_inside_model_a_data_cannot_be_forecast():
    sf.check_season_after_training("FALL", 2026)
    sf.check_season_after_training("WINTER", 2027)
    for season, year in (("SUMMER", 2026), ("WINTER", 2026), ("FALL", 2018), ("SPRING", 2020)):
        with pytest.raises(sf.SeasonNotAllowed):
            sf.check_season_after_training(season, year)
    with pytest.raises(sf.SeasonNotAllowed):
        sf.check_season_after_training("AUTUMN", 2026)


# --- listing ----------------------------------------------------------------------------------------------------------

def media(**overrides):
    base = {"id": 7, "idMal": 70, "title": {"romaji": "Shiki", "english": "Seasons"}, "format": "TV", "status": "RELEASING",
            "episodes": 12, "duration": 24, "season": "FALL", "seasonYear": 2026, "countryOfOrigin": "JP", "isAdult": False,
            "startDate": {"year": 2026, "month": 10, "day": 3}, "endDate": {"year": None, "month": None, "day": None},
            "source": "MANGA", "genres": ["Drama"], "studios": {"nodes": [{"name": "Studio"}]}, "averageScore": 75,
            "popularity": 9000, "relations": {"edges": []}, "coverImage": {"large": "https://img.example/7.jpg"},
            "nextAiringEpisode": {"episode": 11, "airingAt": 1_797_000_000}}
    return {**base, **overrides}


def test_forecast_doc_is_tagged_and_allows_airing_shows():
    doc = sf.to_forecast_doc(media(), datetime(2026, 12, 11, tzinfo=timezone.utc))
    assert doc["role"] == candidates.FORECAST_ROLE and doc["eligible"] and doc["exclusion_reasons"] == []
    assert doc["cover_url"] == "https://img.example/7.jpg" and doc["episodes_aired"] == 10
    assert sf.episodes_aired(media(status="FINISHED", nextAiringEpisode=None)) == 12
    assert sf.episodes_aired(media(nextAiringEpisode=None)) is None
    not_started = sf.to_forecast_doc(media(status="NOT_YET_RELEASED"), datetime(2026, 12, 11, tzinfo=timezone.utc))
    assert not not_started["eligible"] and not_started["exclusion_reasons"] == ["not_airing_or_finished"]


# --- ledger, features, prediction ----------------------------------------------------------------------------------------

SCHEDULE = {"ep1": jst(10, 3), "ep2": jst(10, 10), "ep3": jst(10, 17), "ep4": jst(10, 24), "final": None}


def w1_snapshots(popularity=5000):
    out = []
    for offset in range(0, 24):
        day = jst(10, 2) + offset * DAY
        episode = {jst(10, 3): 1, jst(10, 10): 2, jst(10, 17): 3, jst(10, 24): 4}.get(day)
        out.append({"date": day, "episode": episode, "average_score": 70 + offset // 7, "popularity": popularity + offset,
                    "in_progress": 1000, "trending": 5, "releasing": True})
    return out


def eligible_doc(show_id="anilist:7", relations=None, w1_status="collected"):
    return {"_id": show_id, "eligible": True, "status": "RELEASING", "episodes": 12, "format": "TV",
            "source_material": "MANGA", "genres": ["Drama"], "relations": relations or [], "w1_status": w1_status,
            "start_date": {"year": 2026, "month": 10, "day": 3}, "end_date": None,
            "markers": {"schedule": SCHEDULE}}


def test_ledger_and_features_follow_model_a_rules():
    today = jst(12, 11)
    prequel = {"type": "PREQUEL", "id": "anilist:1", "media_type": "ANIME", "format": "TV"}
    docs = [eligible_doc("anilist:7", [prequel]), eligible_doc("anilist:8", w1_status=None)]
    w1 = {"anilist:7": w1_snapshots(), "anilist:8": []}
    result = {r["_id"]: r for r in sf.build_forecasts(docs, w1, {"anilist:1": (81, jst(3, 20))}, today)}
    good = result["anilist:7"]
    assert good["reasons"] == [] and good["ep3"]["date"] == jst(10, 23)   # latest scored record in [M4 - 3, M4 - 1]
    assert good["features"]["ep3_score"] == good["ep3"]["score"] and good["features"]["prequel_finale_score"] == 81
    assert good["features"]["is_sequel"] and good["features"]["episodes_planned"] == 12
    assert result["anilist:8"]["reasons"] == ["no_w1_records"] and "features" not in result["anilist:8"]


def test_low_popularity_and_episode_4_not_aired_are_excluded():
    low = sf.build_forecasts([eligible_doc()], {"anilist:7": w1_snapshots(popularity=900)}, {}, jst(12, 11))[0]
    assert low["reasons"] == ["ep3_popularity_low"]
    early = sf.build_forecasts([eligible_doc()], {"anilist:7": w1_snapshots()}, {}, jst(10, 20))[0]
    assert early["reasons"] == ["episode_4_not_aired"]
    assert sf.episode_4_in_future(eligible_doc(), jst(10, 20)) and not sf.episode_4_in_future(eligible_doc(), jst(10, 24))


def test_prediction_uses_the_locked_pipeline_output():
    class Model:   # stands in for the fitted pipeline: predicts a change of +2 points
        def predict(self, X):
            assert "ep3_score" in X.columns and "popularity" in X.columns
            return np.full(len(X), 2.0)

    features = sf.build_forecasts([eligible_doc()], {"anilist:7": w1_snapshots()}, {}, jst(12, 11))[0]["features"]
    assert sf.predict({"model": Model(), "popularity_variant": "raw"}, [features]) == [features["ep3_score"] + 2.0]
    assert sf.predict({"model": Model(), "popularity_variant": "raw"}, []) == []


def test_model_file_must_match_the_lock():
    lock = json.loads((ROOT / "reports" / "model_a_test_lock.json").read_text(encoding="utf-8"))
    bundle = {"family": "ridge", "alpha": lock["alpha"], "popularity_variant": lock["popularity_variant"],
              "fit_on": "train + validation"}
    sf.check_bundle(bundle, lock)
    for change in ({"alpha": 10}, {"popularity_variant": "season_pct"}, {"fit_on": "train"}, {"family": "rf"}):
        with pytest.raises(sf.LockMismatch):
            sf.check_bundle({**bundle, **change}, lock)
    with pytest.raises(FileNotFoundError):
        sf.load_locked_model(ROOT / "artifacts" / "models" / "does_not_exist.joblib", ROOT / "reports" / "model_a_test_lock.json")


def test_prediction_document_has_the_spec_fields():
    doc = sf.prediction_doc("anilist:7", 74.56789, "FALL", 2026, 72, "ab" * 32)
    assert {k: doc[k] for k in ("model", "model_version", "title_id", "label", "role")} == \
        {"model": "A", "model_version": "model_a_v1", "title_id": "anilist:7", "label": "finale_score", "role": "forecast"}
    assert doc["value"] == 74.5679 and doc["_id"] == "model_a_v1:anilist:7" and "created_at" not in doc   # set on insert


# --- labels ------------------------------------------------------------------------------------------------------------------

def w2_records(transition=True):
    days = [jst(12, 1) + i * DAY for i in range(5)]
    return [{"date": d, "episode": 12 if i == 2 else None, "average_score": 74 + i, "popularity": 1, "in_progress": 1,
             "trending": 1, "releasing": i <= 2 or not transition} for i, d in enumerate(days)]


def test_actual_finale_is_the_primary_label_and_says_whether_it_is_settled():
    assert sf.actual_finale(w2_records(), 12) == {"score": 76, "date": jst(12, 3), "settled": True}
    assert sf.actual_finale(w2_records(transition=False), 12)["settled"] is False
    assert sf.actual_finale([], 12) is None


def test_only_finished_forecast_shows_get_a_label_request():
    window = {"from": jst(12, 1), "to": jst(12, 12)}
    docs = [{"_id": "a", "forecast_status": "forecast", "status": "FINISHED", "trend_windows": {"w2": window}},
            {"_id": "b", "forecast_status": "forecast", "status": "RELEASING", "trend_windows": {"w2": None}},
            {"_id": "c", "forecast_status": "excluded", "status": "FINISHED", "trend_windows": {"w2": window}},
            {"_id": "d", "forecast_status": "forecast", "status": "FINISHED", "trend_windows": {"w2": window},
             "w2_status": "collected"}]
    assert [d["_id"] for d in sf.label_todo(docs)] == ["a"]


# --- counts and budget ----------------------------------------------------------------------------------------------------------

def test_exclusions_are_counted_by_first_reason():
    docs = [{"exclusion_reasons": ["format", "episodes_unknown"]}, {"exclusion_reasons": ["format"]},
            {"exclusion_reasons": [], "forecast_reasons": ["ep3_popularity_low"]}, {"exclusion_reasons": [], "forecast_reasons": []}]
    assert sf.exclusion_counts(docs) == {"format": 2, "ep3_popularity_low": 1}


def test_budget_respects_stage_caps_and_the_hard_cap():
    assert sum(sf.STAGE_CAPS.values()) <= sf.HARD_CAP == 100
    assert sf.STAGE_CAPS == {"listing": 4, "markers": 12, "w1": 50, "labels": 15}
    assert sf.stage_budget_left("w1", {}) == 50 and sf.stage_budget_left("w1", {"w1": 48}) == 2
    assert sf.stage_budget_left("labels", {"listing": 40, "w1": 50}) == 10   # the hard cap binds first
    assert sf.stage_budget_left("markers", {"markers": 13}) == 0


def test_dry_run_makes_zero_requests(capsys):
    before = anilist.stats["requests"]
    forecast_season.main(["--dry-run", "--season", "FALL", "--year", "2026"])
    out = capsys.readouterr().out
    assert anilist.stats["requests"] == before
    assert "Season: FALL 2026" in out and "at most 81 (hard cap 100)" in out and "Dry run: 0 requests" in out
    with pytest.raises(sf.SeasonNotAllowed):
        forecast_season.main(["--dry-run", "--season", "SUMMER", "--year", "2026"])


# --- forecast data never reaches training or evaluation ------------------------------------------------------------------------

FORECAST_NAMES = ("forecast_candidates", "forecast_trends", "season_forecast")


def training_and_evaluation_modules():
    files = sorted((ROOT / "episode_three" / "features").glob("*.py")) + sorted((ROOT / "episode_three" / "models").glob("*.py"))
    files += [p for p in sorted((ROOT / "scripts").glob("*.py")) if p.name not in ("forecast_season.py", "export_app_snapshot.py")]
    files += [ROOT / "episode_three" / "collect" / name for name in ("model_a_candidates.py", "airing_markers.py", "score_trends.py")]
    assert len(files) > 40
    return files


def test_no_training_or_evaluation_code_names_the_forecast_data():
    for path in training_and_evaluation_modules():
        source = path.read_text(encoding="utf-8")
        for name in FORECAST_NAMES:
            assert name not in source, f"{path.name} mentions {name}"


def test_forecast_script_writes_only_forecast_collections():
    """Every collection the script touches is a forecast collection, predictions or sync_runs. model_a_snapshots is
    only read (find), for the prequel feature."""
    source = (ROOT / "scripts" / "forecast_season.py").read_text(encoding="utf-8")
    used = set(re.findall(r"database\[([^\]]+)\]", source))
    assert used == {"sf.CANDIDATES", "sf.TRENDS", "sf.PREDICTIONS", '"sync_runs"', '"model_a_snapshots"'}
    assert re.findall(r'database\["model_a_snapshots"\]\.(\w+)', source) == ["find"]
    assert set(sf.TRAINING_COLLECTIONS).isdisjoint({sf.CANDIDATES, sf.TRENDS, sf.PREDICTIONS})
