"""Secret scan of the FULL git history before the repo goes public (TASK 024 ruling a). No new tools: plain git.

Run from the episode-three folder:
    python -m scripts.secret_scan

What it does:
1. `git log -p --all --full-history` (every commit on every branch, as patches); every ADDED line is searched for
   database connection strings, passwords, tokens and keys. A secret removed later was added by some commit, so
   searching added lines over all commits covers the whole history.
2. `git log --all --full-history -- .env`: the .env file must never have been committed.
3. Every hit is printed with its commit, file and line number, the value MASKED (two characters and the length).
   Each hit is classified: "secret" (a real-looking value) or "reference" (a placeholder, an environment variable
   name, code that reads a value, or a test fixture). Exit code 1 if any secret or a committed .env is found: then STOP,
   publish nothing, and report.

4. The strongest check: the REAL values in the local .env (the database user, password and host from MONGODB_URI) are
   searched for, literally (plain and URL-encoded), in every patch and every commit message. Only counts are printed.
   The password must appear 0 times; the user and host are reported (not secrets on their own, but not needed in a
   public repo either).

Nothing is printed unmasked, so the output can be pasted into a report.
"""
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Connection strings: scheme, optional user:password@, host. The scheme is split so this file never matches itself.
CONNECTION = re.compile(r"mongodb(?:\+srv)?:" r"//(?:(?P<user>[^\s:/@\"'`]+)(?::(?P<password>[^\s@\"'`]*))?@)?(?P<host>[^\s/\"'`?]*)")
ASSIGNMENT = re.compile(r"(?i)\b(?P<name>[A-Z0-9_]*(?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key)[A-Z0-9_]*)"
                        r"\s*[:=]\s*(?P<value>\"[^\"]*\"|'[^']*'|[^\s,;)#`]+)")
KNOWN_FORMATS = {
    "GitHub token": re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{30,}"),
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "API key (sk-)": re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_\-]{20,}"),
    "Slack token": re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}"),
    "private key block": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
}
PLACEHOLDER = re.compile(r"^(?:<[^>]*>|\$\{?[A-Za-z_]+\}?|\{[^}]*\}|x+|\*+|\.+|(?:your|my)?[_-]?(?:password|pass|user(?:name)?|"
                         r"secret|token|key|db[_-]?user|cluster)[_-]?(?:here)?|changeme|example|none|null|true|false|\"\"|'')$",
                         re.IGNORECASE)
CODE_VALUE = re.compile(r"^(?:[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*(?:\(.*|\[.*)?|\d+|[A-Za-z_]+\(.*)$")


@dataclass
class Hit:
    commit: str
    path: str
    line: int
    kind: str
    masked: str
    verdict: str          # "secret" or "reference: <why>"


def mask(value):
    """Two characters, then stars: enough to recognise in your own files, not enough to use."""
    value = value or ""
    return f"{value[:2]}*** ({len(value)} chars)" if value else "(empty)"


def strip_quotes(value):
    return value[1:-1] if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'" else value


def classify_connection(match, path):
    password = match.group("password")
    host = match.group("host") or ""
    if password is None:
        return "reference: no password in it"
    if PLACEHOLDER.match(password) or not password:
        return "reference: placeholder password"
    if path.startswith("tests/") and ("example" in host or "localhost" in host or host.endswith(".invalid")):
        return "reference: test fixture with a fake host"
    return "secret"


def classify_assignment(name, value, path):
    if value[:1] in "[({":
        return "reference: code (a list, call or format field)"
    value = strip_quotes(value)
    if not value or PLACEHOLDER.match(value):
        return "reference: placeholder"
    if not (value.startswith(("'", '"'))) and CODE_VALUE.match(value) and not re.search(r"\d.*[A-Za-z]|[A-Za-z].*\d", value):
        return "reference: code (a name, call or number)"
    if path.endswith((".md", ".txt")) and len(value) < 6:
        return "reference: prose"
    if CODE_VALUE.match(value) and ("(" in value or "." in value or "[" in value):
        return "reference: code (a name, call or number)"
    if path.startswith("tests/"):
        return "reference: test fixture"
    return "secret"


def scan_line(text, path):
    """[(kind, masked value, verdict)] for one added line."""
    found = []
    for m in CONNECTION.finditer(text):
        shown = f"mongodb://{mask(m.group('user')) if m.group('user') else ''}:{mask(m.group('password'))}@{mask(m.group('host'))}" \
            if m.group("password") is not None else f"connection string without a password (host {mask(m.group('host'))})"
        found.append(("connection string", shown, classify_connection(m, path)))
    for m in ASSIGNMENT.finditer(text):
        if CONNECTION.search(m.group("value")):
            continue                                    # already reported as a connection string
        found.append((f"assignment {m.group('name')}", mask(strip_quotes(m.group("value"))),
                      classify_assignment(m.group("name"), m.group("value"), path)))
    for kind, pattern in KNOWN_FORMATS.items():
        for m in pattern.finditer(text):
            found.append((kind, mask(m.group(0)), "reference: test fixture" if path.startswith("tests/") else "secret"))
    return found


def scan_patch(patch):
    """Walk `git log -p` output: track the commit, the file and the new-file line number; scan added lines only."""
    hits, commit, path, line = [], None, None, 0
    for raw in patch.splitlines():
        if raw.startswith("commit ") and len(raw.split()) >= 2 and re.fullmatch(r"[0-9a-f]{40}", raw.split()[1]):
            commit, path = raw.split()[1][:7], None
        elif raw.startswith("+++ "):
            path = None if raw == "+++ /dev/null" else raw[6:] if raw.startswith("+++ b/") else raw[4:]
        elif raw.startswith("@@"):
            m = re.search(r"\+(\d+)", raw)
            line = int(m.group(1)) if m else 0
        elif path is not None and raw.startswith("+"):
            for kind, masked, verdict in scan_line(raw[1:], path):
                hits.append(Hit(commit, path, line, kind, masked, verdict))
            line += 1
        elif path is not None and raw.startswith(" "):
            line += 1
    return hits


def git(*args):
    done = subprocess.run(["git", *args], cwd=PROJECT_ROOT, capture_output=True, check=True)
    return done.stdout.decode("utf-8", errors="replace")


def read_env(path):
    """{KEY: value} from a .env file (KEY=value lines; quotes stripped). Values are never printed."""
    values = {}
    if path.exists():
        for raw in path.read_text(encoding="utf-8").splitlines():
            if "=" in raw and not raw.lstrip().startswith("#"):
                key, value = raw.split("=", 1)
                values[key.strip()] = strip_quotes(value.strip())
    return values


def local_values(env):
    """{label: [spellings]} for the parts of the local connection string that must not be in the history."""
    uri = env.get("MONGODB_URI") or ""
    if not uri:
        return {}
    parts = urlsplit(uri)
    found = {}
    if parts.password:
        found["database password"] = sorted({unquote(parts.password), parts.password, quote(unquote(parts.password), safe="")})
    if parts.username:
        found["database user"] = sorted({unquote(parts.username), parts.username})
    if parts.hostname:
        found["cluster host"] = [parts.hostname]
    found["full connection string"] = [uri]
    return found


def count_commits_with(values, texts):
    """How many commits (patch or message) contain any spelling of the value."""
    return sum(1 for text in texts if any(v and v in text for v in values))


def main():
    sys.stdout.reconfigure(errors="backslashreplace")
    commits = git("rev-list", "--all").split()
    env_commits = git("log", "--all", "--full-history", "--format=%h", "--", ".env").split()
    hits = scan_patch(git("log", "-p", "--all", "--full-history", "--no-color", "--no-ext-diff", "--format=commit %H"))
    secrets = [h for h in hits if h.verdict == "secret"]
    per_commit = git("log", "-p", "--all", "--full-history", "--no-color", "--no-ext-diff", "--format=%x00commit %H%n%B").split("\x00")
    local = {label: count_commits_with(values, per_commit) for label, values in local_values(read_env(PROJECT_ROOT / ".env")).items()}
    leaked = [label for label in ("database password", "full connection string") if local.get(label)]

    print(f"Commits scanned: {len(commits)} (all branches, full history; added lines only)")
    print(f".env ever committed: {'YES in ' + ', '.join(env_commits) if env_commits else 'never'}")
    print(f"Hits: {len(hits)} ({len(secrets)} look like real secrets, {len(hits) - len(secrets)} references)")
    for h in hits:
        print(f"  {h.commit}  {h.path}:{h.line}  {h.kind}  {h.masked}  -> {h.verdict}")
    print("Local .env values searched in every patch and commit message (counts only):" if local else
          "Local .env values: no MONGODB_URI in .env, so this check was skipped.")
    for label, n in local.items():
        print(f"  {label}: in {n} commits")
    if secrets or env_commits or leaked:
        n = len(secrets) + len(leaked)
        print(f"\nSTOP: {n} secrets found{' and .env was committed' if env_commits else ''}. "
              "Do not publish. Rotate the Atlas password and report to the instructor.")
        sys.exit(1)
    print("\n0 secrets found.")


if __name__ == "__main__":
    main()
