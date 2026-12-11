"""Model B candidates chosen on validation (0 AniList requests; the test split is NOT loaded).

Run from the episode-three folder (after build_model_b_features):
    python -m scripts.train_model_b

Tunes Logistic, RandomForest and HistGradientBoosting with user-grouped 5-fold CV inside train, scores each family's
best configuration once on validation next to B1-B3, chooses the highest validation ROC-AUC, and writes
reports/model_b_selection_v1.json (no timestamps, no runtime: same data and code, same bytes). The chosen pipeline
(fitted on train) is saved to artifacts/models/model_b_v1_candidate.joblib (git-ignored). Takes about 10 minutes.
"""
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


def main():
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
