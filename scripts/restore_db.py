"""Restore a backup made by scripts.backup_db into a database you name (TASK 026). 0 AniList requests.

Run from the episode-three folder:
    python -m scripts.restore_db backups/2026-12-15 --target episode_three_restore
    python -m scripts.restore_db backups/2026-12-15 --target episode_three_restore --replace
    python -m scripts.restore_db backups/2026-12-15 --target episode_three --replace --i-mean-production

--target has no default on purpose. Restoring into the production database "episode_three" is refused
unless --i-mean-production is given. Collections that already hold documents are refused unless --replace
(which drops them first). Every file is checked against the manifest's sha256 and count before anything is written.
"""
import argparse
import sys

from episode_three import backup, db


def main():
    parser = argparse.ArgumentParser(description="Restore a backup folder into a named MongoDB database.")
    parser.add_argument("folder", help="a backup folder, e.g. backups/2026-12-15")
    parser.add_argument("--target", required=True, help="the database to restore into (no default)")
    parser.add_argument("--replace", action="store_true", help="drop target collections that already hold documents")
    parser.add_argument("--i-mean-production", action="store_true",
                        help=f"allow --target {backup.PRODUCTION_DB} (the production database)")
    args = parser.parse_args()
    sys.stdout.reconfigure(errors="backslashreplace")

    restored = backup.restore_backup(db.get_client(), args.folder, args.target,
                                     allow_production=args.i_mean_production, replace=args.replace)
    print(f"Restored into '{args.target}' (sha256 and counts checked first):")
    for name, count in restored.items():
        print(f"  {name:<26} {count:>9,} documents")
    print(f"Total: {len(restored)} collections, {sum(restored.values()):,} documents")


if __name__ == "__main__":
    try:
        main()
    except backup.RestoreRefused as error:
        print(f"\nRestore refused: {error}", file=sys.stderr)
        sys.exit(2)
    except Exception as error:
        print("\nRestore stopped: " + db.explain_error(error), file=sys.stderr)
        sys.exit(1)
