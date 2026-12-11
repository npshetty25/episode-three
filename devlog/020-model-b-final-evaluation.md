# 020 — Model B final evaluation on the locked test set (Phase 8, step 3)

- **Date:** 2026-12-11
- **Task:** TASK 020 from the instructor (spec v1.18 → v1.19). **0 AniList requests. The test split was loaded exactly once.**
- **Status:** Done. **FAIL** against the pre-registered bar: RF beats B3 by +0.025 ROC-AUC on test (bar +0.03), but reliably (paired CI [+0.020, +0.031] above 0). Phase 8 is closed.

## Summary

The leaf size was settled before the lock (200, interior). The plan was committed as a pre-registration lock. The RandomForest and B3 were then refitted on train + validation (136,694 rows, 4,239 users) and scored once on the 748 test users, using the thresholds from the lock.

## Files changed (one commit each)

| Commit | What |
|---|---|
| `f4846a8`, `fd0b614` | `--extend-rf-leaf` (code), then its result in `model_b_selection_v1.json` |
| `275e04a` | `models/final_b.py` (lock build and check, run-once guard, refit, evaluation, report rendering), `scripts/lock_model_b_test.py`, `fit_b3(allowed_splits=...)` for the final refit; tests |
| `1ea8cd8` | `reports/model_b_test_lock.json` (the pre-registration; test split not loaded) |
| `1628b85` | `scripts/evaluate_model_b_final.py` (the only Model B code with `allow_test=True`); the grep test now expects exactly the two final scripts |
| `98cb71e` | fix: `lock_sha256` recorded Model A's lock (see Failures) |
| `f06d38c` | `reports/model_b_v1.json`, `reports/model_b_v1.md` |
| next | spec v1.19 + this devlog |

## Leaf-size extension (ruling a)

| min_samples_leaf | 20 | 50 | 100 | **200** | 400 |
|---|---|---|---|---|---|
| CV ROC-AUC (mean ± std) | 0.8703 ± 0.0083 | 0.8717 ± 0.0080 | 0.8721 ± 0.0081 | **0.8721 ± 0.0086** | 0.8711 ± 0.0087 |

200 beats 100 only in the 5th decimal (0.872110 vs 0.872069), but it is the CV best and an interior point. On validation: ROC-AUC 0.8577, paired vs B3 +0.0211 [+0.0158, +0.0263], new threshold 0.2008.

## Test result (24,078 rows, 748 users, 7.37% dropped)

| Model | ROC-AUC [95% CI] | PR-AUC [95% CI] | Brier | Threshold | P | R | F1 |
|---|---|---|---:|---:|---:|---:|---:|
| B1 | 0.713 [0.699, 0.728] | 0.189 [0.163, 0.218] | 0.0646 | 0.142 | 0.200 | 0.337 | 0.251 |
| B2 | 0.807 [0.788, 0.825] | 0.249 [0.208, 0.284] | 0.0612 | 0.156 | 0.248 | 0.450 | 0.320 |
| B3 | 0.836 [0.822, 0.849] | 0.341 [0.298, 0.382] | 0.0580 | 0.137 | 0.312 | 0.476 | 0.377 |
| **RF** | **0.861 [0.848, 0.874]** | **0.381 [0.337, 0.425]** | **0.0553** | 0.201 | 0.360 | 0.477 | 0.410 |

Paired: **RF − B3 ROC-AUC +0.0252 [+0.0203, +0.0307]**, PR-AUC +0.0399 [+0.0285, +0.0519]. RF − B2 ROC-AUC +0.0541 [+0.0460, +0.0642], PR-AUC +0.1325 [+0.1084, +0.1640].

**Criterion: FAIL** (+0.0252 < +0.03). The paired CI lies entirely above 0, so RF is reliably better than B3, but not by the margin set in advance.

## Sensitivity (descriptive)

| Group (test) | Users | Rows | Drop rate | RF ROC / PR | B3 ROC / PR |
|---|---:|---:|---:|---|---|
| Q1 (16–48) | 190 | 1,443 | 7.28% | 0.846 / 0.373 | 0.838 / 0.322 |
| Q2 (48–92) | 187 | 3,107 | 7.11% | 0.829 / 0.338 | 0.802 / 0.305 |
| Q3 (92–173) | 184 | 5,814 | 7.95% | 0.846 / 0.376 | 0.826 / 0.348 |
| Q4 (173–724) | 187 | 13,714 | 7.20% | 0.876 / 0.399 | 0.851 / 0.357 |
| top 1% | 8 | 1,206 | 7.38% | 0.916 / 0.474 | 0.887 / 0.427 |

- The top 10% of users (75) contribute 30.9% of test rows.
- **Calibration** (10 bins of 2,407–2,408 rows, predicted / observed): 0.0007/0.0004, 0.0028/0.0025, 0.0069/0.0083, 0.0128/0.0120, 0.0215/0.0203, 0.0342/0.0353, 0.0542/0.0569, 0.0885/0.0897, 0.1467/0.1554, 0.3387/0.3565. The model under-predicts slightly at the top (by 0.009 and 0.018 in the last two bins).
- **Robustness:** RF 0.861 → 0.808 ROC-AUC with show features blanked; B2 is 0.807. RF blanked − B2 = +0.0009 [−0.0019, +0.0039]. Ruling g stands: Nirav's unaired shows are scored with the model, which on those rows ranks like his own drop rate.

## README row

`| Model B: drop predictor | ROC-AUC (test, 748 users) | 0.713 | 0.807 | 0.836 | RandomForest | 0.861 [0.848, 0.874]; +0.025 vs B3 (FAIL at +0.03) |`

## Verification

1. `pytest -q`: 296 passed, 1 deselected, 0 warnings, no network.
2. `--extend-rf-leaf`: CV per leaf size, "Chosen leaf size: 200 (interior)", test not loaded.
3. Lock written and committed (`1ea8cd8`) before the evaluation script was committed.
4. Evaluation: run 1, the test split loaded once. The fit frame was checked against the lock (136,694 / 4,239). The train + validation fingerprint matched the lock.
5. Second run: "Stopped: already evaluated ... use --rerun-reason", exit 1, before any data was loaded.

## Failures and issues

- **The recorded lock hash was Model A's.** `final_b` imported `lock_sha256` from Model A's module. That function's *default* path is Model A's lock, and I called it without a path. The only run therefore recorded `cfa2cd9a843c…` (Model A, the same hash as spec v1.13) instead of Model B's `6943bf2a0b6f…`. I spotted it because the hash matched v1.13.
  - **Effect:** none on the results. The lock *check* read the Model B lock, and the config and thresholds came from it. Only the stored label was wrong.
  - **Fix:** `final_b.lock_sha256` now has its own default (`98cb71e`), with a test that it differs from Model A's.
  - **Report:** I corrected the single field in `model_b_v1.json` and recorded the correction in a `corrections` entry (cause, fix commit, `test_split_reloaded: false`). I did **not** rerun the evaluation, because that would have loaded the test split a second time just for a label.
  - Status: fixed.
- A test I first wrote for the script's run-once refusal worked around a default argument instead of passing the path. I rewrote it: the script now passes `REPORT_JSON` explicitly, and the test also checks that nothing is loaded before the refusal.

## Surprises

1. **Test was a little kinder than validation.** RF scored 0.861 (validation 0.858), and the gain over B3 grew from +0.021 to +0.025. B2 rose from 0.789 to 0.807. This is the same user-composition effect seen in TASK 018/019, this time in the other direction.
2. **The CI's upper end (+0.0307) just touches the bar.** Strictly, the data can't say the true gain is below 0.03, only that the measured one is. The pre-registered rule uses the point estimate, so it's a FAIL.
3. **On test, heavy users are where RF shines** (top 1%: 0.916). On validation the same group was where B2 collapsed. With only 8 users in that group, it swings a lot between splits.
4. The test users' maximum history is 724 entries, far below Nirav's 4,181. The test result says nothing direct about users like him.

## Teach Nirav

1. **Keeping the bar.** The +0.03 was written down before anyone saw a test number. Now that the result is +0.025, the honest move is to say "FAIL", not to decide afterwards that +0.025 was fine. An interviewer trusts a missed bar more than a moved one.
2. **"Statistically better" vs "good enough".** These are two separate questions. Is RF really better than B3? Yes: the whole CI is above 0. Is it better by the amount we said would matter? No. Your README can state both in one line.
3. **Probabilities you can trust.** On 748 people the model had never seen, shows it called "about 34%" were dropped 36% of the time. So the dashboard's "x% chance to drop" means what it says, if anything a touch low at the top.

## Next

Phase 9: the Streamlit dashboard, including how Nirav's predictions are shown (outside the training range; unaired shows ranked like his own drop rate).
