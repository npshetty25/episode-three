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
PAGES = ["Home.py", "pages/1_Model_Report.py", "pages/2_Season_Forecast.py", "pages/3_Will_It_Be_Dropped.py",
         "pages/9_About_and_Credits.py"]
FORECAST_PAGE = "pages/2_Season_Forecast.py"
DROPPED_PAGE = "pages/3_Will_It_Be_Dropped.py"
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
    assert "mild look-ahead" in text and "read from finished shows" in text          # TASK 023 disclosure


def test_streamlit_config_works_on_cloud_and_hides_the_deploy_button():
    """TASK 024 fix-up: no server.address in the project config (Cloud reads it; localhost could stop the deployed app
    loading). Local privacy comes from the user-level config instead."""
    import tomllib
    config = tomllib.loads((APP.parent / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    assert config["client"]["toolbarMode"] == "viewer" and config["browser"]["gatherUsageStats"] is False
    assert "address" not in config.get("server", {})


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


@pytest.mark.parametrize("page", [FORECAST_PAGE, DROPPED_PAGE])
def test_prediction_pages_compute_no_metric(page):
    """TASK 022 ruling e and TASK 023 ruling a: each row is shown on its own. No averaging, error or score function and
    no numeric library on either prediction page."""
    source = (APP / page).read_text(encoding="utf-8")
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


# --- Will It Be Dropped? (TASK 023) -------------------------------------------------------------------------------------

def pick(at, profile):
    at.selectbox[0].set_value(profile).run()
    assert not at.exception
    return at


def test_dropped_page_offers_six_profiles_and_the_flag_line_from_the_report(snapshot):
    at = run(DROPPED_PAGE)
    assert at.selectbox[0].options == ["Test user A", "Test user B", "Test user C", "Test user D",
                                       "Author: finished shows (hold-out)", "Author: planning & watching list"]
    assert [i.value for i in at.info] == ["**The flag line:** shows at or above 20% are flagged; about 1 in 3 flagged "
                                          "shows was really dropped on test."]

    report = json.loads((snapshot / "model_b_report.json").read_text(encoding="utf-8"))
    report["primary"]["rf"].update(threshold=0.3, precision=0.24)          # read from the report, not typed
    (snapshot / "model_b_report.json").write_text(json.dumps(report), encoding="utf-8")
    assert "at or above 30% are flagged; about 1 in 4 flagged" in run(DROPPED_PAGE).info[0].value


@pytest.mark.parametrize("profile", ["Test user A", "Test user B", "Test user C", "Test user D"])
def test_each_test_user_shows_rows_by_chance_and_the_selection_rule(snapshot, profile):
    at = pick(run(DROPPED_PAGE), profile)
    letter = profile[-1]
    table = at.dataframe[0].value
    assert list(table.columns) == ["Title", "Drop chance", "Flagged", "What happened"]
    assert list(table["Title"]) == [f"{letter} high", f"{letter} low"]
    assert list(table["Flagged"]) == ["Yes", "No"] and list(table["What happened"]) == ["Dropped", "Completed"]
    text = visible_text(at)
    assert "16, 48, 92, 173, 724" in text and "fixed random seed (42)" in text and "Kaggle user ids are not shown" in text
    assert not at.warning                                         # the author's banners are for the author's views only


def test_holdout_shows_the_author_banners_and_no_score(snapshot):
    at = pick(run(DROPPED_PAGE), "Author: finished shows (hold-out)")
    assert list(at.dataframe[0].value["Title"]) == ["Dropped one", "Kept"]
    banners = [w.value for w in at.warning]
    assert len(banners) == 2 and "4,181" in banners[0] and "2,750" in banners[0] and "capped" in banners[0]
    assert "bulk import" in banners[1]
    assert "no score is computed" in visible_text(at)


def test_my_list_shows_the_score_source_of_every_row_and_four_banners(snapshot):
    at = pick(run(DROPPED_PAGE), "Author: planning & watching list")
    table = at.dataframe[0].value
    assert list(table.columns) == ["Title", "Status", "Drop chance", "Flagged", "Airing", "Score used"]
    assert list(table["Title"]) == ["Forecast show", "Unaired show", "Community show"]
    assert list(table["Score used"]) == ["forecast", "none", "current community"]
    assert list(table["Airing"]) == ["Airing", "Not aired yet", "Aired"]
    banners = [w.value for w in at.warning]
    assert len(banners) == 4 and "have not aired yet" in banners[2] and "still airing" in banners[3]
    assert "ROC-AUC 0.81 vs 0.81" in banners[2]                   # both numbers from the Model B report

    at.radio[0].set_value("Planning").run()
    assert list(at.dataframe[0].value["Title"]) == ["Unaired show", "Community show"]


def test_importance_chart_says_what_it_was_computed_on(snapshot):
    at = run(DROPPED_PAGE)
    caption = next(c.value for c in at.caption if c.value.startswith("Computed on"))
    assert "validation set" in caption and "selection candidate" in caption and "not the test set" in caption


def test_importance_chart_uses_short_labels_and_a_table_of_full_names(snapshot):
    """TASK 026: long names were cut off on the chart's axis ("Viewer's drop rat..."); short labels plus a table."""
    tree = ast.parse((APP / DROPPED_PAGE).read_text(encoding="utf-8"))
    inputs = next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
                  and getattr(node.targets[0], "id", "") == "INPUTS")
    shorts = [short for short, _ in inputs.values()]
    assert max(map(len, shorts)) <= 22 and len(set(shorts)) == len(shorts)
    assert inputs["drop_share_n"][0] == "Finished+dropped count"      # TASK 027: says what is counted
    report = json.loads((APP.parent / "reports" / "model_b_v1.json").read_text(encoding="utf-8"))
    assert set(report["config"]["features"]) <= set(inputs), "every Model B input has a label"
    at = run(DROPPED_PAGE)
    legend = at.dataframe[-1].value
    assert list(legend.columns) == ["Input", "What it is", "Importance"]
    assert len(legend) == 10 and all(len(label) <= 22 for label in legend["Input"])
    assert legend.iloc[0].tolist() == ["Viewer genre drop rate", "Viewer's drop rate in the show's genres", 0.07219]


def test_missing_demo_file_says_which_script_makes_it(snapshot):
    (snapshot / "dropped_demo.json").unlink()
    at = run(DROPPED_PAGE)
    assert not at.exception and "python -m scripts.export_dropped_demo" in at.error[0].value


AUTHOR_LINE = ("The author drops about 3% of the shows they finish or drop, so {} the 20% flag line; the order of the "
               "list still shows which shows are likeliest to be dropped.")


def test_my_list_explains_why_nothing_is_flagged_from_the_data(snapshot):
    demo_path = snapshot / "dropped_demo.json"
    demo = json.loads(demo_path.read_text(encoding="utf-8"))
    demo["my_list"] = [{**r, "flagged": False} for r in demo["my_list"]]
    demo_path.write_text(json.dumps(demo), encoding="utf-8")
    at = pick(run(DROPPED_PAGE), "Author: planning & watching list")
    assert AUTHOR_LINE.format("no show here reaches") in visible_text(at)

    report = json.loads((snapshot / "model_b_report.json").read_text(encoding="utf-8"))
    report["nirav"].update(history_dropped=400, history_entries=4000)         # 10%: read from the report, not typed
    (snapshot / "model_b_report.json").write_text(json.dumps(report), encoding="utf-8")
    assert "The author drops about 10% of the shows" in visible_text(pick(run(DROPPED_PAGE), "Author: planning & watching list"))


def test_my_list_line_does_not_claim_nothing_is_flagged_when_a_row_is(snapshot):
    at = pick(run(DROPPED_PAGE), "Author: planning & watching list")       # the fixture has one flagged row
    assert AUTHOR_LINE.format("few shows here reach") in visible_text(at)


def test_forecast_caption_uses_the_instructor_wording(snapshot):
    assert any("A few finished shows prove nothing either way, so they are not summarised; the model's quality is the "
               "test result above." in c.value for c in run(FORECAST_PAGE).caption)


# --- Public mode (TASK 024 ruling c) ------------------------------------------------------------------------------------

PUBLIC_LINE = ("Demo viewers from the anonymous Kaggle test set are shown only in the local version: that data was "
               "collected from MyAnimeList, and its per-user rows are not republished.")


@pytest.fixture
def public_only(tmp_path, monkeypatch):
    """app_data/ absent, public_data/ present: the deployed situation. Uses the folder fallback, not the forced folder."""
    write_fixture(tmp_path / "public_data", public=True)
    monkeypatch.delenv("EPISODE_THREE_APP_DATA", raising=False)
    monkeypatch.setenv("EPISODE_THREE_LOCAL_DATA", str(tmp_path / "app_data"))
    monkeypatch.setenv("EPISODE_THREE_PUBLIC_DATA", str(tmp_path / "public_data"))
    return tmp_path


@pytest.mark.parametrize("page", PAGES)
def test_every_page_runs_from_the_public_snapshot_alone(public_only, page):
    at = run(page)
    assert not at.exception
    errors = [e.value for e in at.error]
    assert errors == [] or (page.endswith("Model_Report.py") and len(errors) == 1 and errors[0].startswith("**FAIL**"))
    assert any("Data as of 2026-12-11 00:00 UTC: the public snapshot" in c.value for c in at.caption)
    assert "Test user" not in visible_text(at)


def test_public_mode_replaces_the_test_users_with_one_line(public_only):
    at = run(DROPPED_PAGE)
    assert [i.value for i in at.info][1:] == [PUBLIC_LINE]                          # after the flag line
    assert at.selectbox[0].options == ["Author: finished shows (hold-out)", "Author: planning & watching list"]
    assert list(at.dataframe[0].value["Title"]) == ["Dropped one", "Kept"]           # the hold-out, from public_data/
    at = pick(at, "Author: planning & watching list")
    assert list(at.dataframe[0].value["Score used"]) == ["forecast", "none", "current community"]


def test_local_snapshot_wins_when_it_exists(public_only):
    write_fixture(public_only / "app_data")
    at = run(DROPPED_PAGE)
    assert PUBLIC_LINE not in [i.value for i in at.info] and at.selectbox[0].options[0] == "Test user A"


def test_local_mode_does_not_show_the_public_line(snapshot):
    assert PUBLIC_LINE not in [i.value for i in run(DROPPED_PAGE).info]
