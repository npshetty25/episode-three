# 019 — Model B candidates chosen on validation (Phase 8, step 2)

- **Date:** 2026-12-11
- **Task:** TASK 019 from the instructor (spec v1.17 → v1.18). **0 AniList requests. Test split not loaded.**
- **Status:** Done. Chosen: **RandomForest** (max_features 0.33, min_samples_leaf 100), which beats B3 on validation by +0.021 ROC-AUC [+0.016, +0.026]. **That is below the +0.03 bar Phase 8 sets on test.**

## Summary

Three families (Logistic, RandomForest, HistGradientBoosting) use the full feature set. Each is tuned with 5-fold CV inside train, with folds split by user. Each family's best configuration is fitted on train and scored once on validation next to B1–B3. The highest validation ROC-AUC (RandomForest) is chosen.

## Files changed (one commit each)

| Commit | What |
|---|---|
| `c411bfc` | `models/features_b.py`: build_xy, the stateless derive step (episodes_log, episodes_vs_user, drop_share_n_log), preprocessor per family; 6 tests |
| `054e07a` | `models/train_b.py`: user_folds (GroupKFold 5 by user), grids, tune_family (refuses non-train rows), fit_family, predict_proba_drop; 4 tests |
| `c6d66e8` | `models/select_b.py` (validation table, paired vs B3, choice, robustness, ruling g), `scripts/train_model_b.py`; 3 tests |
| `2d8b3b8` | calibration bins (10 equal-count) + permutation importance (raw inputs, so genres and source_material are each one group); 2 tests |
| `a0f7323` | the CV table's parameter column was too narrow (HGB parameters ran into the numbers) |
| next | `reports/model_b_selection_v1.json`, spec v1.18, this devlog |

## CV inside train (ROC-AUC, mean ± std across 5 user folds)

| Family | Configuration | Mean ± std |
|---|---|---|
| Logistic | C 0.01 (best) / 0.1 / 1 / 10 | 0.8572 ± 0.0105 / 0.8571 / 0.8570 / 0.8569 |
| RF | sqrt, leaf 20 / 50 / 100 | 0.8694 / 0.8698 / 0.8692 (± ~0.008) |
| RF | 0.33, leaf 20 / 50 / **100 (best)** | 0.8703 / 0.8717 / **0.8721 ± 0.0081** |
| HGB | lr 0.05, 200 iter, 15 leaves (best) | **0.8738 ± 0.0087** |
| HGB | the other 7 configurations | 0.8665 – 0.8735 |

## Validation (24,501 rows, 748 users)

| Model | ROC-AUC [95% CI] | PR-AUC [95% CI] | Brier | Threshold | P | R | F1 |
|---|---|---|---:|---:|---:|---:|---:|
| B1 | 0.732 [0.714, 0.748] | 0.186 [0.157, 0.218] | 0.0569 | 0.142 | 0.192 | 0.380 | 0.255 |
| B2 | 0.789 [0.769, 0.805] | 0.210 [0.179, 0.242] | 0.0554 | 0.156 | 0.210 | 0.391 | 0.274 |
| B3 | 0.837 [0.824, 0.849] | 0.325 [0.286, 0.366] | 0.0514 | 0.137 | 0.304 | 0.436 | 0.358 |
| Logistic | 0.844 [0.832, 0.857] | 0.345 [0.305, 0.389] | 0.0506 | 0.176 | 0.358 | 0.388 | 0.372 |
| **RandomForest** | **0.858 [0.845, 0.870]** | **0.364 [0.326, 0.404]** | **0.0494** | 0.202 | 0.356 | 0.454 | 0.399 |
| HGB | 0.857 [0.845, 0.869] | 0.361 [0.323, 0.402] | 0.0494 | 0.199 | 0.353 | 0.453 | 0.397 |

**Paired vs B3** (same user resamples):

| Family | ROC-AUC difference | PR-AUC difference |
|---|---|---|
| Logistic | +0.0076 [+0.0037, +0.0114] | +0.0201 [+0.0082, +0.0318] |
| RF | +0.0211 [+0.0156, +0.0263] | +0.0389 [+0.0220, +0.0559] |
| HGB | +0.0202 [+0.0135, +0.0261] | +0.0365 [+0.0197, +0.0523] |

**Ruling d:** RF has the highest validation ROC-AUC, and its paired CI vs B3 lies entirely above 0, so it **beats B3**.

## Robustness (show features blanked as on Nirav's unaired shows)

| Model | Normal ROC / PR | Blanked ROC / PR |
|---|---|---|
| B2 | 0.789 / 0.210 | 0.789 / 0.210 |
| B3 | 0.837 / 0.325 | 0.789 / 0.210 |
| Logistic | 0.844 / 0.345 | 0.784 / 0.228 |
| **RF** | 0.858 / 0.364 | **0.789 / 0.224** |
| HGB | 0.857 / 0.361 | 0.791 / 0.223 |

**Ruling g:** RF (blanked) − B2 ROC-AUC = +0.0008 [−0.0028, +0.0044]. That is not below B2 beyond noise, so in Phase 9 **Nirav's unaired shows are scored with the model**. On those rows, though, the model ranks exactly as well as his own drop rate, no better.

## Calibration (RF, validation, 10 equal-count bins of 2,450–2,451 rows)

| Bin | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| Mean predicted | 0.0007 | 0.0028 | 0.0066 | 0.0119 | 0.0199 | 0.0310 | 0.0482 | 0.0785 | 0.1313 | 0.3067 |
| Observed | 0.0012 | 0.0016 | 0.0057 | 0.0139 | 0.0180 | 0.0327 | 0.0506 | 0.0751 | 0.1216 | 0.3233 |

Well calibrated: no bin is off by more than 0.017.

## Permutation importance (RF, validation, drop in ROC-AUC when shuffled)

user_genre_drop_rate 0.0722 · show_drop_rate_train 0.0314 · user_drop_rate 0.0293 · drop_share 0.0186 · user_n_history_log 0.0024 · average_score 0.0020 · episodes 0.0015 · user_avg_episodes_completed 0.0004 · source_material 0.0001 · genres −0.0002.

## Verification

1. `pytest -q`: 287 passed, 1 deselected, 0 warnings, no network.
2. `train_model_b`: 90 CV fits + 4 final fits on train, 505 s. Prints "Test split not loaded".
3. Determinism: run 2's JSON is identical to run 1's except `code_commit` (`a0f7323` only widened a printed column). The committed report comes from run 2, so its `code_commit` is clean.

## Failures and issues

- An edit script of mine stopped halfway because its anchor text (`return out`) appeared twice in the file. Nothing was written, the two new tests failed as they should, and I re-applied the edit with a unique anchor.
- A test I wrote for ruling g first used B2 as the "clearly better" reference, but in the small synthetic data B2 is barely better than random. I fixed the test to use a clearly informative reference; the code was right.
- The CV table's parameter column was too narrow (cosmetic). Fixed in `a0f7323`.

## Surprises

1. **The gain over B3 (+0.021 [+0.016, +0.026]) is below the +0.03 bar Phase 8 must clear on test.** Even the top of the CI is under 0.03. Unless test differs a lot from validation, Model B will "beat B3" but not meet "good enough". I'm reporting it now so nobody is surprised in TASK 020.
2. **Every family scores about 0.014 lower on validation than in CV** (RF 0.872 → 0.858). B2, which learns nothing, also drops (train 0.822 → validation 0.789). So the 748 validation users are simply harder to predict. That gap is about 1.7 fold standard deviations: plausible for one draw of users.
3. **Both tree families picked their simplest settings** (RF: the biggest leaves, 100; HGB: the smallest model, lr 0.05 / 200 iterations / 15 leaves), and these are the edges of the grids. More regularisation might add a little. The grids were pre-declared, so I didn't extend them.
4. **Logistic's C hardly matters** (0.8569–0.8572): with 112k rows the penalty is negligible.
5. **Genres and source_material add nothing** (≈ 0 importance). The genre information already sits in user_genre_drop_rate, the most important feature by far.
6. RF and HGB are practically tied (0.858 vs 0.857). RF is chosen only because ruling d says highest ROC-AUC, with no other tie-break.

## Teach Nirav

1. **Grouped CV:** each of the 5 folds holds out whole people. The model is always graded on users it never saw, which is exactly your situation: it never saw you.
2. **No class weights:** telling the model "drops count 13× more" makes it shout "drop!" more often. Rankings can look better, but a show it calls "30%" would really drop far less often. The dashboard shows the percentage, so it has to be honest. The bins above show it is.
3. **Calibration:** in bin 10 the model said 30.7% on average, and 32.3% of those shows really were dropped. That is calibrated.

**Quick check:** the fold std (about 0.008) tells you something B3's single validation CI can't. What is it?

## Next

TASK 020: the pre-registration lock, then one refit on train + validation and one scoring on test.
