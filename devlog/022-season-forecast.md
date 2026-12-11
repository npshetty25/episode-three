# 022 — Season Forecast: the locked Model A on Fall 2026 (Phase 9, step 2)

- **Date:** 2026-12-11
- **Task:** TASK 022 from the instructor (spec v1.20 → v1.21). **31 AniList requests** (budget 81, hard cap 100); the second run used 0. The test split was not loaded.
- **Status:** Done, pending the author's screenshot of the Season Forecast page.

## Summary

`python -m scripts.forecast_season` lists the current season's shows, finds their episode dates, downloads the daily scores up to episode 4, builds Model A's features exactly as for training rows, and predicts each show's finale score with the model file the final evaluation tested (`model_a_v1.joblib`, checked against the lock; no refit). For shows that have already finished, the real finale score is fetched **after** the prediction and shown next to it, one show at a time. The forecast lives in its own collections, tagged `role: "forecast"`, and Model A's training code refuses such documents. The new dashboard page shows the table with the uncertainty from Model A's test.

## Files changed (one commit each)

| Commit | What |
|---|---|
| `dabd079` TASK 021: streamlit config | `.streamlit/config.toml`: no usage statistics, localhost only (asked for in the TASK 021 review) |
| `cf81c8a` forecast mode in collectors | `model_a_candidates.py` (eligibility statuses, forecast listing query, `assert_not_forecast`), `airing_markers.py` (forecast batches), guards in `features/model_a.py` and `models/data_a.py`, `tests/test_forecast_mode.py` |
| `53d0c47` forecast script + predictions | `episode_three/collect/season_forecast.py`, `scripts/forecast_season.py`, `tests/test_season_forecast.py` |
| `151bc8f` season forecast page | `app/pages/2_Season_Forecast.py`, `forecast.json` in `app_snapshot.py` / `export_app_snapshot.py`, Home link, app tests |
| this commit | `docs/SPEC.md` v1.21, this devlog |

## The run (Fall 2026)

| Stage | Requests (budget) | Result |
|---|---:|---|
| listing | 2 (4) | 64 shows listed, 40 eligible |
| markers | 7 (12) | 40 shows in 7 batches (airing shows: episodes 1-4, 12 per request) |
| w1 trends | 21 (50) | 40 shows in 5 batches (predicted 20) |
| features + prediction | 0 | **38 forecasts** (37 airing, 1 finished) |
| finale labels | 1 (15) | 1 finished show |
| **total** | **31 (hard cap 100)** | second run: 0 requests, nothing rewritten except the same values |

Excluded, by first reason: episodes_unknown 19 (18 airing shows with no planned episode count on AniList, 1 not started), duration_unknown 4, no_w1_records 2 (Cyberpunk: Edgerunners 2 and Fool Night, both released all at once), duration_short 1. No HTTP 429s, no retries.

Highest predicted finale: 86.1 STEEL BALL RUN JoJo's Bizarre Adventure 2nd - 3rd STAGE (ep3 86), 84.8 The Apothecary Diaries Season 3 (85), 81.7 The Ramparts of Ice Season 2 (81), 81.7 Blue Box Season 2 (81), 81.2 Aoashi Season 2 (80).
Lowest: 59.9 Magic Repo Man: Dumped by My Party, I'll Cash In With a Cute Support Fairy to Become the Strongest! (61), 59.8 #I'm Looking For a Zombie (60), 52.2 Welsh & Shedar (52), 52.1 HORROR COLLECTOR (52), 51.0 Dandivine (51).

Finished shows, per show: STEEL BALL RUN JoJo's Bizarre Adventure 2nd - 3rd STAGE, predicted 86.1, actual 87 (settled). No average is computed (ruling e).

## Verification

- `python -m pytest`: **345 passed, 1 deselected, 0 warnings** (314 before + 8 forecast-mode + 15 forecast + 8 app/snapshot).
- Forecast mode: RELEASING and FINISHED allowed, other statuses excluded; training mode unchanged (still `not_finished`); every other exclusion code kept.
- Separation: `build_all` and the Model A loader raise on `role: "forecast"`; no training/evaluation module names `forecast_candidates`, `forecast_trends` or `season_forecast`; the script's only non-forecast collection is `model_a_snapshots`, and only with `find`. In Atlas after the run: 64/64 forecast candidates and 40/40 forecast trend documents carry the role; 0 Fall 2026 documents in `model_a_candidates` or `model_a_features`.
- Locked model: the bundle must equal the lock (family, alpha, variant, fit rows); a mismatch raises before any request. Prediction plumbing tested with a stand-in model (ep3 score + predicted change).
- Dry run: 0 requests (tested with the network guard); seasons up to Summer 2026 refused.
- Page (AppTest, fixture): rows sorted by prediction; the status filter; the uncertainty text changes when the report's numbers change (so it is read, not typed); the no-forecast message; exclusions largest first; no averaging or error function and no numeric library in the page module.
- Real data: the page renders 38 rows with 0 exceptions.

## Failures and issues

1. **"first reason"** on the page tripped the banned-word test; reworded to "the earliest rule it fails".
2. **Exclusion table order:** the snapshot writer sorts JSON keys, so the counts arrived alphabetically. The page now sorts by count (tested).
3. **A docstring** in `model_a_candidates.py` named the forecast module and failed the separation grep; reworded rather than loosening the test.
4. **Correction to the TASK 021 report:** it quoted Model A's verdict as "(1.5215 vs 1.6908)". The committed report and the page say **1.5194 vs 1.6884**; the page was always right (it reads the snapshot), the report text was typed from memory.

## Decisions

- **Separate collections, plus the role tag** (ruling a's choice): the Model A feature build reads whole collections, so a tag alone would rely on every future query remembering a filter.
- **Season = the broadcast quarter in JST.** AniList's own season definition puts December in Winter; anime seasons, and the instructor's "today is in Fall 2026", are quarters.
- **`episode_4_not_aired`:** without M(4) the ep3 snapshot window is not closed yet. It is checked on every run, so a later run can still forecast such a show.
- **Prequel feature:** read from `model_a_snapshots` for the forecast shows' prequels only (label score and finale day), the same rule the training rows used. This reads labels of earlier shows, some of them from the test seasons, as a feature value; nothing is evaluated.
- **Settled labels only:** a finished show's actual score is shown when the trend records already switch from releasing to not releasing; otherwise "not settled yet".
- **Cover images** are exported but not shown, so the page stays fully offline.

## Teach Nirav

- **Using a locked model:** the forecast loads the exact file the final test scored and checks it against the lock before spending a request. So "typical error ±1.5 points" on the page honestly describes the model making these predictions.
- **Why no "live accuracy":** one finished show (86.1 predicted, 87 actual) is an anecdote, not evidence, and its label is days old. The project quotes only the pre-registered test, so the page shows the pair and computes nothing from it.
- **Keeping inference data out of training:** forecast shows live in their own collections, tagged `forecast`, and the code that builds or loads training data refuses them. A future retrain cannot pick them up by accident.

## Next

The author screenshots the Season Forecast page. Instructor questions: whether airing shows with no announced episode count (19 of 64) should stay excluded, and the prequel-feature reading of `model_a_snapshots`.
