"""Fill README.md's generated blocks from the committed reports (TASK 025 ruling b). 0 network requests.

Run from the episode-three folder:
    python -m scripts.render_readme_results

Each block sits between <!-- NAME:START --> and <!-- NAME:END --> markers and is rewritten in place:
  SUMMARY      the "In 30 seconds" figures        reports/model_a_v1.json, reports/model_b_v1.json
  RESULTS      one results table per model        the same reports
  EVIDENCE     lock commit -> results commit      git: the commits that added each test lock and each report
  SCREENSHOTS  the three screenshots              docs/img/*.png if all exist, otherwise a note naming the missing files
  DEMO         the demo GIF under the pitch       docs/img/demo.gif if it exists, otherwise a note (TASK 027)
No number in these blocks is typed by hand: tests/test_readme.py fails if the README differs from a fresh render.
Running it twice changes nothing.
"""
import json
import math
import re
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
README = PROJECT_ROOT / "README.md"
REPORTS = PROJECT_ROOT / "reports"
BLOCKS = ("DEMO", "SUMMARY", "RESULTS", "EVIDENCE", "SCREENSHOTS")
SCREENSHOTS = [("docs/img/season-forecast.png", "Season Forecast"),
               ("docs/img/will-it-be-dropped.png", "Will It Be Dropped? (the author's view)"),
               ("docs/img/model-report.png", "Model Report")]
DEMO_GIF = "docs/img/demo.gif"
DEMO_ALT = ("Demo of the live app: Home, then Model Report, then Season Forecast, then Will It Be Dropped? "
            "(the author's view), then About and Credits")
DEMO_MAX_BYTES = 10 * 1024 * 1024
A_NAMES = {"B1": "Baseline 1: the score stays where it is after episode 3",
           "B2": "Baseline 2: every show gets the average finale score",
           "B3": "Baseline 3: a straight-line fit on the episode-3 score",
           "ridge": "**Model A: ridge regression on the change**"}
B_NAMES = {"B1": "Baseline 1: the show's drop rate among training viewers",
           "B2": "Baseline 2: the viewer's own drop rate",
           "B3": "Baseline 3: both rates combined (logistic regression)",
           "rf": "**Model B: random forest**"}


def num(x, digits):
    return f"{x:.{digits}f}".replace("-", "−")


def signed(x, digits):
    return ("+" if x >= 0 else "−") + f"{abs(x):.{digits}f}"


def ci(pair, digits, sign=False):
    fmt = (lambda v: signed(v, digits)) if sign else (lambda v: num(v, digits))
    return f"[{fmt(pair[0])}, {fmt(pair[1])}]"


def summary_block(a, b):
    ca, cb = a["criterion"], b["criterion"]
    rf, b3 = b["primary"]["rf"], b["primary"]["B3"]
    margin = ca["reduction_pct"] - ca["required_pct"]
    a_verdict = (f"**{ca['result']}**" + (", by a hair" if ca["result"] == "PASS" and margin < 0.5 else "")
                 + f": the bar set in advance was an MAE at least {ca['required_pct']:g}% below Baseline 1")
    paired_b = b["paired"]["rf-B3"]["roc_auc"]
    return "\n".join([
        f"- **Model A** predicts a new season's final AniList score from data available after episode 3. "
        f"Tested once on {a['rows']['evaluated']} shows it never saw ({a['data_window']['evaluated']}): "
        f"MAE **{num(a['primary']['ridge']['mae'], 2)}** {ci(a['primary']['ridge']['mae_ci95'], 2)} points on the "
        f"0-100 scale, vs {num(ca['b1_mae'], 2)} for \"the score stays where it is\", {ca['reduction_pct']:.2f}% lower. "
        f"{a_verdict}.",
        f"- **Model B** predicts whether a viewer finishes or drops a show. Tested once on {b['users']['test']} viewers it "
        f"never saw ({b['rows']['test']:,} shows): ROC-AUC **{num(rf['roc_auc'], 3)}** {ci(rf['roc_auc_ci95'], 3)}, vs "
        f"{num(b3['roc_auc'], 3)} for the best baseline. It beats that baseline reliably (paired difference "
        f"{signed(paired_b['difference'], 3)} {ci(paired_b['ci95'], 3, sign=True)})"
        + (f" but **misses** the pre-set bar of {signed(cb['bar'], 2)} (**FAIL**). {bar_note(cb, paired_b)}"
           if cb["result"] == "FAIL"
           else f" and **clears** the pre-set bar of {signed(cb['bar'], 2)} (**PASS**)."),
    ])


def bar_note(criterion, paired):
    """TASK 026 ruling 2: say how the bar was judged, and whether the interval reaches it."""
    low, high = paired["ci95"]
    reach = "doesn't rule out" if high >= criterion["bar"] else "rules out"
    return (f"The bar was judged on the point estimate, as decided before testing; the interval "
            f"({signed(low, 3)} to {signed(high, 3)}) {reach} a true gain of {criterion['bar']:g}.")


def tenth_name(index, count):
    return "top tenth" if index == count - 1 else "bottom tenth" if index == 0 else f"tenth {index + 1} of {count}"


def calibration_sentence(bins):
    """TASK 026 ruling 3: the largest gap between predicted and observed, over every tenth."""
    gaps = [abs(b["mean_predicted"] - b["observed"]) for b in bins]
    worst = max(range(len(bins)), key=gaps.__getitem__)
    bound = math.ceil(round(gaps[worst] * 100, 9)) / 100          # rounded UP to 0.01 (round() drops float noise)
    return (f"Calibration on test: in every tenth of the test rows, sorted by prediction, the mean predicted probability "
            f"was within {bound:.2f} of the observed drop rate (largest gap: {tenth_name(worst, len(bins))}, "
            f"{num(bins[worst]['mean_predicted'], 3)} vs {num(bins[worst]['observed'], 3)}).")


def results_block(a, b):
    ca, cb = a["criterion"], b["criterion"]
    pa, pb = a["paired"]["ridge_minus_b1"], b["paired"]["rf-B3"]["roc_auc"]
    lines = [f"**Model A** ({a['rows']['evaluated']} test shows, {a['data_window']['evaluated']}; fitted on "
             f"{a['rows']['fit']} shows, {a['data_window']['fit']}). Lower MAE is better; 95% CIs from 1,000 bootstrap "
             "resamples of the test shows.", "",
             "| Model | Test MAE [95% CI] | Paired vs Baseline 1 [95% CI] | Pre-set bar |", "|---|---|---|---|"]
    for key, name in A_NAMES.items():
        m = a["primary"][key]
        paired = f"{signed(pa['mean'], 3)} {ci(pa['ci95'], 3, sign=True)}" if key == "ridge" else ""
        bar = f"**{ca['result']}** ({ca['reduction_pct']:.2f}% lower; needed {ca['required_pct']:g}%)" if key == "ridge" else ""
        lines.append(f"| {name} | {num(m['mae'], 2)} {ci(m['mae_ci95'], 2)} | {paired} | {bar} |")
    lines += ["", f"**Model B** ({b['users']['test']} test viewers, {b['rows']['test']:,} shows, "
              f"{b['test_drop_rate'] * 100:.1f}% dropped). Higher is better; 95% CIs from 1,000 bootstrap resamples of "
              "the test viewers (all of a viewer's shows move together).", "",
              "| Model | Test ROC-AUC [95% CI] | PR-AUC [95% CI] | Paired ROC-AUC vs Baseline 3 [95% CI] | Pre-set bar |",
              "|---|---|---|---|---|"]
    for key, name in B_NAMES.items():
        m = b["primary"][key]
        paired = f"{signed(pb['difference'], 3)} {ci(pb['ci95'], 3, sign=True)}" if key == "rf" else ""
        bar = f"**{cb['result']}** (needed {signed(cb['bar'], 2)})" if key == "rf" else ""
        lines.append(f"| {name} | {num(m['roc_auc'], 3)} {ci(m['roc_auc_ci95'], 3)} | "
                     f"{num(m['pr_auc'], 3)} {ci(m['pr_auc_ci95'], 3)} | {paired} | {bar} |")
    rf = b["primary"]["rf"]
    lines += ["", f"{calibration_sentence(b['sensitivity']['calibration_rf'])} At the locked flag line ({rf['threshold'] * 100:.0f}%) it catches "
              f"{rf['recall'] * 100:.0f}% of drops, and {rf['precision'] * 100:.0f}% of flagged shows were dropped."]
    return "\n".join(lines)


def git(*args):
    return subprocess.run(["git", *args], cwd=PROJECT_ROOT, capture_output=True, text=True, check=True).stdout.strip()


def added_in(path):
    """The commit that added a file (7-character hash) and its subject."""
    return git("log", "--diff-filter=A", "--format=%h|%s", "--abbrev=7", "--", path).splitlines()[-1].split("|", 1)


def evidence(a, b):
    rows = []
    for label, lock, report, data in (("Model A", "reports/model_a_test_lock.json", "reports/model_a_v1.json", a),
                                      ("Model B", "reports/model_b_test_lock.json", "reports/model_b_v1.json", b)):
        (lock_commit, _), (result_commit, _) = added_in(lock), added_in(report)
        before = subprocess.run(["git", "merge-base", "--is-ancestor", lock_commit, result_commit], cwd=PROJECT_ROOT).returncode == 0
        rows.append({"label": label, "lock": lock_commit, "result": result_commit, "before": before, "runs": data["run_count"]})
    return rows


def evidence_block(rows):
    lines = ["| Model | Test plan locked in | Results committed in | Lock is an ancestor of the results | Test runs |",
             "|---|---|---|---|---|"]
    lines += [f"| {r['label']} | `{r['lock']}` | `{r['result']}` | {'yes' if r['before'] else '**no**'} | {r['runs']} |"
              for r in rows]
    return "\n".join(lines)


def screenshots_block(root=PROJECT_ROOT):
    missing = [path for path, _ in SCREENSHOTS if not (root / path).exists()]
    if missing:
        return "*Screenshots are added after the app is deployed: " + ", ".join(f"`{p}`" for p in missing) + ".*"
    return "\n".join(f"**{title}**\n\n![{title}]({path})\n" for path, title in SCREENSHOTS).rstrip()


def demo_block(root=PROJECT_ROOT):
    if not (root / DEMO_GIF).exists():
        return f"*A demo GIF is added after the app is deployed: `{DEMO_GIF}`.*"
    return f"![{DEMO_ALT}]({DEMO_GIF})"


def render(a, b, evidence_rows, root=PROJECT_ROOT):
    return {"DEMO": demo_block(root), "SUMMARY": summary_block(a, b), "RESULTS": results_block(a, b),
            "EVIDENCE": evidence_block(evidence_rows), "SCREENSHOTS": screenshots_block(root)}


def apply(text, blocks):
    """Replace the content between each block's markers; every marker pair must be present exactly once."""
    text = text.replace("\r\n", "\n")                     # a Windows checkout may have CRLF line endings
    for name, content in blocks.items():
        pattern = re.compile(rf"(<!-- {name}:START -->\n)(?:.*?\n)?(<!-- {name}:END -->)", re.DOTALL)
        if len(pattern.findall(text)) != 1:
            raise ValueError(f"README.md needs exactly one <!-- {name}:START --> ... <!-- {name}:END --> pair")
        text = pattern.sub(lambda m: m.group(1) + content + "\n" + m.group(2), text)
    return text


def load_reports():
    read = lambda name: json.loads((REPORTS / name).read_text(encoding="utf-8"))
    return read("model_a_v1.json"), read("model_b_v1.json")


def main():
    sys.stdout.reconfigure(errors="backslashreplace")
    a, b = load_reports()
    old = README.read_text(encoding="utf-8").replace("\r\n", "\n")
    new = apply(old, render(a, b, evidence(a, b)))
    if new != old:
        README.write_text(new, encoding="utf-8", newline="\n")
    print(f"README results updated ({len(BLOCKS)} blocks; {'changed' if new != old else 'no change'}).")


if __name__ == "__main__":
    main()
