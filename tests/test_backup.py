"""Backup and restore (TASK 026): files round-trip every type exactly, and unsafe restores are refused.

The offline tests use a small in-memory stand-in for a database. The live test (python -m pytest -m live)
backs up a fixture collection in episode_three_test, drops it, restores it there and compares.
"""
import copy
import gzip
import json
from datetime import datetime, timezone

import pytest
from bson import Decimal128, Int64, ObjectId

from episode_three import backup

NOW = datetime(2026, 12, 15, 9, 30, tzinfo=timezone.utc)


def fixture_docs():
    """Documents with the types a plain-JSON backup would lose: dates (ms precision, as MongoDB stores them),
    ObjectIds, 64-bit integers, decimals, None, nesting."""
    return [
        {"_id": ObjectId("6b0000000000000000000001"), "when": datetime(2026, 10, 10, 12, 59, 3, 123000, tzinfo=timezone.utc),
         "big": Int64(12_735), "small": 7, "ratio": 0.25, "price": Decimal128("1.10"), "missing": None,
         "nested": {"list": [1, "two", {"three": 3.0}], "date": datetime(2020, 1, 1, tzinfo=timezone.utc)}},
        {"_id": ObjectId("6b0000000000000000000002"), "title": "Ｆｕｌｌ-width and émoji ✓", "tags": []},
        {"_id": ObjectId("6b0000000000000000000003"), "when": None, "score_100": 85},
    ]


class FakeCollection:
    def __init__(self, docs=(), indexes=()):
        self.docs = [copy.deepcopy(d) for d in docs]
        self.indexes = list(indexes)

    def find(self, query, sort=None, batch_size=None):
        return sorted(copy.deepcopy(self.docs), key=lambda d: d["_id"])

    def list_indexes(self):
        return [{"v": 2, "key": {"_id": 1}, "name": "_id_"}] + self.indexes

    def count_documents(self, query, limit=0):
        return min(len(self.docs), limit) if limit else len(self.docs)

    def insert_many(self, docs):
        self.docs.extend(copy.deepcopy(docs))

    def drop(self):
        self.docs, self.indexes = [], []

    def create_index(self, keys, name, **options):
        self.indexes.append({"v": 2, "key": dict(keys), "name": name, **options})


class FakeDatabase:
    def __init__(self, name, collections=None):
        self.name, self.collections = name, collections or {}

    def list_collection_names(self, filter=None):
        return list(self.collections)

    def __getitem__(self, name):
        return self.collections.setdefault(name, FakeCollection())


class FakeClient:
    def __init__(self):
        self.databases = {}

    def __getitem__(self, name):
        return self.databases.setdefault(name, FakeDatabase(name))


def source_db():
    return FakeDatabase("episode_three", {
        "my_entries": FakeCollection(fixture_docs(), [{"v": 2, "key": {"title_id": 1}, "name": "title_id_1"},
                                                      {"v": 2, "key": {"user": 1, "t": -1}, "name": "u_t", "unique": True}]),
        "empty_one": FakeCollection()})


def test_backup_writes_one_file_per_collection_and_a_manifest(tmp_path):
    manifest = backup.backup_database(source_db(), root=tmp_path, now=NOW)
    folder = tmp_path / "2026-12-15"
    assert sorted(p.name for p in folder.iterdir()) == ["empty_one.json.gz", "manifest.json", "my_entries.json.gz"]
    assert not list(tmp_path.glob(".*partial"))
    on_disk = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    entries = on_disk["collections"]
    assert on_disk["database"] == "episode_three" and on_disk["created_at"] == "2026-12-15T09:30:00+00:00"
    assert {n: e["count"] for n, e in entries.items()} == {"empty_one": 0, "my_entries": 3}
    assert entries["my_entries"]["sha256"] == backup.sha256_of(folder / "my_entries.json.gz")
    assert entries["my_entries"]["indexes"] == [
        {"name": "title_id_1", "keys": [["title_id", 1]], "options": {}},
        {"name": "u_t", "keys": [["user", 1], ["t", -1]], "options": {"unique": True}}]
    assert manifest["folder"] == str(folder)
    with gzip.open(folder / "my_entries.json.gz", "rt", encoding="utf-8") as file:
        first = file.readline()
    assert '"$oid": "6b0000000000000000000001"' in first and '"$date"' in first and '"$numberLong": "12735"' in first


def test_same_data_gives_the_same_sha256(tmp_path):
    one = backup.backup_database(source_db(), root=tmp_path / "a", now=NOW)
    two = backup.backup_database(source_db(), root=tmp_path / "b", now=NOW)
    assert one["collections"]["my_entries"]["sha256"] == two["collections"]["my_entries"]["sha256"]


def test_restore_round_trips_counts_documents_and_types_exactly(tmp_path):
    backup.backup_database(source_db(), root=tmp_path, now=NOW)
    client = FakeClient()
    restored = backup.restore_backup(client, tmp_path / "2026-12-15", "episode_three_test")
    assert restored == {"empty_one": 0, "my_entries": 3}
    docs = sorted(client["episode_three_test"]["my_entries"].docs, key=lambda d: d["_id"])
    assert docs == fixture_docs()
    first = docs[0]
    assert type(first["_id"]) is ObjectId and type(first["big"]) is Int64 and type(first["small"]) is int
    assert first["when"] == datetime(2026, 10, 10, 12, 59, 3, 123000, tzinfo=timezone.utc)
    assert first["when"].utcoffset().total_seconds() == 0 and type(first["price"]) is Decimal128
    assert [i["name"] for i in client["episode_three_test"]["my_entries"].indexes] == ["title_id_1", "u_t"]


def test_restore_refuses_production_without_the_flag(tmp_path):
    backup.backup_database(source_db(), root=tmp_path, now=NOW)
    client = FakeClient()
    with pytest.raises(backup.RestoreRefused, match="--i-mean-production"):
        backup.restore_backup(client, tmp_path / "2026-12-15", "episode_three")
    assert client.databases == {}, "nothing may be touched before the refusal"
    with pytest.raises(backup.RestoreRefused, match="explicitly"):
        backup.restore_backup(client, tmp_path / "2026-12-15", "")
    assert backup.restore_backup(client, tmp_path / "2026-12-15", "episode_three", allow_production=True)["my_entries"] == 3


def test_restore_refuses_a_non_empty_target_unless_replace(tmp_path):
    backup.backup_database(source_db(), root=tmp_path, now=NOW)
    client = FakeClient()
    client["episode_three_test"].collections["my_entries"] = FakeCollection([{"_id": 1, "keep": "me"}])
    with pytest.raises(backup.RestoreRefused, match="my_entries.*--replace"):
        backup.restore_backup(client, tmp_path / "2026-12-15", "episode_three_test")
    assert client["episode_three_test"]["my_entries"].docs == [{"_id": 1, "keep": "me"}]
    backup.restore_backup(client, tmp_path / "2026-12-15", "episode_three_test", replace=True)
    assert len(client["episode_three_test"]["my_entries"].docs) == 3


def test_restore_refuses_a_tampered_or_incomplete_backup(tmp_path):
    backup.backup_database(source_db(), root=tmp_path, now=NOW)
    folder = tmp_path / "2026-12-15"
    path = folder / "my_entries.json.gz"
    path.write_bytes(path.read_bytes()[:-5])
    with pytest.raises(backup.RestoreRefused, match="sha256"):
        backup.restore_backup(FakeClient(), folder, "episode_three_test")
    with pytest.raises(backup.RestoreRefused, match="not a backup folder"):
        backup.restore_backup(FakeClient(), tmp_path, "episode_three_test")


def test_restore_script_has_no_default_target():
    import subprocess
    import sys
    result = subprocess.run([sys.executable, "-m", "scripts.restore_db", "backups/x"], capture_output=True, text=True,
                            cwd=backup.PROJECT_ROOT)
    assert result.returncode == 2 and "--target" in result.stderr


def test_backups_folder_is_git_ignored():
    lines = (backup.PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "backups/" in lines


@pytest.mark.live
def test_live_backup_and_restore_into_episode_three_test(tmp_path):
    from episode_three import db
    client = db.get_client()
    database = client["episode_three_test"]
    name = "backup_roundtrip_fixture"
    database[name].drop()
    database[name].insert_many(fixture_docs())
    database[name].create_index("score_100", name="score_100_1")
    manifest = backup.backup_database(database, root=tmp_path, now=NOW, collections=[name])
    database[name].drop()
    try:
        restored = backup.restore_backup(client, manifest["folder"], "episode_three_test")
        assert restored == {name: 3}
        assert list(database[name].find({}, sort=[("_id", 1)])) == fixture_docs()
        assert "score_100_1" in database[name].index_information()
    finally:
        database[name].drop()
