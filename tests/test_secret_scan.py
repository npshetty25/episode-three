"""Offline tests for scripts/secret_scan.py. Fake secrets are built by joining pieces, so this file itself never contains
a connection string or a token that the history scan would have to explain."""
from scripts import secret_scan as scan

SCHEME = "mongodb+srv:" + "//"
FAKE_PASSWORD = "Tr0ub4dor" + "AndHorse"


def patch(*added, path="episode_three/config.py", commit="a" * 40):
    lines = [f"commit {commit}", f"diff --git a/{path} b/{path}", f"--- a/{path}", f"+++ b/{path}", "@@ -0,0 +10,9 @@"]
    return "\n".join(lines + [f"+{line}" for line in added])


def test_a_real_looking_connection_string_is_a_secret_and_masked():
    hits = scan.scan_patch(patch("x = 1", f"URI = '{SCHEME}alice:{FAKE_PASSWORD}@cluster9.abcde.mongodb.net/db'"))
    assert len(hits) == 1
    hit = hits[0]
    assert (hit.commit, hit.path, hit.line, hit.verdict) == ("aaaaaaa", "episode_three/config.py", 11, "secret")
    assert FAKE_PASSWORD not in hit.masked and "Tr***" in hit.masked and "(17 chars)" in hit.masked


def test_placeholders_and_code_are_references():
    lines = [f"MONGODB_URI={SCHEME}<user>:<password>@<cluster>.mongodb.net",
             f"see {SCHEME} in the Atlas docs",
             "password=None",
             "password=urlsplit(uri).password",
             "trakt-api" + "-key: <client_id>",
             "secrets = [h for h in hits]"]
    assert all(h.verdict.startswith("reference") for h in scan.scan_patch(patch(*lines, path="docs/SPEC.md")))


def test_assigned_passwords_and_known_token_formats_are_secrets():
    token = "gh" + "p_" + "A1b2C3d4" * 5
    hits = scan.scan_patch(patch(f'DB_PASSWORD = "{FAKE_PASSWORD}"', f"auth = {token}", path="scripts/x.py"))
    assert [h.verdict for h in hits] == ["secret", "secret"]
    assert all(FAKE_PASSWORD not in h.masked and token not in h.masked for h in hits)


def test_only_added_lines_are_scanned_and_line_numbers_follow_the_new_file():
    text = patch("ok").replace("+ok", " context\n-" + f"PASSWORD = '{FAKE_PASSWORD}'" + "\n+" + f"PASSWORD = '{FAKE_PASSWORD}'")
    hits = scan.scan_patch(text)
    assert len(hits) == 1 and hits[0].line == 11


def test_local_env_values_are_counted_never_returned(tmp_path):
    env = tmp_path / ".env"
    env.write_text(f'MONGODB_URI="{SCHEME}alice:p%40ss{FAKE_PASSWORD}@cluster9.abcde.mongodb.net/?x=1"\nOTHER=1\n',
                   encoding="utf-8")
    values = scan.local_values(scan.read_env(env))
    assert set(values) == {"database password", "database user", "cluster host", "full connection string"}
    assert f"p@ss{FAKE_PASSWORD}" in values["database password"] and f"p%40ss{FAKE_PASSWORD}" in values["database password"]
    commits = ["commit 1\nnothing here", f"commit 2\n+pw = p@ss{FAKE_PASSWORD}", "commit 3\nhost cluster9.abcde.mongodb.net"]
    assert scan.count_commits_with(values["database password"], commits) == 1
    assert scan.count_commits_with(values["cluster host"], commits) == 1
    assert scan.local_values({}) == {}


def test_mask_keeps_two_characters_and_the_length():
    assert scan.mask("abcdefgh") == "ab*** (8 chars)" and scan.mask("") == "(empty)"
