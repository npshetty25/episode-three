# 025 — README (recruiter-first), results generated from the reports (Phase 9, step 5)

- **Date:** 2026-12-15
- **Task:** TASK 025 from the instructor (spec v1.24 → v1.25). **0 AniList requests.**
- **Status:** Done. Waiting on the author: the app URL and three screenshots.

## Summary

`README.md` is written for two readers. A recruiter should get the point in 30 seconds: the pitch, then both test results with their CIs and one honest line each. An engineer should trust it after 5 minutes: how each model works, full results tables, the pre-registration evidence, limitations and design decisions. Every number in it is generated from the committed reports by `scripts/render_readme_results.py`, and a test fails if they drift. `LICENSE` is MIT.

## Files changed

| Commit | What |
|---|---|
| `caa11cf` README results generator | `scripts/render_readme_results.py`, `tests/test_readme.py` (generator tests) |
| `5209903` README | `README.md`; the generator fills empty blocks and ignores CRLF; README tests (fresh render, wording, shape) |
| `1eea9fc` README (screenshot names) | hyphenated screenshot names (see Failures) |
| `1b6e5c5` license | `LICENSE` |
| `9127c91` license (standard text) | the exact MIT text (see Failures) |
| this commit | `docs/SPEC.md` v1.25, this devlog |

## What the generator fills

| Block | Source | Content |
|---|---|---|
| SUMMARY | both report JSONs | Model A MAE 1.52 [1.38, 1.66] vs 1.69, 10.01% lower, "PASS, by a hair" (added only when the margin over the bar is under half a point); Model B ROC-AUC 0.861 [0.848, 0.874] vs 0.836, paired +0.025 [+0.020, +0.031], "misses the pre-set bar of +0.03 (FAIL)" |
| RESULTS | both report JSONs | a table per model (3 baselines + the model, CI, paired CI vs the best baseline, PASS/FAIL), Model B calibration and precision/recall at the locked threshold |
| EVIDENCE | git | lock commit → results commit, "lock is an ancestor of the results", test runs (1 each) |
| SCREENSHOTS | `docs/img/` | the three images once all exist; a note until then |

## Verification

- `python -m scripts.render_readme_results` → "README results updated (4 blocks; changed)"; again → "(4 blocks; no change)", and no git diff.
- `python -m pytest`: **423 passed, 1 deselected** (415 + 8 README tests).
- The README tests fail if a report number changes without a re-render, if a banned phrase appears, or if the README goes over 250 lines.
- `python -m scripts.secret_scan`: 0 secrets.

## Failures and issues

1. **An empty block didn't match:** the pattern needed at least one line between the markers. It now accepts an empty block, and Windows line endings are ignored so a CRLF checkout doesn't fail the test.
2. **A test failure was committed (`5209903`).** I piped pytest through `tail`, which hid the exit code. The separation guard (no non-forecast script may name the forecast module) caught the screenshot name `season_forecast.png` in the generator. Fixed in `1eea9fc` with hyphenated names; the guard stays as it is. From now on I read the pytest summary line before committing.
3. **LICENSE:** the first version added a paragraph about data after the MIT text, which can stop GitHub recognising the license. Now the standard text only; the README's License section says the data isn't covered.

## Decisions

- **Three claims checked against the code before publishing:**
  1. The final evaluation "refuses to run unless the lock is committed unchanged, and refuses a second run without a recorded reason". That is what `final_a` / `final_b` check; they don't literally compare the model with the lock.
  2. The test-split guard covers every `allow_test=True`.
  3. Model A's CIs resample shows; Model B's resample viewers.
- **"How this was built" in the author's voice** ("I made the decisions…"), as agreed. The rest of the README says "the author".
- **`<APP_URL>` in backticks:** a bare `<APP_URL>` is read as an HTML tag and disappears on GitHub.
- **The Mermaid diagram** uses only plain flowchart syntax. GitHub renders it; VS Code's built-in preview needs a Mermaid extension.

## Teach Nirav

- **Generated, not typed:** if a number in the README is copied by hand, it goes stale the moment a report changes. A test that re-renders the README and compares turns "I hope it's right" into "it can't be wrong without a red test".
- **Honest framing sells:** "misses its pre-set bar, but beats the best baseline reliably" earns more trust from an engineer than a bigger number with no bar.

## Next

- The author adds `docs/img/season-forecast.png`, `will-it-be-dropped.png` and `model-report.png`, runs `python -m scripts.render_readme_results`, and commits.
- After deployment: replace `<APP_URL>` with the app link.
