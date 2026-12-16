"""README.md: generated blocks match the committed reports (TASK 025 ruling b), and the wording rules apply (ruling c)."""
import copy
import re
from pathlib import Path

import pytest

from scripts import render_readme_results as rr

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def reports():
    return rr.load_reports()


def test_blocks_carry_the_report_numbers(reports):
    a, b = reports
    blocks = rr.render(a, b, rr.evidence(a, b))
    assert "MAE **1.52** [1.38, 1.66]" in blocks["SUMMARY"] and "10.01% lower" in blocks["SUMMARY"]
    assert "**PASS**, by a hair" in blocks["SUMMARY"]
    assert "ROC-AUC **0.861** [0.848, 0.874]" in blocks["SUMMARY"] and "but **misses** the pre-set bar of +0.03 (**FAIL**)" in blocks["SUMMARY"]
    assert "+0.025 [+0.020, +0.031]" in blocks["SUMMARY"]
    results = blocks["RESULTS"]
    assert "| Baseline 1: the score stays where it is after episode 3 | 1.69 [1.53, 1.85] |  |  |" in results
    assert "| 1.52 [1.38, 1.66] | −0.169 [−0.273, −0.059] | **PASS** (10.01% lower; needed 10%) |" in results
    assert "| 0.861 [0.848, 0.874] | 0.381 [0.337, 0.425] | +0.025 [+0.020, +0.031] | **FAIL** (needed +0.03) |" in results
    assert "748 test viewers, 24,078 shows, 7.4% dropped" in results


def test_fail_line_says_how_the_bar_was_judged(reports):
    """TASK 026 ruling 2: the sentence follows the FAIL line, with the interval from the report."""
    a, b = reports
    summary = rr.summary_block(a, b)
    note = ("(**FAIL**). The bar was judged on the point estimate, as decided before testing; the interval "
            "(+0.020 to +0.031) doesn't rule out a true gain of 0.03.")
    assert note in summary
    narrow = copy.deepcopy(b)
    narrow["paired"]["rf-B3"]["roc_auc"]["ci95"] = [0.021, 0.029]
    assert "(+0.021 to +0.029) rules out a true gain of 0.03." in rr.summary_block(a, narrow)


def test_calibration_sentence_names_the_largest_gap(reports):
    """TASK 026 ruling 3: the bound is the largest gap rounded UP to 0.01, and the tenth it came from."""
    assert ("in every tenth of the test rows, sorted by prediction, the mean predicted probability was within 0.02 of "
            "the observed drop rate (largest gap: top tenth, 0.339 vs 0.356).") in rr.results_block(*reports)
    bins = [{"mean_predicted": 0.10, "observed": 0.10}] * 10
    bins = bins[:3] + [{"mean_predicted": 0.20, "observed": 0.23}] + bins[4:]     # gap exactly 0.03, 4th tenth
    assert "within 0.03 of the observed drop rate (largest gap: tenth 4 of 10, 0.200 vs 0.230)" in rr.calibration_sentence(bins)
    bins[3] = {"mean_predicted": 0.20, "observed": 0.2301}
    assert "within 0.04" in rr.calibration_sentence(bins)


def test_a_changed_report_changes_the_readme_numbers(reports):
    a, b = copy.deepcopy(reports[0]), copy.deepcopy(reports[1])
    a["primary"]["ridge"]["mae"] = 1.4
    a["criterion"].update(reduction_pct=17.1, result="PASS")
    b["criterion"]["result"] = "PASS"
    blocks = rr.render(a, b, [])
    assert "MAE **1.40**" in blocks["SUMMARY"] and "by a hair" not in blocks["SUMMARY"]
    assert "17.10% lower" in blocks["RESULTS"] and "and **clears** the pre-set bar of +0.03 (**PASS**)" in blocks["SUMMARY"]


def test_locks_were_committed_before_the_results(reports):
    rows = rr.evidence(*reports)
    assert [(r["label"], r["lock"], r["result"], r["before"], r["runs"]) for r in rows] == [
        ("Model A", "c3067c0", "b1913b0", True, 1), ("Model B", "1ea8cd8", "f06d38c", True, 1)]


def test_apply_replaces_between_markers_only_and_is_idempotent():
    text = "intro\n<!-- RESULTS:START -->\nold\n<!-- RESULTS:END -->\noutro\n"
    once = rr.apply(text, {"RESULTS": "new\ntable"})
    assert once == "intro\n<!-- RESULTS:START -->\nnew\ntable\n<!-- RESULTS:END -->\noutro\n"
    assert rr.apply(once, {"RESULTS": "new\ntable"}) == once
    empty = "a\n<!-- RESULTS:START -->\n<!-- RESULTS:END -->\r\nb\n"           # empty block, CRLF tail
    assert rr.apply(empty, {"RESULTS": "x"}) == "a\n<!-- RESULTS:START -->\nx\n<!-- RESULTS:END -->\nb\n"
    with pytest.raises(ValueError, match="SUMMARY"):
        rr.apply(text, {"SUMMARY": "x"})


def test_screenshots_block_waits_for_all_three_images(tmp_path):
    assert "Screenshots are added after the app is deployed" in rr.screenshots_block(tmp_path)
    for path, _ in rr.SCREENSHOTS:
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_bytes(b"png")
    block = rr.screenshots_block(tmp_path)
    assert block.count("![") == 3 and "docs/img/model-report.png" in block


def test_demo_block_waits_for_the_gif_and_has_alt_text(tmp_path):
    assert rr.demo_block(tmp_path) == "*A demo GIF is added after the app is deployed: `docs/img/demo.gif`.*"
    (tmp_path / "docs/img").mkdir(parents=True)
    (tmp_path / rr.DEMO_GIF).write_bytes(b"GIF89a")
    block = rr.demo_block(tmp_path)
    assert block.startswith("![Demo of the live app: Home, then Model Report, then Season Forecast") and block.endswith("(docs/img/demo.gif)")


def test_committed_demo_gif_is_at_most_10_mb():
    gif = ROOT / rr.DEMO_GIF
    if gif.exists():
        assert gif.stat().st_size <= rr.DEMO_MAX_BYTES, f"{rr.DEMO_GIF} is {gif.stat().st_size / 2**20:.1f} MB (limit 10 MB)"


# --- The committed README.md --------------------------------------------------------------------------------------------

README = ROOT / "README.md"


def test_readme_numbers_equal_a_fresh_render_from_the_reports(reports):
    a, b = reports
    text = README.read_text(encoding="utf-8").replace("\r\n", "\n")
    assert rr.apply(text, rr.render(a, b, rr.evidence(a, b))) == text, \
        "README.md differs from the reports: run python -m scripts.render_readme_results"


def test_readme_follows_the_wording_rules():
    """Ruling c: the app's banned-phrase list also applies to the README."""
    from tests.test_app import BANNED, NOT_AFFILIATED
    text = README.read_text(encoding="utf-8").lower()
    assert NOT_AFFILIATED.lower() in text
    text = text.replace(NOT_AFFILIATED.lower(), "")
    assert "endorse" not in text, "the only mention of endorsement is the non-affiliation line"
    for pattern, rule in BANNED.items():
        found = re.search(pattern, text)
        assert not found, f"README: '{found.group(0)}' ({rule})"


def test_readme_shape():
    text = README.read_text(encoding="utf-8")
    assert len(text.splitlines()) <= 250
    assert "**Live app:** [episode-three.streamlit.app](https://episode-three.streamlit.app/)" in text and "<APP_URL>" not in text
    assert "```mermaid" in text
    for heading in ("## In 30 seconds", "## Architecture", "## How each model works", "## Results",
                    "## How the evaluation was kept honest", "## Limitations", "## How this was built (from the author)",
                    "## Run it locally", "## Credits and data terms", "## License"):
        assert heading in text, heading
    run_locally = text.split("## Run it locally", 1)[1].split("\n## ", 1)[0]
    assert "pause after 30 days" in run_locally and "scripts.backup_db" in run_locally and "scripts.restore_db" in run_locally
