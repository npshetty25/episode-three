"""Back up the project's MongoDB database to local files, and restore a backup (TASK 026; spec §16 risk 6).

Why: the free Atlas cluster has no backups, and it pauses after 30 days without connections.
No new tools: pymongo's own bson.json_util writes MongoDB Extended JSON in "canonical" mode, which
keeps every type exactly (dates, ObjectIds, 64-bit integers, decimals), unlike plain JSON.

A backup is one folder, backups/<UTC date>/:
    <collection>.json.gz   one canonical Extended JSON document per line, gzip-compressed, sorted by _id
    manifest.json          per collection: file name, document count, sha256 of the file, size, indexes
A restore checks every file's sha256 and count BEFORE it writes anything, and only ever writes into a
database named explicitly; the production database needs an extra confirmation.
"""
import gzip
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from bson import json_util

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKUP_ROOT = PROJECT_ROOT / "backups"            # git-ignored
MANIFEST = "manifest.json"
PRODUCTION_DB = "episode_three"
BATCH = 1000

# Canonical mode keeps exact types; tz_aware gives dates back in UTC, like the project's MongoClient does.
JSON_OPTIONS = json_util.CANONICAL_JSON_OPTIONS.with_options(tz_aware=True, tzinfo=timezone.utc)


class RestoreRefused(Exception):
    """A restore that would be unsafe (production without confirmation, non-empty target, bad backup)."""


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def index_specs(collection):
    """The collection's indexes except the automatic _id index, as plain JSON-friendly dicts."""
    specs = []
    for index in collection.list_indexes():
        if index["name"] == "_id_":
            continue
        options = {k: v for k, v in index.items() if k not in ("v", "key", "name", "ns")}
        specs.append({"name": index["name"], "keys": [[field, direction] for field, direction in index["key"].items()],
                      "options": options})
    return specs


def write_collection(collection, path):
    """Write every document, sorted by _id, one per line. Returns the number written.

    mtime=0 keeps the gzip header free of the current time, so the same data gives the same sha256.
    """
    count = 0
    with open(path, "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as packed:
        for doc in collection.find({}, sort=[("_id", 1)], batch_size=BATCH):
            packed.write((json_util.dumps(doc, json_options=JSON_OPTIONS) + "\n").encode("utf-8"))
            count += 1
    return count


def backup_database(database, root=BACKUP_ROOT, now=None, collections=None):
    """Back up `database` (all its collections, or only `collections`) into root/<UTC date>/.

    Written into a temporary folder first and renamed at the end, so a failed run never leaves a
    half-written backup under the date's name. An earlier backup from the same day is replaced.
    Returns the manifest (a dict).
    """
    now = now or datetime.now(timezone.utc)
    names = sorted(collections if collections is not None
                   else (n for n in database.list_collection_names(filter={"type": "collection"})
                         if not n.startswith("system.")))
    final = Path(root) / now.strftime("%Y-%m-%d")
    partial = Path(root) / f".{final.name}.partial"
    if partial.exists():
        shutil.rmtree(partial)
    partial.mkdir(parents=True)
    manifest = {"database": database.name, "created_at": now.isoformat(timespec="seconds"),
                "format": "gzip; one canonical MongoDB Extended JSON document per line, sorted by _id",
                "collections": {}}
    for name in names:
        file_name = f"{name}.json.gz"
        count = write_collection(database[name], partial / file_name)
        manifest["collections"][name] = {"file": file_name, "count": count, "sha256": sha256_of(partial / file_name),
                                         "bytes": (partial / file_name).stat().st_size,
                                         "indexes": index_specs(database[name])}
    (partial / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    if final.exists():
        shutil.rmtree(final)
    partial.rename(final)
    manifest["folder"] = str(final)
    return manifest


def read_documents(path):
    """Yield the documents of one backup file, with their exact types."""
    with gzip.open(path, "rt", encoding="utf-8") as file:
        for line in file:
            yield json_util.loads(line, json_options=JSON_OPTIONS)


def check_backup(folder):
    """Read the manifest and check every file against it (sha256 and document count). Returns the manifest."""
    folder = Path(folder)
    if not (folder / MANIFEST).exists():
        raise RestoreRefused(f"{folder} has no {MANIFEST}: not a backup folder.")
    manifest = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    for name, entry in manifest["collections"].items():
        path = folder / entry["file"]
        if not path.exists() or sha256_of(path) != entry["sha256"]:
            raise RestoreRefused(f"{entry['file']} is missing or does not match its sha256 in the manifest.")
        with gzip.open(path, "rt", encoding="utf-8") as file:
            lines = sum(1 for _ in file)
        if lines != entry["count"]:
            raise RestoreRefused(f"{entry['file']} has {lines} documents; the manifest says {entry['count']}.")
    return manifest


def restore_backup(client, folder, target, allow_production=False, replace=False):
    """Restore the backup in `folder` into the database named `target`. Returns {collection: count}.

    Refuses (RestoreRefused, before writing anything):
      - target "episode_three" unless allow_production (the --i-mean-production flag);
      - a target collection that already holds documents, unless replace (then it is dropped first);
      - a backup whose files do not match the manifest.
    """
    if not target:
        raise RestoreRefused("Name the target database explicitly.")
    if target == PRODUCTION_DB and not allow_production:
        raise RestoreRefused(f"Refusing to restore into the production database '{PRODUCTION_DB}'. "
                             "Pass --i-mean-production if that is really intended.")
    manifest = check_backup(folder)
    database = client[target]
    occupied = [name for name in manifest["collections"] if database[name].count_documents({}, limit=1)]
    if occupied and not replace:
        raise RestoreRefused(f"These collections in '{target}' already hold documents: {', '.join(occupied)}. "
                             "Pass --replace to drop them first.")
    restored = {}
    for name, entry in manifest["collections"].items():
        collection = database[name]
        if replace:
            collection.drop()
        batch = []
        for doc in read_documents(Path(folder) / entry["file"]):
            batch.append(doc)
            if len(batch) == BATCH:
                collection.insert_many(batch)
                batch = []
        if batch:
            collection.insert_many(batch)
        for index in entry["indexes"]:
            collection.create_index([tuple(key) for key in index["keys"]], name=index["name"], **index["options"])
        restored[name] = collection.count_documents({})
        if restored[name] != entry["count"]:
            raise RuntimeError(f"{name}: restored {restored[name]} documents, the backup has {entry['count']}.")
    return restored
