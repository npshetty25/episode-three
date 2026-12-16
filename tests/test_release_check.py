"""The release checklist's own checks (TASK 027). The pytest and secret-scan items are not run here: pytest inside pytest
would recurse, and the secret scan has its own tests."""
import json

from scripts import release_check as rc

ROOT = rc.PROJECT_ROOT


def test_the_committed_license_is_the_exact_mit_text():
    text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert rc.license_is_mit(text) and rc.license_is_mit(text.replace("\n", "\r\n"))
    assert rc.check_license()[0]


def test_any_change_to_the_mit_text_fails():
    text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert not rc.license_is_mit(text + "\nThe data is not covered by this license.\n")   # the TASK 025 mistake
    assert not rc.license_is_mit(text.replace("free of charge", "for a fee"))
    assert not rc.license_is_mit(text.replace("MIT License", "Apache License"))
    assert not rc.license_is_mit(text.replace("Copyright (c) 2026 ", "Copyright 2026 "))


def test_readme_links_skip_web_links_and_anchors():
    text = ("[spec](docs/SPEC.md) [web](https://anilist.co) ![shot](docs/img/x.png \"title\") [here](#results) "
            "[part](reports/model_b_v1.md#calibration) [mail](mailto:a@b.c)")
    assert rc.readme_repo_links(text) == ["docs/SPEC.md", "docs/img/x.png", "reports/model_b_v1.md"]


def test_missing_link_target_fails(tmp_path):
    (tmp_path / "README.md").write_text("[ok](LICENSE) [gone](docs/missing.md)", encoding="utf-8")
    (tmp_path / "LICENSE").write_text("x", encoding="utf-8")
    ok, detail = rc.check_readme_links(tmp_path)
    assert not ok and "docs/missing.md" in detail and "2 repo links, 1 missing" in detail


def test_the_committed_readme_passes_the_link_and_render_checks():
    ok, detail = rc.check_readme_links()
    assert ok and detail.endswith(" 0 missing")
    assert rc.check_readme_render() == (True, "no change")


def test_public_data_guard(tmp_path):
    assert rc.check_public_data()[0], "the committed public_data/ passes"
    (tmp_path / "manifest.json").write_text(json.dumps({"public": True}), encoding="utf-8")
    (tmp_path / "dropped_demo.json").write_text(json.dumps({"test_users": [{"label": "Test user 1"}]}), encoding="utf-8")
    ok, detail = rc.check_public_data(tmp_path)
    assert not ok and detail.startswith("3 Kaggle user rows")
    (tmp_path / "dropped_demo.json").write_text("{}", encoding="utf-8")
    (tmp_path / "manifest.json").write_text("{}", encoding="utf-8")
    assert rc.check_public_data(tmp_path) == (False, "0 Kaggle user rows in 1 files; manifest public: False")


def test_locks_are_ancestors_of_their_results():
    ok, detail = rc.check_locks()
    assert ok and "c3067c0 -> b1913b0 (ancestor)" in detail and "1ea8cd8 -> f06d38c (ancestor)" in detail


def test_a_crashing_check_is_a_fail(monkeypatch, capsys):
    monkeypatch.setattr(rc, "CHECKS", [("boom", lambda: 1 / 0), ("fine", lambda: (True, "ok"))])
    try:
        rc.main()
    except SystemExit as stop:
        assert stop.code == 1
    out = capsys.readouterr().out
    assert "FAIL  boom" in out and "ZeroDivisionError" in out and "PASS  fine" in out and "1 of 2 passed" in out
