# 023 — "Will It Be Dropped?": Model B on test users, the author's hold-out and the author's list (Phase 9, step 3)

- **Date:** 2026-12-11
- **Task:** TASK 023 from the instructor (spec v1.21 → v1.22). **32 AniList requests** (list sync 26, show refresh 6; budget sync 30 / anime 20, hard cap 50). The test split was loaded once, for display only.
- **Status:** Done, pending the author's 3 screenshots. One item is open: the Season Forecast wording tweak was named without its text.

## Summary

`python -m scripts.export_dropped_demo` re-syncs the author's AniList list, refreshes the stats of the shows the author is planning or watching, and runs the locked Model B (`model_b_v1`, no refit, threshold 0.2008) on three kinds of rows:
1. four Kaggle test users, one per history-size quarter, picked by a fixed rule;
2. the author's own hold-out (80% history → predict the 20%);
3. the author's planning/watching list, where airing shows use Model A's predicted finale as their score.

It writes the list predictions to Atlas and everything to `app_data/dropped_demo.json`. The new page shows each profile row by row, with banners and the importance chart. No metric is computed anywhere in this task.

## Files changed (one commit each)

| Commit | What |
|---|---|
| `b50ff9a` sync + anime refresh | `anilist_sync.py` (request hook, `list_changes`), `collect/model_b_anime.py` (`model_b_anime_current`, `prediction_show_ids`, `to_current_doc`), `tests/test_sync_refresh.py` |
| `e444067` demo export | `episode_three/models/demo_b.py`, `scripts/export_dropped_demo.py`, `app_snapshot.py` (`write_extra_file`, manifest keeps the demo file), allow-list now 3 scripts, `tests/test_dropped_demo.py` |
| `a8f8d1d` will-it-be-dropped page | `app/pages/3_Will_It_Be_Dropped.py`, `data.load(..., missing_message)`, Home link, demo fixture, AppTest per profile |
| `64d1845` about wording + config | About: Model A episode-count look-ahead; `.streamlit/config.toml` `[client] toolbarMode = "viewer"`; config test |
| this commit | `docs/SPEC.md` v1.22, this devlog |

## The run

| Step | Requests (cap) | Result |
|---|---:|---|
| dry run | 0 | sync due (last 1,485.7 h ago), ≤ 27 planned; refresh 252 shows, ≤ 7 planned; total 34 |
| list sync | 26 (30) | 12,735 entries; inserted 0, modified 0, deleted 0; **0 added, 0 removed, 0 status changes since 2026-10-10** |
| show refresh | 6 (20) | 253 of 253 shows into `model_b_anime_current`; 0 missing from `model_b_anime` |
| predict + write | 0 | 253 list predictions to Atlas; `dropped_demo.json` 193,591 B |
| **total** | **32 (hard cap 50)** | 0 HTTP 429s |

| Profile | Quarter | History | Rows | Dropped | Flagged |
|---|---|---:|---:|---:|---:|
| Test user A | Q1 (16-48) | 47 | 11 | 1 | 2 |
| Test user B | Q2 (48-92) | 53 | 13 | 0 | 0 |
| Test user C | Q3 (92-173) | 131 | 32 | 1 | 0 |
| Test user D | Q4 (173-724) | 252 | 63 | 2 | 0 |
| Author hold-out | outside range | 3,345 | 836 | 27 | 4 |
| Author list | outside range | 4,181 | 253 | (future) | 0 |

These counts are for the report only: the page shows rows, not totals, and no score is computed from them.

Author list by score source: forecast 30 (all airing), current community 30 (28 airing, 2 aired), none 193 (192 unaired, 1 aired with no score). Unaired 192, airing 58. Highest drop chance on the list: 10.8%, so nothing reaches the 20% flag line, which fits the author's 3.0% drop rate.

## Verification

- `python -m pytest`: **379 passed, 1 deselected, 0 warnings** (345 before + 5 sync/refresh + 15 demo export + 14 app page/config).
- Allow-list: exactly `final_a`, `final_b`, `export_dropped_demo` call `allow_test=True`.
- No metric: no sklearn metric import or call and no `.mean(` in the export script or `demo_b.py`; no averaging function or numeric library on the page.
- Demo users reproducible and one per quarter; the hold-out follows the training rule and its features never see target rows; every list row has a score source; dry run makes 0 requests (network guard).
- Page (AppTest, fixture): six profiles, each sorted by chance; the flag line changes when the report's numbers change (read, not typed); banners only on the author's views (2 on hold-out, 4 on my list); the importance caption names validation and the selection candidate; a missing demo file names its script.
- Real data (AppTest): all six profiles render with 0 exceptions (11 / 13 / 32 / 63 / 836 / 253 rows).

## Failures and issues

1. A test helper named `test_frame` was collected by pytest as a test (`PytestReturnNotNoneWarning`); renamed `users_frame`.
2. The snapshot-determinism test counted manifest entries; the fixture now adds the demo file, so the expectation includes it.
3. **The list has 253 rows; the v1.20 report said 252,** with no list change in between. Not traced yet; raised with the instructor.
4. **The Season Forecast wording tweak** was listed in the task without its text. It is not guessed; the page is unchanged and commit 4 is named "about wording + config" to say so.

## Decisions

- **`model_b_anime_current` instead of updating `model_b_anime`:** ruling e says the training data stays exactly as it is. Updating in place would change the stats behind the committed features.
- **The demo file is written by its own export,** and `export_app_snapshot` keeps its manifest entry while the file exists. So refreshing the other pages never needs the test split again.
- **The picker uses the task's labels** ("Nirav: hold-out", "Nirav: my list"); the rest of the page says "the author", like the other pages.
- **Flag line from the report:** `round(100 × threshold)`% and "1 in `round(1 / precision)`" (0.2008 → 20%, 0.3598 → 3).

## Teach Nirav

- **Re-using the test set for display is fine; re-using it to evaluate is not.** The test was a one-shot exam: the score is final. Showing a few test users' rows afterwards doesn't change that score, as long as nothing is measured, tuned or refitted on them. That's why the script computes no metric, and why the run is logged as "test loaded for display".
- **A fair demo uses a rule fixed in advance.** If you pick the users whose predictions look good, the demo lies. One user per quarter, drawn with seed 42, means anyone can re-run it and get the same four users.
- **How the two models connect.** For a show airing now, Model B needs the show's score, but the community score after a few episodes is immature. Model A predicts the finale score, so that prediction becomes Model B's score input ("forecast" in the Score used column).

## Next

- The author runs the checks, takes 3 screenshots (a test user, the hold-out, my list) and confirms there's no Deploy button and only a localhost URL.
- Instructor: the Season Forecast wording text; the 253 vs 252 difference.
