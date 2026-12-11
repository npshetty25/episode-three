# 021 — Dashboard skeleton: Home, Model Report, About & Credits (Phase 9, step 1)

- **Date:** 2026-12-11
- **Task:** TASK 021 from the instructor (spec v1.19 → v1.20). **0 AniList requests.** The test splits were not loaded; the app shows the committed test reports.
- **Status:** Done, pending the author's screenshots of the three pages.

## Summary

The dashboard now has three pages. All of them read a small JSON snapshot (`app_data/`) written by an export script, so the app itself never talks to MongoDB. Every result number on the pages comes from that snapshot, and both verdicts are shown plainly: Model A narrowly passes its pre-set bar (MAE 10.01% better than Baseline 1, against 10%), and Model B fails its bar (+0.025 ROC-AUC over Baseline 3, against +0.03). The Model Report also explains how the author's own list sits outside Model B's training range.

## Files changed (one commit each)

| Commit | What |
|---|---|
| `7fd1049` install streamlit | `requirements.txt`: streamlit 1.68.0 + 21 dependencies from `pip freeze`; no existing pin changed |
| `85f5820` snapshot export | `episode_three/app_snapshot.py` (pure view builders), `scripts/export_app_snapshot.py`, `tests/test_app_snapshot.py`, `.gitignore` (`app_data/`) |
| `f52ee7d` home + about pages | `app/data.py`, `app/Home.py`, `app/pages/9_About_and_Credits.py` |
| `ae065b6` model report page | `app/pages/1_Model_Report.py`; Home links to it |
| `d5100f4` app tests | `tests/test_app.py` (14 tests); `tests/conftest.py` allows loopback connections only |
| this commit | `docs/SPEC.md` v1.20, this devlog |

## The snapshot (ruling a)

`python -m scripts.export_app_snapshot` reads Atlas (`my_entries` and the latest `anilist_list` row in `sync_runs`) plus the committed reports, and writes:

| File | Bytes | Source |
|---|---:|---|
| `home.json` | 370 | Atlas `my_entries`, `sync_runs` |
| `model_a_report.json` | 3,520 | `reports/model_a_v1.json`, `reports/model_a_data_funnel.md`, lock commit `c3067c0` |
| `model_b_report.json` | 8,705 | `reports/model_b_v1.json`, `reports/model_b_data_funnel.md`, the Model B feature meta, the author's entries, lock commit `1ea8cd8` |
| `manifest.json` | 554 | export time and the list above |

Each file carries a `_meta` block with its source and export time. The JSON is written with sorted keys, so two exports of the same data differ only in the export time (tested). The folder is git-ignored. The author's list had 12,735 entries at the last sync (2026-10-10 14:09 UTC).

`app/data.py` is the only way pages read data: `st.cache_data` keyed by path and modification time (a new export is picked up without restarting), and if a file is missing the page shows the export command and stops. The `EPISODE_THREE_APP_DATA` environment variable moves the folder; the tests use it to point at a fixture.

## Pages

- **Home:** the pitch, both models in two plain sentences each with their test results and verdicts, the author's list status counts (Watching, Planning, Completed, Dropped, Paused, in that order), last sync, links to the other pages, and a note that Season Forecast, Will It Be Dropped? and My List are planned.
- **Model Report:** one tab per model. Test table with 95% CIs for every baseline and the model, the paired CI against the best baseline, a green PASS or red FAIL box, data funnel, sensitivity (Model A per season and by format/sequel; Model B by viewer volume), Model B's calibration chart, the pre-registration line (lock commit, test loaded once, and for Model B the recorded hash correction), and the author's profile disclosure (ruling d). MAE, ROC-AUC, PR-AUC and Brier get one plain line each.
- **About & Credits:** AniList API; Kaggle "Anime Recommendation Database 2020" by hernan4444 (CC0, scraped from MyAnimeList); "Not affiliated with or endorsed by AniList or MyAnimeList."; what the project is and is not; limitations; eight design decisions from §17.

The two sentences "Model A is never worse" (per season) and "Model B beats Baseline 3 in every group" are computed from the snapshot, not typed in, so they cannot go stale.

## Verification

- `python -m pytest`: **314 passed, 1 deselected, 0 warnings** (296 before + 4 snapshot + 14 app tests).
- App tests (AppTest, offline, fixture snapshot): every page runs with no exception; Home shows the fixture counts (Planning 1, Completed 3, Dropped 1); the Model Report has exactly one PASS (Model A) and one FAIL (Model B); About shows the non-affiliation line; every page shows the export command when the snapshot is missing; no module under `app/` imports pymongo, `episode_three.db` or dotenv, or mentions `MONGODB_URI`; no banned phrase on any rendered page; no decimal number typed into any string in `app/`.
- The claims in the sensitivity text were checked against the snapshot before being computed: Model A's MAE is below Baseline 1's in all 7 test seasons, and Model B's ROC-AUC is above Baseline 3's in all 4 quarters and the top 1%.
- The author runs `streamlit run app/Home.py` and screenshots each page (pending).

## Failures and issues

1. **AppTest could not find the Model Report page** while Home linked to it before it existed (`StreamlitPageNotFoundError`). The link was removed in the home commit and added back with the page.
2. **The offline network guard broke AppTest.** On Windows, asyncio builds its internal "wake up" socket pair by connecting to 127.0.0.1, which the guard refused. The guard now allows loopback addresses (127.0.0.1, ::1) only; every other connection is still refused, so offline tests still cannot reach AniList or Atlas.
3. **The first database-import test was too broad:** it searched for "MONGODB" and matched the docstring that says the app *never* connects to MongoDB. It now looks for `MONGODB_URI`, the variable `db.py` actually reads.
4. **The hard-coded-number test caught "0.5 would be a coin flip"** on Home. That is a definition (what random ranking scores), not a result, so that one phrase is exempt.
5. Earlier drafts typed accuracy numbers into Home and About, and used "His list"; both were changed to read from the snapshot and say "the author's list".

## Decisions

- **Export, then display.** The app never imports the database code. That keeps secrets out of the app, makes the pages fast and repeatable, and lets the dashboard be deployed later as a snapshot (§11 phase 12, risk 15).
- **Tests read the rendered page,** not only the source, so the wording test sees what a recruiter sees, including numbers filled in from the data.
- **Page numbering** `1_` and `9_` leaves room for Season Forecast, Will It Be Dropped? and My List.
- **Not added (outside ruling d):** spec §7 (v1.5) also asks the Model Report to give the MAL-typed count of the author's list (4,674 to 4,791). Ruling d does not mention it, so it is raised with the instructor, not guessed.

## Teach Nirav

- **Separating data export from the app.** One script talks to the database and writes plain files; the app only reads those files. If the database is down, the app still works; if someone reads the app's code, they find no connection string. A test enforces it.
- **Honest reporting in the UI.** The page shows the FAIL in red with the margin and says the bar was not moved. No number is typed by hand: if the report changes, the page changes. Caveats about the author's own profile sit next to the results, not in a footnote.
- **Testing a UI with AppTest.** AppTest runs a page's script without a browser and lets the test read what it drew: metrics, tables, alert boxes. With a fixture snapshot in a temporary folder, the tests are fast, offline and repeatable.

## Next

The author screenshots the three pages and confirms the app works offline. Then the remaining pages: Season Forecast (Model A), Will It Be Dropped? (Model B, Kaggle test users + the author's tab), My List (optional).
