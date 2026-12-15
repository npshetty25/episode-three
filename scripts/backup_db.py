"""Back up every collection of the project database to backups/<UTC date>/ (TASK 026). 0 AniList requests.

Run from the episode-three folder:
    python -m scripts.backup_db                     # the episode_three database
    python -m scripts.backup_db --database episode_three_test

Each collection becomes <collection>.json.gz (canonical Extended JSON, one document per line), and
manifest.json records the counts and sha256 values. backups/ is git-ignored: it holds personal data.
Restore with:  python -m scripts.restore_db backups/<date> --target <database>
"""
import argparse
import sys

from episode_three import backup, config, db


def main():
    parser = argparse.ArgumentParser(description="Back up a MongoDB database to backups/<UTC date>/.")
    parser.add_argument("--database", default=config.MONGODB_DB, help=f"database to back up (default: {config.MONGODB_DB})")
    args = parser.parse_args()
    sys.stdout.reconfigure(errors="backslashreplace")

    manifest = backup.backup_database(db.get_client()[args.database])
    print(f"Backed up database '{manifest['database']}' at {manifest['created_at']}:")
    total = 0
    for name, entry in manifest["collections"].items():
        total += entry["bytes"]
        print(f"  {name:<26} {entry['count']:>9,} documents  {entry['bytes'] / 1024:>9,.1f} KB")
    files = len(manifest["collections"]) + 1
    print(f"Total: {len(manifest['collections'])} collections, "
          f"{sum(e['count'] for e in manifest['collections'].values()):,} documents, {total / 1024 / 1024:.2f} MB compressed")
    print(f"Written: {manifest['folder']} ({files} files incl. {backup.MANIFEST})")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("\nBackup stopped: " + db.explain_error(error), file=sys.stderr)
        sys.exit(1)
