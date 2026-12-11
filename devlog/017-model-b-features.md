# 017 — Model B features to Parquet, plus Nirav's rows (Phase 7, step 3)

- **Date:** 2026-12-11
- **Task:** TASK 017 from the instructor (spec v1.15 → v1.16). **0 AniList requests.** Nothing was written to Atlas.
- **Status:** Done. 160,772 feature rows (112,193 / 24,501 / 24,078) and 252 prediction rows for Nirav.

## Summary

Each target entry gets one feature row: four user features built only from that user's history, and eight show features. The show drop rate comes only from training users' history. Per-user and per-show counts come from MongoDB aggregation pipelines and are checked against pandas on the real data. Features are written to Parquet. Nirav's rows use the same functions; he is flagged as outside the training range.

## Files changed (one commit each)

| Commit | What |
|---|---|
| `a20372a` | fix sklearn warnings: realistic `prequel_finale_score` in the Model A test fixtures |
| `f14034d` | `features/model_b.py` (counts, pipelines, smoothing, user/show features, Nirav's entries, fingerprint) + 13 tests, including the leakage tests |
| `26015d1` | `scripts/build_model_b_features.py` |
| `8dc2084` | `reports/model_b_features_v1.md` |
| next | spec v1.16 + this devlog |

## Results

- Rows: train 112,193 (3,491 users), validation 24,501 (748), test 24,078 (748). They equal the TASK 016 target counts.
- Aggregation == pandas on the real data: 4,987 user counts, 3,438 show counts.
- Show-rate prior (training history drop rate): 0.0810. Clip: log1p(2,750) = **7.9197** (the largest training user has 3,437 entries, of which 2,750 are history).
- Null rates (train / validation / test): source_material 0.14 / 0.08 / 0.06%, genres 0.01 / 0.02 / 0.00%, average_score 0.03 / 0.00 / 0.00%. All other features 0%.
- Train-only means: user_drop_rate 0.081, user_genre_drop_rate 0.078, user_avg_episodes_completed 23.6, episodes 24.2 (median 13, max 726), average_score 72.4, drop_share 0.068, show_drop_rate_train 0.079. The full table is in the report.
- `data_fingerprint` 3b0669ab4cc2b8e42a17a69e34ad04b94af78bdd561e1e8d0e1c105262bd58e4; Nirav's file 799fb4abf176....
- Nirav: history 4,181 (126 dropped); prediction rows 252 (200 planning, 52 current); airing 59; missing shows 0 (prediction and history).

## Verification

1. `check_db` connects.
2. `pytest -q`: 252 passed, 1 deselected, **0 warnings** (was 2,541).
3. Builder: the counts above.
4. Run twice: same fingerprint, byte-identical report.

## Failures and issues

- **The 2,541 sklearn warnings (ruling h).** `SimpleImputer(strategy="median")` cannot compute a median for a column with no values, so it warns and skips it. Model A's test fixtures had `prequel_finale_score = None` on every row. I checked the real data: every Model A fold has 5 to 66 known prequel scores, so this only happened in tests. Fixed the fixtures to look like real data (some sequels have a prequel score). The Model A code is locked and unchanged. Status: fixed.
- No failures in the build itself.

## Surprises

1. **None of Nirav's 252 prediction shows has training history.** His PLANNING/CURRENT list is almost all 2026–27 shows (median start year 2027; 88 have no start date). The Kaggle data ends in 2020. His only two older shows are long-running ones that nobody can complete, so they are not in the completed/dropped sample. As a result, `show_drop_rate_train` is the 0.0810 prior on all his rows. At first this looked like an id-format bug; I checked and it is real.
2. **His rows look nothing like training rows.** `episodes` is missing on 86.1% (training 0%) and `average_score` on 76.6% (training 0.03%). `drop_share_n` has median 43.5 (training 66,003). In Phase 8 the imputers will learn their fill values from training rows where almost nothing is missing, then apply them to his rows. That needs saying next to his predictions.
3. `is_airing` (59) is larger than CURRENT (52) because some PLANNING shows are airing now.
4. The validation split's target drop rate is lower than train's (6.44% vs 7.88%, from TASK 016). That's ordinary user-to-user variation, and nothing was tuned on it.

## Decisions

- **Aggregation test without a database:** mongomock is not in the tech stack, and adding it needs your approval. So the offline test runs the two pipelines through a tiny evaluator (about 30 lines) that understands exactly `$match`, `$unwind` and `$group` with `$sum`. The real guarantee is the check on live data: the builder stops if Atlas and pandas disagree.
- `user_n_history` (unclipped) is computed for the report, but it is not a feature.
- Nirav's prediction candidates are chosen with `titles` (format TV, non-adult) and must then pass the same filter in `model_b_anime`.

## Teach Nirav

1. **Leakage through aggregates.** Imagine predicting whether user 42 drops Show X, where Show X's drop rate counts user 42's own drop of Show X. The answer is hidden inside the feature. Counting only training users' *history* rows means no row's own label is ever in its features. A test flips every target label and checks that no feature changes.
2. **Smoothing.** Three action shows with one drop isn't really a "33% action drop rate". It's too little evidence. `(drops + 10 × overall rate) / (n + 10)` acts as if you had also watched 10 average shows, so small counts stay near your overall rate and big counts speak for themselves.
3. **Out-of-range inputs.** Your 4,181 history entries are more than any training user's (2,750). A model only knows the range it was trained on, so the count is capped at 2,750, and every row of yours says `outside_training_range = true`.

## Next

Phase 8: encode genres and source, then the baselines B1–B3, the candidate models, and the test lock.
