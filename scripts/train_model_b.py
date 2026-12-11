"""Model B candidates chosen on validation (0 AniList requests; the test split is NOT loaded).

Run from the episode-three folder (after build_model_b_features):
    python -m scripts.train_model_b
    python -m scripts.train_model_b --extend-rf-leaf     # TASK 020 ruling a: RF leaf-size extension only

Tunes Logistic, RandomForest and HistGradientBoosting with user-grouped 5-fold CV inside train, scores each family's
best configuration once on validation next to B1-B3, chooses the highest validation ROC-AUC, and writes
reports/model_b_selection_v1.json (no timestamps, no runtime: same data and code, same bytes). The chosen pipeline
(fitted on train) is saved to artifacts/models/model_b_v1_candidate.joblib (git-ignored). Takes about 10 minutes.
"""
import argparse
import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import joblib

from episode_three.models import data_b, run_info, select_b

REPORT = PROJECT_ROOT / "reports" / "model_b_selection_v1.json"
ARTIFACT = PROJECT_ROOT / "artifacts" / "models" / "model_b_v1_candidate.joblib"


def extend_rf_leaf():
    """Add the leaf-size extension to the existing selection report (the rest of the report is unchanged)."""
    started = time.perf_counter()
    frames = data_b.load_model_b(("train", "validation"))          # the test split is never requested
    print(f"Train {len(frames['train']):,} rows, validation {len(frames['validation']):,} rows. Test split not loaded.\n")
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    if report["chosen"]["family"] != "rf":
        raise SystemExit(f"the selection chose {report['chosen']['family']!r}; the leaf extension is for RF only")
    extension = select_b.extend_rf_leaf(frames["train"], frames["validation"], run_info.code_commit())
    print("\n".join(select_b.extension_lines(extension)))
    report["rf_leaf_extension"] = extension
    REPORT.write_text(select_b.render(report), encoding="utf-8", newline="\n")
    print(f"\nFits: {extension['fits']}. Runtime {time.perf_counter() - started:.0f} s. Updated {REPORT.relative_to(PROJECT_ROOT)} "
          "(rf_leaf_extension). Test split not loaded. 0 AniList requests used.")


def main():
    parser = argparse.ArgumentParser(description="Choose the Model B configuration on validation (test split never loaded).")
    parser.add_argument("--extend-rf-leaf", action="store_true", help="TASK 020 ruling a: RF min_samples_leaf extension only")
    if parser.parse_args().extend_rf_leaf:
        return extend_rf_leaf()
    started = time.perf_counter()
    frames = data_b.load_model_b(("train", "validation"))          # the test split is never requested
    print(f"Train {len(frames['train']):,} rows, validation {len(frames['validation']):,} rows. Test split not loaded.\n")
    report, models = select_b.run_selection(frames["train"], frames["validation"], data_b.load_meta(), run_info.code_commit(),
                                            data_b.data_fingerprint(frames), run_info.versions(select_b.LIBRARIES))
    print()
    print("\n".join(select_b.lines(report)))
    REPORT.write_text(select_b.render(report), encoding="utf-8", newline="\n")
    ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(models[report["chosen"]["family"]], ARTIFACT)
    fits = report["total_fits"]
    print(f"\nFits: {fits['cv']} in CV + {fits['final_on_train']} final fits on train. Runtime {time.perf_counter() - started:.0f} s.")
    print(f"Wrote {REPORT.relative_to(PROJECT_ROOT)} and {ARTIFACT.relative_to(PROJECT_ROOT)} (code_commit {report['code_commit'][:10]}). "
          "Test split not loaded. 0 AniList requests used.")


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as error:
        print(f"\nStopped: {error}. Run python -m scripts.build_model_b_features first.", file=sys.stderr)
        sys.exit(1)
