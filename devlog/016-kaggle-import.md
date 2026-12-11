# 016 — Kaggle sample imported as Model B training data (Phase 7, step 2)

- **Date:** 2026-12-11 (code started 2026-10-19, resumed after a break)
- **Task:** TASK 016 from the instructor (spec v1.14 → v1.15). **0 AniList requests.**
- **Status:** Done. 4,987 users, 813,739 entries in `mal_user_lists`; database 95 MB of 512.

## Summary

Every row of the 5,000-user Kaggle sample is kept only if its MAL id maps to exactly one AniList TV, non-adult anime. Users with fewer than 20 rows left are dropped. The users are split 70/15/15, and each user's entries are split into history (features) and target (what Model B predicts). Each stored entry has four fields only.

## Files changed (one commit each)

| Commit | What |
|---|---|
| `cd1b572` | `collect/kaggle_import.py`: classification, filters, user split, history/target, documents, funnel report; tests (2026-10-19) |
| `d01e636` | `scripts/import_kaggle_users.py` (2026-10-19) |
| `863138d` | **align with rulings:** the 350 MB check runs after every batch, so the import stops before writing more (it used to check only at the end); fake-collection tests for batches of 500, stale-user deletion and re-run idempotence |
| `3c15120` | `db_stats`: total = dataSize + indexSize (the run failed without it, see below) |
| `726b573` | `reports/model_b_data_funnel.md` |
| next | spec v1.15 + this devlog |

Checked against rulings a–h before running. Apart from the size check (g), the October code already matched: the reasons and their order, the ≥ 20 filter, the sorted-and-permuted user split with `default_rng(42)`, `n_target = max(1, floor(0.2n))` with `default_rng([42, user_id])`, the four entry keys, the document shape, batches of 500 + delete by `$nin`, the `split` index, and Nirav not stored.

## Funnel (850,801 rows, 5,000 users)

| Step | Removed | Left |
|---|---:|---:|
| bad_status_code | 0 | 850,801 |
| duplicate_pair | 0 | 850,801 |
| unmapped | 401 | 850,400 |
| ambiguous_mapping (MAL 32136) | 1 | 850,399 |
| format_unknown | 0 | 850,399 |
| format_not_tv (TV_SHORT 31,698, ONA 3,302, SPECIAL 98, OVA 7) | 35,105 | 815,294 |
| adult | 1,318 | 813,976 |
| users below 20 (13 users) | 237 | **813,739** |

Overall drop rate 7.71% (62,774 dropped of 813,739).

## Per split

| Split | Users | History | Target | Target drop rate | Entries/user min / median / max |
|---|---:|---:|---:|---:|---|
| train | 3,491 | 455,633 | 112,193 | 7.88% | 20 / 116 / 3,437 |
| validation | 748 | 99,491 | 24,501 | 6.44% | 20 / 110 / 1,873 |
| test | 748 | 97,843 | 24,078 | 7.37% | 20 / 114.5 / 904 |

Validation's lower drop rate (6.44% vs 7.88%) is ordinary variation between users. With 748 users, a few heavy droppers move the rate. Nothing was tuned to it.

## Storage

- dbStats (dataSize + indexSize): **32 MB before → 95 MB after**. The 32 MB already contains 500 users from the failed first run (check_db showed 26.7 MB before any run).
- `mal_user_lists`: 4,987 documents, 72.6 MB BSON = **89 B per entry** (estimate ~95 B), 8.4 MB on disk (compressed). Spot-checked: entries have exactly `anime_id, mal_id, status, role`; indexes `_id_`, `split_1`.
- The second run left the content identical, but on-disk storage rose from 14 to 26 MB. Rewriting the same documents makes WiredTiger allocate fresh space, and it reclaims that later. The quota counts dataSize, which stayed at 94 MB.

## Verification

1. `python -m scripts.check_db` → connected, round trip 228 ms.
2. `python -m pytest -q` → 238 passed before the fixes (1 deselected = the live-network test); `tests/test_kaggle_import.py` now has 21 tests, all passing, with no network.
3. `python -m scripts.import_kaggle_users` → the funnel above, 3,491 / 748 / 748.
4. Ran it again → identical counts; the report is byte-identical (`cmp`), and `git status` showed no report change.

## Failures and issues

- **First import run stopped with `KeyError: 'totalSize'`.** Cause: the shared Atlas tier's `dbStats` has no `totalSize`. The old code filtered it out silently, and the new per-batch check then indexed it. That happened after the first batch was written, so 500 users were written before it stopped. Fix: total = dataSize + indexSize, the same measure as `db.py` (plus a test). The second run upserted those 500 users again, and the content is identical. Status: fixed.

## Differences from TASK 015

- 815,294 rows after the format filter vs 815,295 in TASK 015. The 1 row is MAL 32136, which maps to two AniList entries. TASK 015 counted it as TV; ruling a now excludes it as ambiguous_mapping.
- **Adult (1,318 rows) is new.** TASK 015's comparison did not apply the adult filter to the sample. This is why the drop rate is 7.71% here vs 7.72%.
- Users: 4,987, as predicted.
- **Finding: Nirav is now above the training range.** Under AniList TV the largest user has 3,437 entries (4,434 under MAL TV). His 4,181 is above all 4,987 users. Spec v1.5's wording ("inside the range") is now wrong, and the Model Report has to say so.

## Decisions

- Kept "first row of a duplicate pair is kept" (there were 0 duplicates, so it changed nothing).
- The size check stops between batches rather than rolling back. A partial import is harmless because a re-run makes the collection whole again.

## Teach Nirav

1. **Split by user.** If one person's shows were in both training and testing, the model could memorise that person's habits ("this user drops a lot"), and test scores would look better than they will for a new person. Putting each user entirely in one split makes the test score honest.
2. **History vs target.** For each user we hide 20% of their shows (targets) and compute their features (drop rate, genres) only from the other 80% (history). If a target row were in the history, the model would be shown the answer.
3. **Data minimisation.** Episodes watched gives away the label: someone who dropped a show stopped partway through. If that column were stored, someone could accidentally use it as a feature someday. Because it is never stored, that mistake can't happen.

## Next

TASK 017: Nirav's features from `my_entries` under the same filter, then the Model B features and baselines.
