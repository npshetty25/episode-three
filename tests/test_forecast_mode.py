"""Forecast mode in the Model A collectors (TASK 022): eligibility with RELEASING allowed, marker batching for
airing shows, and the guards that keep forecast documents out of Model A's training and evaluation data."""
import pytest

from episode_three.collect import airing_markers as markers
from episode_three.collect import model_a_candidates as candidates
from episode_three.features import model_a
from episode_three.models import data_a


def media(**overrides):
    base = {"id": 1, "format": "TV", "countryOfOrigin": "JP", "isAdult": False, "episodes": 12, "duration": 24,
            "status": "FINISHED"}
    return {**base, **overrides}


def test_forecast_mode_allows_releasing_and_finished():
    for status in ("RELEASING", "FINISHED"):
        assert candidates.check_eligibility(media(status=status), candidates.FORECAST_STATUSES) == (True, [])
    for status in ("NOT_YET_RELEASED", "HIATUS", "CANCELLED"):
        assert candidates.check_eligibility(media(status=status), candidates.FORECAST_STATUSES) == \
            (False, ["not_airing_or_finished"])


def test_training_mode_is_unchanged():
    assert candidates.check_eligibility(media(status="RELEASING")) == (False, ["not_finished"])
    assert candidates.check_eligibility(media()) == (True, [])


def test_forecast_mode_keeps_every_other_exclusion_reason():
    show = media(status="RELEASING", episodes=40, duration=5, format="MOVIE")
    eligible, reasons = candidates.check_eligibility(show, candidates.FORECAST_STATUSES)
    assert not eligible and reasons == ["format", "episodes_out_of_range", "duration_short"]
    assert candidates.check_eligibility(media(status="RELEASING", episodes=None), candidates.FORECAST_STATUSES) == \
        (False, ["episodes_unknown"])


def test_forecast_query_only_adds_cover_and_next_episode():
    extra = candidates.FORECAST_SEASON_QUERY.replace(" " + candidates.FORECAST_FIELDS, "")
    assert extra == candidates.SEASON_QUERY and "coverImage" not in candidates.SEASON_QUERY


def doc(show_id, status, episodes, day=1):
    return {"_id": f"anilist:{show_id}", "status": status, "episodes": episodes,
            "start_date": {"year": 2026, "month": 10, "day": day}}


def test_forecast_batches_ask_airing_shows_for_episodes_1_to_4_only():
    docs = [doc(i, "RELEASING", 12 if i % 2 else 24, i % 28 + 1) for i in range(1, 27)]
    docs += [doc(100, "FINISHED", 10), doc(101, "FINISHED", 10), doc(102, "FINISHED", 11)]
    batches = markers.make_forecast_batches(docs)
    finished, airing = batches[:2], batches[2:]
    assert [(n, [d["_id"] for d in group]) for n, group in finished] == \
        [(10, ["anilist:100", "anilist:101"]), (11, ["anilist:102"])]
    assert [n for n, _ in airing] == [None, None, None] and [len(g) for _, g in airing] == [12, 12, 2]
    assert markers.batch_episodes(None) == [1, 2, 3, 4] and markers.batch_episodes(10) == [1, 2, 3, 4, 10]
    assert sorted(d["_id"] for _, g in batches for d in g) == sorted(d["_id"] for d in docs)


def test_markers_without_a_finale_request_have_no_final_day():
    rows = [{"episode": n, "airingAt": 1_791_000_000 + n * 604_800} for n in (1, 2, 3, 4)]
    found = markers.markers_from_schedule(rows, None)
    assert found["final"] is None and all(found[f"ep{n}"] is not None for n in (1, 2, 3, 4))


def forecast_doc(show_id):
    return {"_id": show_id, "role": candidates.FORECAST_ROLE, "eligible": True, "season": "FALL", "season_year": 2026}


def test_feature_builder_refuses_forecast_documents():
    with pytest.raises(candidates.ForecastDataInTraining, match="model_a.build_all"):
        model_a.build_all([forecast_doc("anilist:1")], {}, {})


def test_data_loader_refuses_forecast_documents():
    row = {**forecast_doc("anilist:1"), "split": "test", "features": {}, "label": {"score": 70, "offset_days": 0}, "flags": {}}
    with pytest.raises(candidates.ForecastDataInTraining, match="to_frames"):
        data_a.to_frames([row])

    class Cursor(list):
        def sort(self, *args):
            return self

    class Collection:
        def find(self, query):
            return Cursor([row])

    with pytest.raises(candidates.ForecastDataInTraining, match="load_documents"):
        data_a.load_documents(database={data_a.FEATURES: Collection()})
