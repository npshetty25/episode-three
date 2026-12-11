"""Offline tests for the Streamlit dashboard (app/). Each page is run with Streamlit's AppTest against a small fixture
snapshot written into a temporary folder, so no database, network or real app_data/ is needed."""
import ast
import json
import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from tests.test_app_snapshot import write_fixture

APP = Path(__file__).resolve().parent.parent / "app"
PAGES = ["Home.py", "pages/1_Model_Report.py", "pages/2_Season_Forecast.py", "pages/9_About_and_Credits.py"]
FORECAST_PAGE = "pages/2_Season_Forecast.py"
NOT_AFFILIATED = "Not affiliated with or endorsed by AniList or MyAnimeList."


@pytest.fixture
def snapshot(tmp_path, monkeypatch):
    write_fixture(tmp_path)
    monkeypatch.setenv("EPISODE_THREE_APP_DATA", str(tmp_path))
    return tmp_path


def run(page):
    return AppTest.from_file(str(APP / page), default_timeout=60).run()


def visible_text(at):
    """All the words a visitor can read on a page: text elements, alerts, metric labels and table cells."""
    parts = []
    for kind in ("title", "header", "subheader", "markdown", "caption", "info", "success", "warning", "error"):
        parts += [str(e.value) for e in getattr(at, kind)]
    parts += [f"{m.label} {m.value}" for m in at.metric]
    for table in at.table:
        frame = table.value
        parts += [str(x) for x in frame.index] + [str(x) for x in frame.columns] + [str(x) for x in frame.to_numpy().ravel()]
    return "\n".join(parts)


@pytest.mark.parametrize("page", PAGES)
def test_every_page_runs_without_exceptions(snapshot, page):
    at = run(page)
    assert not at.exception
    errors = [e.value for e in at.error]
    assert errors == [] or (page.endswith("Model_Report.py") and len(errors) == 1 and errors[0].startswith("**FAIL**"))
    assert any("Data as of 2026-12-11 00:00 UTC" in c.value for c in at.caption)


def test_home_shows_the_fixture_status_counts(snapshot):
    at = run("Home.py")
    assert {m.label: m.value for m in at.metric} == {"Planning": "1", "Completed": "3", "Dropped": "1"}
    assert "demo" in visible_text(at) and "5" in visible_text(at)


def test_model_report_shows_pass_for_a_and_fail_for_b(snapshot):
    at = run("pages/1_Model_Report.py")
    successes, errors = [e.value for e in at.success], [e.value for e in at.error]
    assert len(successes) == 1 and successes[0].startswith("**PASS**") and "Baseline 1" in successes[0]
    assert len(errors) == 1 and errors[0].startswith("**FAIL**") and "not changed after seeing the result" in errors[0]
    text = visible_text(at)
    assert "4,181" in text and "2,750" in text and "724" in text and "capped" in text     # ruling d disclosure
    assert "committed in git (c3067c0)" in text and "committed in git (1ea8cd8)" in text   # pre-registration statements


def test_about_states_that_the_project_is_not_affiliated(snapshot):
    at = run("pages/9_About_and_Credits.py")
    assert [i.value for i in at.info] == [NOT_AFFILIATED]
    text = visible_text(at)
    assert "hernan4444" in text and "CC0" in text and "AniList API" in text


@pytest.mark.parametrize("page", PAGES)
def test_missing_snapshot_shows_how_to_create_it(tmp_path, monkeypatch, page):
    monkeypatch.setenv("EPISODE_THREE_APP_DATA", str(tmp_path / "absent"))
    at = run(page)
    assert not at.exception
    assert [e.value for e in at.error] == [at.error[0].value] and "python -m scripts.export_app_snapshot" in at.error[0].value


def app_modules():
    files = sorted(APP.rglob("*.py"))
    assert len(files) >= 4
    return files


def test_no_app_module_touches_the_database():
    """Ruling a: the app reads the exported snapshot only. It never imports pymongo or episode_three.db."""
    for path in app_modules():
        source = path.read_text(encoding="utf-8")
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""] + [f"{node.module}.{a.name}" for a in node.names]
            else:
                continue
            for name in names:
                assert not name.startswith(("pymongo", "episode_three.db", "dotenv")), f"{path.name} imports {name}"
        assert "MONGODB_URI" not in source, f"{path.name} reads the database connection string"


def test_season_forecast_shows_one_row_per_show_sorted_by_prediction(snapshot):
    at = run(FORECAST_PAGE)
    table = at.dataframe[0].value
    assert list(table.columns) == ["Title", "Status", "Episodes aired", "Episode-3 score", "Predicted finale", "Actual finale"]
    assert list(table["Title"]) == ["English 4", "English 1", "English 2", "Show 3"]
    assert list(table["Predicted finale"]) == [90.2, 81.0, 74.5, 66.0]
    assert list(table["Actual finale"]) == ["", "", "77", "not settled yet"]
    assert list(table["Episodes aired"]) == ["9 of 12", "9 of 12", "12 of 12", "12 of 12"]
    text = visible_text(at)
    assert "AniList lists no planned episode count yet" in text and "Fall 2026" in text
    reasons = at.table[0].value
    assert list(reasons.index) == ["AniList lists no planned episode count yet",
                                   "fewer than 2,000 AniList users had it on their list at episode 3"]   # largest first
    assert list(reasons["Shows"]) == [2, 1]

    at.radio[0].set_value("Finished").run()
    assert list(at.dataframe[0].value["Title"]) == ["English 2", "Show 3"]


def test_forecast_uncertainty_comes_from_the_test_report(snapshot):
    at = run(FORECAST_PAGE)
    assert any("typical error ±1.5 points (MAE); about 9 in 10 test shows finished within 3 points" in i.value for i in at.info)

    report = json.loads((snapshot / "model_a_report.json").read_text(encoding="utf-8"))
    report["primary"]["ridge"].update(mae=2.04, within_3=71.0)
    (snapshot / "model_a_report.json").write_text(json.dumps(report), encoding="utf-8")
    at = run(FORECAST_PAGE)
    assert any("typical error ±2.0 points (MAE); about 7 in 10 test shows" in i.value for i in at.info)


def test_forecast_page_without_a_forecast_says_how_to_make_one(snapshot):
    (snapshot / "forecast.json").write_text(json.dumps({"season": None, "season_year": None, "counts": {},
                                                         "exclusions": {}, "rows": []}), encoding="utf-8")
    at = run(FORECAST_PAGE)
    assert not at.exception and "python -m scripts.forecast_season" in at.info[0].value and not at.dataframe


def test_forecast_page_computes_no_metric_across_shows():
    """Ruling e: the page shows each show on its own. No averaging, error or score function and no numeric library."""
    source = (APP / FORECAST_PAGE).read_text(encoding="utf-8")
    assert not re.search(r"\b(mean|median|std|var|average|corr|sum|abs|mae|rmse|brier|roc_auc)\s*\(", source, re.IGNORECASE)
    assert not re.search(r"^\s*(import|from)\s+(numpy|sklearn|scipy|statistics)", source, re.MULTILINE)
    assert ".agg(" not in source and ".describe(" not in source


# Wording rules (spec section 1). Each pattern is searched in the lower-cased text a visitor can read.
BANNED = {
    r"\bfirst\b": "no 'first' claims",
    r"real[- ]?time": "the app shows a snapshot, not real-time data",
    r"like a show|you'?ll like|whether you like": "Model B predicts finishing or dropping, not liking",
    r"\baccura(te|cy)\b": "no accuracy claims; the reports use MAE and ROC-AUC",
    r"guarantee|state[- ]of[- ]the[- ]art|best[- ]in[- ]class": "no overclaiming",
    r"(?<!not )\ba tracker\b|\btracks your\b": "the project is not a tracker",
    r"\bhis\b|\bhe\b|\bhim\b": "refer to 'the author' instead",
}


@pytest.mark.parametrize("page", PAGES)
def test_wording_avoids_banned_phrases(snapshot, page):
    text = visible_text(run(page)).lower().replace(NOT_AFFILIATED.lower(), "")
    assert "endorse" not in text, "the only mention of endorsement is the non-affiliation line"
    for pattern, rule in BANNED.items():
        found = re.search(pattern, text)
        assert not found, f"{page}: '{found.group(0)}' ({rule})"


def test_no_results_number_is_typed_into_the_app():
    """Every score on the pages comes from the snapshot: no string in app/ contains a decimal number like 0.861 or 1.52.
    The one exception is a definition, not a result: a ROC-AUC of 0.5 means coin-flip ranking."""
    for path in app_modules():
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                text = node.value.replace("0.5 would be a coin flip", "")
                assert not re.search(r"\d\.\d", text), f"{path.name}: {node.value!r}"
