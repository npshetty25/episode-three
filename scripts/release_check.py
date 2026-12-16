"""Release checklist (TASK 027): every item prints PASS or FAIL; exit code 1 if any fails. 0 network requests to AniList.

Run from the episode-three folder:
    python -m scripts.release_check

Items:
  1. secret scan: 0 secrets                      (scripts.secret_scan, full git history)
  2. README numbers: a fresh render changes nothing (scripts.render_readme_results, checked without writing)
  3. public_data guard: 0 Kaggle user rows, manifest marked public
  4. every README link to a repo file exists
  5. LICENSE is the exact MIT text
  6. both test locks are ancestors of their results commits
  7. pytest exit code 0                          (the offline suite; takes a few minutes)
  8. git status clean                            (checked last, so it also catches a check that wrote a file)
"""
import json
import re
import subprocess
import sys
from pathlib import Path

from episode_three import app_snapshot
from scripts import render_readme_results as rr

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DATA = PROJECT_ROOT / "public_data"

MIT_BODY = """Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE."""
MIT_HEADER = re.compile(r"MIT License\n\nCopyright \(c\) \d{4} [^\n]+\n\n")

# A markdown link or image: [text](target) or ![alt](target "title").
LINK = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")


def run(*args):
    return subprocess.run(args, cwd=PROJECT_ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")


def last_line(text):
    lines = [line for line in text.splitlines() if line.strip()]
    return lines[-1].strip() if lines else ""


# --- The checks: each returns (passed, detail) ---------------------------------------------------------------------

def check_secret_scan():
    result = run(sys.executable, "-m", "scripts.secret_scan")
    return result.returncode == 0 and "0 secrets found." in result.stdout, last_line(result.stdout + result.stderr)


def check_readme_render(root=PROJECT_ROOT):
    a, b = rr.load_reports()
    text = (root / "README.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    same = rr.apply(text, rr.render(a, b, rr.evidence(a, b))) == text
    return same, "no change" if same else "README differs from a fresh render: run python -m scripts.render_readme_results"


def check_public_data(folder=PUBLIC_DATA):
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    files = {p.name: (json.loads(p.read_text(encoding="utf-8")), "") for p in sorted(folder.glob("*.json"))
             if p.name != "manifest.json"}
    rows = app_snapshot.kaggle_user_rows(files)
    ok = not rows and manifest.get("public") is True
    return ok, f"{len(rows)} Kaggle user rows in {len(files)} files; manifest public: {manifest.get('public') is True}" + (
        f" ({'; '.join(rows[:3])})" if rows else "")


def readme_repo_links(text):
    """Targets of README links that point into the repo (not web links, not in-page anchors), without #anchors."""
    targets = []
    for target in LINK.findall(text):
        if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith("#"):
            continue
        targets.append(target.split("#", 1)[0])
    return targets


def check_readme_links(root=PROJECT_ROOT):
    targets = readme_repo_links((root / "README.md").read_text(encoding="utf-8"))
    missing = [t for t in targets if not (root / t).exists()]
    return not missing, f"{len(targets)} repo links, {len(missing)} missing" + (f": {', '.join(missing)}" if missing else "")


def license_is_mit(text):
    text = text.replace("\r\n", "\n").strip("\n")
    header = MIT_HEADER.match(text)
    return bool(header) and text[header.end():] == MIT_BODY


def check_license(root=PROJECT_ROOT):
    text = (root / "LICENSE").read_text(encoding="utf-8")
    ok = license_is_mit(text)
    holder = re.search(r"Copyright \(c\) (\d{4} [^\n]+)", text)
    return ok, (f"MIT, copyright {holder.group(1).strip()}" if ok and holder else "not the exact MIT text")


def check_locks():
    a, b = rr.load_reports()
    rows = rr.evidence(a, b)
    ok = len(rows) == 2 and all(r["before"] for r in rows)
    return ok, "; ".join(f"{r['label']} {r['lock']} -> {r['result']} ({'ancestor' if r['before'] else 'NOT an ancestor'})"
                         for r in rows)


def check_pytest():
    result = run(sys.executable, "-m", "pytest", "-q")
    return result.returncode == 0, f"{last_line(result.stdout)}; exit code {result.returncode}"


def check_git_clean():
    status = run("git", "status", "--porcelain").stdout.splitlines()
    return not status, "clean" if not status else f"{len(status)} changed or untracked: {', '.join(s[3:] for s in status[:5])}"


CHECKS = [("secret scan: 0 secrets", check_secret_scan),
          ("README render: no change", check_readme_render),
          ("public_data guard: 0 Kaggle user rows", check_public_data),
          ("README links to repo files exist", check_readme_links),
          ("LICENSE is the exact MIT text", check_license),
          ("test locks are ancestors of the results", check_locks),
          ("pytest exit code 0", check_pytest),
          ("git status clean", check_git_clean)]


def main():
    sys.stdout.reconfigure(errors="backslashreplace")
    failed = 0
    for name, check in CHECKS:
        try:
            ok, detail = check()
        except Exception as error:                     # a check that crashes is a FAIL, not a stack trace
            ok, detail = False, f"{type(error).__name__}: {error}"
        failed += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {name:<42} {detail}", flush=True)
    print(f"\n{len(CHECKS) - failed} of {len(CHECKS)} passed." + (" Release blocked." if failed else " Ready to release."))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
