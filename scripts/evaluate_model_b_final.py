"""The Model B final evaluation: the ONE run that loads the test split. 0 AniList requests.

Run from the episode-three folder, only after reports/model_b_test_lock.json is committed:
    python -m scripts.evaluate_model_b_final
    python -m scripts.evaluate_model_b_final --rerun-reason "<why>"     # only if a rerun is unavoidable; it is recorded

Checks the lock (exists, committed, unchanged) and the run-once guard, loads train + validation + test, checks the
train + validation fingerprint against the lock, refits RF and B3 on train + validation, scores test once with the
locked thresholds, and writes reports/model_b_v1.json and reports/model_b_v1.md. The final pipeline is saved to
artifacts/models/model_b_v1.joblib (git-ignored).
"""
import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import joblib
import pandas as pd

from episode_three.models import data_b, final_b, report_b, run_info

ARTIFACT = PROJECT_ROOT / "artifacts" / "models" / "model_b_v1.joblib"


def main():
    parser = argparse.ArgumentParser(description="Model B final evaluation on the locked test split (run once).")
    parser.add_argument("--rerun-reason", default=None, help="required if reports/model_b_v1.json already exists")
    args = parser.parse_args()

    lock = final_b.check_lock()
    run_count, rerun_reasons = final_b.check_run_once(final_b.REPORT_JSON, rerun_reason=args.rerun_reason)
    frames = data_b.load_model_b(("train", "validation", "test"), allow_test=True)     # the one place for Model B
    trainval = {"train": frames["train"], "validation": frames["validation"]}
    if data_b.data_fingerprint(trainval) != lock["trainval_data_fingerprint"]:
        raise final_b.LockError("the train + validation data changed since the lock was written")
    test_fingerprint = data_b.data_fingerprint({"test": frames["test"]})
    print(f"Lock OK (sha256 {final_b.lock_sha256()[:12]}...). Test split loaded: {len(frames['test']):,} rows, "
          f"{frames['test']['user_key'].nunique()} users. Run {run_count}.")

    fit_frame = pd.concat([frames["train"], frames["validation"]], ignore_index=True)
    fitted = final_b.refit(fit_frame, lock)
    print(f"Refitted RandomForest and B3 on {fitted['n_fit']:,} rows ({fitted['users_fit']:,} users).\n")
    test = frames["test"]
    pred = final_b.scores(fitted, test)
    blanked = final_b.scores(fitted, report_b.blank_show_features(test, data_b.load_meta()["show_rate_prior"]))
    report = final_b.evaluate(test, pred, blanked, lock)
    report.update({
        "task": "TASK 020", "model": "Model B v1 (RandomForest drop predictor)",
        "config": {"family": lock["family"], "params": lock["params"], "thresholds": lock["thresholds"], "features": lock["features"]},
        "fit": {"rows": fitted["n_fit"], "users": fitted["users_fit"]},
        "code_commit": run_info.code_commit(), "versions": run_info.versions(final_b.select_b.LIBRARIES),
        "trainval_data_fingerprint": lock["trainval_data_fingerprint"], "test_data_fingerprint": test_fingerprint,
        "lock_sha256": final_b.lock_sha256(), "run_count": run_count, "rerun_reasons": rerun_reasons,
    })
    print("\n".join(final_b.table_lines(report)))
    for name, d in report["paired"].items():
        print(f"  {name}: ROC-AUC {d['roc_auc']['difference']:+.4f} [{d['roc_auc']['ci95'][0]:+.4f}, {d['roc_auc']['ci95'][1]:+.4f}]   "
              f"PR-AUC {d['pr_auc']['difference']:+.4f} [{d['pr_auc']['ci95'][0]:+.4f}, {d['pr_auc']['ci95'][1]:+.4f}]")
    print(f"\n{report['criterion']['statement']}\n")
    s = report["sensitivity"]
    print(f"By user volume (test n_history quartile edges {s['n_history_quartile_edges']}), RF vs B3 ROC-AUC / PR-AUC:")
    for name, g in s["by_user_volume"].items():
        rf = "-" if g["rf"] is None else f"{g['rf']['roc_auc']:.3f} / {g['rf']['pr_auc']:.3f}"
        b3 = "-" if g["B3"] is None else f"{g['B3']['roc_auc']:.3f} / {g['B3']['pr_auc']:.3f}"
        print(f"  {name:<16}{g['users']:>5} users {g['rows']:>7,} rows  drop {100 * g['drop_rate']:.2f}%   RF {rf}   B3 {b3}")
    print(f"  Top 10% of users ({s['top_10pct_users']['users']}) = {100 * s['top_10pct_users']['row_share']:.1f}% of test rows.")
    print("\nCalibration on test (RF, 10 equal-count bins): mean predicted / observed")
    print("  " + ", ".join(f"{b['mean_predicted']:.4f}/{b['observed']:.4f}" for b in s["calibration_rf"]))
    rb = s["robustness"]
    d = rb["rf_blanked_minus_B2"]["roc_auc"]
    print(f"\nRobustness (show features blanked): RF {rb['rf']['normal']['roc_auc']:.3f} -> {rb['rf']['blanked']['roc_auc']:.3f} ROC-AUC, "
          f"B2 {rb['B2']['normal']['roc_auc']:.3f}; RF blanked - B2 {d['difference']:+.4f} [{d['ci95'][0]:+.4f}, {d['ci95'][1]:+.4f}]")
    print("\nREADME row:\n" + final_b.readme_row(report))

    final_b.REPORT_JSON.write_text(final_b.render(report), encoding="utf-8", newline="\n")
    final_b.REPORT_MD.write_text(final_b.markdown(report), encoding="utf-8", newline="\n")
    ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(fitted["rf"], ARTIFACT)
    print(f"\nWrote reports/model_b_v1.json, reports/model_b_v1.md and {ARTIFACT.relative_to(PROJECT_ROOT)}. "
          f"Test split loaded {run_count} time(s) in total. 0 AniList requests used.")


if __name__ == "__main__":
    try:
        main()
    except (final_b.LockError, final_b.AlreadyEvaluated) as error:
        print(f"\nStopped: {error}", file=sys.stderr)
        sys.exit(1)
