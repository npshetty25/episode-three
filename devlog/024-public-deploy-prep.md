# 024 — Secret scan, public snapshot, deployment prep (Phase 9, step 4)

- **Date:** 2026-12-11
- **Task:** TASK 024 from the instructor (spec v1.22 → v1.23). **0 AniList requests.**
- **Status:** Done on the code side. Next: the author makes the repo public and deploys (manual steps below), after the instructor reads the report.

## Summary

Before the repo goes public, `scripts/secret_scan.py` searches the whole git history for secrets. It found none, and the real Atlas password, user and host appear in 0 commits. The dashboard now has a committed public snapshot, `public_data/`, with no Kaggle user-level rows. The app falls back to it whenever the local `app_data/` is missing, which is what will happen on Streamlit Community Cloud. `app/requirements.txt` keeps the cloud build to three packages.

## Files changed (one commit each)

| Commit | What |
|---|---|
| `f2840a6` secret scan | `scripts/secret_scan.py`, `tests/test_secret_scan.py` |
| `c5a1c01` public snapshot + fallback | `export_app_snapshot --public`, `app_snapshot.public_demo` / `kaggle_user_rows` / `write_snapshot(public=)`, `app/data.py` folder choice + `is_public`, the public-mode line on page 3, tests |
| `bed6745` app requirements | `app/requirements.txt`, `tests/test_app_requirements.py` |
| `37abe95` public_data | `public_data/` (6 files), `tests/test_public_data.py` |
| this commit | `docs/SPEC.md` v1.23, this devlog |

## Secret scan (masked output)

```
Commits scanned: 171 (all branches, full history; added lines only)
.env ever committed: never
Hits: 18 (0 look like real secrets, 18 references)
  7 in the scanner and its tests (code and fake fixtures, f2840a6)
  7ae3434  .env.example:2               placeholder connection string <user>:<password>@<cluster>
  7ae3434  docs/SPEC.md:83              trakt-api-key: <client_id> (placeholder)
  7ae3434  episode_three/config.py:36   placeholder connection string (the error-message example)
  7ae3434  episode_three/db.py:102,104  password = urlsplit(...).password / None (code)
  2dbc8e7  devlog/001-project-setup.md:19,38   the scheme name only, no password
Local .env values searched in every patch and commit message: password 0, user 0, cluster host 0, full string 0
0 secrets found.
```

## public_data/

| File | Bytes |
|---|---:|
| home.json | 370 |
| model_a_report.json | 3,520 |
| model_b_report.json | 8,705 |
| forecast.json | 19,172 |
| dropped_demo.json | 174,022 (local: 193,591; minus the 4 test users and the selection rule) |
| manifest.json | 993 (`"public": true`) |

Data as of 2026-12-11 17:13 UTC. 0 Kaggle user rows: no `mal_user`, `user_key`, `Test user` or `test_users` anywhere in the folder (tested on the committed files).

## Verification

- `python -m pytest`: **411 passed, 1 deselected** (384 + 6 scan + 4 snapshot + 8 app public mode + 2 requirements + 7 committed public_data).
- Public mode (AppTest, `app_data/` absent, the real `public_data/`): Home, Model Report, Season Forecast, Will It Be Dropped? and About all run with 0 exceptions. The only error box is Model B's FAIL verdict, as in local mode. The "data as of" line says "the public snapshot". On page 3, both author profiles render rows, the public line is shown and "Test user" appears nowhere.
- Local mode is unchanged: `app_data/` wins when its manifest exists (tested), with the four test users.
- A public export with the local demo file (test users included) raises and writes nothing (tested).

## Failures and issues

1. The scanner's first run flagged `trakt-api-key: <client_id>` in the spec as a secret: the value pattern swallowed the closing backtick, so the placeholder check failed. The pattern now stops at backticks.
2. After its own commit, the scanner flagged `secrets = [h for h ...` in itself. Values starting with a bracket are now treated as code. The commit was amended before it was pushed.
3. **`server.address = "localhost"` in `.streamlit/config.toml`.** Cloud reads the repo root's config, and its docs don't list `server.address` among the options it overrides. The deployed app may therefore try to listen on localhost only. Not changed (ruling e); raised with the instructor.

## Decisions

- **Literal search for the real values,** on top of patterns: patterns can miss a password typed on its own, but an exact search for the actual password cannot. Only counts are printed.
- **The public demo file comes from `app_data/dropped_demo.json`,** not from re-running the demo export, so the test split is not loaded again.
- **Folder choice by `app_data/manifest.json`,** not by the folder alone: an empty `app_data/` falls back to public.
- **pyarrow pinned** although the app doesn't import it: `st.dataframe` sends data as Arrow.

## For the instructor: could be private once public (listed, not removed)

1. **Commit author email:** all 171 commits carry the author's university address (`ni***@learner.manipal.edu`). It becomes visible on GitHub once the repo is public. Rewriting it needs a history rewrite (your call); a GitHub noreply address would avoid it for future commits.
2. **The author's name "Nirav"** appears in 50 tracked files (devlogs, spec, tests, script output) and in `public_data` (the source text in `home.json`, `manifest.json` and `model_b_report.json`).
3. **AniList username `npshetty25`** in 6 devlogs and `public_data/home.json` (shown on Home by design).
4. **Devlog 001** describes the two chat exposures of the database password (rotated since). Devlog 006 names the author's ISP (Jio) and its DNS block address. Devlogs 001/005 mention the Atlas IP access list.
5. **Spec §15 "How to teach Nirav"** quotes the author's personal learning preferences, and the devlogs' "Teach Nirav" sections describe the author as a beginner.
6. **The author's full planning & watching list and hold-out** (253 + 836 titles with drop chances) are in `public_data/dropped_demo.json`, by ruling b.
7. **One real Kaggle user number** in a docstring example (`demo_b.py:50`; replaced by a made-up id in the fix-up below); other ids in tests and the spec are made up (1, 2, 3, 77, 12345). Anonymous, but real.

## Teach Nirav

1. **Git never forgets.** Deleting a secret in a new commit leaves it in the old one, and anyone who clones a public repo gets every old commit. So the scan reads the whole history, not just today's files.
2. **Public vs local builds.** The same app shows four test viewers on your laptop and a one-line note on the internet: it serves whatever the folder it finds is allowed to contain.
3. **Minimal dependencies.** The cloud installs only what `app/requirements.txt` lists: three packages instead of the whole ML stack, so it builds faster and has less to break.

## Fix-up (instructor review, 0 AniList requests, no commit rewritten)

| Commit | What |
|---|---|
| `77f7815` config for cloud | `.streamlit/config.toml` without `server.address`; config test updated |
| `f5f7061` redact IPs | devlog 006: 3 addresses redacted; `tests/test_no_ip_addresses.py` |
| `558627b` test-id cleanup | `demo_b.py` docstring id → `mal_user:12345`; this devlog's list item; real-id guard in `tests/test_public_data.py` |
| `d9a8b9b` redact IPs (test examples) | the IP test scans its own tracked file, and its examples included the redacted ISP address: now private-range addresses joined from pieces |
| this commit | spec v1.24, this section |

**Local replacement for `server.address`.** The project config no longer binds the app to this computer. To keep the local app private, create the user-level file `%USERPROFILE%\.streamlit\config.toml` (for example `C:\Users\<you>\.streamlit\config.toml`), never committed, containing:

```toml
[server]
address = "localhost"
```

Streamlit reads the user-level file and then the project file. The project file no longer sets `server.address`, so the user-level value applies. After this, `streamlit run app/Home.py` shows only a Local URL again.

**IP addresses (current files only).**

| File | Addresses | Replaced with |
|---|---:|---|
| devlog/006-tv-movie-tracker.md | 3 (the ISP's DNS-block address; 2 TMDB CloudFront addresses, one of them partial) | "<ISP block address, redacted>", "<CloudFront address, redacted>" ×2 |
| devlogs 001 / 005 | 0 (they mention the Atlas IP access list, with no address) | n/a |

None of these was a home IP, so the label "<home IP, redacted>" from the task would have been inaccurate; each placeholder names what it replaced. Allowed and kept: 0.0.0.0 (devlog 001's "no 0.0.0.0/0" rule), 127.0.0.1 (spec, devlog 021, the test network guard), 8.8.8.8 (Google Public DNS: `db.py` error advice and devlog 006). The old addresses remain in git history (history kept on purpose).

**Kaggle ids.** The docstring id was a real one: it is in the 5,000-user sample. It also appeared in this devlog's own list of things to review. Both are replaced. The new test failed on the old files and passes now.

**Results.** `python -m pytest`: **415 passed, 1 deselected** (411 + 2 IP + 2 Kaggle-id tests; the config test was changed, not added). `python -m scripts.secret_scan`: 175 commits, 23 hits, all references; real password / user / host in 0 commits; **0 secrets found**. Root commit `5546a99adbec8267469b14b2bf1d8449096e9ab4`, unchanged; every new commit was added on top, none amended after push.

## Next (manual, by the author, after the instructor's go)

1. GitHub → repo Settings → General → Danger Zone → Change visibility → Public.
2. share.streamlit.io → Create app → repo `npshetty25/episode-three`, branch `master`, main file `app/Home.py`; Advanced settings → Python 3.13. No secrets are needed: the app never connects to MongoDB.
