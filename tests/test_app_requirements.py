"""app/requirements.txt lists every package the app imports (TASK 024 ruling d), pinned to the venv's versions."""
import ast
import sys
from importlib import metadata
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "app"
LOCAL_MODULES = {p.stem for p in APP.glob("*.py")}          # app/data.py is imported as "data"
IMPORT_TO_PACKAGE = {"PIL": "pillow", "yaml": "pyyaml", "sklearn": "scikit-learn"}


def requirements():
    pins = {}
    for line in (APP / "requirements.txt").read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            name, _, version = line.partition("==")
            pins[name.strip().lower()] = version.strip()
    return pins


def third_party_imports():
    found = {}
    for path in sorted(APP.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names = [node.module]
            else:
                continue
            for name in names:
                top = name.split(".")[0]
                if top not in sys.stdlib_module_names and top not in LOCAL_MODULES:
                    found.setdefault(IMPORT_TO_PACKAGE.get(top, top).lower(), set()).add(path.name)
    return found


def test_every_app_import_is_in_the_app_requirements():
    imports, pins = third_party_imports(), requirements()
    assert {"streamlit", "pandas"} <= set(imports)
    missing = {package: sorted(files) for package, files in imports.items() if package not in pins}
    assert not missing, f"add to app/requirements.txt: {missing}"


def test_app_requirements_are_pinned_to_the_venv_and_stay_small():
    pins = requirements()
    assert set(pins) == {"streamlit", "pandas", "pyarrow"}       # pyarrow: st.dataframe's data format
    for package, version in pins.items():
        assert version and version == metadata.version(package), package
