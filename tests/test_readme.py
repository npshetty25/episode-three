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
    with pytest.raises(ValueError, match="SUMMARY"):
        rr.apply(text, {"SUMMARY": "x"})


def test_screenshots_block_waits_for_all_three_images(tmp_path):
    assert "Screenshots are added after the app is deployed" in rr.screenshots_block(tmp_path)
    for path, _ in rr.SCREENSHOTS:
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_bytes(b"png")
    block = rr.screenshots_block(tmp_path)
    assert block.count("![") == 3 and "docs/img/model_report.png" in block
