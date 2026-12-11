"""Model B baselines on train and validation (0 AniList requests; the test split is NOT loaded).

Run from the episode-three folder (after build_model_b_features):
    python -m scripts.evaluate_model_b_baselines

Reads data/processed/model_b_features_v1.parquet (train + validation only), fits B3 on train, chooses each baseline's
F1 threshold on validation, and writes reports/model_b_baselines_v1.json (no timestamps: same data and code, same
bytes). Confidence intervals resample users, not rows.
"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from episode_three.models import data_b, report_b, run_info

REPORT = PROJECT_ROOT / "reports" / "model_b_baselines_v1.json"


def main():
    frames = data_b.load_model_b(("train", "validation"))          # the test split is never requested
    meta = data_b.load_meta()
    report, _, _ = report_b.build_report(frames["train"], frames["validation"], meta, run_info.code_commit(),
                                         data_b.data_fingerprint(frames), run_info.versions(report_b.LIBRARIES))
    r = report
    print(f"Train {r['rows']['train']:,} rows / {r['users']['train']:,} users (drop rate {100 * r['positive_rate']['train']:.2f}%); "
          f"validation {r['rows']['validation']:,} rows / {r['users']['validation']:,} users (drop rate {100 * r['positive_rate']['validation']:.2f}%).")
    print("Test split not loaded.\n")
    print("\n".join(report_b.table_lines(r)))
    print("\nThresholds were chosen on validation (max F1) and applied unchanged to train.")
    print("\nPaired differences on validation (same user resamples):")
    for name, d in r["paired_validation"].items():
        print(f"  {name:<18}{d['difference']:+.4f}  [{d['ci95'][0]:+.4f}, {d['ci95'][1]:+.4f}]")
    rc = r["row_vs_cluster_validation_B3"]
    print(f"\nB3 validation ROC-AUC CI: users resampled {rc['cluster_ci95']}, rows resampled {rc['row_ci95']}: "
          f"the user-level interval is {rc['width_ratio']:.2f}x as wide.")
    c = r["b3_coefficients"]
    print(f"\nB3: log-odds(drop) = {c['intercept']:.4f} + {c['show_drop_rate_train']:.4f} x show_drop_rate_train + {c['user_drop_rate']:.4f} x user_drop_rate")
    for line in report_b.extra_lines(r):
        print(line)
    REPORT.write_text(report_b.render(r), encoding="utf-8", newline="\n")
    print(f"\nWrote {REPORT.relative_to(PROJECT_ROOT)} (code_commit {r['code_commit'][:10]}, "
          f"data_fingerprint {r['data_fingerprint_train_validation'][:12]}...). Test split not loaded. 0 AniList requests used.")


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as error:
        print(f"\nStopped: {error}. Run python -m scripts.build_model_b_features first.", file=sys.stderr)
        sys.exit(1)
