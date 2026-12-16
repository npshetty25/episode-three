# Episode Three

**Two ML models on anime data: one predicts a new anime season's final score after only three episodes, the other predicts whether a viewer will finish or drop a show. A read-only copy of the author's AniList list demonstrates them on a real profile.**

**Live app:** [episode-three.streamlit.app](https://episode-three.streamlit.app/) · **Built with:** Python, MongoDB Atlas, scikit-learn, Streamlit

<!-- DEMO:START -->
![Demo of the live app: Home, then Model Report, then Season Forecast, then Will It Be Dropped? (the author's view), then About and Credits](docs/img/demo.gif)
<!-- DEMO:END -->

## In 30 seconds

<!-- SUMMARY:START -->
- **Model A** predicts a new season's final AniList score from data available after episode 3. Tested once on 337 shows it never saw (Winter 2025 to Summer 2026): MAE **1.52** [1.38, 1.66] points on the 0-100 scale, vs 1.69 for "the score stays where it is", 10.01% lower. **PASS**, by a hair: the bar set in advance was an MAE at least 10% below Baseline 1.
- **Model B** predicts whether a viewer finishes or drops a show. Tested once on 748 viewers it never saw (24,078 shows): ROC-AUC **0.861** [0.848, 0.874], vs 0.836 for the best baseline. It beats that baseline reliably (paired difference +0.025 [+0.020, +0.031]) but **misses** the pre-set bar of +0.03 (**FAIL**). The bar was judged on the point estimate, as decided before testing; the interval (+0.020 to +0.031) doesn't rule out a true gain of 0.03.
<!-- SUMMARY:END -->

Both results come from a single run on a test set that was locked in git before it was opened (see [How the evaluation was kept honest](#how-the-evaluation-was-kept-honest)).

## What already exists, and what is new here

- **Not new:** tracking anime lists. AniList, MyAnimeList, Simkl and others already do it. This project is not a tracker and does not replace one: AniList stays the source of truth, and the app reads a snapshot of the author's list.
- **Not new:** anime recommenders and score or popularity predictors. A model that predicts a score is not new in itself.
- **What we didn't find in existing tools (as far as our research went):** predicting a season's *final* score from data available after episode 3 (Model A); a per-viewer finish-or-drop predictor (Model B); and the two combined, where Model A's predicted finale score becomes Model B's score input for shows still airing.

## Screenshots

<!-- SCREENSHOTS:START -->
*Screenshots are added after the app is deployed: `docs/img/season-forecast.png`, `docs/img/will-it-be-dropped.png`, `docs/img/model-report.png`.*
<!-- SCREENSHOTS:END -->

## Architecture

```mermaid
flowchart LR
    anilist["AniList GraphQL API"] --> collectors["Collectors<br/>(rate-limited, budgeted)"]
    collectors --> atlas[("MongoDB Atlas<br/>my_entries, titles,<br/>model_a_candidates, score_trends,<br/>model_b_anime, forecast_*,<br/>predictions, sync_runs")]
    kaggle["Kaggle CSV<br/>(MyAnimeList 2020)"] --> sample["Sample: 5,000 users<br/>(seed 42)"]
    sample --> mal[("mal_user_lists<br/>(in Atlas)")]
    atlas --> features["Feature builds<br/>(aggregation pipelines)"]
    mal --> features
    features --> models["Model A: ridge<br/>Model B: random forest"]
    models --> reports["Committed reports<br/>+ test locks"]
    models --> atlas
    atlas --> export["Snapshot export"]
    reports --> export
    export --> public["public_data/<br/>(committed JSON)"]
    public --> app["Streamlit app"]
```

The app never connects to the database: it reads only the exported JSON snapshot. The public app therefore needs no credentials and no model files.

## How each model works

**Model A: the season's final score.**
- For each show, take its AniList score in the days just before episode 4 aired (the "episode-3 score").
- Predict the *change* from that score to the finale score, not the score itself. Most shows move only a few points, so the change is the hard, informative part.
- Inputs: the episode-3 score, its change since episode 1, popularity and its growth, episode count, format, source material, genres, and a prequel's final score.
- Ridge regression (alpha 100). Splits are by season: older seasons for fitting and choosing, the newest seasons for the one test.

**Model B: finish or drop.**
- Training viewers come from the anonymous Kaggle MyAnimeList 2020 dataset. Each viewer's finished or dropped shows are split 80/20 into history and targets.
- Viewer features (drop rate, genre drop rate, history size) are built from the history only. The model predicts the targets.
- Viewers, not rows, are split into train, validation and test, so no test viewer is ever seen in fitting.
- Leakage rules: a show's drop rate uses training viewers only, and a viewer's features never see their own targets. Both are enforced by tests.
- Random forest (300 trees, max_features 0.33, min_samples_leaf 200). The predicted probabilities are checked for calibration on test.

## Results

<!-- RESULTS:START -->
**Model A** (337 test shows, Winter 2025 to Summer 2026; fitted on 873 shows, Fall 2018 to Fall 2024). Lower MAE is better; 95% CIs from 1,000 bootstrap resamples of the test shows.

| Model | Test MAE [95% CI] | Paired vs Baseline 1 [95% CI] | Pre-set bar |
|---|---|---|---|
| Baseline 1: the score stays where it is after episode 3 | 1.69 [1.53, 1.85] |  |  |
| Baseline 2: every show gets the average finale score | 7.11 [6.59, 7.62] |  |  |
| Baseline 3: a straight-line fit on the episode-3 score | 1.70 [1.54, 1.85] |  |  |
| **Model A: ridge regression on the change** | 1.52 [1.38, 1.66] | −0.169 [−0.273, −0.059] | **PASS** (10.01% lower; needed 10%) |

**Model B** (748 test viewers, 24,078 shows, 7.4% dropped). Higher is better; 95% CIs from 1,000 bootstrap resamples of the test viewers (all of a viewer's shows move together).

| Model | Test ROC-AUC [95% CI] | PR-AUC [95% CI] | Paired ROC-AUC vs Baseline 3 [95% CI] | Pre-set bar |
|---|---|---|---|---|
| Baseline 1: the show's drop rate among training viewers | 0.713 [0.699, 0.728] | 0.189 [0.163, 0.218] |  |  |
| Baseline 2: the viewer's own drop rate | 0.807 [0.788, 0.825] | 0.249 [0.208, 0.284] |  |  |
| Baseline 3: both rates combined (logistic regression) | 0.836 [0.822, 0.849] | 0.341 [0.298, 0.382] |  |  |
| **Model B: random forest** | 0.861 [0.848, 0.874] | 0.381 [0.337, 0.425] | +0.025 [+0.020, +0.031] | **FAIL** (needed +0.03) |

Calibration on test: in every tenth of the test rows, sorted by prediction, the mean predicted probability was within 0.02 of the observed drop rate (largest gap: top tenth, 0.339 vs 0.356). At the locked flag line (20%) it catches 48% of drops, and 36% of flagged shows were dropped.
<!-- RESULTS:END -->

The full numbers, sensitivity tables and largest errors are in [`reports/model_a_v1.md`](reports/model_a_v1.md) and [`reports/model_b_v1.md`](reports/model_b_v1.md), with the data funnels in `reports/*_data_funnel.md`.

## How the evaluation was kept honest

- **Pre-registration.** Before each test set was opened, the model, its settings, the metrics and the pass mark were written to a lock file and committed. The final evaluation refuses to run unless the lock is committed unchanged, and refuses a second run without a recorded reason.
- **One test run.** Each test split was loaded once for evaluation. Nothing was tuned afterwards, including Model B, which missed its bar.
- **Honest intervals.** Model A's CIs resample test shows. Model B's resample whole test viewers, because one viewer's shows are not independent of each other. Comparisons with the best baseline are paired, on the same resamples.
- **Leakage tests.** Tests fail if the forecast's data reaches Model A's training code, if a viewer's features see their own targets, or if any module other than the final evaluations (and one display-only export) loads a test split.

<!-- EVIDENCE:START -->
| Model | Test plan locked in | Results committed in | Lock is an ancestor of the results | Test runs |
|---|---|---|---|---|
| Model A | `c3067c0` | `b1913b0` | yes | 1 |
| Model B | `1ea8cd8` | `f06d38c` | yes | 1 |
<!-- EVIDENCE:END -->

The commit hashes are the evidence: git history is kept unchanged for this reason.

## Limitations

- **Model B learned from 2020 MyAnimeList users** and is shown on 2026 AniList data; habits and the two sites' users may differ.
- **The Kaggle data has no shows after 2020**, so a new show's drop rate among training viewers is unknown and falls back to the overall rate.
- **`drop_share` timing:** the share of AniList viewers who dropped a show was read from AniList at collection time, years after the Kaggle viewers watched it.
- **The Kaggle sample was drawn under MyAnimeList's TV definition**, which differs slightly from AniList's.
- **Model A's episode count is a mild look-ahead:** for training shows it was read from finished shows, so it is the final count.
- **Model A's data starts in Fall 2018**, and covers only Japanese TV and web series (TV/ONA).
- **The author's profile is outside Model B's training range:** 4,181 finished or dropped shows vs at most 2,750 for a training viewer, so that input is capped.
- **The author's statuses came from a bulk import** of a MyAnimeList list, not from marking shows one at a time.
- **Airing shows' drop shares are immature:** most viewers have not reached the end yet.
- **Snapshots, not live data:** every page shows data as of its export time.

## Design decisions worth asking about

- **No TMDB:** its API terms prohibit use in machine-learning applications, so TV and movies were dropped instead of worked around.
- **A dashboard on AniList, not a tracker:** AniList's terms prohibit competing list services, so the app is read-only and AniList stays the source of truth.
- **Kaggle instead of other AniList users:** AniList's terms prohibit mass collection, so Model B trains on an anonymous public dataset, and its per-user rows are not republished.
- **A snapshot-only app:** the app reads exported JSON, so a database outage cannot break it, and the public deployment holds no secrets.
- **Separate collections for the season forecast:** a tag alone would rely on every training query remembering a filter; separate collections make the leak impossible by construction.
- **Git history kept as evidence:** rewriting it would change the hashes that prove each test plan was committed before its result.

## How this was built (from the author)

Built as an exercise in directing AI-assisted development. Claude Code wrote the code and an AI instructor planned the tasks; I made the decisions between options, ran every acceptance check myself, and kept the spec, devlogs and test locks in this repo as the record. Every design choice here is one I can explain.

The record: [`docs/SPEC.md`](docs/SPEC.md) (versioned spec with a changelog), [`devlog/`](devlog/) (one entry per task), and `reports/*_test_lock.json` (the pre-registrations).

## Run it locally

The dashboard alone needs neither the database nor the models:

```bash
python -m venv venv
venv/Scripts/activate          # macOS/Linux: source venv/bin/activate
pip install -r app/requirements.txt
streamlit run app/Home.py      # reads public_data/
```

To rebuild everything from the sources (Python 3.13, a MongoDB Atlas database, and the Kaggle dataset downloaded locally):

1. `pip install -r requirements.txt`, then copy `.env.example` to `.env` and fill in `MONGODB_URI`, `ANILIST_USERNAME` and `MAL_DATA_DIR`. Check with `python -m scripts.check_db`.
2. The author's list: `python -m scripts.sync_anilist`.
3. Model A data: `collect_model_a_candidates`, `collect_airing_markers`, `collect_score_trends`, then `build_model_a_features`. These make many rate-limited AniList requests; each collector prints its request budget.
4. Model A: `train_model_a`, `evaluate_model_a_baselines`, `lock_model_a_test`, `evaluate_model_a_final`.
5. Model B data: `import_kaggle_users`, `collect_model_b_anime`, `build_model_b_features`.
6. Model B: `train_model_b`, `evaluate_model_b_baselines`, `lock_model_b_test`, `evaluate_model_b_final`.
7. The app's data: `forecast_season`, `export_dropped_demo`, then `export_app_snapshot` (local `app_data/`) or `export_app_snapshot --public` (`public_data/`).
8. `streamlit run app/Home.py` (it reads `app_data/` when present). `python -m pytest` runs the offline test suite.

Each step is `python -m scripts.<name>` from the repo root.

Free Atlas clusters pause after 30 days without connections (resume them in the Atlas UI) and keep no backups: `python -m scripts.backup_db` writes `backups/<UTC date>/`, and `python -m scripts.restore_db backups/<date> --target <database>` restores one.

## Credits and data terms

- **AniList** (anilist.co): list, show and score data through the public GraphQL API, used non-commercially under its terms.
- **Kaggle, "Anime Recommendation Database 2020" by hernan4444** (CC0), scraped from MyAnimeList. Used to train Model B. Its per-user rows are not republished here or in the public app.
- Not affiliated with or endorsed by AniList or MyAnimeList.

## License

The code is under the [MIT License](LICENSE). The data is not covered: it belongs to, and is used under the terms of, the sources above.
