# 026: README wording rulings, backups, small cleanups (Phase 9)

Date: 2026-12-15. AniList requests: **0**. Spec: v1.26.

## Summary

Four README wording rulings (two of them generated from the report), a pymongo-only backup and restore, the ±60 s burst window for the origin rule, and short labels on the importance chart. **Blocked:** Atlas could not be reached from this machine during the task. The SSL handshake was refused (`TLSV1_ALERT_INTERNAL_ERROR`), which is what Atlas does when the current IP is not on the Network Access list. So the real backup, the live round-trip test, the origin-change check against the stored list and the snapshot re-export are left for the author's acceptance run.

## Files and commits

| Commit | What |
|---|---|
| `db75dd7` TASK 026: README wording | `scripts/render_readme_results.py` (`bar_note`, `calibration_sentence`), `README.md`, `tests/test_readme.py` |
| `acb55a3` TASK 026: backup + restore | `episode_three/backup.py`, `scripts/backup_db.py`, `scripts/restore_db.py`, `tests/test_backup.py`, `.gitignore` (`backups/`), README "Run it locally" |
| `ced5f53` TASK 026: burst window | `episode_three/anilist_sync.py` (`entry_origins`, `origin_changes`), `scripts/sync_anilist.py`, `tests/test_anilist_sync.py` |
| `6eb5542` TASK 026: chart labels (snapshots pending Atlas) | `app/pages/3_Will_It_Be_Dropped.py`, `tests/test_app.py` |
| TASK 026: spec v1.26 + devlog | `docs/SPEC.md`, this file |

## The generated README lines

- Ruling 2: "The bar was judged on the point estimate, as decided before testing; the interval (+0.020 to +0.031) doesn't rule out a true gain of 0.03." The wording flips to "rules out" if the interval's top is below the bar (tested).
- Ruling 3: "Calibration on test: in every tenth of the test rows, sorted by prediction, the mean predicted probability was within 0.02 of the observed drop rate (largest gap: top tenth, 0.339 vs 0.356)." The largest gap is 0.0178, rounded **up** to 0.02. `round(gap * 100, 9)` comes before `ceil`, so a gap of exactly 0.03 stays 0.03 and does not become 0.04 through float noise (tested).

## Backup format

`backups/<UTC date>/<collection>.json.gz`: one canonical Extended JSON document per line, sorted by `_id`. gzip is written with `mtime=0`, so the same data gives the same sha256. `manifest.json` holds the count, sha256, bytes and indexes (except `_id_`) for each collection. Everything is written into `.<date>.partial` and renamed at the end, so a failed run never leaves a half-written folder under the date's name.

Restore checks, before anything is written:
- The target database is named.
- The target is not `episode_three`, unless `--i-mean-production` is given.
- The manifest exists, and every file's sha256 and line count match it.
- No target collection already holds documents, unless `--replace` is given (then it is dropped first).

After inserting, it recreates the indexes and checks the counts again.

## Burst window

`entry_origins` sorts the timestamps once and counts each entry's neighbours in `[t − 60, t + 60]` with `bisect_left` / `bisect_right`. The count includes the entry itself, matching the old rule, where "50 share the minute" included the entry. New tests:
- 50 entries from 12:59:35 to 13:00:24 (split 25 + 25 by the clock minute, so the old rule missed both halves) are all "mal_import".
- 49 entries are not an import, and 50 are.
- An entry 61 s after a burst's last entry is "anilist". So is one whose window reaches only 10 burst entries.
- 12,735 entries in reverse order keep their order.

Consequence, written down in the spec: an entry added within 60 s of a whole burst counts as part of it. Nothing can tell the two apart.

## Verification

- `python -m pytest -q`: `439 passed, 2 deselected in 354.46s`, exit code 0. The 2 deselected are the live tests: the existing sync test and the new backup round-trip.
- `python -m scripts.render_readme_results`, run twice: "changed", then "no change".
- The backup tests round-trip ObjectId, Int64 vs int, Decimal128, millisecond UTC dates, None, nesting and non-ASCII text exactly through the fake database. They also check that nothing is touched before a refusal.
- **Not run (Atlas unreachable):** `scripts.backup_db`, `pytest -m live`, the origin-change check, and the snapshot re-export.

## Failures and issues

- Atlas unreachable (see the summary). `python -m scripts.check_db` gives the same message: "Could not reach Atlas within 10 seconds… is your current IP on the allowlist?"
- **Snapshots not re-exported.** Both exports read Atlas. The chart labels live in the page, so a re-export would only change the timestamps in `app_data/` and `public_data/`. It is still worth running once Atlas is back.
- The app tests took 140 s alone, and the full suite took 354 s, against about 80 s earlier today. Same tests, the machine was busy; nothing failed.

## Decisions

- Backup logic in `episode_three/backup.py`, with thin scripts on top, so it is testable without a database.
- One document per line (JSON Lines) instead of one big JSON array, so a large collection is streamed and never held in memory.
- `--replace` is separate from `--i-mean-production`. Restoring into an empty test database needs neither flag; overwriting production needs both.
- Short labels and the full names live in the page (`INPUTS`), not in the snapshot: they are display text. The table under the chart is the accessible version of the tooltip.
- The sync reports `origin_changes` (stored vs fresh origin, per entry) and stores it in `sync_runs.counts`.

## Teach Nirav

- **Canonical Extended JSON:** plain JSON has no date type and only one number type. `{"$date": ...}` and `{"$numberLong": "12735"}` keep the exact BSON types, so a restored document equals the original. A backup you can't restore exactly is not a backup.
- **Sliding window vs clock minute:** "same minute" is like asking whether two people were born the same day. Two people born 5 minutes apart on either side of midnight fail that test. "Within 60 s of each other" has no boundary to fall across.
- **Refuse before writing:** every check happens before the first insert, so a refused restore leaves the database exactly as it was.

## Addendum (2026-12-16): origin check without AniList requests

Atlas was still unreachable on 2026-12-16. Added `python -m scripts.sync_anilist --check-origins`. It recomputes every stored entry's origin from its stored `created_at` with the current rule, then prints how many would change and the first 20 `_id`s. It uses 0 AniList requests and does not depend on the 24-hour skip. Test: a stored 50-entry burst straddling a minute boundary, which the old rule saved as "anilist", is reported; once corrected, nothing is reported. pytest: `440 passed, 2 deselected in 155.27s`, exit code 0.

## Addendum (2026-12-16): Atlas reachable again; the blocked checks

The author added the current IP to Atlas Network Access. All of the following used 0 AniList requests.
- `python -m scripts.backup_db`: 14 collections, 42,943 documents, **8.07 MB compressed, 15 files** (14 `.json.gz` + `manifest.json`) in `backups/2026-12-16/`. Largest: `mal_user_lists` 5.0 MB, `titles` 1.4 MB. `git status` is clean (git-ignored).
- `python -m pytest -m live -q tests/test_backup.py`: `1 passed, 8 deselected`, exit code 0.
- A full restore of the real backup into a scratch database `episode_three_restore_check`: every collection's documents (compared in full, sorted by `_id`) and index names were **identical** to `episode_three`. 0 collections differed. The scratch database was then dropped.
- `restore_db ... --target episode_three` without the flag: "Restore refused: …", exit code 2.
- `python -m scripts.sync_anilist --check-origins`: 12,735 stored entries, **0 would change**. The ±60 s rule agrees with the minute rule on the real list, as expected: both imports were created inside single minutes.
- Snapshots: `export_app_snapshot` and `export_app_snapshot --public` re-exported. Only `exported_at` changed in every file (checked field by field), and the sizes were identical. Committed as `bfe9803 TASK 026: snapshots`. `export_dropped_demo` was **not** re-run: it re-syncs and refreshes through AniList (up to 50 requests), and the labels live in the page, so it would change nothing the chart shows.

## Addendum (2026-12-16): the author's sync (closes TASK 026)

The author ran `python -m scripts.sync_anilist` on 2026-12-16 with the normal 24-hour rule:
- **26 AniList requests** (budget 30).
- Entries: 12,735, all unchanged (0 inserted, 0 modified, 0 deleted).
- Titles: 10,950 modified (AniList's daily score and popularity changes), 1,785 unchanged.
- Origin: mal_import 12,735.
- **"Origin changes vs the stored entries: 0"**: the same answer as `--check-origins`, now from a real sync.

## Next

TASK 027: final release (label fix, demo GIF, release checklist, v1.0 tag).
