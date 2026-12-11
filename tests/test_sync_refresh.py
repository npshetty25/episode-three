"""TASK 023 ruling e: the list sync's request-budget hook, the list diff, and the refresh of Nirav's prediction shows
(stored in a separate collection, so model_b_anime, the training input, is never rewritten)."""
from datetime import datetime, timezone
from pathlib import Path

import pytest

from episode_three import anilist_sync
from episode_three.clients import anilist
from episode_three.collect import model_b_anime as mba

ROOT = Path(__file__).resolve().parent.parent


def test_fetch_list_checks_the_budget_before_every_chunk(monkeypatch):
    calls = []

    def fake_post_query(query, variables=None):
        calls.append(("request", variables["chunk"]))
        return {"MediaListCollection": {"lists": [], "hasNextChunk": variables["chunk"] < 3}}

    def check():
        calls.append(("check", len([c for c in calls if c[0] == "request"])))
        if len([c for c in calls if c[0] == "request"]) >= 2:
            raise RuntimeError("budget")

    monkeypatch.setattr(anilist, "post_query", fake_post_query)
    assert len(anilist_sync.fetch_list("someone")) == 3            # no hook: unchanged behaviour
    calls.clear()
    with pytest.raises(RuntimeError, match="budget"):
        anilist_sync.fetch_list("someone", before_request=check)
    assert calls == [("check", 0), ("request", 1), ("check", 1), ("request", 2), ("check", 2)]


def test_list_changes_between_two_syncs():
    before = {"anilist:1": "PLANNING", "anilist:2": "CURRENT", "anilist:3": "COMPLETED"}
    after = {"anilist:2": "COMPLETED", "anilist:3": "COMPLETED", "anilist:4": "PLANNING"}
    assert anilist_sync.list_changes(before, after) == {
        "added": ["anilist:4"], "removed": ["anilist:1"], "status_changed": [("anilist:2", "CURRENT", "COMPLETED")]}
    assert anilist_sync.list_changes(after, after) == {"added": [], "removed": [], "status_changed": []}


def test_prediction_shows_are_planning_or_current_tv_and_not_adult():
    titles = {f"anilist:{i}": {"_id": f"anilist:{i}", "anilist_id": i, "format": fmt, "is_adult": adult}
              for i, fmt, adult in ((1, "TV", False), (2, "MOVIE", False), (3, "TV", True), (4, "TV", False), (5, "TV", False))}
    entries = [{"title_id": "anilist:1", "anilist_status": "PLANNING"}, {"title_id": "anilist:2", "anilist_status": "PLANNING"},
               {"title_id": "anilist:3", "anilist_status": "CURRENT"}, {"title_id": "anilist:4", "anilist_status": "COMPLETED"},
               {"title_id": "anilist:5", "anilist_status": "CURRENT"}, {"title_id": "anilist:9", "anilist_status": "PLANNING"}]
    assert mba.prediction_show_ids(entries, titles) == [1, 5]


def test_refreshed_documents_have_the_training_fields_plus_role():
    media = {"id": 5, "idMal": 50, "format": "TV", "status": "RELEASING", "episodes": None, "duration": 24, "source": "MANGA",
             "countryOfOrigin": "JP", "isAdult": False, "genres": ["Drama"], "averageScore": 71, "popularity": 4000,
             "startDate": {"year": 2026}, "stats": {"statusDistribution": [{"status": "COMPLETED", "amount": 30},
                                                                           {"status": "DROPPED", "amount": 10}]}}
    at = datetime(2026, 12, 11, tzinfo=timezone.utc)
    doc = mba.to_current_doc(media, at)
    assert {k: v for k, v in doc.items() if k not in ("role", "fetched_at")} == mba.to_model_b_anime_doc(media)
    assert doc["role"] == "inference" and doc["fetched_at"] == at and doc["drop_share"] == 0.25


def test_training_feature_build_never_reads_the_refreshed_collection():
    for path in [ROOT / "scripts" / "build_model_b_features.py", *sorted((ROOT / "episode_three" / "features").glob("*.py")),
                 *sorted((ROOT / "episode_three" / "models").glob("*.py"))]:
        assert mba.CURRENT_COLLECTION not in path.read_text(encoding="utf-8"), path.name
    assert mba.CURRENT_COLLECTION != mba.COLLECTION
