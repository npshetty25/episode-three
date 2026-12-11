# 018 — Model B evaluation harness + baselines on validation (Phase 8, step 1)

- **Date:** 2026-12-11
- **Task:** TASK 018 from the instructor (spec v1.16 → v1.17). **0 AniList requests. Test split not loaded.**
- **Status:** Done. Best baseline on validation: **B3, ROC-AUC 0.837 [0.824, 0.849]**.

## Summary

The harness loads train and validation from Parquet (test is refused), scores three baselines, and reports ROC-AUC, PR-AUC, Brier and P/R/F1 with user-level bootstrap CIs. It also reports paired differences, breakdowns by user volume, and a robustness check that blanks the show features the way they are blank on Nirav's unaired shows.

## Files changed (one commit each)

| Commit | What |
|---|---|
| `fe4587c` | `models/data_b.py` (loader, test lock, disjoint users, fingerprint, n_history); `metrics.py` (roc_auc, pr_auc, brier, precision_recall_f1, best_f1_threshold, cluster bootstrap plain + paired); the feature build also writes `model_b_features_v1.meta.json`; 13 tests |
| `4175d7f` | `models/baselines_b.py` (B1, B2, B3), `models/report_b.py`, `scripts/evaluate_model_b_baselines.py`; 4 tests |
| `378f7d2` | breakdowns (d) + robustness (e) in `report_b.py`; 3 tests |
| next | `reports/model_b_baselines_v1.json`, spec v1.17, this devlog |

## Validation table (24,501 rows, 748 users, 6.44% dropped)

| Baseline | ROC-AUC [95% CI] | PR-AUC [95% CI] | Brier | Threshold | P | R | F1 |
|---|---|---|---:|---:|---:|---:|---:|
| B1 show drop rate | 0.732 [0.714, 0.748] | 0.186 [0.157, 0.218] | 0.0569 | 0.142 | 0.192 | 0.380 | 0.255 |
| B2 user drop rate | 0.789 [0.769, 0.805] | 0.210 [0.179, 0.242] | 0.0554 | 0.156 | 0.210 | 0.391 | 0.274 |
| **B3 logistic on both** | **0.837 [0.824, 0.849]** | **0.325 [0.286, 0.366]** | **0.0514** | 0.137 | 0.304 | 0.436 | 0.358 |

Train (thresholds from validation): B1 0.720 / 0.211, B2 0.822 / 0.304, B3 0.851 / 0.402 (ROC-AUC / PR-AUC). A constant guess at the base rate has Brier 0.060.

**Paired (validation, same user resamples):** B3 − B1 ROC-AUC +0.105 [+0.089, +0.123], PR-AUC +0.139 [+0.111, +0.167]. B3 − B2 ROC-AUC +0.048 [+0.037, +0.061], PR-AUC +0.115 [+0.092, +0.142].

**B3:** log-odds(drop) = −4.4274 + 9.6688 × show_drop_rate_train + 8.1669 × user_drop_rate.

**Cluster vs row bootstrap:** B3's validation ROC-AUC CI is [0.824, 0.849] when resampling users and [0.827, 0.846] when resampling rows, so the user-level interval is **1.35×** as wide.

## Breakdowns (validation, descriptive)

| Group | Users | Rows | Drop rate | B1 | B2 | B3 (ROC-AUC / PR-AUC) |
|---|---:|---:|---:|---|---|---|
| Q1 (16–49 history entries) | 187 | 1,352 | 6.36% | 0.707 / 0.207 | 0.766 / 0.202 | 0.816 / 0.325 |
| Q2 (49–88) | 190 | 3,104 | 6.96% | 0.723 / 0.221 | 0.780 / 0.198 | 0.832 / 0.347 |
| Q3 (88–174) | 184 | 5,726 | 6.20% | 0.737 / 0.185 | 0.799 / 0.220 | 0.847 / 0.333 |
| Q4 (174–1,499) | 187 | 14,319 | 6.42% | 0.738 / 0.185 | 0.789 / 0.208 | 0.837 / 0.322 |
| top 1% of users | 8 | 1,596 | 4.64% | 0.788 / 0.216 | 0.658 / 0.081 | 0.821 / 0.254 |

- The top 10% of users (75) contribute 33.0% of validation rows.
- Rows whose show has no training history: **2** (too few for metrics).

## Robustness (validation, show features blanked as on Nirav's unaired shows)

| Baseline | Normal ROC-AUC / PR-AUC | Blanked |
|---|---|---|
| B1 | 0.732 / 0.186 | **0.500 / 0.064** |
| B2 | 0.789 / 0.210 | 0.789 / 0.210 |
| B3 | 0.837 / 0.325 | **0.789 / 0.210** (= B2) |

## Verification

1. `pytest -q`: 272 passed, 1 deselected, 0 warnings, no network.
2. The evaluation prints the table, paired CIs, breakdowns, robustness table and "Test split not loaded".
3. Second run: the report is byte-identical (`cmp`), and `code_commit` is clean (378f7d2, no `-dirty`).

## Failures and issues

- **Too slow at first.** sklearn's ROC-AUC took about 72 ms per call on train, so the bootstrap would have taken about 6 minutes per run. Inside one bootstrap the scores never change, only the weights. So I sort the rows once and compute ROC-AUC and PR-AUC from weighted running totals. A test checks the results equal sklearn's across 20 random cases with ties and weights. Now about 3 s per 1,000 resamples, and the whole run takes about 19 s. Status: fixed before the first commit.
- No other failures.

## Surprises

1. **Validation has almost no "unseen show" rows (2), while all 252 of Nirav's rows are unseen.** Validation therefore says nothing directly about his situation. Only the blanked robustness check does, and it shows that on his rows B3 becomes B2.
2. **The heaviest users are where the user rate fails.** For the top 1% of users, B2 falls to 0.658 ROC-AUC (PR-AUC 0.081), while B1 holds at 0.788. Nirav is beyond even these users (4,181 history entries vs a validation maximum of 1,499), so B2's weakness on heavy users matters for him.
3. **B2 scores higher on train than on validation (0.822 vs 0.789, CIs not overlapping) although B2 learns nothing.** The difference is only *which users* landed in each split, and train's drop rate is higher too (7.88% vs 6.44%). Even a 748-user split can move a metric by more than its own CI suggests. That's worth remembering before reading too much into small gains in Phase 8.
4. B3's best-F1 threshold (0.137) is about twice the base rate. At that threshold, 30% of flagged rows are real drops, catching 44% of all drops.

## Decisions

- **Meta sidecar:** the evaluation needs the exact prior, to find rows with no training history. Rather than read Atlas, the feature build writes `model_b_features_v1.meta.json`. The Parquet and its fingerprint are unchanged.
- **Ties in the user ranking:** the "top 1% / 10% of users" list is ordered by n_history with a stable sort, so equal counts keep user_key order and the result is deterministic.
- **Quartiles:** these are quartiles of *users*. With tied counts at the edges, the four groups hold 187 / 190 / 184 / 187 users.

## Teach Nirav

1. **ROC-AUC vs PR-AUC.** B3's ROC-AUC of 0.837 sounds great. But at its best threshold only 30% of the shows it flags as "will drop" really were dropped, because drops are only 6–7% of rows. ROC-AUC asks "are drops ranked above completions?"; PR-AUC asks "when I flag something, how often am I right?". For a "you'll probably drop this" badge, the second question matters.
2. **Cluster bootstrap.** One heavy user can have 1,000 rows, and those rows rise and fall together. Resampling *people* gives an interval 1.35× as wide as resampling rows, and that wider interval is the honest one.
3. **Calibration (Brier).** If the dashboard says "31% chance to drop", then of all the shows shown at 31%, about 31% should actually be dropped. Brier scores that: B3 0.051 against 0.060 for always guessing the average.

**Quick check:** on your unaired planning shows, why can B1 do no better than a coin flip?

## Next

Phase 8, step 2: the candidate models (logistic regression with all features, random forest, gradient boosting), tuned on train with user-grouped CV, compared on validation, then the test lock.
