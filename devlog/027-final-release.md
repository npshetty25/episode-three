# 027: Final release: label fix, demo GIF slot, release checklist, v1.0 (Phase 12)

Date: 2026-12-16. AniList requests: **0**. Spec: v1.27.

## Summary

Recorded the author's TASK 026 sync, renamed the last unclear chart label, added a generated slot for the demo GIF, wrote `scripts/release_check.py`, and brought the spec and the instructor handoff to the final state. **Waiting on the author:**
- the live app URL (`<APP_URL>` stays until then);
- `docs/img/demo.gif`;
- confirmation that the cloud app works, before the `v1.0` tag.

## Files and commits

| Commit | What |
|---|---|
| `cb50ae6` TASK 026: sync result | devlog 026: the author's sync (26 requests, 0 origin changes) |
| `6b77c0c` TASK 027: label fix + snapshots | `drop_share_n` → "Finished+dropped count"; test; `public_data/` re-exported |
| `1ee3a74` TASK 027: release check | `scripts/release_check.py`, `tests/test_release_check.py` |
| `c6312fa` TASK 027: README demo slot (app link pending) | DEMO block in `scripts/render_readme_results.py` and README; tests (alt text, ≤ 10 MB) |
| TASK 027: spec v1.27 + handoff + devlog | `docs/SPEC.md`, `docs/INSTRUCTOR_HANDOFF.md`, this file |
| (later) TASK 027: README app link + demo | when the author sends the URL and the GIF |

## Label decision

"AniList viewer count" **was** `drop_share_n`: AniList's COMPLETED + DROPPED count for the show (`episode_three/features/model_b.py`). So it was renamed "Finished+dropped count" (22 characters) in the label, and therefore in the table under the chart. A test pins the new label. `drop_share_n` is not among the 10 inputs whose importance was measured, so the chart's bars are unchanged.

Snapshots re-exported with 0 requests. Field-by-field diff: only `exported_at` changed, plus `home.last_synced_at` (now the author's 2026-12-16 10:27 UTC sync).

## Release check

Eight items, each printing `PASS`/`FAIL` with a detail. A check that crashes counts as FAIL, not a stack trace. Exit code 1 on any FAIL. Notes:
- **Git status is checked last**, so it also catches a check that wrote a file.
- **README render** compares a fresh render with the file without writing it.
- **LICENSE**: the MIT header (any year and holder) plus the exact MIT body. Line endings are normalised; anything appended fails, which is the TASK 025 mistake.
- **README links**: markdown links and images. Web links, `mailto:` and in-page anchors are skipped; `#fragment` is stripped.
- **pytest** runs the offline suite; testing that item inside pytest would recurse, so its tests cover the other checks.

## README

- 172 lines.
- The DEMO block sits between the "Live app" line and "In 30 seconds". Until `docs/img/demo.gif` exists it reads "*A 30-second demo GIF is added after the app is deployed: `docs/img/demo.gif`.*"; after that it shows the GIF with alt text naming the four pages in order.
- The renderer now fills 5 blocks; the second run says "no change".

## Verification

- `python -m pytest -q` (at `c6312fa`): see the report; the final line and exit code are copied from the release check run.
- `python -m scripts.release_check`: run after the last commit, output in the report.

## Failures and issues

- First run of `test_readme_links_skip_web_links_and_anchors` failed: I expected `[not](a link)` to count as a link, but a target with a space is not a markdown link and the regex correctly skips it. The test's expectation was fixed, not the code.

## Decisions

- The demo uses the existing generated-block mechanism, so the README renders cleanly without the GIF and the release check's link test can never point at a missing GIF.
- The commit for the app link and the GIF keeps the planned name ("TASK 027: README app link + demo") for when both exist; the slot went in under an honest "(app link pending)" name.
- The handoff now ends with "never reuse the v1 test sets": both have been opened, so a v2 needs a new locked test.

## Teach Nirav

- **A release checklist as code:** a list in your head gets skipped when you're tired; a script that exits 1 cannot be skipped by accident, and its output is the proof you attach to the release.
- **An annotated tag** (`git tag -a`) is a named, dated, signed-off pointer to one commit: "v1.0 is exactly this code". Recruiters (and you, in a year) can check out that state even after later commits.

## Addendum: app link, demo GIF, release

- **Live app:** https://episode-three.streamlit.app/ (deployed by the author; the author checked every page). `<APP_URL>` is replaced and `test_readme_shape` now checks the link and that no placeholder is left.
- **Demo GIF:** the author's recording was 15.07 MB, 1902×801, 566 frames, 65.6 s: over the 10 MB limit, and longer than the ~30 s target.
  - Before publishing, I checked frames at 0, 7, 21, 43, 51, 56 and 65 s: only the app's address, the public AniList username and extension icons are visible.
  - I reduced it to 960 px wide (GitHub shows README images at most about 880 px wide), with one palette shared by all frames so unchanged areas stay identical between frames: **9.25 MB**, all 566 frames and the 65.6 s timing kept. A first attempt with one palette per frame grew to 16.33 MB, because every pixel then counted as changed.
  - The original is kept outside the repo.
  - **Deviation:** it runs 65.6 s, not ~30 s, and shows Home → Model Report → Season Forecast → Will It Be Dropped? (author view) → About and Credits, not the planned order. The alt text follows the recording.
- README: 172 lines. Commit `cd3c7fa TASK 027: README app link + demo`.
- **Still a note:** the Screenshots section reads "*Screenshots are added after the app is deployed: …*". The three PNGs were never recorded; that is for the instructor to decide (record them, or drop the section now that the GIF exists).
- The release check and the tag follow on the commit that adds this addendum (the hash is in the report).

## Close (2026-12-16): screenshots section removed

Instructor decisions:
- The 65 s GIF is accepted as recorded (order and alt text unchanged).
- The README's Screenshots section goes: the GIF and the live app cover it.

What changed:
- Removed the section, the SCREENSHOTS generator block, its 3 PNG paths and its test; `test_readme_shape` now checks the section stays gone.
- README: 166 lines. The renderer fills 4 blocks; both runs said "no change" (the block was removed from the README by hand).
- Commit `d714fd3 TASK 027: remove screenshots section`. This is a docs-only change after the release, so **`v1.0` stays on `6c4368b`**: a published tag is never moved.
- Release check on `d714fd3`: 8 of 8 PASS (pytest `449 passed, 2 deselected in 77.12s`, exit code 0; one test fewer, the screenshots test).

## Next

None: v1.0 is released. To reopen the project, see `docs/INSTRUCTOR_HANDOFF.md`.
