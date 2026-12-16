# Episode Three: Project Spec v1.27 (2026-12-16)

> Written by the instructor; saved here verbatim by TASK 002. Changes to the plan go into a new spec version with a changelog entry, not silent edits.

## Changelog

**v1.27 (2026-12-16)**, TASK 027 (final release; **0 AniList requests** by the developer). **v1.0 released.**
1. **TASK 026 sync result.** The author's `sync_anilist` on 2026-12-16 used 26 AniList requests. Entries: 12,735, all unchanged (0 inserted / modified / deleted). Titles: 10,950 modified (daily score and popularity changes), 1,785 unchanged. Origin: mal_import 12,735. "Origin changes vs the stored entries: 0", matching the 0-request `sync_anilist --check-origins`.
2. **Label fix.** `drop_share_n` (AniList's COMPLETED + DROPPED count for the show) is labelled "Finished+dropped count". It is not one of the 10 inputs on the importance chart, so the chart is unchanged. The snapshots were re-exported; only `exported_at` and `last_synced_at` changed.
3. **Release check.** `python -m scripts.release_check` prints PASS/FAIL for: secret scan 0 secrets; README render "no change"; `public_data/` with 0 Kaggle user rows and a public manifest; every README link to a repo file exists; LICENSE is the exact MIT text; both test locks are ancestors of their results commits; pytest exit code 0; git status clean (checked last). Exit code 1 if any item fails.
4. **README demo and app link.** Live app: https://episode-three.streamlit.app/ (replaces `<APP_URL>`; `test_readme_shape` checks it). A generated DEMO block under the pitch shows `docs/img/demo.gif` with alt text, and a one-line note if the file is missing. The author's recording was reduced to 960 px wide (9.25 MB, limit 10 MB). It runs 65.6 s (target about 30 s) and shows Home → Model Report → Season Forecast → Will It Be Dropped? (author view) → About and Credits; the alt text follows it.
5. **Handoff.** `docs/INSTRUCTOR_HANDOFF.md` describes the final state: phases done, where the results live, and how to resume (re-add the IP, resume a paused cluster, back up and restore, refresh, run the release check, never reuse the v1 test sets).
6. **v1.0.** The annotated tag `v1.0` ("Episode Three v1.0") goes on the release commit after the author confirms the cloud app works. Phase 12 is done. The limitations list is unchanged.

**v1.26 (2026-12-15)**, TASK 026 (README wording rulings, backups, small cleanups; **0 AniList requests**). From now on every report shows pytest's own final line and its exit code (no piping through tail or head).
1. **README wording.** (1) "What we didn't find in existing tools (as far as our research went):" replaces "New here, as far as our research found:". (2) After Model B's FAIL line, generated from the report: "The bar was judged on the point estimate, as decided before testing; the interval (+0.020 to +0.031) doesn't rule out a true gain of 0.03." (it says "rules out" if the interval's top is below the bar). (3) The calibration sentence is generated: "in every tenth, the mean predicted probability was within <largest gap, rounded up to 0.01> of the observed drop rate (largest gap: <tenth>, <predicted> vs <observed>)"; today 0.02, top tenth, 0.339 vs 0.356. (4) Section title "How this was built (from the author)".
2. **Backups (§16 risk 6, no new tools).** `python -m scripts.backup_db` writes every collection of `episode_three` to `backups/<UTC date>/<collection>.json.gz` (bson.json_util canonical Extended JSON, one document per line, sorted by `_id`; `backups/` is git-ignored) and `manifest.json` (per collection: count, sha256, bytes, indexes). `python -m scripts.restore_db <folder> --target <database>`: `--target` has no default; `episode_three` is refused without `--i-mean-production`; collections that already hold documents are refused without `--replace`; every file's sha256 and count are checked before anything is written. The README's "Run it locally" notes the 30-day Atlas pause and these two commands. This replaces the planned `mongodump` (MongoDB Database Tools) in §16.
3. **Burst rule (v1.6 ruling 7, done).** An entry is "mal_import" if ≥ `IMPORT_BURST_MIN_ENTRIES` (50) entries, itself included, have `createdAt` within ±`IMPORT_BURST_WINDOW_SECONDS` (60) of its own (sorted timestamps + bisect); a missing `createdAt` is still "mal_import". Consequence: an entry added within 60 s of a whole burst counts as part of it. The sync now prints how many stored entries changed origin.
4. **Importance chart labels.** Short labels (≤ 22 characters, e.g. "Viewer genre drop rate", "Show drop rate (train)") on the chart, with a table under it giving each input's full name and importance. The labels live in the page, not in the snapshots.

**v1.25 (2026-12-15)**, TASK 025 (README, recruiter-first; **0 AniList requests**). Builds on the 2026-12-11 decisions: public repo, public Streamlit app, an open account of how the project was built.
1. **Ruling a: structure.** `README.md` (166 lines, limit about 250): title, pitch, live-app placeholder `<APP_URL>` and "Built with"; In 30 seconds; what exists vs what is new (§1 wording); screenshots; one Mermaid architecture diagram; how each model works; one results table per model (all baselines, test metric with 95% CI, paired CI vs the best baseline, PASS/FAIL vs the pre-set bar); how the evaluation was kept honest (with the lock and results commits); limitations; design decisions (§17 and the rulings); how this was built (the agreed text); run it locally; credits and data terms; license. This replaces the §13 outline and results-table template.
2. **Ruling b: numbers are generated.** `python -m scripts.render_readme_results` rewrites four marked blocks: SUMMARY (the "In 30 seconds" figures) and RESULTS from `reports/model_a_v1.json` / `model_b_v1.json`; EVIDENCE from git (the commits that added each test lock and each report, and whether the lock is an ancestor of the results: Model A `c3067c0` → `b1913b0`, Model B `1ea8cd8` → `f06d38c`); SCREENSHOTS from `docs/img/season-forecast.png`, `will-it-be-dropped.png` and `model-report.png` (a note until all three exist). A second run changes nothing. `tests/test_readme.py` fails if the README differs from a fresh render. Screenshot files use hyphens because the separation guard allows no non-forecast script to name the forecast module.
3. **Ruling c: wording.** The app's banned-phrase list (§1) also runs on `README.md`; the only mention of endorsement is the non-affiliation line.
4. **Ruling d: license.** `LICENSE`: the standard MIT text, copyright `npshetty25` (the git author name). The README states that the data is not covered.

**v1.24 (2026-12-11)**, TASK 024 fix-up (pre-publication cleanup; **0 AniList requests**; no commit rewritten).
1. **Git history is kept** (decision 2026-12-11). The commit hashes are the evidence that each test lock was committed before its results (Model A `c3067c0`, Model B `1ea8cd8`); rewriting history would change every hash after the rewrite point. The root commit stays `5546a99`. Consequence: the author's university email stays on the existing commits; **future commits use the GitHub noreply address** (set by the author in git config).
2. **IP addresses redacted in current files only.** No home IP was in any current file (devlogs 001 and 005 mention the Atlas access list but contain no address). Devlog 006 held three non-home addresses: the ISP's DNS-block address (now "<ISP block address, redacted>") and two CloudFront addresses ("<CloudFront address, redacted>"). `tests/test_no_ip_addresses.py` allows no IPv4 address (full, or partial like "a.b.c.x") in tracked text files except 0.0.0.0, 127.0.0.1, 8.8.8.8 (Google Public DNS, advice in `db.py`'s error message) and the RFC 5737 documentation ranges.
3. **Kaggle ids:** a real sampled Kaggle user id in a `demo_b.py` docstring example was replaced by the made-up `mal_user:12345` (not in the sample). A test checks every tracked file against the 5,000 sampled ids in the forms this project writes them (`mal_user:N`, `user_id N`, `Kaggle user N`); it skips where the git-ignored sample is absent.
4. **`server.address` moved to the user-level config.** The project `.streamlit/config.toml` keeps `gatherUsageStats = false` and `toolbarMode = "viewer"` and no longer sets `server.address` (Cloud reads the repo-root config, and binding to localhost could stop the deployed app loading). Locally the author keeps the app private with `%USERPROFILE%\.streamlit\config.toml` = `[server]` / `address = "localhost"` (never committed).
5. **Kept on purpose:** the author's name, the AniList username, the devlogs, the spec's teaching sections, and the author's list in `public_data/`.
6. **README (written in TASK 025)** will state openly how the project was built: Claude Code wrote the code under Nirav's direction, decisions were made with an AI instructor, and Nirav ran every acceptance check.

**v1.23 (2026-12-11)**, TASK 024 (secret scan, public snapshot, deployment prep; **0 AniList requests**). Decisions (Nirav, 2026-12-11): the dashboard is deployed as a **public Streamlit Community Cloud app**, and the repo `npshetty25/episode-three` becomes **public after a clean secret scan**. Cloud starts apps from the repo root, uses the dependency file in the entrypoint's directory first, supports only Python versions still receiving security updates (default 3.12; chosen in the deploy dialog), and overrides some config (it forces `browser.gatherUsageStats = true`).
1. **Ruling a: secret scan before anything is published.** `python -m scripts.secret_scan` (plain git, no new tool): every added line of `git log -p --all --full-history` is searched for connection strings, password / secret / token / key assignments and known token formats; `.env` must never have been committed (`git log --all --full-history -- .env`); and the real values from the local `.env` (database password, user, cluster host, whole connection string) are searched literally (plain and URL-encoded) in every patch and commit message. Hits are printed with commit, file and line, values masked; exit 1 on any secret. **Result: 171 commits, .env never committed, 18 hits, all references (placeholders, code, the scanner's own test fixtures), the real password / user / host in 0 commits: 0 secrets found.** The two chat exposures recorded in devlog 001 never reached git, and that password was rotated twice.
2. **Ruling b: public snapshot.** `python -m scripts.export_app_snapshot --public` writes **`public_data/` (committed)**: home, both model reports (with their funnels), the season forecast, and `dropped_demo.json` reduced to the author's hold-out, planning & watching list and the importance chart (read from `app_data/`; the test split is not loaded again). Every Kaggle test-user row (`test_users`, and `selection_rule`, which only describes them) is left out, since MAL-scraped user-level data is never published (§4.6). The export refuses to write if any file would contain a test user or a Kaggle user marker (`mal_user`, `user_key`, `Test user`, `test_users`). Its manifest says `"public": true` (local: `false`). Result: 6 files, 206,782 B, **0 Kaggle user rows**.
3. **Ruling c: which folder.** The app reads `app_data/` when its manifest exists (local), otherwise `public_data/` (the deployed app; `app_data/` is git-ignored). In public mode "Will It Be Dropped?" replaces the test-user profiles with: "Demo viewers from the anonymous Kaggle test set are shown only in the local version: that data was collected from MyAnimeList, and its per-user rows are not republished." The "data as of" line says "the public snapshot".
4. **Ruling d: `app/requirements.txt`** next to the entrypoint, with only what the app needs: streamlit 1.68.0, pandas 3.0.6, pyarrow 25.0.1 (the venv's versions). A test parses every module under `app/` and fails if a third-party import is missing from it, and checks that the pins equal the installed versions.
5. **Ruling e: nothing else changes.** Models, reports and test locks are untouched; `public_data/` holds JSON only (tested), no model file.

**v1.22 amendment (2026-12-11)**, TASK 023 fix-up (0 AniList requests); items 4, 9 and 10 below are superseded where they differ:
- **252 vs 253 traced.** A genuine AniList data change, not a filter bug: between the `model_b_anime` collection (TASK 016) and today's list sync, AniList changed the format of 5 planned shows. anilist:186057, 195703 and 209895 had no format and are now TV (in); anilist:202503 and 203275 were TV and are now ONA (out). Net +1. The saved v1.20 rows (`data/processed/nirav_features_v1.parquet`, 252) and today's 253 differ by exactly these 5 ids. Airing 59 → 58: anilist:185874 (BLEACH: Thousand-Year Blood War - The Calamity) finished. Training data unchanged (`model_b_anime` still holds the old formats).
- **Bug fixed on the way:** `export_app_snapshot` counted the author's prediction rows with the training documents only, so after the refresh it would report 250 while the page shows 253. Both exports now build the show documents with one function, `demo_b.author_shows` (training documents, refreshed ones for the prediction shows); the snapshot counts 253 / airing 58 / history 4,181 (126 dropped). Tested.
- **Wording:** the Season Forecast caption reads "A few finished shows prove nothing either way, so they are not summarised; the model's quality is the test result above." Picker labels: "Author: finished shows (hold-out)" and "Author: planning & watching list". The list view adds "The author drops about 3% of the shows they finish or drop, so no show here reaches the 20% flag line; the order of the list still shows which shows are likeliest to be dropped." (3% = history_dropped / history_entries and 20% = the locked threshold, both read from the report; "they" replaces the task's "he", per the wording rules in §1; if a row is ever flagged, "few shows here reach" replaces "no show here reaches").

**v1.22 (2026-12-11)**, TASK 023 ("Will It Be Dropped?" page: Model B on four test users, the author's hold-out and the author's list; **32 AniList requests**: list sync 26, show refresh 6; budget sync 30 / anime 20, hard cap 50). Also: the About page discloses Model A's episode-count look-ahead, and `toolbarMode = "viewer"` hides Streamlit's Deploy button.
1. **Ruling a: display-only use of the test split.** `scripts/export_dropped_demo.py` is the third and last module allowed to call `load_model_b(allow_test=True)` (with `final_a` / `final_b`; the allow-list test names all three, with a comment). It computes **no metric of any kind** (no sklearn metric import or call and no `.mean(` in the script or `models/demo_b.py`; the page has no averaging function or numeric library, tested), does not refit, and uses the locked threshold (0.200832). The run is recorded in `sync_runs` (`_id` `dropped_demo:<UTC time>`) with `test_loaded_for_display: true` and a note. The test split's quartile edges are checked against the committed report before anything is built (§7).
2. **Ruling b: four demo users by a pre-fixed rule.** Test users are put in quarters by n_history (`pd.qcut`, edges 16 / 48 / 92 / 173 / 724, the report's), and one user per quarter is drawn with `numpy.random.default_rng(42)` (one generator, Q1 to Q4) from the quarter's ids sorted by Kaggle number. Shown as "Test user A-D" with no Kaggle id; the page states the rule. Rows: title, drop chance, flagged (>= 0.2008) yes/no, what happened, sorted by chance. Result: A Q1, 47 history entries, 11 rows; B Q2, 53, 13; C Q3, 131, 32; D Q4, 252, 63 (tested reproducible, one per quarter) (§8).
3. **Ruling c: the author's hold-out.** The author's 4,181 labelled AniList TV entries are split 80/20 by the training rule (`split_history_target`, `default_rng([42, 0])`, target count `max(1, floor(0.2 n))`): **836 targets (27 dropped)**, user features from the **3,345** history entries only (n_history capped at the training maximum), tested so features never see target rows. Shown per row; no metric.
4. **Ruling d: the author's list.** PLANNING and CURRENT TV shows (non-adult), features from the full history (capped). Airing shows with a Fall 2026 forecast get Model A's predicted finale as `average_score`; each row records its `score_source`: **forecast 30, current community 30 (28 airing), none 193**; **192 unaired**, 58 airing; **253 rows** (the v1.20 Model B report counted 252 with no list change since; the one-row difference is not traced yet). 3 history shows have no show data and are left out; 0 prediction shows are missing.
5. **Ruling e: refresh before predicting.** The list was re-synced (26 requests; the 24 h rule applies; 12,735 entries; **0 added, 0 removed, 0 status changes** since the 2026-10-10 sync). The 253 prediction shows were re-fetched (6 requests) into a **new collection `model_b_anime_current`** (`role: "inference"`, `fetched_at`; job `model_b_anime_current` in `sync_runs`, also under the 24 h rule), so `model_b_anime`, the training input, stays exactly as it is; 0 prediction shows were missing from `model_b_anime`. Why a separate collection: updating `model_b_anime` in place would change the stats behind the committed training features (§5).
6. **Ruling f: banners** on the author's views: outside the training range (4,181 vs 2,750, capped) and the bulk MyAnimeList import on both; on "my list" also unaired shows (ranked only about as well as the viewer's own drop rate; ROC-AUC numbers read from the report) and airing shows (drop shares still forming).
7. **Ruling g: importance chart** from `reports/model_b_selection_v1.json` `importance_chosen_validation`, not recomputed, labelled "validation set (Phase 8 model selection)" and "selection candidate: random forest (max_features 0.33, min_samples_leaf 100), fitted on train only"; 10 inputs.
8. **Ruling h: writes.** The 253 list predictions go to Atlas `predictions` (model "B", model_version "model_b_v1", label "drop_probability", `_id` `model_b_v1:<title_id>:<inputs digest>`, `created_at` on insert, plus role, score_source, unaired, model_sha256). Test-user and hold-out rows go only to `app_data/dropped_demo.json` (git-ignored, 193,591 B; no Kaggle id in the file); its manifest entry survives a later `export_app_snapshot`.
9. **Page.** `app/pages/3_Will_It_Be_Dropped.py`: profile picker (Test user A-D, Nirav: hold-out, Nirav: my list), rows table, the flag line read from the report ("shows at or above 20% are flagged; about 1 in 3 flagged shows was really dropped on test"), the selection rule, banners, a score-source legend, the importance chart, data as of. On the real data 0 of the author's 253 list rows reach the flag line (highest 10.8%), consistent with the author's 3.0% drop rate.
10. **Not done:** "the Season Forecast wording tweak" was named in the task without its text; the page is unchanged until the wording is given.

**v1.21 (2026-12-11)**, TASK 022 (Season Forecast: the locked Model A v1 on Fall 2026; **31 AniList requests**; test split not loaded). Also from TASK 021's review: `.streamlit/config.toml` turns off Streamlit's usage statistics and serves the app on localhost only.
1. **Ruling a: season and separation.** `python -m scripts.forecast_season [--dry-run] [--season S --year Y]`; the default season is the **broadcast quarter of today's JST date** (Jan-Mar Winter, Apr-Jun Spring, Jul-Sep Summer, Oct-Dec Fall; 2026-12-11 is Fall 2026). Seasons inside Model A's data (up to Summer 2026) are refused. The collectors gained a forecast mode (eligibility statuses, a listing query with cover and next episode, marker batches); the forecast's data goes to **separate collections** `forecast_candidates` and `forecast_trends`, and every document carries `role: "forecast"`. Why separate collections instead of a role in `model_a_candidates`: the Model A feature build reads every document of `model_a_candidates` and `score_trends`, and a 2026 show would land in the test split; with separate collections no training code can even see them. Guards: `model_a.build_all` and `data_a.load_documents` / `to_frames` raise `ForecastDataInTraining` on any `role: "forecast"` document; no training or evaluation module names the forecast collections; the script only reads `model_a_snapshots` (tested). After the run: 0 Fall 2026 documents in `model_a_candidates` and `model_a_features` (§5, §7).
2. **Ruling b: eligibility** = Model A's rules with RELEASING and FINISHED allowed (other statuses: `not_airing_or_finished`); same exclusion codes; popularity >= 2,000 at the ep3 snapshot; floored ep3 window (K = 3). One forecast-only rule: **`episode_4_not_aired`** (M(4) after today), because the ep3 snapshot is taken before M(4). Airing shows ask the airing schedule for episodes 1-4 only (12 shows per request); finished shows also for the finale N (§7).
3. **Ruling c: the locked model.** `artifacts/models/model_a_v1.joblib` is loaded as saved by the final evaluation and checked against `reports/model_a_test_lock.json` (ridge, alpha 100, popularity variant raw, fit on train + validation) before any request; its sha256 (146d294ce460...) is stored with every prediction. No refit; the test split is not loaded. The prequel feature uses the finale label of each forecast show's prequels from `model_a_snapshots` (only those prequels' label fields are read), the same rule as for training rows (§7).
4. **Ruling d: uncertainty** shown on the page is read from Model A's test report: "typical error ±1.5 points (MAE); about 9 in 10 test shows finished within 3 points" (MAE 1.5194, within 3 points 88.4%). No new accuracy number (§1).
5. **Ruling e: finished shows.** Finale labels are requested **after** the prediction (w2 window, primary label rule); the actual score is shown next to the prediction per show only when the label is settled (the trend records already switch from releasing to not releasing). No aggregate is computed on forecast shows (tested on the page module and the export view) (§1).
6. **Ruling f: predictions.** Written to `predictions` (model "A", model_version "model_a_v1", title_id, value, label "finale_score", created_at set on insert only, plus role, season, ep3_score, model_sha256), `_id` `model_a_v1:<title_id>`, so a re-run never duplicates; then exported to `app_data/forecast.json` (19,172 B). The app still reads only the snapshot (§5, §8).
7. **Result (Fall 2026).** Requests: listing 2, markers 7, w1 21, labels 1 = **31 of 100** (budget 4 / 12 / 50 / 15); second run **0**. **Listed 64, eligible 40, forecast 38** (37 airing, 1 finished). Excluded, by first reason: episodes_unknown 19 (18 of them airing shows with no planned episode count on AniList yet), duration_unknown 4, no_w1_records 2 (both released all at once), duration_short 1. Predictions 51.0 to 86.1. Finished: STEEL BALL RUN JoJo's Bizarre Adventure 2nd - 3rd STAGE, predicted 86.1, actual 87 (§7).
8. **Page.** `app/pages/2_Season_Forecast.py`: table sorted by predicted finale (title, status, episodes aired, episode-3 score, predicted finale, actual finale), status filter, the uncertainty line, "how this works" in 3 sentences, exclusions by reason, data as of. The cover URL is exported but not shown, so the page needs no network (§8).

**v1.20 (2026-12-11)**, TASK 021 (dashboard skeleton: Home, Model Report, About & Credits; 0 AniList requests; Phase 9 started):
1. **Streamlit 1.68.0**, the latest release, installed and pinned with its dependencies (altair 6.4.0, pillow 13.0.0, protobuf 7.37.0, starlette 1.10.0, uvicorn 0.56.0, watchdog 7.1.1 and others); runs on Python 3.13.5 with pandas 3.0.6 and numpy 2.5.3, no existing pin changed. Only built-in charts (`st.line_chart`, `st.table`, `st.metric`) and the built-in `streamlit.testing.v1.AppTest` are used (§9).
2. **Ruling a: snapshot export.** `python -m scripts.export_app_snapshot` reads Atlas (`my_entries`, the latest `anilist_list` `sync_runs` row) and the committed reports, and writes `app_data/` (git-ignored): `home.json` (370 B), `model_a_report.json` (3,520 B), `model_b_report.json` (8,705 B), `manifest.json` (554 B). Every file has a `_meta` block (source, export time); the manifest lists each file's source and size. The pure view-building code is `episode_three/app_snapshot.py` (tested offline on the committed reports). **The app never imports pymongo or `episode_three.db`** and never reads `MONGODB_URI` (tested by parsing every module under `app/`). The app reads the folder through `app/data.py` (`st.cache_data`, keyed by path and modification time); if a file is missing the page shows "run: python -m scripts.export_app_snapshot" and stops (§8).
3. **Ruling b: Kaggle demo users' rows stay local.** No Kaggle row is in the snapshot; Model B's page shows aggregate results only (§8).
4. **Ruling c: wording follows §1.** No "first", no "predicts whether you'll like a show", no "real-time", no endorsement (only the line "Not affiliated with or endorsed by AniList or MyAnimeList."), not a tracker, and **every result number is read from the snapshot** of the committed test reports (a test fails if any string in `app/` contains a decimal number; the one exception is the definition "0.5 would be a coin flip"). Model B's FAIL is shown as an error box with the margin (+0.025 vs a +0.03 bar) and "The mark was not changed after seeing the result." Model A's PASS is shown as narrow (10.01% vs 10%). Banned phrases are tested on every page's rendered text (§1).
5. **Ruling d: the author's profile on the Model Report.** States that the AniList list's 4,181 finished-or-dropped TV entries are outside Model B's training range (largest training user 2,750 history entries; no test user above 724), that the entry-count feature is capped at the training maximum, and that on unaired shows the model ranks only as well as the viewer's own drop rate (blanked RF 0.808 vs B2 0.807; +0.0009 [-0.0019, +0.0039]). The page uses "the author", not a pronoun (§7, §8).
6. **Pages built.** `app/Home.py` (pitch, both models in plain words with their test results and verdicts, status counts of the author's list, last sync, links), `app/pages/1_Model_Report.py` (one tab per model: test table with 95% user/season CIs for all baselines and the model, paired CI vs the best baseline, PASS/FAIL vs the pre-set bar, data funnel, Model B calibration chart (10 bins, predicted vs actual), sensitivity highlights, pre-registration statement with lock commit and run count, MAE / ROC-AUC / PR-AUC / Brier explained in one line each) and `app/pages/9_About_and_Credits.py` (AniList API; Kaggle "Anime Recommendation Database 2020" by hernan4444, CC0, scraped from MyAnimeList; non-affiliation line; limitations; design decisions from §17). Numbering leaves room for Season Forecast, Will It Be Dropped? and My List (§8).
7. **Tests.** `tests/test_app.py` (14 AppTest tests, offline, fixture snapshot in a temporary folder via `EPISODE_THREE_APP_DATA`) + `tests/test_app_snapshot.py` (4). The offline network guard in `tests/conftest.py` now allows loopback connections only (127.0.0.1, ::1), which asyncio needs on Windows to build its internal socket pair; every outside connection is still refused (§12).

**v1.19 (2026-12-11)**, TASK 020 (Model B final evaluation on the locked test set; 0 AniList requests; Phase 8 closed):
1. **Ruling a: leaf-size extension before the lock.** RF-only GroupKFold(5) on train, max_features 0.33, min_samples_leaf {20, 50, 100, 200, 400}: CV ROC-AUC 0.8703, 0.8717, 0.8721, **0.8721**, 0.8711 (100: 0.872069; 200: 0.872110). **Final leaf size 200, an interior optimum.** Validation re-reported: ROC-AUC 0.8577 [0.8453, 0.8695], PR-AUC 0.3613, Brier 0.0495; paired vs B3 +0.0211 [+0.0158, +0.0263]. Threshold re-chosen on validation: **0.2008** (P 0.354, R 0.454, F1 0.398). Family and max_features not reopened (§7).
2. **Ruling b: pre-registration lock.** `reports/model_b_test_lock.json` (config, features, preprocessing, thresholds B1 0.1419 / B2 0.1562 / B3 0.1372 / RF 0.2008, planned metrics and sensitivity, code commit 275e04a, train + validation fingerprint a22d29cb77f0...) committed (1ea8cd8) before the evaluation script existed in git and before any test row was loaded. The evaluation refuses to run unless the lock exists, is committed and unchanged, and reads config and thresholds from it (§7, §13).
3. **Ruling c: final fit** of RF and B3 on train + validation: **136,694 rows, 4,239 users** (checked against the lock). B1 = show_drop_rate_train as built (not recomputed); B2 needs no fit (§7).
4. **Ruling d: primary result on test (24,078 rows, 748 users, 7.37% dropped).** ROC-AUC [95% user CI] / PR-AUC [CI] / Brier / P / R / F1 at the locked thresholds: B1 0.713 [0.699, 0.728] / 0.189 / 0.0646 / 0.200 / 0.337 / 0.251; B2 0.807 [0.788, 0.825] / 0.249 / 0.0612 / 0.248 / 0.450 / 0.320; B3 0.836 [0.822, 0.849] / 0.341 / 0.0580 / 0.312 / 0.476 / 0.377; **RF 0.861 [0.848, 0.874] / 0.381 [0.337, 0.425] / 0.0553 / 0.360 / 0.477 / 0.410**. Paired: RF - B3 ROC-AUC **+0.0252 [+0.0203, +0.0307]**, PR-AUC +0.0399 [+0.0285, +0.0519]; RF - B2 ROC-AUC +0.0541 [+0.0460, +0.0642], PR-AUC +0.1325 [+0.1084, +0.1640] (§7).
5. **Criterion: FAIL.** RF - B3 = +0.0252 < +0.03 (point estimates). The paired CI lies entirely above 0, so RF is reliably better than B3, but not by the pre-registered margin. The bar is not changed. (The CI's upper end, +0.0307, just reaches the bar: the data cannot rule out a true gain of 0.03, nor show one.) (§7)
6. **Ruling e: sensitivity (descriptive).** Test n_history quartile edges 16 / 48 / 92 / 173 / 724. RF vs B3 ROC-AUC: Q1 0.846 / 0.838, Q2 0.829 / 0.802, Q3 0.846 / 0.826, Q4 0.876 / 0.851, top 1% (8 users, 1,206 rows) 0.916 / 0.887: RF ahead in every group. Top 10% of users = 30.9% of test rows. Calibration (10 equal-count bins of 2,407-2,408 rows): 0.0007/0.0004 ... 0.1467/0.1554, 0.3387/0.3565; the top two bins are 0.009 and 0.018 under-predicted. Robustness: RF 0.861 -> 0.808 ROC-AUC with show features blanked, B2 0.807; RF blanked - B2 +0.0009 [-0.0019, +0.0039], so ruling g (v1.18) stands: Nirav's unaired shows are scored with the model, which there ranks like his own drop rate (§7).
7. **Ruling f: run once.** Test split loaded **1 time** (run_count 1, no rerun reasons). A second run stops with "already evaluated; use --rerun-reason" before anything is loaded (tested) (§7).
8. **Ruling g: fingerprints.** The report stores the train + validation fingerprint (matches the lock) and the test fingerprint, computed when the lock was opened. **Correction:** the run recorded `lock_sha256` of Model A's lock (cfa2cd9a843c...) because `final_b` re-exported `final_a.lock_sha256`, whose default path is Model A's lock. Fixed in 98cb71e (with a test); the report's field was corrected to the Model B lock's hash (6943bf2a0b6f...) **without reloading the test split**, and the correction is recorded in the report's `corrections` field. Results unaffected (§13).
9. **Deliverables.** `reports/model_b_v1.json`, `reports/model_b_v1.md` (with the README row) and `artifacts/models/model_b_v1.joblib` (git-ignored). README row: `| Model B: drop predictor | ROC-AUC (test, 748 users) | 0.713 | 0.807 | 0.836 | RandomForest | 0.861 [0.848, 0.874]; +0.025 vs B3 (FAIL at +0.03) |` (§13).

**v1.18 (2026-12-11)**, TASK 019 (Model B candidates chosen on validation; 0 AniList requests; test split not loaded):
1. **Ruling a: features.** user_drop_rate, user_genre_drop_rate, user_n_history_log, user_avg_episodes_completed, episodes (log1p), episodes_vs_user = log1p(episodes) - log1p(user_avg_episodes_completed) (computed in a stateless first step), source_material (one-hot, unseen ignored), genres (multi-hot, vocabulary from the fit rows), average_score, popularity_log, drop_share, drop_share_n (log1p), show_drop_rate_train. Numeric: median imputation + missing indicators (+ scaling for Logistic only). One Pipeline per family, fitted on the fold's training rows only; 37 model columns (§7).
2. **Ruling b: tuning** by GroupKFold(5) on TRAIN grouped by user (default, deterministic), scoring ROC-AUC. Validation is never passed to the search (tested on the indices). Mean and std across folds are reported for every configuration (§7).
3. **Ruling c: grids (pre-declared), no class weights anywhere.** Logistic C {0.01, 0.1, 1, 10}; RandomForest 300 trees, min_samples_leaf {20, 50, 100} x max_features {sqrt, 0.33}; HGB learning_rate {0.05, 0.1} x max_iter {200, 500} x max_leaf_nodes {15, 31}, l2 1.0, no early stopping. **90 CV fits + 4 final fits on train**, about 8.5 minutes (§7).
4. **CV results (mean +- std across 5 user folds).** Logistic best C 0.01: 0.8572 +- 0.0105 (all four C within 0.0003). RandomForest best max_features 0.33, min_samples_leaf 100: 0.8721 +- 0.0081. HGB best learning_rate 0.05, max_iter 200, max_leaf_nodes 15: 0.8738 +- 0.0087. Fold std is about 0.008-0.010 ROC-AUC from user composition alone (§7).
5. **Ruling d/e: validation (24,501 rows, 748 users).** ROC-AUC [95% CI] / PR-AUC [95% CI] / Brier: B3 0.837 [0.824, 0.849] / 0.325 [0.286, 0.366] / 0.0514; Logistic 0.844 [0.832, 0.857] / 0.345 / 0.0506; **RandomForest 0.858 [0.845, 0.870] / 0.364 [0.326, 0.404] / 0.0494**; HGB 0.857 [0.845, 0.869] / 0.361 / 0.0494. Paired vs B3 (ROC-AUC): Logistic +0.0076 [+0.0037, +0.0114], **RF +0.0211 [+0.0156, +0.0263]**, HGB +0.0202 [+0.0135, +0.0261]; PR-AUC: +0.020, +0.039, +0.037, all CIs above 0. **Chosen: RandomForest (max_features 0.33, min_samples_leaf 100); it beats B3 under ruling d.** Validation threshold 0.202 (P 0.356, R 0.454, F1 0.399) (§7).
6. **Warning for TASK 020: the validation gain over B3 (+0.021) is below the +0.03 bar** that the spec sets on test. If test behaves like validation, Model B will not meet "good enough"; the bar is not changed (§7).
7. **Robustness (blanked show features, ROC-AUC / PR-AUC):** RF 0.858 / 0.364 -> 0.789 / 0.224; HGB -> 0.791 / 0.223; Logistic -> 0.784 / 0.228; B2 0.789 / 0.210 (§7).
8. **Ruling g (pre-declared for Phase 9):** chosen (blanked) - B2 ROC-AUC = +0.0008 [-0.0028, +0.0044]: not below B2 beyond noise, so **Nirav's unaired shows are scored with the model**, not B2. On those rows the model ranks no better than his own drop rate; the page says so (§8).
9. **Ruling f: calibration and importance (chosen family, validation).** 10 equal-count bins: mean predicted vs observed from 0.0007 / 0.0012 up to 0.3067 / 0.3233; no bin is off by more than 0.017. Permutation importance (drop in ROC-AUC): user_genre_drop_rate 0.072, show_drop_rate_train 0.031, user_drop_rate 0.029, drop_share 0.019, user_n_history_log 0.002, average_score 0.002, episodes 0.002, user_avg_episodes_completed 0.0004, source_material 0.0001, genres -0.0002 (§7).
10. **Ruling h: fixed for TASK 020.** The chosen configuration, B3 and the validation threshold (0.202) are refitted on train + validation and scored on test exactly once, under a committed pre-registration lock, as for Model A. `artifacts/models/model_b_v1_candidate.joblib` holds the train-only fit (git-ignored) (§7, §13).

**v1.17 (2026-12-11)**, TASK 018 (Model B evaluation harness + baselines on validation; 0 AniList requests; test split not loaded):
1. **Ruling a: loader.** `models/data_b.load_model_b(splits=("train", "validation"))` reads the Parquet with a filter on `split`; asking for "test" without `allow_test=True` raises `TestSplitLocked` before the file is opened. Users are asserted disjoint across splits. The feature build also writes `model_b_features_v1.meta.json` (prior, k, clip, fingerprint; the Parquet is unchanged) so the evaluation needs no database (§7).
2. **Ruling b: metrics.** ROC-AUC (primary), PR-AUC (average precision), Brier score, and precision / recall / F1 at the threshold that maximises F1 on validation; the threshold is recorded and reused unchanged (on train here, on test in Phase 8). ROC-AUC and PR-AUC are computed from rows sorted once (equal to sklearn, ties and weights included; tested), so 1,000 resamples of 112k rows take about 3 s (§7).
3. **Ruling c: cluster bootstrap.** CIs resample users with replacement (all of a user's rows together), 1,000 resamples, seed 42; a user drawn k times weighs k on each row (tested equal to copying rows). Paired differences use the same resamples. On validation B3's ROC-AUC CI is **1.35x** as wide as a row bootstrap's (§7).
4. **Validation results (24,501 rows, 748 users, 6.44% dropped).** ROC-AUC [95% CI] / PR-AUC [95% CI] / Brier / F1 at the validation threshold: **B1 0.732 [0.714, 0.748] / 0.186 [0.157, 0.218] / 0.0569 / 0.255; B2 0.789 [0.769, 0.805] / 0.210 [0.179, 0.242] / 0.0554 / 0.274; B3 0.837 [0.824, 0.849] / 0.325 [0.286, 0.366] / 0.0514 / 0.358.** Paired: B3 - B1 ROC-AUC +0.105 [+0.089, +0.123], PR-AUC +0.139 [+0.111, +0.167]; B3 - B2 ROC-AUC +0.048 [+0.037, +0.061], PR-AUC +0.115 [+0.092, +0.142]. A constant guess has Brier 0.060. **B3 is the best baseline on validation**, so the Phase 8 bar (ROC-AUC at least 0.03 above the best baseline) is set by B3's ROC-AUC **on test**, measured once in Phase 8 (§7).
5. **B3 coefficients** (log-odds): intercept -4.4274, show_drop_rate_train +9.6688, user_drop_rate +8.1669 (§7).
6. **Ruling d: breakdowns (descriptive only).** n_history quartile edges 16 / 49 / 88 / 174 / 1,499; B3 ROC-AUC by quartile 0.816 / 0.832 / 0.847 / 0.837; top 1% of users (8 users, 1,596 rows): B2 falls to 0.658 while B1 is 0.788. The top 10% of users (75) contribute 33.0% of validation rows. Rows whose show has no training history: **2** (no metrics) (§7).
7. **Ruling e: robustness ("Nirav-like" rows).** Validation with show_drop_rate_train set to the prior and average_score / episodes / drop_share missing: B1 0.732 -> **0.500** ROC-AUC (PR-AUC 0.186 -> 0.064, the base rate); B2 unchanged 0.789 / 0.210; **B3 0.837 -> 0.789, exactly B2** (it can only rank by the user rate). On Nirav's unaired shows the show side of the baselines carries nothing (§7).
8. **Ruling f: determinism.** `reports/model_b_baselines_v1.json` has no timestamps; it records code_commit, the train + validation data fingerprint (a22d29cb77f0...) and library versions. Two runs give identical bytes (§13).
9. **Nirav's rows are not evaluation data.** They have no labels (PLANNING / CURRENT). Phase 9 decides how they are shown: the planning list with an "outside the training range / no show history" banner and/or a hold-out of his finished history (§7, §8).

**v1.16 (2026-12-11)**, TASK 017 (Model B features to Parquet, plus Nirav's rows; 0 AniList requests):
1. **Ruling a: `show_drop_rate_train`** (also baseline B1 in Phase 8) = `(drops + 10 x global) / (n + 10)` from **training users' history entries only**; global = the drop rate over those entries = **0.0810**. Target entries and validation/test users are never counted. A show with no training history gets the global rate. 3,438 shows have training history (§7).
2. **Ruling b: user features from history only.** `user_drop_rate`; `user_n_history_log = log1p(n_history)` **clipped at the training maximum, log1p(2,750) = 7.9197**; `user_genre_drop_rate` = mean over the target show's genres of `(drops in g + 10 x user_drop_rate) / (entries in g + 10)` (no genres -> user_drop_rate); `user_avg_episodes_completed` (§7).
3. **Ruling c: show features:** episodes, source_material, genres (a list; encoded in Phase 8), average_score, popularity_log = log1p(popularity), drop_share, drop_share_n = COMPLETED + DROPPED, show_drop_rate_train. **format is not a feature** (always TV) (§7).
4. **Ruling d: storage in Parquet, not Atlas.** `data/processed/model_b_features_v1.parquet` (git-ignored; columns user_key, anime_id, split, label (dropped = 1), the 12 features): **112,193 / 24,501 / 24,078 rows** (train / validation / test), `data_fingerprint` 3b0669ab4cc2... (§5).
5. **Ruling e: aggregations.** Per-user history counts and the training-only show counts are MongoDB pipelines (`$unwind -> $match -> $group`) on `mal_user_lists`; the builder recomputes both in pandas on the real data and stops if they differ (they are equal: 4,987 users, 3,438 shows). Per-genre user stats are computed in pandas. Offline test: a minimal evaluator for those stages (mongomock is not in the stack) (§5).
6. **Ruling f: Nirav.** History = his `my_entries` that are AniList TV and non-adult (COMPLETED / REPEATING = completed, DROPPED = dropped): **4,181 entries, 126 dropped**. Prediction rows = PLANNING / CURRENT AniList TV non-adult: **252 (200 planning, 52 current), 59 airing** (AniList RELEASING). Columns add `anilist_status`, `is_airing`, `outside_training_range`. Missing from `model_b_anime`: 0 prediction shows, 0 history shows. File `data/processed/nirav_features_v1.parquet` (git-ignored) (§7).
7. **Ruling g: test split.** Its features are built; only row counts and null rates are reported, no statistic of test labels. Phase 8 locks test as Model A did (§7).
8. **Ruling h: the sklearn warnings (2,541).** Cause: Model A's test fixtures set `prequel_finale_score` to None on every row, so `SimpleImputer(median)` had nothing to learn and skipped the column. Real data always has known prequel scores in every fold (5 to 66 per fit set). Fixed in the fixtures; the locked Model A code is unchanged. Now 0 warnings (§12).
9. **Nirav is outside the training range (confirms v1.15 item 10).** His 4,181 history entries exceed the largest training user's 2,750 history entries; `user_n_history_log` is clipped from 8.3385 to 7.9197 and every row has `outside_training_range = true` (§7).
10. **Finding: his prediction rows are unlike training rows.** All 252 shows have no training history (they are 2026-27 shows, plus two long-running ones that cannot be "completed"), so `show_drop_rate_train` is the prior 0.0810 on every row; `episodes` is missing on 86.1% (training 0%), `average_score` on 76.6% (training 0.03%); `drop_share_n` median 43.5 (training 66,003), 160 of 252 below 100. For him the show features carry little information; Phase 8/9 must say so next to his predictions (§7).

**v1.15 (2026-12-11)**, TASK 016 (Kaggle sample imported as Model B training data; 0 AniList requests):
1. **Ruling a: the TV filter.** A sample row is kept only if its MAL id maps to **exactly one** `model_b_anime` document with format TV and is_adult false. Exclusion reasons, counted at the first one a row fails: bad_status_code (0/5/33/55), duplicate_pair, unmapped, ambiguous_mapping, format_unknown, format_not_tv (sub-reason = the AniList format), adult. No country filter. Result on 850,801 rows: bad status 0, duplicates 0, unmapped 401, ambiguous 1 (MAL 32136), format unknown 0, **not TV 35,105 (TV_SHORT 31,698, ONA 3,302, SPECIAL 98, OVA 7)**, **adult 1,318** -> 813,976 rows (§7).
2. **Ruling b: users with at least 20 remaining entries.** 13 users (237 rows) fall below: **4,987 users, 813,739 entries**, drop rate 7.71%. The sample was drawn under MAL's TV definition and is **not redrawn**; this is disclosed in `reports/model_b_data_funnel.md` (§7).
3. **Ruling c: user split 70/15/15** (replaces GroupShuffleSplit): sort the unique user ids, permute with `numpy.random.default_rng(42)`, slice. **3,491 / 748 / 748** users; no user is in two splits (§7).
4. **Ruling d: history/target per user.** `n_target = max(1, floor(0.2 x n))`, chosen with a per-user generator `default_rng([42, user_id])`, so one user's roles never depend on other users. Every user has at least 1 history and 1 target entry (n >= 20 gives 4+ targets) (§7).
5. **Ruling e: data minimisation.** A stored entry holds only `anime_id` ("anilist:<id>"), `mal_id`, `status` ("completed" | "dropped") and `role` ("history" | "target"). Episodes watched and ratings are never stored (§5).
6. **Ruling f: `mal_user_lists` documents.** `_id` "mal_user:<id>", `split`, `n_entries`, `n_history`, `n_target`, `entries`. Written in batches of 500 (upserts), then documents whose `_id` is not in the current user set are deleted. Index on `split`. A re-run gives identical content and an identical report (verified) (§5).
7. **Ruling g: size.** The database size is measured as dataSize + indexSize (the shared Atlas tier returns no totalSize), checked **after every batch**; the import stops before the next batch if it passes 350 MB. Measured: total 32 MB -> **95 MB** (the 32 MB includes 500 documents from a first run that stopped on the missing totalSize field). `mal_user_lists`: 72.6 MB BSON = **89 B per entry** (estimate ~95 B), 8.4 MB compressed on disk (§5).
8. **Ruling h: Nirav is not stored in `mal_user_lists`.** His features come from `my_entries` (TASK 017). Under the same filter he has 4,181 labelled entries, 3.0% dropped, 11 of them MAL non-TV (§7).
9. **Per split.** Train: 455,633 history / 112,193 target rows, target drop rate 7.88%, entries per user 20 / 116 / 3,437 (min / median / max). Validation: 99,491 / 24,501, 6.44%, 20 / 110 / 1,873. Test: 97,843 / 24,078, 7.37%, 20 / 114.5 / 904 (§7).
10. **Finding: Nirav is now above the training range.** Under AniList TV the largest training user has **3,437** entries (it was 4,434 under MAL TV), so his 4,181 is **above every one of the 4,987 users**. The v1.5 disclosure ("inside the range but at the extreme top") no longer holds; the Model Report must say he is outside the range (§7).

**v1.14 (2026-10-19)**, TASK 015 (Model B show features from AniList + the TV-filter comparison):
1. **Ruling a: new collection `model_b_anime`**, `_id` "anilist:<id>", `mal_id` indexed. It is not `titles` (the list sync) and not `mal_anime`. Fields: ids, format, status, episodes, duration, source, country, is_adult, genres, start_year, average_score, popularity, the raw `status_distribution` amounts and the computed `drop_share` (DROPPED / (COMPLETED + DROPPED), null when the denominator is 0). Nothing else from `stats` is stored. A second small collection, **`model_b_unmapped`** (`_id` "mal:<id>"), records the MAL ids AniList does not know, so a missing join is data (ruling e) (§5).
2. **Ruling b: the planned `mal_anime` collection is DROPPED.** The Kaggle `anime.csv` stays local and is used only for the MAL type, the adult filter and the comparison (§5).
3. **Ruling c: the anime universe** = the Kaggle sample's anime (4,593 MAL ids) union Nirav's TV completed / dropped / repeating non-adult entries and his planning / current entries (4,593 titles), deduplicated before any request: **6,050 anime** (overlap 3,136). Every one of Nirav's titles has a MAL id, so all were fetched through `idMal_in`; the `id_in` route exists and is tested but was not needed (§6).
4. **Ruling d: storage.** Raw statusDistribution amounts plus `drop_share`; no other stats (§5).
5. **Ruling e: unmapped ids are recorded, not guessed.** 154 MAL ids have no AniList entry (401 sample rows, 0.05%; examples 4024, 7904, 18007, 21433, 21447) (§6).
6. **Request cost.** 50 ids per request with `stats` raised no complexity error. **121 requests in total** (1 developer trial + 120), cap 160, about 4.4 minutes, 0 HTTP 429s, 0 retries. Chunks of ids use `is_complete`, so a full page costs no extra request. Stored: 5,897 documents (all with a usable drop_share) + 154 unmapped = 6,051, one more than the universe because **MAL id 32136 (Narara Superboard, 1 sample row) maps to two AniList entries** (205608 and 205615, a split series); both are stored and the ambiguity is for TASK 016 to resolve (§6).
7. **TV-filter comparison (sample of 850,801 rows, 5,000 users, 4,593 anime).** (i) MAL Type = TV: 850,801 rows, drop rate 7.84%. (ii) AniList format = TV: **815,295 rows (95.8%), 3,527 anime, 4,987 users keep 20+ rows (13 fall below 20), drop rate 7.72%**; (iii) both is identical to (ii) because the sample is all MAL TV. The 1,066 MAL-TV anime that are not AniList TV: **TV_SHORT 873 (19.0% of anime, 31,698 rows = 3.7%)**, no AniList record 154 (401 rows), ONA 35, SPECIAL 3, OVA 1. Nirav under AniList TV: **4,181 labelled, 3.0% dropped**, as expected; 11 of them are MAL non-TV (ONA 4, Special 3, Movie 2, OVA 2) and 864 are too new for the 2020 file to type (§7).
8. **The opposite direction (AniList TV, MAL non-TV).** These cannot be in the sample. Only Nirav's are identifiable without more requests: 11 anime, of which 10 appear in the full `animelist.csv` (109,224,747 rows, scanned in chunks in 34 s) with 60,478 completed/dropped rows from 48,019 users: small. Mapping every anime in `anime.csv` would take 12,922 more lookups = **259 more requests** (about 9 minutes) (§7).
9. **Coverage.** 850,400 of 850,801 sample rows (100.0%) have an AniList record, all with a usable drop_share. Of the 262 MAL TV anime with unknown episode counts, 162 were fetched and 159 have an episode count on AniList now; 100 were not in the universe (2 requests to fetch). 53 stored documents have no AniList format (null), so they are not TV (§7).

**v1.13 (2026-10-19)**, TASK 014 (Model A final evaluation on the locked test set; 0 AniList requests; Phase 6 closed):
1. **Ruling a: alpha boundary extension before the lock.** Ridge-only time CV over alpha {0.1, 1, 10, 100, 300, 1000, 3000}, popularity raw. CV MAE: 1.888, 1.843, 1.764, **1.696**, 1.742, 1.848, 1.931. The CV-best alpha is **100, an interior optimum** (the earlier "edge of the grid" worry is resolved). Validation re-reported unchanged: MAE 1.73 [1.51, 1.96], paired vs B1 -0.217 [-0.378, -0.063]. Family and popularity variant were not reopened (§7).
2. **Ruling b: pre-registration lock.** `reports/model_a_test_lock.json` (final config, features, preprocessing, planned metrics and sensitivity analyses, code commit, train + validation fingerprint `67e472c9b566...`) was committed (`c3067c0`) before the evaluation script existed in git and before any test row was loaded. The evaluation refuses to run unless the lock exists and is committed with no changes, and reads alpha, variant and feature list from it. The lock script never overwrites an existing lock (§7, §13).
3. **Ruling c: final fit** of the Ridge pipeline, B2 and B3 on train + validation (873 shows; genre vocabulary and imputation medians from those rows). B1 needs no fit (§7).
4. **Ruling d: primary result on the 337 test shows (Winter 2025 to Summer 2026).** MAE [95% CI]: B1 1.69 [1.53, 1.85], B2 7.11 [6.59, 7.62], B3 1.70 [1.54, 1.85], **Ridge 1.52 [1.38, 1.66]**. RMSE: 2.27 / 8.59 / 2.25 / 2.01. Within +-3: 89.3% / 24.9% / 84.3% / 88.4%. Paired (Ridge - baseline): vs B1 -0.169 [-0.273, -0.059], vs B3 -0.179 [-0.275, -0.071]. **Criterion (test MAE at least 10% below B1): PASS, but narrowly: 10.01% lower (1.5194 vs 1.6884)**. Ridge's share within +-3 (88.4%) is slightly below B1's (89.3%); its gain comes from fewer large misses (RMSE 2.01 vs 2.27) (§7).
5. **Ruling e: sensitivity (descriptive, nothing tuned).** Ridge beats or ties B1 in all 7 test seasons (largest gap Summer 2026: 1.41 vs 1.83; smallest Winter 2026: 1.48 vs 1.50), for TV (1.50 vs 1.67) and ONA (1.71 vs 1.82), for sequels (1.52 vs 1.79) and non-sequels (1.52 vs 1.65). Excluding flagged shows (marker_disagreement 1, label_offset_unusual 1, m1_unknown 4, fallback windows 6, all together 8): Ridge 1.50-1.52, B1 1.67-1.69, unchanged. Against the secondary label (324 shows have one): Ridge 2.66, B1 2.82. Ridge never loses to B1 on any breakdown (§7).
6. **Ruling f: run-once guard.** `reports/model_a_v1.json` is written once; a second run stops with "already evaluated" unless `--rerun-reason` is given, which is stored with a run count. Test split loaded: **1 time** (run_count 1, no rerun reasons). Only `scripts/evaluate_model_a_final.py` sets the allow_test flag (a test greps for it) (§7).
7. **Ruling g: fingerprints.** The report stores the train + validation fingerprint (matches the lock) and the test fingerprint `18c8433b7da9...`, the lock file hash `cfa2cd9a843c...` and the code commit `e4f255dfb6` (§13).
8. **Deliverables.** `reports/model_a_v1.json`, `reports/model_a_v1.md` (with the README results row) and `artifacts/models/model_a_v1.joblib` (git-ignored). The report records no timestamps (§13).

**v1.12 (2026-10-19)**, TASK 013 (Model A candidates chosen on validation; 0 AniList requests, test split not loaded):
1. **Ruling a: the target is the change.** `delta = finale score - ep3_score`; prediction = `clip(ep3_score + predicted delta, 0, 100)`. All metrics are computed on the finale score as before (§7).
2. **Ruling b: hyperparameters are chosen by expanding-window time CV inside train**, never on validation. Folds by `season_year`: fit <= 2019 -> score 2020; <= 2020 -> 2021; <= 2021 -> 2022; <= 2022 -> 2023 (Fall 2018 counts as 2018). They are passed to `GridSearchCV(cv=list)` with scoring = negative MAE on the finale score. `tune_family` refuses any frame that is not the train split (§7).
3. **Ruling c: popularity variant** (log1p raw ep3 popularity, `ep3_popularity_season_pct`, `ep3_popularity_vs_prev_season`) is chosen per family by the same CV (§7).
4. **Ruling d: pre-declared grids**, <= 12 configurations per family: Ridge alpha {0.1, 1, 10, 100} (4); RandomForest 500 trees, min_samples_leaf {5, 10, 20} x max_features {0.33, 1.0} (6); HistGradientBoosting learning_rate {0.03, 0.1} x max_iter {200, 500} x max_leaf_nodes {15, 31}, l2 1.0, no early stopping (8); random_state 42. Total 18 configurations x 3 popularity variants = 54, 216 CV fits plus 3 refits (§7).
5. **Ruling e: preprocessing lives inside one Pipeline per family**, fitted on a fold's training rows only: numeric median imputation with missing-indicator columns (plus StandardScaler for Ridge only), one-hot for format and source_material (unseen categories ignored), multi-hot genres with the vocabulary learned from the fitting rows (unseen genres ignored), log1p for popularity and in-progress counts. Features: ep3_score, ep1_score, score_delta_1_3, popularity (variant), popularity_growth_1_3, ep3_in_progress, episodes_planned, format, source_material, genres, is_sequel, prequel_finale_score, prequel_score_known (§7).
6. **Ruling f: selection rule.** The family with the lowest validation MAE is chosen. It is "better than B1" only if the paired bootstrap 95% CI of (model abs error - B1 abs error) over the 192 validation shows lies entirely below 0 (1,000 resamples, seed 42). Paired CIs versus B3 are reported too. If no family beats B1 the lowest-MAE family is still chosen and the report says so (§7).
7. **Ruling g (for TASK 014):** the chosen configuration AND the baselines are refitted on train + validation, then evaluated on test exactly once (§7).
8. **Result.** Time-CV MAE (mean of 4 folds): Ridge 1.696 (raw, alpha 100), RandomForest 1.683 (vs_prev, leaf 5, max_features 0.33), HistGradientBoosting 1.776 (vs_prev, lr 0.03, 200 iterations, 15 leaves). Validation MAE: Ridge **1.73** [1.51, 1.96], RandomForest 1.76 [1.54, 2.00], HGB 1.84 [1.61, 2.09], B1 1.95, B3 1.98. **Chosen: Ridge (popularity raw, alpha 100). It beats B1: paired difference -0.217 [-0.378, -0.063]; and B3: -0.251 [-0.404, -0.110].** RandomForest also beats B1 (-0.184 [-0.345, -0.017]); HGB does not (-0.105 [-0.305, +0.088]). Ridge's validation MAE is 11.2% below B1, above the "at least 10%" bar of §7. Top permutation importances (Ridge, descriptive only): score_delta_1_3, ep3_score, genres, source_material, popularity (§7).
9. **Note on the report.** `reports/model_a_selection_v1.json` follows v1.11 ruling e (no timestamps, `code_commit` = last commit touching code). The fitted candidate is saved to `artifacts/models/model_a_v1_candidate.joblib` (git-ignored). `run_info.py` now holds the shared `code_commit()` / `versions()` helpers; `joblib` is added to the recorded library versions of the selection report (§9, §13).

**v1.11 (2026-10-19)**, TASK 012 (Model A evaluation harness + baselines, validation only):
1. **Ruling a: `label_offset_unusual` = `label_offset_days` not in {-1, 0, +1}.** Replaces v1.10 item 3 ("offset != 0"). Among the 1,210 trainable shows it flags **8** (train 4, validation 3, test 1); trainable counts are unchanged (681 / 192 / 337) (§7).
2. **Ruling b: split-cour prequels dropped by the date rule keep `prequel_finale_score` = null and `prequel_score_known` = false.** No change to the code (15 shows) (§7).
3. **Ruling c: null ep1 features are kept** (127 trainable shows). Imputation (median + `add_indicator`) happens inside the model pipelines in TASK 013, fitted on train only. Baselines do not need it (§7).
4. **Ruling d: the test split is loaded only by an explicit final evaluation (TASK 014).** `load_model_a` raises `TestSplitLocked` for "test" unless `allow_test=True`, before touching the database; the query only names the requested splits. Splits are asserted disjoint by `_id` and by `(season_year, season)` (§7).
5. **Ruling e: the committed report has no timestamps.** `reports/model_a_baselines_v1.json` holds `code_commit`, `data_fingerprint` and the library versions; git history records when. Same code + same data gives an identical file (verified by running twice). **Replaces "creation date" in §7 (Model report).** Two refinements, flagged for the instructor: (i) `code_commit` is the last commit that changed code (`episode_three/`, `scripts/`, `requirements.txt`, with `-dirty` if edited), not plain HEAD, because committing the report itself would move HEAD and make the next run differ; (ii) `data_fingerprint` is the sha256 of the **train and validation** documents only (sorted by `_id`, sorted keys), recorded in `data_fingerprint_splits`, so that no code path in this task reads test rows (§7, §13).
6. **Ruling f: uncertainty.** Validation MAE is reported with a bootstrap 95% CI (1,000 resamples of validation shows, seed 42, numpy only). Models are not ranked on differences inside the interval (§7).
7. **Baselines on validation (192 shows).** B1 (finale = ep3 score) MAE **1.95** [1.69, 2.21], RMSE 2.66, 83.9% within +-3. B2 (train mean 68.41) MAE 6.81 [6.02, 7.63]. B3 (linear, `y = -3.7467 + 1.0587 * ep3_score`) MAE 1.98 [1.73, 2.25]: no better than B1. The "good enough" bar (test MAE at least 10% below B1) therefore means about 1.75 on validation-like data (§7).
8. **scikit-learn 1.9.0 pinned** with numpy 2.5.3 unchanged (Python 3.13.5); pulled and pinned: scipy 1.18.1, joblib 1.6.0, threadpoolctl 3.7.0, narwhals 2.27.1, cloudpickle 3.1.2. `pip check`: no conflicts (§9).
9. **Ledger order corrected (TASK 011 labelling bug).** A binge release (no markers at all) is now reported as `m3_not_before_m4 (binge)` before the "markers missing" check, as v1.8 item 8 says. Funnel steps become `m3_not_before_m4` 25 (19 binge, 6 same-day) and `no_ep1_4_trends` 11 (was 6 and 30); excluded and trainable totals are unchanged (§7).

**v1.10 (2026-10-19)**, TASK 011 (Model A feature pipeline, 0 AniList requests):
1. **Floored snapshot windows (instructor correction).** A snapshot is the latest record with `average_score > 0` in `[max(M(prev) + 1, M(next) - K), M(next) - 1]` with **K = 3**, requiring `M(prev) < M(next)`; used for ep3 (M(3), M(4)) and ep1 (M(1), M(2)). The floor stops a snapshot being taken on the airing day of the episode we must not have seen. Impact on the 1,377 eligible shows with w1 data: **ep3 window narrowed for 1 show, which lost its ep3 snapshot; ep1 window narrowed for 5 shows, 1 lost its ep1 snapshot** (its ep1 features are null, the show is kept). A wider K never changes an existing snapshot (latest wins; tested). K = 6 only after the instructor's ruling: the diagnosis (`scripts/diagnose_ep3_window.py`) finds **0 of the 31** shows without an ep3 snapshot rescued by K = 6, so there is nothing to rule on (§7).
2. **Window-1 data only for features.** Feature functions take `snapshots_w1` and the schedule; label functions take `snapshots_w2`. A test asserts the signatures and source of the feature functions never mention window 2 or labels, and that changing window-2 data leaves every feature identical (§7).
3. **Label offset.** `label_offset_days` = date of the last scored releasing record minus the finale day; `label_offset_unusual` = offset is not 0. It replaces `label_at_window_edge`, which fired on 41% of shows only because the stored window starts on the finale day. Among the 1,210 trainable shows: offset 0 = 1,117, +1 = 74, -1 = 11, other 8; 93 flagged. **ASSUMPTION: the "unusual" rule was not in the task text I received; "offset != 0" is my proposal from TASK 010 (§7).**
4. **Trainability (the exclusion ledger).** Every one of the 1,431 eligible shows gets `trainable` or `excluded` with reasons, stored on `model_a_candidates` (`model_a_status`, `model_a_reasons`, `model_a_subreasons`). Funnel order: `no_w1_records`, `no_ep1_4_trends`, `m3_not_before_m4` (+ binge / same_day / inverted), `no_ep3_snapshot` (+ lost_to_floor / no_scored_record / empty_window), `ep3_popularity_low` (ep3 popularity < 2,000), `no_primary_label`. Result: **1,210 trainable** (train 681, validation 192, test 337); excluded 221 = 54 + 30 + 6 + 31 + 85 + 15. ONA is not excluded as a class; flags (marker_disagreement, m1_unknown, multi_episode_premiere, label_offset_unusual, fallback windows) exclude nothing (§7).
5. **Popularity normalisations.** Raw ep3 popularity drifts across years, so two versions are stored and Phase 6 validation chooses: `ep3_popularity_season_pct` (mid-rank percentile among same-season shows with an ep3 snapshot and popularity >= 2,000; a mild look-sideways at same-season peers) and `ep3_popularity_vs_prev_season` (ratio to the median ep3 popularity of the PREVIOUS season, strictly past). Nulls among trainable shows: season percentile 0; vs previous season 26, all Fall 2018 (no earlier season) (§7).
6. **Prequel features.** `is_sequel` = a PREQUEL relation to an anime of format TV / ONA / TV_SHORT / MOVIE (OVA and Special do not count). `prequel_finale_score` = that prequel's primary label only if the prequel is in our data AND its finale day is before this show's ep3 snapshot date; `prequel_score_known` says which. 314 trainable shows are sequels, 228 have a usable prequel score; **15 shows had a prequel dropped by the date rule** (listed in `reports/model_a_data_funnel.md`) (§7).
7. **Pipeline shape.** Python (pure functions) writes `model_a_snapshots`; an aggregation pipeline `$match` trainable, `$lookup` the candidate metadata, `$project` only named columns (no `current_*` field can pass), `$set` the split (train <= 2023, validation 2024, test 2025 to Summer 2026), `$merge` into `model_a_features` by `_id`. Re-running gives identical output; index on `split`. The split is also assigned in Python for the report, and the script asserts both agree and that the splits do not overlap in time (§5, §7).
8. **Data funnel report.** `reports/model_a_data_funnel.md` is committed and deterministic (no timestamps). It has no feature-label correlations.

**v1.9 (2026-10-19)**, TASK 010 (trend collection, window 2 = the label window):
1. **w2 union-width cap = 14 days.** `make_w2_batches` sorts by finale day, at most 10 shows per batch, and starts a new batch when the union window would exceed `W2_MAX_UNION_DAYS`. The cap was chosen by a cost model, not by feel: with no releasing filter, w2 returns one record per show-day of the union window, so cost = records // 50 + 1 per batch. Predicted for the 1,377 shows with w1 data: cap 12 = 666 requests, **cap 14 = 548**, cap 20 = 568, cap 40 = 638. A w2 window is 12 days on its own, so 14 lets only near-identical finales share a batch. Cap 14: 323 batches, 18,658 records (§6).
2. **Labels are data, not features.** Primary label = the last scored record with `releasing: true`. Secondary label = the scored record nearest to finale + 7 days within +5..+9. Both are computed only from `snapshots_w2`; feature code must never read it (TASK 011 asserts this). Flags (diagnostics, nothing is excluded here): `no_transition`, `finale_episode_mismatch`, `label_at_window_edge` (§7).
3. **Shows without w1 get `w2_status: skipped_no_w1`** (54 shows) and cost no request: no features means a useless label (§6).
4. **ONA is not excluded as a class.** The 52 ONA shows stay; they are judged by the per-show rules (binge, ep3 snapshot), not by format (§7).
5. **`marker_disagreement` flag** (`markers.flags.marker_disagreement`, `markers.disagreement_episodes`): true when a trend marker and the schedule marker for episode 1-4 differ by more than one day. 16 of 1,377 shows (1.2%): ep1 1, ep2 6, ep3 7, ep4 9. Nothing is excluded; Model A is trained with and without them as a sensitivity (§7).
6. **ep3-window rule: TBD.** The rule is "diagnose first; at most ONE variant, named by the instructor before any training". The variant is not named yet, so it is not implemented (§7, §16).
7. **Request budget.** w2 cap 800 for the task, minus 1 reserved for `probe_trends_single`; the cap counts earlier runs from `sync_runs` (job `score_trends_w2`). Model A total so far: TASK 007 = 77, TASK 008 = 155, TASK 009 = 839, TASK 010 = 1 (developer test batch) + Nirav's run (about 548 predicted).

**v1.8 (2026-10-18)**, TASK 009 (trend collection, window 1):
1. **Per-window statuses and "trainable".** Each window has its own status on `model_a_candidates`: `w1_status` and `w2_status`, each `collected` or `no_records`. The two windows live in separate arrays in `score_trends` (`snapshots_w1`, `snapshots_w2`), so each can be re-collected on its own. A show is **trainable** when both windows are collected and it has an episode-3 snapshot and a label; that field is computed in TASK 010, not here (§5, §7).
2. **`is_complete` = pair coverage.** The optional early stop in `anilist.collect_pages` is true when the rows already contain every (show, episode) pair the query asked for (`covers_every_pair`); each show has at most one schedule row per episode, so a page of exactly shows × episodes rows needs no second request. It is tested; if a pair is missing or rows repeat, it keeps paging (§4.1).
3. **w2 is batched by finale date WITHOUT the releasing filter.** After the finale the records are `releasing: false`, and the secondary label (finale + 5…9 days) needs them, so w2 returns a record for every show-day of the union window. The projected w2 cost is about 923 requests on union windows (floor 430) (§6).
4. **The finale is validated from the trend transition.** M(final) comes from the airing schedule; the last `releasing: true` record (the releasing → not-releasing transition) is used to check it, and the primary label is that last releasing record (§7).
5. **Trend sort rule.** Trend queries sort `[MEDIA_ID, DATE]` (both are in AniList's `MediaTrendSort`; `date_greater`/`date_lesser` are plain `Int` Unix seconds). Sorting by DATE alone leaves ties between the shows of a batch on the same day, and an unstable tie order can skip or repeat rows across pages. We also dedupe on `(mediaId, date)`, count the duplicates, and trim to each show's own window in Python (§4.1, §6).

6. **40-day union cap (after the pilot).** `make_w1_batches` sorts by w1 start and starts a new batch when it reaches 10 shows OR adding the next show would make the batch's union window wider than `W1_MAX_UNION_DAYS` = 40. A w1 window longer than 40 days stays alone. Reason: with `releasing: true` AniList returns a record for every AIRING day inside the union window, so a wide window downloads many rows that are then trimmed away (§6).
7. **Model-based stop rule.** The airing-overlap model predicts the raw records of a batch: for each show, the overlap of the union window with the show's airing period (day after episode 1 → finale day). It matched the 6 real batches of the pilot within 6% (tested against a fixture, each within 10%). After every batch the collector compares cumulative actual with predicted records; after at least 10 batches it stops if the ratio exceeds 1.15, and logs both totals to `sync_runs`. This replaces the pilot's 1.3× rule against the own-window estimate, which tripped on a wrong yardstick. Predicted requests per batch = records // 50 + 1 (an exact multiple of 50 costs one extra empty page, as real batches showed) (§6).
8. **Binge releases fall under M(3) < M(4).** A show released all at once (start date = end date, or M(1) = M(final)) cannot have M(3) < M(4); it is reported as `m3_not_before_m4` with the sub-label `binge` (`is_binge`) and excluded by the ep3 rule in TASK 010, not before (§7).
9. **`m1_unknown` → ep1 features null, show kept.** If M(1) is unknown from both the schedule and the trend records, only the episode-1 features are null (the model must handle missing ep1 features); the show is not excluded. Throwing away good rows is its own kind of bias (§7).
10. **w2 = one contiguous window** `[M(final) − 1, M(final) + 10]`, fetched without the releasing filter and batched by finale date with the same size and width cap (§6).

Also recorded: the request cap (1,100 for the task) counts every earlier run of the script, read from `sync_runs` (job `score_trends_w1`).

**v1.7 (2026-10-17)**, TASK 008 (airing markers and trend windows):
1. **Pagination stop rule:** a paged AniList query stops when `hasNextPage` is false OR a page has fewer rows than `perPage`. It is one shared helper, `anilist.collect_pages`, with a request-budget hook and a page limit. It also accepts an optional `is_complete(rows)` early stop: when the rows already cover everything the query could return (for the marker batches, every requested show/episode pair), no further page can exist, so the extra request AniList's `hasNextPage` would trigger on an exactly-full 50-row page is skipped (§4.1, §6).
2. **M(n) marker provenance and fallback windows (§6, §7).** Marker days come from the airing schedule, one query per batch of up to 10 shows that share the same episode count N, asking only for episodes 1–4 and N (`episode_in`); the EARLIEST row per episode wins. Every marker day is stored as a UTC datetime at 00:00 JST, the same convention as AniList's trend dates. Per show, two trend windows are stored, each padded by a day (TASK 009 trims exactly in Python, so nothing depends on whether `date_greater`/`date_lesser` are inclusive):
   - **w1** (episodes 1–4): `[M(1) − 1, M(4) + 1]` from the schedule (using the earliest and latest of the four, so an out-of-order schedule still gives a valid window); if any of eps 1–4 is missing, `[start_date − 1, start_date + 35]` with source `fallback_start_date`; no complete start day: no window (`start_date_unknown`).
   - **w2** (finale): `[M(final) − 1, M(final) + 10]`; otherwise the same from `end_date` (source `fallback_end_date`; `end_date_unknown` if absent). Neither window: `markers_unavailable`.
   - `collection_status`: `excluded` if a window cannot be built, `pending` if the finale + 9 days is still in the future (JST), else `ready`. The source of each window is recorded (`marker_source`), so every later exclusion is explainable and the fallback's effect can be measured.
   - Flags are recorded, NOT used to exclude yet (final rules come in TASK 010 once trend markers exist): `non_monotonic`, `multi_episode_premiere`, `ep4_same_day_as_ep3`, `finale_row_missing`.
3. **Popularity drift, for TASK 010.** The candidate list pre-filters on today's popularity. (a) Shows at or above 2,000 today but below it at episode 3 are removed later by the real filter (popularity at the ep3 snapshot). (b) Shows that were at or above 2,000 at episode 3 but are below it today never entered the candidate list (a survivor bias, probably small). TASK 010 must measure and report both (§6, §16 risk 17).

**v1.6 (2026-10-17)**, the instructor's rulings (TASK 007):
1. **Phase 5 order:** candidates → markers → trend windows → features (§6, §11).
2. **Eligibility adds `status = FINISHED`.** Current popularity ≥ 2,000 is a pre-filter only (§6).
3. **Candidates live in `model_a_candidates`.** Snapshot rules are Python pure functions; aggregation does the reshape + `$merge` (§5, §6).
4. **Model B "TV" = AniList format TV on both sides** (re-applied to the Kaggle sample in Phase 7). Nirav's count = 4,181; the MAL-typed count is still disclosed (§7).
5. **No 0–100 → 1–10 conversion** (removed from §7 and risk 11).
6. **Dashboard:** Kaggle test users by default, plus a Nirav tab with a banner. Nirav's drop rate is kept with its counts. Phase 8 adds a user-feature ablation (§7, §8).
7. **Burst rule → ±60 s sliding window,** in a later cleanup task (§5).
8. **OPEN-3:** the schema accepts `mediaId_in`; historical coverage per the TASK 007 probe. **OPEN-4:** FINISHED + finale + 9 days ≤ today (JST), else "pending" (§16).
9. **Merge risks 12/15; fix the v1.4 item order; fix §4.1's cap line** per the TASK 007 check (§4.1, §16).

**v1.5 (2026-10-10)**, project refocus (revised TASK 006):
1. **Purpose: a portfolio/showcase project.** Nirav is not a daily user, so scope favours ML and data-engineering depth over tracker features (§1).
2. **REMOVED phases** (numbers kept so devlog references stay valid): Phase 4 (TV/movie tracker), Phase 10 (music / ytmusicapi), Phase 11 (TV Model A, already dropped in v1.4). Parts B/D/E of the earlier TASK 006 are cancelled; TVMaze is not adopted (§11, §17).
3. **Kept scope:** AniList sync (Phase 3, done), Model A (Phases 5–6), Model B (Phases 7–8), Streamlit dashboard (Phase 9), polish + deployment (Phase 12) (§2, §11).
4. **Dashboard pages:** Home, Season Forecast, Will It Be Dropped?, Model Report, About & Credits, plus an optional read-only "My List" view (§8).
5. **Demo profiles:** (a) anonymous held-out Kaggle TEST users, predicted drop probability vs what actually happened; (b) Nirav's own synced list (his consent). **Never other AniList users' lists** (§8).
6. **Nirav's personal features use the same filter as training** (TV, non-adult, completed vs dropped), and the Model Report discloses where his profile sits relative to the training users (§7). `reports/profile_vs_training.md` measured it. With the TV-format filter: 4,181 labelled entries (percentile 99.98; the training maximum is 4,434, so inside the range but at the extreme top) and a 3.0% drop rate (percentile 43, typical). **But 493 of his 617 `TV_SHORT` entries are typed `TV` on MAL**, so counted the way MAL types shows his count is 4,674 to 4,791, **above the training maximum**. Safe statement: his profile is at or beyond the edge of the training range for volume.
7. **Positioning:** "unified tracker" wording removed; the uniqueness is Model A + Model B + their combination (§1).
8. **Deployment** is decided in Phase 12, not now: a hosted Streamlit app conflicts with the Atlas IP allowlist (risk 15). Options then: a demo snapshot without live DB access, or other approaches (§11, §16).
9. **Origin rule:** burst detection replaces the fixed `MAL_IMPORT_CUTOFF`: an entry is "mal_import" if ≥ `IMPORT_BURST_MIN_ENTRIES` (50) entries share its `createdAt` UTC minute; a missing `createdAt` counts as "mal_import" (§5).
10. **Sync improvements:** Atlas is pinged before any AniList request (fail fast); a sync is skipped when the last one finished under `SYNC_MIN_INTERVAL_HOURS` (24) ago, unless `--force` (§5).
11. **Rejected alternatives** are collected in a new §17 (Trakt, TMDB, TVMaze, MAL-as-tracker, own anime tracker, and others); they are interview material.

**v1.4 (2026-10-10)**, the instructor's rulings after the TASK 006 terms check:
1. **TMDB rejected.** Its API terms (https://www.themoviedb.org/api-terms-of-use) prohibit use *"in connection with, including for training, a machine learning (ML) or artificial intelligence (AI) based Application"*; Episode Three is an ML application (§4.3).
2. **Phase 11's TMDB-based TV Model A is dropped** (§2, §11, §16).
3. **Trakt rejected** for Phase 4: free accounts are limited to 250 watchlist items and (since July 2026) one connected community app, the limits keep changing, and OAuth with refresh tokens adds work (§4.2). The TV/movie approach follows in a revised TASK 006: **TV via TVMaze, movies as minimal manual entries**; our database is their source of truth, so backups are needed from Phase 4.
4. **`--stale` rule deviation (TASK 005):** an imported entry is listed only while `updated_at ≤ created_at + IMPORT_EDIT_GRACE_SECONDS` (60), i.e. until it is edited on AniList. **The 180-day rule still applies** to every CURRENT/PAUSED entry, imported or not (confirmed in code and by a test) (§5).
5. **AniList sync safety (TASK 006 Part C):** AniList entry documents carry `source: "anilist"`; the sync reads and deletes **only** documents matching `source = "anilist"` AND `username`, so manual TV/movie entries in `my_entries` can never be deleted by it. `synced_at` is renamed `content_changed_at` (last time the content actually changed) on AniList entries and titles (§5).
6. **Full MAL history re-imported (2026-10-10):** Nirav replaced his 139-entry list with his full history, **12,735 entries** (COMPLETED 12,017, PLANNING 338, DROPPED 203, PAUSED 103, CURRENT 74), all created at 12:59 UTC. `MAL_IMPORT_CUTOFF` moved to 2026-10-10 14:00 UTC, so all are `origin: "mal_import"`. A sync is now **26 requests** (500 entries per chunk, ~1 min); `episode_three` is 15.2 MB (§5, §6).

**v1.3 (2026-10-08)**, the instructor's rulings after TASK 004, plus the tracker decision:
1. Model B data **CLEARED**. TASK 004's PARTIAL is accepted: the Phase 7 importer drops and logs undocumented status codes (0/5/33/55) and duplicate pairs (§4.6).
2. Adult filter = **OR**: exclude if `Genres` contains "Hentai" OR `Rating` starts with "Rx" (§4.6).
3. Model B **show-level features come from AniList** for both training and inference anime (fetch ~4,600 training anime via `idMal_in`, ~95 requests, minimal fields). The drop-share feature uses AniList `stats.statusDistribution` for both. The training-user smoothed drop rate is a Phase 8 experiment. Flag: the drop share of currently airing shows is immature (§7).
4. Known coverage gap: the Kaggle data has no anime after ~2020 (0/10 recent shows present); this is why ruling 3 exists. README limitation (§4.6).
5. Storage estimate for `mal_user_lists` ≈ 81 MB (mean 170 entries/user) (§5).
6. 262 TV anime with unknown episode counts are excluded for v1; note it in the Phase 8 report (§4.6).
7. **Tracker decision:** AniList is Nirav's tracker. Our own anime tracker in MongoDB is NOT allowed (AniList terms, clause 5). MAL was considered and rejected. TV/movies: decided in Phase 4 (§4.1, §5).
8. Status mapping AniList → MAL training codes (§5).
9. Entry `origin` = "mal_import" or "anilist", from the real `createdAt` data. Imported entries have stale progress and mostly unset dates; Model B never uses progress or dates (§5).

**v1.2 (2026-10-07)**, the instructor's rulings after the TASK 003 probe:
1. Model A season window: **Fall 2018 → Summer 2026**. Earlier seasons are excluded (no usable daily trend records) (§6).
2. New eligibility filter: exclude shows whose episode duration is < 10 min (§6).
3. Trend dates are **JST days**; "has score" means `averageScore > 0` (§4.1, §7).
4. Marker day M(n) defined (§7).
5. ep3 and ep1 snapshot definitions, with the `multi_episode_premiere` flag (§7).
6. **Primary finale label = the last releasing record** (finale-day record), stored with `label_source`. Finale +7 days is a secondary sensitivity label reported in Phase 6 (§7).
7. Collection method = **option C**: `mediaId_in` batches of ~10, date windows only; every query names only the filters it uses (§4.1, §6).
8. Risk 4 rewritten: `X-RateLimit-Remaining` does not predict 429s; `Retry-After` is the real protection (§4.1, §16).
9. Open item for Phase 5: test `airingSchedules` with `mediaId_in` (§16).
10. Open item: confirm Summer 2026 shows have reached finale + 7 days before counting them (§16).
11. Model B data decided: the hernan4444 Kaggle dataset for v1, with an optional later time-based test on the svanoo 2022 dataset (§4.6, OPEN-1).

Also updated: §9 pandas, numpy, pyarrow and pytest installed in TASK 004.

**v1.1 (2026-10-04)**, after TASK 002:
1. `mal_user_lists._id` is a prefixed string, `"mal_user:<id>"`. No exceptions to the `_id` convention (§5).
2. Storage estimate revised: an embedded user-list entry is about 95 B in BSON, so `mal_user_lists` ≈ 95 MB and the project ≈ 145 MB. Measure with `dbStats` right after the import (§5).
3. Constraints: no weekly-hour cap and no deadline; phases are sized for quality, not speed (§14).
4. Model A snapshot definitions (ep1, ep3, finale) are **PENDING TASK 003**, because `MediaTrend.episode` is the episode released on that day (§7).
5. New standing engineering rules: batch writes, timeouts on every network call, resumable long jobs (§5).
6. Workflow: small commits, one per logical change (§10).

Also updated: §9 `requests` installed in TASK 003 (needed for the probe); §5 sample dataset dropped in TASK 002.

**v1.0 (2026-10-04):** first version.

## 1. Goal and positioning

**The problem.** Trackers record what you've watched, but they can't answer two questions every viewer has: "Is this new show worth continuing?" and "Will I actually finish this?"

**Purpose (v1.5).** A portfolio/showcase project, not a daily-use app. Nirav is not a daily user, so scope favours ML and data-engineering depth over tracker features.

**One-sentence pitch.** Two ML models on anime data: one predicts a new anime season's final score after only three episodes, the other predicts whether a viewer will finish or drop a show. A read-only copy of the author's AniList list demonstrates them on a real profile.

**What is NOT unique (say this openly in the README):**
- Tracking anime lists: AniList, MyAnimeList, Simkl and others already do this. This project is not a tracker and does not replace one; AniList stays the source of truth.
- Anime recommenders and score/popularity predictors exist. A model that predicts a score is not new in itself; the specific framings below are what we found no existing tool for.

**What IS unique (as far as our research found):**
- Model A: predicting a season's *final* score from data available after episode 3.
- Model B: a per-user finish-vs-drop predictor.
- The two combined: Model A's prediction feeds Model B for currently airing shows.

**Claims Nirav must never make:**
- "Nothing like this exists" or "the first tracker that..."
- "Predicts whether you'll like a show" (Model B predicts finishing vs dropping, not enjoyment).
- Any accuracy number not produced by our own test-set evaluation.
- That the models use real-time data if they use snapshots.
- Anything implying endorsement by AniList or MyAnimeList (the source of the Kaggle data).
- That this is a tracker, or a replacement for AniList (v1.5).

## 2. Scope

**MVP features (v1.5):**
1. Read-only sync of Nirav's AniList list into MongoDB (done, Phase 3).
2. Model A (anime only), trained and evaluated against baselines.
3. Model B (anime only), trained and evaluated against baselines.
4. Streamlit dashboard: Home, Season Forecast, Will It Be Dropped?, Model Report, About & Credits, plus an optional read-only "My List" view.
5. Polish and a deployment decision (Phase 12).

**Removed in v1.5 (reason: portfolio focus, Nirav is not a daily user):** the TV/movie tracker (Phase 4), YouTube Music and anime theme songs (Phase 10), and the TV Model A (Phase 11, already dropped in v1.4 because TMDB's terms prohibit ML/AI use). See §17.

**Out of scope:** Java/JavaFX, desktop widget, FastAPI service, Spotify, multi-user accounts, survival analysis, a TV/movie tracker, music features, writing data back to AniList, tracking anime for anyone but Nirav.

**MVP definition of done:**
- The AniList sync runs repeatedly without creating duplicates.
- Both models have a committed evaluation report showing results against every baseline.
- All MVP dashboard pages work locally.
- Tests pass.
- The README draft includes the results table and an honest limitations section.

## 3. Features (what Nirav sees)

| Feature | On screen | What it does |
|---|---|---|
| Anime sync | "Last synced" time on Home | Pulls Nirav's AniList list and upserts it into MongoDB (read-only) |
| Season Forecast | Current-season anime with at least 3 aired episodes: episode-3 score, predicted finale score ± typical error | Model A |
| Will It Be Dropped? | Predicted drop probability per show, for demo profiles (held-out Kaggle test users, and Nirav) | Model B |
| Model Report | Metrics vs baselines, error charts, and where Nirav's profile sits relative to the training users | Reads committed evaluation reports |
| About & Credits | Data-source credits (AniList, the Kaggle dataset), limitations | Satisfies attribution terms |
| My List *(optional)* | Read-only view of the synced AniList list | `my_entries` + `titles` |

## 4. Data sources

### 4.1 AniList GraphQL (anime: Nirav's list, metadata, score trends)
- **Endpoint:** `POST https://graphql.anilist.co`, JSON body `{"query": ..., "variables": ...}`. Docs: https://docs.anilist.co
- **Auth:** none for public data. Nirav's list must be public, or we add OAuth later. No account or key needed for MVP.
- **Rate limit:** the API is currently degraded and limited to 30 requests per minute as a temporary measure, normally 90. Exceeding it gives a 1-minute timeout, and a separate burst limiter blocks too many requests in a very short period.
  - **Our rule:** one shared helper sleeps about 2.2 seconds between requests (≈27/min), and on HTTP 429 waits for `Retry-After` seconds before retrying.
  - **v1.2:** responses show `X-RateLimit-Limit: 30`, but 429s also arrive while `X-RateLimit-Remaining` is 20+ (a hidden limiter, TASK 003). `Retry-After` is the real protection; `Remaining` cannot be used to avoid 429s.
- **Query rules (v1.2, from TASK 003):**
  - Every query names only the filters it uses. Filters passed as `null` are not ignored: `mediaId_in: null` → HTTP 500, `episode_lesser: null` / `date_greater: null` → HTTP 400.
  - Paginate with `hasNextPage` only; `pageInfo.total` is a placeholder (always 5000).
  - Trend `date` values are stamped at 00:00 JST: all day arithmetic uses **JST days**. A record "has a score" only if `averageScore > 0` (each show's first releasing day has 0).
- **Key queries and fields:**
  - **Nirav's list:** `MediaListCollection(userName, type: ANIME)` → `lists { entries { status progress score startedAt completedAt updatedAt media { id idMal ... } } }`. Entries come in chunks, max 500 per chunk, so loop chunks.
  - **Season listing:** `Page(perPage: 50) { media(season, seasonYear, type: ANIME, format_in: [TV, ONA]) {...} }`. Page allows max 50 entries per page.
  - **Score trends:** `Page { mediaTrends(mediaId, releasing: true, sort: DATE) { date episode averageScore popularity inProgress trending } }`. Media trends are documented as the media's daily trend stats, with a filter for stats recorded while the media was releasing.
  - **Media fields we keep:** `id idMal title format episodes duration season seasonYear source countryOfOrigin isAdult genres tags{name rank} studios(isMain:true){nodes{name}} averageScore popularity relations{edges{relationType node{id}}} coverImage{medium}`.
- **Terms of use (important):** AniList is free for non-commercial use, prohibits using the API as a backup or data storage service, prohibits hoarding or mass collection of data, and prohibits use within competing services such as list/tracker services, unless they provide significant sustained syncing with AniList. For purely educational projects like school assignments, they say they tend to be lenient on the mass-collection rule.
  - **Design consequences:**
    - AniList stays the source of truth for Nirav's anime. We only *read* and sync it; we never maintain a separate anime list.
    - **Tracker decision (v1.3).** AniList is Nirav's tracker. Clause 5 of https://docs.anilist.co/guide/terms-of-use prohibits using the API within competing, non-complementary services of the same nature (including anime list/tracker services), for user data and media data. So this app is a **dashboard on top of AniList**: it reads only Nirav's own public list (`MediaListCollection`, no OAuth), never writes to it, never offers tracking to others, stores only fields the app uses, and does not fetch `notes`. Building our own anime tracker in MongoDB is **not allowed**. MAL was considered as the tracker and rejected (its API terms are unverified, and it carries the same "competing service" risk). TV/movies are decided in Phase 4 (AniList's rule does not apply there).
    - AniList's docs say `MediaListCollection` is capped at the 11,000 most recently updated entries, but a chunked fetch returned **all 12,735** of Nirav's entries (v1.6: that cap line was wrong for chunked requests, at least here). Chunked with `chunk`/`perChunk` (max 500) + `hasNextChunk`. Scores are fetched as `score(format: POINT_100)`.
    - **Unknown username:** HTTP 404, `errors: [{"message": "User not found"}]`, `data.MediaListCollection: null` (TASK 005); the sync turns it into a clear error.
    - Model A collection stays modest (about 1,000 shows).
    - We do not mass-collect other users' lists (see OPEN-1).
    - The app name never contains "AniList".

### 4.2 Trakt (TV and movies: Nirav's history): **REJECTED (v1.4)**
- **Why rejected:** free accounts are limited to 250 watchlist items and, since July 2026, one connected community app; the limits keep changing; OAuth with refresh tokens adds work. The v1.0 notes below are kept for reference only.
- **Base URL:** `https://api.trakt.tv`. Headers: `trakt-api-version: 2`, `trakt-api-key: <client_id>`, `Authorization: Bearer <token>`. Docs: https://trakt.docs.apiary.io
- **Auth:** OAuth 2.0 device flow: request a device code from /oauth/device/code, then poll /oauth/device/token, the flow intended for TV, console, and CLI apps.
- **Accounts to create:** a Trakt account and an API app (gives client ID and secret, stored in `.env`).
- **Endpoints (verify in docs during Phase 4):** `GET /sync/watched/shows`, `GET /sync/watched/movies`, `GET /sync/history`, and `GET /users/hidden/dropped`, which retrieves the user's dropped shows.
- **Rate limit:** a Trakt GitHub issue this week cites 500 unauthenticated GET requests per 5 minutes. Authenticated limits are in the docs. We make only a handful of calls, but still handle HTTP 429.
- **Caveat:** Trakt is changing account limits in 2026. Free accounts get a bigger watchlist of 250 instead of 100. Watch history isn't affected for our scale.

### 4.3 TMDB (later: posters, TV episode ratings): **REJECTED (v1.4)**
- **Why rejected:** TMDB's API terms (https://www.themoviedb.org/api-terms-of-use) prohibit using the TMDB APIs or TMDB Content *"in connection with, including for training, a machine learning (ML) or artificial intelligence (AI) based Application"*. Episode Three is an ML application, so TMDB is not used anywhere: no tracker metadata and no TV model. (TASK 006 terms check; the pages were read via search extracts because Nirav's ISP blocks themoviedb.org at DNS level and the site serves a bot challenge to scripts.)
- The v1.0 notes below are kept for reference only.
- **Base URL:** `https://api.themoviedb.org/3`. Auth: API Read Access Token as a Bearer header. Account and API key application required.
- **Endpoint:** `GET /tv/{series_id}/season/{season_number}`, whose response includes episodes with `vote_average` and `vote_count`.
- **Rate limit:** TMDB disabled its legacy limits in 2019 but still has upper limits somewhere around 40 requests per second, and asks you to respect 429s.
- **Terms:** free for non-commercial use with attribution; you must use the TMDB logo and show the notice that the product uses the TMDB API but is not endorsed or certified by TMDB, inside an About or Credits section. A third-party summary says the terms forbid caching TMDB data for longer than six months; verify in the terms when we reach that phase.

### 4.4 ytmusicapi (YouTube Music): **REMOVED (v1.5)**
- **Removed with Phase 10:** music features are not part of the portfolio story, and the library is unofficial and can break. Notes below kept for reference only.
- **Docs:** https://ytmusicapi.readthedocs.io (stable docs are version 1.12.3). Unofficial and can break.
- **Auth:** the docs call OAuth the simplest authentication method, but YouTube removed ytmusicapi's shared OAuth client in November 2024, so you need your own client ID from Google Cloud. The CLI now labels browser-cookie setup as deprecated. **OPEN-7.**
- **Calls:** `get_history()`, `get_library_playlists()`, `get_playlist()`, `get_lyrics()`.
- **Caveat:** history items carry relative labels ("Today", "Yesterday") rather than exact timestamps. Verify in Phase 10. Deduplication will rely on observed order, not timestamps.

### 4.5 AnimeThemes (theme songs): **REMOVED (v1.5)**
- **Removed with Phase 10** (see §4.4). Notes below kept for reference only.
- **Use GraphQL** at `https://graphql.animethemes.moe` (explorer: `/graphiql`). The JSON:API is deprecated and will be removed.
- **Rate limit:** 90 requests per minute; respect `Retry-After`.
- Exact query (anime by AniList ID → themes → songs → artists) to be confirmed in the explorer during Phase 10.

### 4.6 Kaggle MyAnimeList 2020 dataset (Model B training data, recommended)
- https://www.kaggle.com/hernan4444/anime-recommendation-database-2020 (manual download with a Kaggle account).
- `animelist.csv` holds every user's anime with score, watching status, and number of episodes watched: 109 million rows covering 17,562 anime and 325,772 users, about 1.9 GB. Users are numeric IDs, not usernames.
- **Caveat:** it includes adult anime, which we filter out. The license still needs checking on the Kaggle page (Task 004).
- **Decided for v1 (v1.2):** Kaggle shows License = CC0: Public Domain (Version 7, updated ~2021, update frequency "Never"). The data was scraped from MyAnimeList via Jikan, and MAL's terms restrict aggregation, so: non-commercial use only, never commit raw data or user-level rows, and the README states "not affiliated with MyAnimeList" plus the limitation "2020 snapshot; shows after 2020 are absent". Details: `docs/data-notes/kaggle-mal-2020.md`.
- **Optional later:** the svanoo "MyAnimeList Dataset" (2022-03-27 snapshot, has status and `last_interaction_date`, ~14 GB) for a time-based test; a small recent AniList sample only after emailing contact@anilist.co.

### OPEN-1: Model B training data
- **(a) Kaggle MAL 2020 sample.** No API collection, no terms risk, data already anonymized. Downsides: 2020 data, MAL users rather than AniList users.
- **(b) Collect AniList user lists.** Fresh data, but conflicts with the no-mass-collection rule unless AniList agrees.
- **(c) Both:** train on Kaggle, then validate on a small AniList sample (about 300 users) only after emailing contact@anilist.co.
- **Recommendation: (a) for MVP, (c) as an optional extension.** It also gives a good interview answer: "I read the API terms and designed around them."
- **Decided (v1.2): (a)**, the hernan4444 Kaggle dataset, for v1. See §4.6 for the later options.
- **CLEARED (v1.3).** TASK 004's PARTIAL is accepted: the Phase 7 importer drops and logs rows with undocumented status codes (0, 5, 33, 55; 540 rows) and duplicate `(user_id, anime_id)` pairs.
  - **Adult filter = OR:** exclude an anime if `Genres` contains "Hentai" OR `Rating` starts with "Rx".
  - **262 TV anime with unknown episode counts are excluded** for v1; note it in the Phase 8 report.
  - **Coverage gap:** the data has no anime after ~2020 (max MAL_ID 48,492; 0/10 recent shows present). README limitation. This is why Model B's show-level features come from AniList (§7).

## 5. MongoDB design

**Database:** `episode_three` (tests use `episode_three_test`).

**Free-tier constraints that shape the design:**
- Storage is capped at 0.5 GB, counting uncompressed BSON of all documents plus their indexes.
- 100 operations per second, so bulk writes use `insert_many` / `bulk_write`.
- Aggregations ignore `allowDiskUse`, pipelines max out at 50 stages, and in-memory sorts are limited to 32 MB, so heavy joins run in pandas instead.
- No server-side JavaScript.
- The cluster pauses after 30 days with zero connections.

**Conventions:** readable snake_case field names, dates stored as BSON dates in UTC, string `_id`s prefixed with their source so IDs from different sources never collide. Every sync uses upserts keyed on `_id`, so re-running never duplicates.

**Standing engineering rules (v1.1):** round trips from Nirav's network take 0.2–1.4 s (TASK 002), so:
- Any job that writes more than a few documents uses `insert_many` / `bulk_write`, never one write per document in a loop.
- Every network call has a timeout.
- Long jobs are resumable: they skip work already done and log progress (to `sync_runs`, or to files for probes).

### Collections

**`titles`**: one document per anime, show, or movie. Indexes: `media_type`; `mal_id` (to join with Kaggle data); `(season_year, season)`.
```json
{
  "_id": "anilist:154587",
  "source": "anilist",
  "media_type": "anime",
  "title": {"romaji": "Sousou no Frieren", "english": "Frieren: Beyond Journey's End"},
  "mal_id": 52991,
  "format": "TV", "episodes": 28, "duration_min": 24,
  "season": "FALL", "season_year": 2023,
  "source_material": "MANGA", "country": "JP", "is_adult": false,
  "genres": ["Adventure", "Drama", "Fantasy"],
  "tags": [{"name": "Elf", "rank": 95}],
  "main_studios": ["Madhouse"],
  "relations": [{"type": "SEQUEL", "id": "anilist:182255"}],
  "cover_url": "https://...",
  "current_average_score": 90,
  "current_popularity": 420000,
  "fetched_at": {"$date": "2026-10-05T10:00:00Z"}
}
```
TV and movies use IDs like `"tmdb_tv:1396"` / `"tmdb_movie:603"`, with Trakt IDs stored in `trakt_ids`. Values above are illustrative. *(v1.4: TMDB and Trakt are rejected; TV/movie ID formats come with the revised TASK 006.)*

**`my_entries`**: a read-only copy of Nirav's AniList list entries (v1.3; AniList is the tracker), one document per AniList list entry. *(v1.4 planned hand-entered TV/movie entries with `source: "manual"`; cancelled in v1.5. The `source` field and the scoped deletion filter stay as a safety rule.)* References `titles` via `title_id`. Indexes: `title_id`, `mal_status_code`. Entries deleted on AniList are deleted here on the next sync. Documents are only written when their content changed, so a re-sync of unchanged data writes nothing.
```json
{
  "_id": "anilist_entry:123456789",
  "source": "anilist",
  "username": "npshetty25",
  "title_id": "anilist:154587",
  "anilist_status": "COMPLETED",
  "mal_status_code": 2,
  "repeating": false,
  "progress": 28,
  "score_100": 95,
  "started_at": {"year": 2024, "month": 1, "day": null},
  "completed_at": null,
  "created_at": {"$date": "2026-10-08T08:57:54Z"},
  "updated_at": {"$date": "2026-10-08T08:57:54Z"},
  "origin": "mal_import",
  "content_changed_at": {"$date": "2026-10-08T12:00:00Z"}
}
```
- **Deletion scope (v1.4):** the AniList sync reads and deletes only documents matching `source = "anilist"` AND `username` (`stored_entries_filter`, `entry_deletion_filter`). Manual entries can never match; a pure-function test proves it.
- **`content_changed_at` (v1.4, was `synced_at`):** the last time the document's content actually changed. Unchanged documents are not rewritten. Used on AniList entries and AniList titles; existing documents were migrated by `scripts/migrate_anilist_docs.py`.
- **`--stale` report (v1.4):** lists CURRENT/PAUSED entries that are either (a) imported and not edited since (`updated_at ≤ created_at + IMPORT_EDIT_GRACE_SECONDS`, 60 s), or (b) not updated for 180 days. Rule (b) applies to all entries, imported or not.
- **Status mapping (v1.3)** AniList → MAL training codes: CURRENT → 1, COMPLETED → 2, REPEATING → 2 (`repeating: true`), PAUSED → 3, DROPPED → 4, PLANNING → 6.
- `score_100` is `null` when unscored (AniList returns 0). `started_at`/`completed_at` keep AniList's FuzzyDate parts (any may be null) or are `null` when entirely unset; that is normal, not an error.
- **`origin` (v1.3; burst detection since v1.5):** an entry is "mal_import" if at least `IMPORT_BURST_MIN_ENTRIES` (50, a named constant) entries share its `createdAt` UTC minute; otherwise "anilist". A missing `createdAt` counts as "mal_import". *(v1.26: now a sliding window: ≥ 50 entries, itself included, with `createdAt` within ±60 s.)* This replaces the fixed `MAL_IMPORT_CUTOFF` date, which broke when Nirav re-imported. Evidence: the full MAL history (12,735 entries) was created in one minute (2026-10-10 12:59 UTC); the first 139-entry import (2026-10-08) was also one burst. *(v1.6: this rule will become a ±60-second sliding window in a later cleanup task, because a burst straddling a minute boundary can be split and missed.)* Imported entries have stale progress and mostly unset dates; statuses are roughly correct. Model B never uses progress or dates as features, so imported COMPLETED/DROPPED entries are usable as personal history.
- `sync_runs` (one per sync): `_id` "sync:anilist:<UTC ISO time>", job, username, started_at, finished_at, requests_used, counts (fetched, inserted, modified, unchanged, deleted, by_status, titles).
- **Sync behaviour (v1.5):** (1) Atlas is pinged **before** any AniList request, so a refused database connection costs 0 requests (a full sync is 26 requests); (2) if the newest finished `sync_runs` document for this username and database is under `SYNC_MIN_INTERVAL_HOURS` (24) old, the sync prints "synced X h ago, use --force" and makes 0 requests; `--force` overrides it.
Status is normalized across sources to: `watching | completed | dropped | planning | paused | repeating`.

**`model_a_candidates`** (v1.6): every show AniList lists for Fall 2018 → Summer 2026 (TV/ONA, Japan, non-adult, current popularity ≥ 2,000 as a pre-filter), one document per show, with `eligible` and `exclusion_reasons` (format, country, adult, episodes_unknown, episodes_out_of_range, duration_unknown, duration_short, not_finished). It is separate from `titles`, so the list sync never touches it and it can be rebuilt freely. Fields: static show data (title, format, status, episodes, duration_min, season, season_year, dates, source_material, genres, main_studios, relations with prefixed ids) plus `current_average_score` and `current_popularity` (ANALYSIS ONLY, never features) and `listed_at`. Indexes: `(season_year, season)`, `eligible`. Per-season completion is recorded in `sync_runs` (job `model_a_candidates`). **From TASK 008 (v1.7)** each eligible show also gets: `markers.schedule` {ep1, ep2, ep3, ep4, final} (UTC datetimes at 00:00 JST, or null) and `markers.flags`; `marker_source` {w1, w2} (`schedule`, `fallback_start_date`, `fallback_end_date`, or null); `trend_windows` {w1, w2} each {from, to} or null; `collection_status` (`ready`, `pending`, `excluded`) with `collection_reasons`; and `markers_fetched_at`. A re-run skips shows that already have `markers_fetched_at`; progress is logged in `sync_runs` (job `airing_markers`).

**`score_trends`** (v1.8): time-series snapshots for Model A, stored as **one document per anime with embedded arrays, one per window**. The arrays are small (about 20–40 daily records for w1), so embedding is safe and one read returns a show's history. Index: `(season_year, season)`. A window's array is written only after ALL its pages arrived (one `bulk_write` per batch), so a crash never leaves half a show's history.
```json
{
  "_id": "anilist:154587",
  "season": "FALL", "season_year": 2023,
  "snapshots_w1": [
    {"date": {"$date": "2023-10-05T15:00:00Z"}, "episode": null, "average_score": 87, "popularity": 152000,
     "in_progress": 98000, "trending": 1200, "releasing": true}
  ],
  "n_snapshots_w1": 24,
  "w1_collected_at": {"$date": "2026-10-18T09:00:00Z"}
}
```
`date` is the BSON UTC datetime that equals 00:00 JST of that day (the same convention as the marker days). `snapshots_w2` / `n_snapshots_w2` / `w2_collected_at` are added the same way by the finale collection. `model_a_candidates` carries `w1_status` / `w1_collected_at` (and later `w2_*`): `collected`, or `no_records` when a show has no record inside its window. Snapshots are trimmed to the show's own window.

**`model_a_features`**: one row per eligible anime, built by an aggregation pipeline. Index: `split`.

**`forecast_candidates`** and **`forecast_trends`** (v1.21): the season forecast's own copies of the candidate and trend documents (same fields as `model_a_candidates` / `score_trends`, plus `role: "forecast"`, `cover_url`, `episodes_aired`, `forecast_status`, `forecast_reasons`, `ep3`, `predicted_finale`, `actual_finale`). Never read by training or evaluation code; Model A's builders refuse `role: "forecast"`. Progress in `sync_runs` (`_id` `season_forecast:<SEASON>:<YEAR>`, per-stage request counts).
```json
{"_id": "anilist:154587", "split": "train", "ep1_score": 87, "ep3_score": 89, "score_delta_1_3": 2,
 "ep3_popularity": 180000, "popularity_growth_1_3": 1.4, "ep3_in_progress": 120000,
 "episodes_planned": 28, "format": "TV", "source_material": "MANGA",
 "genres": ["Adventure", "Drama", "Fantasy"], "is_sequel": false, "prequel_finale_score": null,
 "label_finale_score": 91, "ep3_snapshot_date": {"$date": "2023-10-27T00:00:00Z"}}
```

**`mal_anime`** and **`mal_user_lists`**: Kaggle data, kept in separate collections so its source is always clear.
```json
{"_id": "mal:5114", "name": "Fullmetal Alchemist: Brotherhood", "type": "TV", "episodes": 64,
 "genres": ["Action", "Adventure", "Drama"], "source_material": "Manga", "mal_score": 9.19, "members": 2248456}
```
```json
{"_id": "mal_user:12345", "split": "train", "n_entries": 143,
 "entries": [{"anime_id": "mal:5114", "status": "completed", "episodes_watched": 64, "role": "history"},
             {"anime_id": "mal:1535", "status": "dropped",   "episodes_watched": 5,  "role": "target"}]}
```
User IDs are Kaggle's numeric IDs, stored as `"mal_user:<id>"` (v1.1); no usernames are ever stored. `role` marks each entry as feature history or a prediction target (section 7).

**`model_b_anime_current`** (v1.22): fresh copies of the `model_b_anime` documents for the author's PLANNING / CURRENT shows (same fields, plus `role: "inference"` and `fetched_at`), used only to predict. Training reads `model_b_anime` only. Refreshed at most every 24 h (`sync_runs` job `model_b_anime_current`).

**`predictions`**: Index: `(model, title_id, created_at desc)`.
```json
{"model": "B", "model_version": "model_b_v1", "title_id": "anilist:21", "value": 0.31,
 "label": "drop_probability", "created_at": {"$date": "2026-11-01T12:00:00Z"}}
```

**`sync_runs`**: one log document per sync or collection run (job, started_at, finished_at, status, counts, errors). It makes long collections resumable and shows "last synced" on Home. Index: `(job, started_at desc)`.

~~**Later:** `listening_history`, `playlists`, `song_links`~~ **Removed in v1.5** with Phase 10.

### Aggregation pipelines we need
1. **Model A features (v1.6):** the marker-day, ep1/ep3 snapshot and label rules are **Python pure functions** (tested offline). MongoDB aggregation does the reshape (one row per anime from `score_trends` windows, joined with `model_a_candidates` for static features) and the `$merge` into `model_a_features`.
2. **Model B user history stats:** `$unwind` entries → `$match` role = history → `$group` by user → count, drops, drop rate. Per-genre drop rates join `mal_anime` genres in pandas, to avoid large `$lookup`s and sorts on the free tier.
3. **Anime global drop rate (training users only):** `$unwind` → `$match` split = train → `$group` by anime_id.
4. **Dashboard:** status counts (`$group`); the planning list joined to latest predictions (`$lookup` with a small pipeline).

### Storage estimate (uncompressed data + indexes)
| Collection | Size estimate |
|---|---|
| `titles` (~6,500 docs × ~2 KB) | ~13 MB |
| `score_trends` (~1,000 × ~8 KB) | ~8 MB |
| `model_a_features` | <1 MB |
| `mal_anime` (~6,000 × ~0.5 KB) | ~3 MB |
| `mal_user_lists` (5,000 users × ~170 entries × ~95 B; v1.3, measured mean 170) | ~81 MB (**v1.15 measured: 4,987 users, 813,739 entries, 72.6 MB BSON, 89 B per entry**) |
| `my_entries`, `predictions`, `sync_runs` | ~2 MB |
| *(later)* `listening_history` (~50 plays/day) | ~6 MB/year |
| Indexes (~15%) | ~15 MB |
| **Total** | **~131 MB** of 512 MB (26%) (v1.3; was ~145 MB) |

v1.1: an embedded entry such as `{"anime_id": "mal:5114", "status": "completed", "episodes_watched": 64, "role": "history"}` is about 95 B in BSON, because field names repeat in every entry. Readable names stay (they fit comfortably); shorten them only if usage passes 350 MB. **Measure with `dbStats` right after the Kaggle import.**

The sample dataset was measured (143 MB) and dropped in TASK 002.

**If usage passes 350 MB:** reduce Kaggle users to 3,000 → stop storing tags → move the Kaggle raw data to local CSVs and keep only aggregated features in Atlas → as a last resort, run a local MongoDB Community server for training data.

## 6. Data collection plan

- **Model A:**
  - Seasons **Fall 2018 to Summer 2026 (32 seasons)** (v1.2). Earlier seasons are excluded: releasing trend records are daily only from 2018-03-20, 2017 records are weekly with no popularity, and 2016 has none (TASK 003).
  - **Eligible shows (v1.6):** format TV or ONA, Japan, not adult, **status FINISHED**, 8–30 planned episodes, **episode duration ≥ 10 min** (v1.2; drops shorts and mini-dramas), and popularity of at least 2,000 at the episode-3 snapshot. The listing query pre-filters on **current** popularity ≥ 2,000, which only widens the net (popularity at episode 3 is almost always below today's) and is never a feature; the real "≥ 2,000 at the ep3 snapshot" filter is applied later from trend data. Every show's exclusion reasons are stored in `model_a_candidates` (TASK 007), so the dataset is auditable. TASK 003 estimated ~820–1,150 usable shows.
  - **Phase 5 order (v1.6):** candidates → markers → trend windows → features.
  - **Trend windows (v1.8, TASK 009):** w1 batches are sorted by start, at most 10 shows and at most 40 days of union window; the model predicts about 35,600 records and 818 requests for the 1,371 shows left after the pilot (the pilot's own-window estimate was too low, see v1.8 item 7). The w2 projection (finale-date batches, no releasing filter, one record per show-day of the union window) is about 171 batches, 29,173 records, 689 requests.
  - **Markers (v1.7, TASK 008):** about 154 batch requests for the 1,431 eligible shows (batches of up to 10 sharing the same N); `scripts/estimate_trend_budget.py` turns the stored windows into TASK 009's request estimate.
  - **Collection method (v1.2) = option C:** `mediaTrends(mediaId_in: [~10 ids])` batches with date windows only: release start → M(4), and finale → finale + 7 days. Estimated ~1,300 requests ≈ 50 min at 27/min (+~10 min of 429 waits). It stores the least data, in the spirit of AniList's no-hoarding rule.
  - Collection is resumable: the candidate listing skips seasons already recorded in `sync_runs` (0 requests unless `--force`); trend collection will skip anime already in `score_trends`.
- **Model B:**
  - Read `animelist.csv` in pandas chunks (it's too big for memory).
  - Keep TV anime only, drop adult titles, keep only completed (status 2) and dropped (status 4) entries.
  - Sample 5,000 users with at least 20 such entries (random seed 42). No API calls; about 30 minutes of local processing.
- **Nirav's data:** a sync is 26 requests (about 1 minute) for 12,735 entries at 500 per chunk. Run manually; it is skipped if the last sync was under 24 hours ago (v1.5).
- **Deduplication:** upserts on `_id` everywhere.
- **Anonymization:** Kaggle IDs are already numeric. If AniList users are ever collected (OPEN-1c), store `sha256(SALT + user_id)` with the salt in `.env`, never store names, and never publish the raw data.

## 7. The models

### Model A: Episode-3 predictor (regression)
- **Unit:** one eligible anime season.
- **Snapshots (v1.2, from the TASK 003 probe).** All days are JST days; a record "has a score" when `averageScore > 0`. `MediaTrend.episode` is non-null only on airing days (00:00 JST airings are marked on two consecutive days).
  - **Marker day M(n)** = the earliest of (a) the JST day of episode n's `airingSchedule.airingAt` and (b) the day of the first trend record with `episode = n`. Taking the earliest keeps snapshots before any reaction to episode n.
  - **ep3 snapshot** = the latest releasing record dated within **[M(4) − 3, M(4) − 1]** that has a score. Requires **M(3) < M(4)** (excludes premieres that release ep 4 together with ep 3). The 3-day window tolerates short AniList outages.
  - **ep1 snapshot** = the same rule with M(2): the latest scored releasing record within [M(2) − 3, M(2) − 1], requiring M(1) < M(2). Otherwise the ep1 features are missing and `multi_episode_premiere` = true.
  - `popularity` and `inProgress` come from the same record as the score.
- **Label (v1.2):**
  - **Primary:** `average_score` of the **last releasing record** (the finale-day record). Stored with `label_source`.
  - **Secondary (sensitivity, reported in Phase 6):** the score at **finale + 7 days**: the nearest scored record within M(final) + 5…+9 (from `releasing: false` records).
  - Store `current_average_score` for analysis only, never as a feature.
- **Exclusions:** no ep3 snapshot; no scored label; episode duration < 10 min; status not FINISHED. **Pending rule (OPEN-4, v1.6):** a show counts only if it is FINISHED and finale + 9 days ≤ today (JST); otherwise it is marked "pending", not excluded.
- **Features (v1):**
  - `ep3_score`, `ep1_score`, `score_delta_1_3`
  - `ep3_popularity`, `popularity_growth_1_3` (ep3 ÷ ep1), `ep3_in_progress`
  - `episodes_planned`, `format`, `source_material`, `genres` (multi-hot)
  - `is_sequel`, `prequel_finale_score` (known before airing, so it's allowed)
  - v2 additions: main-studio prior (computed from training rows only), top tags.
- **Leakage rules:**
  - No value dated after the ep3 snapshot.
  - Never use `current_*` fields or the `stats` distributions.
  - Any prior (studio, genre) is computed from training rows only.
- **Split (by time):** train ≤ 2023 · validation 2024 · test 2025 through Summer 2026.
- **Baselines:** B1 "finale = ep3 score"; B2 training-set mean; B3 linear regression on `ep3_score` alone.
- **Candidate models:** Ridge, RandomForestRegressor, HistGradientBoostingRegressor. Pick by validation MAE, report test once.
- **Metrics:** MAE (points on a 0–100 scale; primary), RMSE, % of predictions within ±3 points.
- **Good enough:** test MAE at least 10% lower than B1. If not, publish the honest result anyway; "the episode-3 score is already a strong signal" is itself a finding.

### Model B: Drop predictor (classification)
- **Unit:** one (user, anime) entry with status completed or dropped. Label: dropped = 1.
- **History/target split:** each user's entries are randomly split 80% history / 20% target (seed 42). Features come only from history; rows are targets. **v1.15:** `n_target = max(1, floor(0.2 x n))`, per-user generator `default_rng([42, user_id])`.
- **Features:**
  - **User:** history drop rate, number of history entries, smoothed drop rate for this anime's genres, average episode count of completed shows.
  - **Anime (v1.3): from AniList for BOTH training and inference anime.** Map the ~4,600 training anime with `idMal_in` (~95 requests, minimal fields): episodes, format, source, genres (multi-hot), average score (0–100), popularity (log scale), and the **drop share** from `stats.statusDistribution` (DROPPED / (COMPLETED + DROPPED)). Reason: the Kaggle data has no anime after ~2020, so `anime.csv` cannot describe Nirav's current shows; using one source for both keeps training and inference consistent.
  - **Flag:** the drop share of currently airing shows is immature (few people have finished or dropped yet).
  - **Phase 8 experiment:** a training-user smoothed drop rate `(drops + k × global) / (n + k)`, k ≈ 10, computed from training users only.
  - `statusDistribution` shape (TASK 005): a list of `{status, amount}` for CURRENT, PLANNING, COMPLETED, DROPPED and PAUSED. It can be selected inside `MediaListCollection` without a complexity error.
- **Leakage rules:** user features never see that user's target entries; global drop rates use training users only. Same-row `rating`/`watched_episodes` are never features. **v1.16:** the show drop rate uses training users' HISTORY entries only (k = 10), the history count is clipped at the training maximum, and features are stored in Parquet (`model_b_features_v1.parquet`), not Atlas.
- **Split:** by user, 70/15/15 train/validation/test. No user appears in two splits. **v1.15:** sorted user ids permuted with `default_rng(42)` and sliced (not GroupShuffleSplit): 3,491 / 748 / 748 users.
- **Baselines:** B1 the anime's global drop rate; B2 the user's history drop rate; B3 logistic regression on both.
- **Models:** LogisticRegression, RandomForestClassifier, HistGradientBoostingClassifier.
- **Metrics:** ROC-AUC (primary), PR-AUC (classes are imbalanced), and precision/recall/F1 at a threshold chosen on validation.
- **Good enough:** ROC-AUC at least 0.03 above the best baseline on test. **v1.19 result: FAIL** (RF 0.861 vs B3 0.836, +0.025; paired CI [+0.020, +0.031] above 0, so reliably better, but short of the bar).
- **Inference for Nirav:**
  - Map his AniList entries to MAL IDs via `titles.mal_id`.
  - **Compute his user features with the same filter as training (v1.5): TV format, non-adult, completed vs dropped** (REPEATING counts as completed), not from all 12,220 labelled entries across formats. **v1.6: "TV" means AniList format TV on both sides:** in Phase 7 the Kaggle sample is re-filtered by mapping its anime to AniList (`idMal`) and keeping AniList format TV. His count is 4,181; the MAL-typed count (4,674–4,791) is still disclosed.
  - Predict for his planning list.
  - For currently airing shows, Model A's predicted finale score replaces the community score (both are AniList 0–100 scores, so **no scale conversion**, v1.6). That's how the two models connect.
- **Known limits:** 2020 MAL users may behave differently from AniList users in 2026; the history/target split is random rather than by time, because Kaggle has no per-entry timestamps.
- **Disclosure of Nirav's profile (v1.5).** The Model Report must state where his profile sits relative to the training users (`reports/profile_vs_training.md`, measured with 0 network requests): 4,181 labelled TV entries (percentile 99.98; the training range is 20–4,434 with a median of 118, so he is inside the range but at the extreme top, and only 1 of 5,000 training users has more), 3.0% dropped (percentile 43; training median 4.1%). Caveats: (a) his history is a bulk import of a MAL list, so statuses are "roughly correct" and not a record of choices made on AniList; (b) **MAL types 493 of his 617 `TV_SHORT` entries as `TV`** (7 as ONA/Special; 117 were added to MAL after the 2020 snapshot), so counted as MAL counts them his labelled count is 4,674 to 4,791, **above the training maximum of 4,434**. The Model Report states both numbers.
- **Demo profiles (v1.5):** (a) anonymous held-out Kaggle TEST users (numeric IDs), showing predicted drop probability vs what actually happened; (b) Nirav's own synced list (his consent). Never other AniList users' lists (AniList terms).

### Storage, display, versioning (both models)
- **Model file:** `artifacts/models/model_a_v1.joblib` (git-ignored).
- **Report:** `reports/model_a_v1.json` (committed), containing features, data window, all metrics vs baselines, scikit-learn version, git commit, and creation date.
- A new version number whenever data or features change.
- Predictions are written to `predictions` with the model version; the dashboard shows the latest.

## 8. Streamlit dashboard

| Page | Shows | Uses |
|---|---|---|
| Home | Counts by status, last sync time, what the project is | `app_data/home.json` (exported from `my_entries`, `sync_runs`) |
| Season Forecast | Current-season shows past episode 4: ep3 score, predicted finale, typical error from the test report; actual finale per show once finished | `app_data/forecast.json` (exported from `forecast_candidates`, written by `scripts/forecast_season.py` with the locked Model A) |
| Will It Be Dropped? | Predicted drop chance per show for a demo profile (four test users, the author's hold-out, the author's list), vs what actually happened where known; global feature importance from model selection | `app_data/dropped_demo.json` (written by `scripts/export_dropped_demo.py` with the locked Model B, v1.22) |
| Model Report | Metrics vs baselines, error charts (Streamlit built-in charts), and Nirav's profile vs the training users | `app_data/model_*_report.json` (exported from `reports/*.json` and the funnel reports) |
| About & Credits | Credits (AniList, Kaggle dataset), limitations, "not affiliated with MyAnimeList or AniList" | static |
| My List *(optional)* | Read-only view of the synced AniList list | `my_entries` + `titles` |

**Public snapshot (v1.23).** The deployed app reads the committed `public_data/` (`export_app_snapshot --public`, no Kaggle test-user rows) whenever `app_data/` is absent.

**Snapshot, not live (v1.20).** The app reads only `app_data/`, written by `python -m scripts.export_app_snapshot`; it never connects to MongoDB. Built so far: Home, Model Report (`pages/1_`), Season Forecast (`pages/2_`, v1.21), Will It Be Dropped? (`pages/3_`, v1.22), About & Credits (`pages/9_`).

**Demo profiles (v1.5):** (a) anonymous held-out Kaggle test users; (b) Nirav's own list. Never other AniList users' lists.

**Dashboard behaviour (v1.6):** "Will It Be Dropped?" shows the Kaggle test users by default, plus a separate Nirav tab with a visible banner about his profile (volume at or beyond the training edge, bulk import). His drop rate is kept, shown with its counts (drops and total). Phase 8 adds a user-feature ablation: Model B with and without user-level features.

## 9. Tech stack

| Tool | Purpose | Status |
|---|---|---|
| Python 3.13.5 + venv | Everything | installed |
| MongoDB Atlas (Free) + Compass | Database + GUI | set up |
| pymongo 4.18.2 | Python ↔ MongoDB | installed |
| python-dotenv 1.2.4 | Load secrets from `.env` | installed |
| requests | Call the AniList API | installed (TASK 003) |
| pandas 3.0.6 (+ numpy 2.5.3) | Data prep, Kaggle CSV chunks | installed (TASK 004) |
| pyarrow 25.0.1 | Write/read Parquet samples (fast, typed, compressed) | installed (TASK 004) |
| scikit-learn (+ joblib, included) | Models, metrics, saving models | Phase 6 |
| Jupyter (VS Code notebooks) | Exploration only | Phase 2 |
| Streamlit 1.68.0 | Dashboard; built-in charts and AppTest only | installed (TASK 021) |
| pytest 9.1.1 | Tests. **New tool:** the standard, simplest Python test runner; needed for section 12 | installed (TASK 004) |
| ~~ytmusicapi~~ | ~~YouTube Music~~ | **Removed in v1.5** (Phase 10) |

For each phase, install the latest version, confirm it supports Python 3.13, and pin it in `requirements.txt`.

**Deliberately not used:** Java/JavaFX (dropped from priorities), FastAPI (Streamlit calls Python directly), Docker, LightGBM/XGBoost (scikit-learn is enough), SHAP (global importance first), Spotify (deprecated endpoints, restricted access), Jikan (unofficial; AniList covers it), ODMs like MongoEngine (raw pymongo teaches MongoDB better), schedulers like Airflow (Windows Task Scheduler is enough), the Kaggle CLI (manual download). Rejected data sources and trackers (Trakt, TMDB, TVMaze, MAL-as-tracker, ytmusicapi, AnimeThemes) are listed with their reasons in §17.

## 10. Project structure
```
episode-three/
├── .env                  # secrets (git-ignored)
├── .env.example          # placeholder keys (committed)
├── .gitignore
├── README.md
├── requirements.txt
├── docs/SPEC.md          # this document
├── devlog/NNN-kebab-title.md
├── episode_three/        # the Python package
│   ├── __init__.py
│   ├── config.py         # reads .env
│   ├── db.py             # MongoClient + get_db()
│   ├── clients/          # anilist.py (v1.5: the only API client)
│   ├── anilist_sync.py   # read-only AniList list sync (v1.5: replaces the planned sync/ folder)
│   ├── collect/          # score_trends.py, kaggle_import.py
│   ├── features/         # model_a.py, model_b.py
│   └── models/           # train_a.py, train_b.py, evaluate.py, predict.py
├── scripts/              # entry points: python -m scripts.<name>
├── app/                  # Streamlit: Home.py + pages/ + data.py (reads app_data/ only)
├── app_data/             # dashboard snapshot JSON (git-ignored; scripts/export_app_snapshot.py)
├── notebooks/            # exploration only, never imported
├── tests/  (+ tests/fixtures/*.json saved API responses)
├── reports/              # model_*_vN.json (committed)
├── data/                 # raw/processed files (git-ignored)
└── artifacts/models/     # .joblib files (git-ignored)
```

**Naming conventions:**
- Files, functions, and variables: `snake_case`. Constants: `UPPER_CASE`. Classes: `PascalCase` (avoid classes unless needed).
- Collections: plural `snake_case`.
- Commit messages: `TASK 0NN: <what>`.
- Commits are small, one per logical change, and each one is a coherent, working step (v1.1).
- Run scripts from the repo root with `python -m scripts.<name>`.

## 11. Build phases

| # | Phase | Goal → definition of done | Nirav can explain afterwards |
|---|---|---|---|
| 1 | Foundation (TASK 002) | Python reaches Atlas; package skeleton; sample data removed | `.env` secrets, MongoClient, what counts toward 512 MB |
| 2 | Risk probes (TASKs 003–004) | Confirm AniList trend coverage; check Kaggle license and size | Why de-risk before building |
| 3 | Anime tracker | AniList client with rate limiter; idempotent sync of Nirav's list into `titles` + `my_entries`; first tests | GraphQL, rate limiting, upserts and idempotency |
| ~~4~~ | ~~TV/movie tracker~~ | **REMOVED (v1.5):** Nirav is not a daily user, and the project is a portfolio piece, so scope favours ML and data-engineering depth over tracker features. TMDB and Trakt were rejected earlier (§17). | Why cutting features made the project stronger |
| 5 | Model A data | **v1.6 order:** candidate list (TASK 007) → marker days → resumable trend windows → feature pipeline into `model_a_features` | Pre-filter vs real filter, embedded arrays, aggregation pipelines |
| 6 | Model A training | Baselines + 3 models; report committed | Regression, MAE, time-based splits, leakage |
| 7 | Model B data | Kaggle sample into `mal_*`; history/target roles | Chunked processing, anonymization, data terms |
| 8 | Model B training | Baselines + 3 models; report committed | Classification, ROC-AUC vs PR-AUC, group splits |
| 9 | Dashboard (**MVP done**) | Home, Season Forecast, Will It Be Dropped?, Model Report, About & Credits, optional My List | How the UI reads data and models |
| ~~10~~ | ~~Music~~ | **REMOVED (v1.5):** music is not part of the portfolio story, and ytmusicapi is unofficial and fragile | n/a |
| ~~11~~ | ~~TMDB + TV Model A (experimental)~~ | **REMOVED (dropped in v1.4):** TMDB's terms prohibit ML/AI use | Why reading API terms is part of the engineering |
| 12 | Polish + deployment | README, diagram, GIF, tests; **decide the deployment approach here** (a hosted Streamlit app conflicts with the Atlas IP allowlist, risk 15: options are a demo snapshot without live DB access, or other approaches) | The whole story in 2 minutes |

## 12. Testing
- **pytest**, run with `python -m pytest`.
- **Unit tests (no network):** status normalization, snapshot selection (ep1/ep3/finale), feature functions, history/target splitting, score-scale conversion, rate-limiter wait calculation.
- **Parsing tests:** saved API responses in `tests/fixtures/` are parsed into our document shapes, so tests never call real APIs.
- **Integration test:** a write/read/delete round trip against `episode_three_test`, marked so it can be skipped when offline.
- **Model smoke tests:** load the saved model, predict one row, check the output range.
- **App tests (v1.20):** Streamlit AppTest runs every page offline on a fixture snapshot; database-import, wording and hard-coded-number guards.
- **Evaluation checks:** split disjointness (no shared users, no overlapping seasons) asserted in code.

## 13. Deliverables
- **README:** problem → pitch → honest "what exists already" → features with screenshots → architecture diagram → how each model works → results table → limitations → setup instructions → credits/attribution.
- **Architecture diagram:** Mermaid in the README (GitHub renders it, no extra tool).
- **Results table template:**

| Model | Metric | Baseline B1 | B2 | B3 | Best model | Test result |
|---|---|---|---|---|---|---|

- **Demo GIF:** about 30 seconds of the dashboard, recorded with ScreenToGif (free, Windows).
- **Resume line:** *"Built two ML models on anime data — predicting an anime season's final score after 3 episodes (MAE [X] vs [Y] baseline) and whether a viewer will drop a show (ROC-AUC [A] vs [B]) — using MongoDB aggregation pipelines over [N] records and a Streamlit dashboard."*

## 14. Constraints
- No weekly-hour cap and no deadline (Nirav, 2026-10-04). The project is for his resume, not tied to any placement drive.
- Phases are sized for quality, not speed: tests in every phase from Phase 3 on, a short results write-up after each model, and no skipped evaluation steps.

## 15. How to teach Nirav (verbatim from his preferences)
From the current brief: *"I'm a complete Python beginner who must understand every decision well enough to explain it in a job interview."*

From the original project brief:
- "Teach me step by step. Give me ONE small step at a time, explain what each part of the code does in simple words, and wait for me to run it and report back before moving on."
- "Prefer simple, readable code over clever code. No unnecessary abstractions, classes, or design patterns unless I need them."
- "When I hit an error, help me understand WHY it happened, not just the fix."
- "Occasionally ask me a quick question to check I understood a concept (e.g. 'why do we store this as a nested array?')."
- "Don't introduce any tool or library that isn't in the tech stack below without asking me first and explaining why."
- "Remind me to commit to Git at the end of each working step, with a sensible commit message."
- "Don't write the whole project for me. I need to understand everything well enough to explain it in an interview."

*Adaptation now that Claude Code writes the code:* every task's "Teach Nirav" section carries the explanation. The developer comments code in plain English, and Nirav runs the acceptance commands himself.

## 16. Open questions and risks

| # | Question / risk | Recommendation |
|---|---|---|
| OPEN-1 | Model B data source | **Decided (v1.2):** hernan4444 Kaggle dataset for v1 (§4.6) |
| OPEN-2 | Do AniList trends go back to 2019 with per-episode scores, and what defines the finale label? | **Resolved (v1.2):** GO from Fall 2018 (90% of sampled shows usable); definitions in §7 |
| OPEN-3 | Does `airingSchedules` accept `mediaId_in` like `mediaTrends`? | **Resolved (v1.6):** yes, the schema accepts `mediaId_in`. Historical coverage is measured by the TASK 007 probe (`scripts/probe_airing_schedules.py`); if schedules have gaps, fall back to trend episode markers (99% within ±1 day of the schedule) |
| OPEN-4 | Summer 2026 shows may not have reached finale + 7 days | **Rule (v1.6):** a show counts only if FINISHED and finale + 9 days ≤ today (JST); otherwise it is "pending" |
| 3 | Kaggle license unclear | TASK 004 checks it. If restrictive, use option (c) with permission from AniList |
| 4 | AniList limit may change from 30/min | **Rewritten (v1.2):** `X-RateLimit-Remaining` does NOT predict 429s (a hidden limiter fires while it shows 20+). Keep the 2.2 s spacing and honour `Retry-After`; that is the real protection |
| 5 | Atlas 512 MB | Drop sample data now; check `dbStats` after each import |
| 6 | Atlas pauses after 30 idle days; no backups on Free | Use it regularly; *(v1.26)* `scripts.backup_db` / `scripts.restore_db` (pymongo only, no `mongodump`) |
| 7 / OPEN-7 | ytmusicapi auth: own Google Cloud OAuth client vs deprecated browser cookies | **Closed (v1.5):** Phase 10 removed |
| 8 | AnimeThemes JSON:API removal | **Closed (v1.5):** Phase 10 removed |
| 9 | Trakt API and limit changes in 2026 | **Closed (v1.4):** Trakt rejected |
| 10 | TMDB episode ratings are current, not as-of-episode-3 | **Closed (v1.4):** TMDB rejected, TV Model A dropped |
| 14 | Nirav's ISP (Jio) blocks some sites at DNS level (themoviedb.org); Atlas DNS timeouts seen too | Encrypted DNS (DoH) on Windows; no IP pinning in code |
| 15 | Atlas IP allowlist: Nirav's IP changes often, so connections time out or are refused with `TLSV1_ALERT_INTERNAL_ERROR` (v1.6: merged with former risk 12) | Add the current IP in Atlas → IP Access List when it happens; `check_db` explains the error. **Deployment (v1.5, decide in Phase 12):** a hosted Streamlit app would have the same problem, since its IP is unknown and changes; evaluate a demo snapshot without live DB access, or other approaches, then |
| 16 | Nirav's profile vs the training users (v1.5) | Measured in `reports/profile_vs_training.md`: with the TV filter, inside the training range at the extreme top for entry count and typical for drop rate; counted the way MAL types shows (TV_SHORT included) his count is above the training maximum. Disclosed in the Model Report |
| 17 | Popularity drift (v1.7): the candidate list pre-filters on TODAY's popularity | TASK 010 applies the real "≥ 2,000 at the ep3 snapshot" filter and reports how many candidates it removes, and how many shows never entered the list (popular at episode 3, below 2,000 today) |
| 11 | MAL 2020 → AniList 2026 shift | State in the limitations section; compare Nirav's predicted vs actual drops over time |
| 13 | Python 3.13 compatibility | Check each library at install time |

## 17. Rejected alternatives (v1.5; interview material)

Each of these was investigated and rejected for a recorded reason. "I read the terms and designed around them" is part of the story.

| Alternative | Why rejected | Decided |
|---|---|---|
| **Trakt** (TV/movie history) | Free accounts are limited to 250 watchlist items and, since July 2026, one connected community app; the limits keep changing; OAuth with refresh tokens adds work | v1.4 |
| **TMDB** (TV/movie metadata, episode ratings) | Its API terms (https://www.themoviedb.org/api-terms-of-use) prohibit use "in connection with, including for training, a machine learning (ML) or artificial intelligence (AI) based Application"; Episode Three is an ML application. Also: no caching beyond 6 months, and Nirav's ISP DNS-blocks the site | v1.4 |
| **TVMaze** (TV metadata) | Not needed after the refocus: there is no TV/movie tracker any more | v1.5 |
| **MyAnimeList as the tracker** | Its API terms were unverified, and it carries the same "competing service" risk as AniList | v1.3 |
| **Our own anime tracker in MongoDB** | AniList's terms (clause 5) prohibit competing, non-complementary list/tracker services. The app is a dashboard on top of AniList | v1.3 |
| **Mass-collecting other AniList users' lists for Model B** | AniList's terms prohibit hoarding and mass collection; the Kaggle dataset (anonymous numeric IDs) is used instead | v1.2 |
| **TV Model A on TMDB episode ratings** (old Phase 11) | Depends on TMDB data, which is prohibited for ML use | v1.4 |
| **TV/movie tracker as a feature** (old Phase 4) | Nirav is not a daily user; the project is a portfolio piece, so ML and data-engineering depth matter more than tracker features | v1.5 |
| **YouTube Music + AnimeThemes** (old Phase 10) | Not part of the portfolio story; ytmusicapi is unofficial and breaks when YouTube changes | v1.5 |
| **Spotify** | Audio-features endpoints deprecated, developer access restricted | v1.0 |
| **Java/JavaFX client** | Dropped from Nirav's priorities | v1.0 |
