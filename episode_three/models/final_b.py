"""The final Model B evaluation: the pre-registration lock, the run-once guard, the refit and the test scoring.

Everything here is pure or touches only local files and git; the one script that loads the Model B test split is
scripts/evaluate_model_b_final.py. The lock file is the plan, committed BEFORE any test row is loaded; the evaluation
reads its configuration and thresholds from it, so nothing can drift from what was registered.
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from episode_three.models import baselines_b, data_b, features_b, final_a, metrics, report_b, select_b, train_b
from episode_three.models.final_a import AlreadyEvaluated, LockError   # shared with Model A

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
LOCK_PATH = PROJECT_ROOT / "reports" / "model_b_test_lock.json"
REPORT_JSON = PROJECT_ROOT / "reports" / "model_b_v1.json"
REPORT_MD = PROJECT_ROOT / "reports" / "model_b_v1.md"
CRITERION = 0.03                  # spec section 7: test ROC-AUC at least 0.03 above the best baseline (B3)
N_BOOT, SEED = 1000, 42

__all__ = ["AlreadyEvaluated", "LockError", "lock_sha256", "build_lock", "check_lock", "check_run_once", "refit",
           "scores", "evaluate", "render", "markdown"]


# --- the lock ---------------------------------------------------------------------------------------------------

def lock_sha256(path=None):
    """sha256 of the MODEL B lock file (line endings normalised). Its own default: final_a.lock_sha256's default is
    Model A's lock, which TASK 020's first run recorded by mistake."""
    return final_a.lock_sha256(LOCK_PATH if path is None else path)


def build_lock(selection, baselines, trainval_fingerprint, rows, users, code_commit):
    """The pre-registration document (deterministic: no timestamps; git records when it was committed)."""
    if selection["chosen"]["family"] != "rf":
        raise LockError(f"the selection report chose {selection['chosen']['family']!r}; TASK 020 locks RandomForest")
    ext = selection["rf_leaf_extension"]
    thresholds = {m: baselines["metrics"]["validation"][m]["threshold"] for m in ("B1", "B2", "B3")}
    thresholds["rf"] = ext["validation"]["threshold"]
    return {
        "purpose": "Pre-registration of the Model B final evaluation. Committed BEFORE any test row is loaded.",
        "family": "rf",
        "params": {"model__max_features": 0.33, "model__min_samples_leaf": ext["chosen_leaf"], "n_estimators": 300,
                   "random_state": 42, "class_weight": None},
        "leaf_selection": {"source": "reports/model_b_selection_v1.json (rf_leaf_extension)", "grid": ext["grid"],
                           "cv_curve": ext["cv_curve"], "chosen_leaf": ext["chosen_leaf"], "chosen_at_boundary": ext["chosen_at_boundary"],
                           "rule": ext["rule"]},
        "features": features_b.INPUT_COLUMNS,
        "preprocessing": ["derive: episodes_log = log1p(episodes); episodes_vs_user = log1p(episodes) - log1p(user_avg_episodes_completed); "
                          "drop_share_n_log = log1p(drop_share_n)",
                          "numeric: SimpleImputer(median, add_indicator=True), no scaling (RandomForest)",
                          "source_material: OneHotEncoder(handle_unknown=ignore)",
                          "genres: multi-hot, vocabulary from the fitting rows, unseen genres ignored",
                          "everything fitted on train + validation rows only"],
        "thresholds": thresholds,
        "threshold_source": "best F1 on validation, models fitted on train: RF from rf_leaf_extension, B1-B3 from reports/model_b_baselines_v1.json",
        "final_fit": {"rows": rows, "users": users,
                      "refit": "RF pipeline and B3 on train + validation; B1 = show_drop_rate_train as built (training users' "
                               "history only, not recomputed); B2 needs no fit"},
        "planned_metrics": {"models": ["B1", "B2", "B3", "rf"],
                            "metrics": ["ROC-AUC with user-bootstrap 95% CI", "PR-AUC with CI", "Brier", "P/R/F1 at the locked threshold"],
                            "paired": ["rf - B3", "rf - B2"], "bootstrap": {"resamples": N_BOOT, "seed": SEED, "level": 95, "unit": "user"}},
        "criterion": f"PASS if test ROC-AUC(rf) - test ROC-AUC(B3) >= {CRITERION} (point estimates), else FAIL; also state whether "
                     "the paired CI vs B3 lies entirely above 0",
        "planned_sensitivity": {"by_user_volume": "n_history quartiles (test edges) and the top 1% of users: rf vs B3",
                                "calibration": "10 equal-count bins on test: mean predicted vs observed (rf)",
                                "robustness": "show features blanked as on Nirav's unaired shows: rf vs B2",
                                "top_10pct_share": "share of test rows from the top 10% of users"},
        "run_once": "reports/model_b_v1.json is written once; a rerun needs --rerun-reason and is stored in the report",
        "code_commit": code_commit, "trainval_data_fingerprint": trainval_fingerprint,
        "test_split": "not loaded when this lock was written",
    }


def check_lock(lock_path=LOCK_PATH, git=final_a._git):
    """The lock must exist AND be committed with no uncommitted changes. Returns the lock as a dict."""
    lock_path = Path(lock_path)
    if not lock_path.exists():
        raise LockError(f"{lock_path.name} does not exist: run scripts.lock_model_b_test and commit it first.")
    return final_a.check_lock(lock_path, git=git)


def check_run_once(report_path=REPORT_JSON, rerun_reason=None):
    """(run_count, rerun_reasons), or AlreadyEvaluated if the report exists and no reason was given."""
    report_path = Path(report_path)
    if report_path.exists() and not rerun_reason:
        raise AlreadyEvaluated('already evaluated (reports/model_b_v1.json exists); use --rerun-reason "<text>" '
                               "and report the rerun to the instructor.")
    return final_a.check_run_once(report_path, rerun_reason)


# --- refit and score ----------------------------------------------------------------------------------------------------

def refit(fit_frame, lock):
    """RF pipeline and B3 fitted on fit_frame (train + validation in the real run). Checks the row and user counts."""
    if len(fit_frame) != lock["final_fit"]["rows"]["total"] or fit_frame["user_key"].nunique() != lock["final_fit"]["users"]["total"]:
        raise LockError(f"the fit frame has {len(fit_frame):,} rows / {fit_frame['user_key'].nunique():,} users; the lock says "
                        f"{lock['final_fit']['rows']['total']:,} / {lock['final_fit']['users']['total']:,}")
    params = {k: v for k, v in lock["params"].items() if k.startswith("model__")}
    rf = train_b.fit_family("rf", params, fit_frame)
    b3 = baselines_b.fit_b3(fit_frame, allowed_splits=("train", "validation"))
    return {"rf": rf, "b3": b3, "n_fit": int(len(fit_frame)), "users_fit": int(fit_frame["user_key"].nunique())}


def scores(fitted, frame):
    X, _ = features_b.build_xy(frame)
    return {"B1": baselines_b.b1(frame), "B2": baselines_b.b2(frame), "B3": baselines_b.b3(fitted["b3"], frame),
            "rf": train_b.predict_proba_drop(fitted["rf"], X)}


# --- evaluate (pure) -------------------------------------------------------------------------------------------------

def _r(x):
    return None if x is None else round(float(x), 6)


def primary_row(y, score, groups, threshold):
    p, r, f1 = metrics.precision_recall_f1(y, score, threshold)
    return {"roc_auc": _r(metrics.roc_auc(y, score)), "roc_auc_ci95": [_r(v) for v in metrics.cluster_bootstrap_ci(metrics.roc_auc, y, score, groups, N_BOOT, SEED)],
            "pr_auc": _r(metrics.pr_auc(y, score)), "pr_auc_ci95": [_r(v) for v in metrics.cluster_bootstrap_ci(metrics.pr_auc, y, score, groups, N_BOOT, SEED)],
            "brier": _r(metrics.brier(y, score)), "threshold": _r(threshold), "precision": _r(p), "recall": _r(r), "f1": _r(f1)}


def evaluate(test, pred, blanked_pred, lock):
    """All planned outputs for the test frame. Thresholds come from the lock, never from these rows."""
    y, groups = test["label"].to_numpy(dtype=float), test["user_key"].to_numpy()
    primary = {m: primary_row(y, pred[m], groups, lock["thresholds"][m]) for m in ("B1", "B2", "B3", "rf")}
    paired = {}
    for ref in ("B3", "B2"):
        paired[f"rf-{ref}"] = select_b.paired_vs(y, pred["rf"], pred[ref], groups, N_BOOT)
    gain = primary["rf"]["roc_auc"] - primary["B3"]["roc_auc"]
    ci_low = paired["rf-B3"]["roc_auc"]["ci95"][0]
    passed = gain >= CRITERION
    criterion = {"rf_minus_b3_roc_auc": _r(gain), "bar": CRITERION, "result": "PASS" if passed else "FAIL",
                 "paired_ci_entirely_above_0": bool(ci_low > 0),
                 "statement": (f"{'PASS' if passed else 'FAIL'}: RF's test ROC-AUC is {gain:+.4f} vs B3 "
                               f"({'at least' if passed else 'below'} the +{CRITERION} bar). The paired 95% CI "
                               f"{'lies entirely above 0' if ci_low > 0 else 'does not lie entirely above 0'}: RF is "
                               f"{'reliably' if ci_low > 0 else 'not reliably'} better than B3.")}

    n_hist = pd.Series(data_b.n_history(test), index=test.index)
    per_user = n_hist.groupby(test["user_key"]).first().sort_index()
    quartile, edges = pd.qcut(per_user, 4, labels=["Q1", "Q2", "Q3", "Q4"], retbins=True)
    row_q = test["user_key"].map(quartile).astype(str).to_numpy()
    ranked = per_user.sort_values(ascending=False, kind="mergesort")
    top1 = test["user_key"].isin(set(ranked.index[:math.ceil(0.01 * len(ranked))])).to_numpy()
    top10 = set(ranked.index[:math.ceil(0.10 * len(ranked))])
    def group(mask):
        """Rows, users, drop rate, and RF vs B3 ROC-AUC / PR-AUC on the masked rows (metrics only if n >= 50, both labels)."""
        mask = np.asarray(mask, dtype=bool)
        yy = y[mask]
        usable = mask.sum() >= report_b.MIN_ROWS and 0 < yy.sum() < len(yy)
        out = {"rows": int(mask.sum()), "users": int(test.loc[mask, "user_key"].nunique()), "drop_rate": _r(yy.mean()) if mask.any() else None}
        for m in ("rf", "B3"):
            out[m] = {"roc_auc": _r(metrics.roc_auc(yy, pred[m][mask])), "pr_auc": _r(metrics.pr_auc(yy, pred[m][mask]))} if usable else None
        return out

    robustness = {m: {"normal": {"roc_auc": _r(metrics.roc_auc(y, pred[m])), "pr_auc": _r(metrics.pr_auc(y, pred[m]))},
                      "blanked": {"roc_auc": _r(metrics.roc_auc(y, blanked_pred[m])), "pr_auc": _r(metrics.pr_auc(y, blanked_pred[m]))}}
                  for m in ("rf", "B2")}
    robustness["rf_blanked_minus_B2"] = select_b.paired_vs(y, blanked_pred["rf"], pred["B2"], groups, N_BOOT)

    return {
        "rows": {"test": int(len(test))}, "users": {"test": int(test["user_key"].nunique())},
        "test_drop_rate": _r(y.mean()), "primary": primary, "paired": paired, "criterion": criterion,
        "sensitivity": {
            "n_history_quartile_edges": [int(round(e)) for e in edges],
            "by_user_volume": {q: group(row_q == q) for q in ("Q1", "Q2", "Q3", "Q4")} | {"top_1pct_users": group(top1)},
            "top_10pct_users": {"users": len(top10), "row_share": _r(test["user_key"].isin(top10).mean())},
            "calibration_rf": select_b.calibration_bins(y, pred["rf"]),
            "robustness": robustness,
        },
    }


def render(report):
    return json.dumps(report, indent=2, sort_keys=True) + "\n"


NAMES = {"B1": "B1 show drop rate", "B2": "B2 user drop rate", "B3": "B3 logistic on both", "rf": "RandomForest (final)"}


def table_lines(report):
    out = [f"{'Test':<24}{'ROC-AUC [95% CI]':>24}{'PR-AUC [95% CI]':>24}{'Brier':>8}{'thr':>7}{'P':>7}{'R':>7}{'F1':>7}"]
    for m, s in report["primary"].items():
        out.append(f"{NAMES[m]:<24}{s['roc_auc']:.3f} [{s['roc_auc_ci95'][0]:.3f}, {s['roc_auc_ci95'][1]:.3f}]"
                   f"{s['pr_auc']:>10.3f} [{s['pr_auc_ci95'][0]:.3f}, {s['pr_auc_ci95'][1]:.3f}]{s['brier']:>8.4f}{s['threshold']:>7.3f}"
                   f"{s['precision']:>7.3f}{s['recall']:>7.3f}{s['f1']:>7.3f}")
    return out


def readme_row(report):
    p, c = report["primary"], report["criterion"]
    return (f"| Model B: drop predictor | ROC-AUC (test, {report['users']['test']} users) | {p['B1']['roc_auc']:.3f} | {p['B2']['roc_auc']:.3f} | "
            f"{p['B3']['roc_auc']:.3f} | RandomForest | {p['rf']['roc_auc']:.3f} [{p['rf']['roc_auc_ci95'][0]:.3f}, {p['rf']['roc_auc_ci95'][1]:.3f}]; "
            f"{c['rf_minus_b3_roc_auc']:+.3f} vs B3 ({c['result']} at +{c['bar']}) |")


def markdown(report):
    p, c, s = report["primary"], report["criterion"], report["sensitivity"]
    lines = ["# Model B v1: final test result", "",
             "Generated by `python -m scripts.evaluate_model_b_final`. Deterministic: no timestamps. Full numbers in `model_b_v1.json`.", "",
             f"- Test: {report['rows']['test']:,} rows from {report['users']['test']} users never used for fitting or choosing; "
             f"drop rate {100 * report['test_drop_rate']:.2f}%.",
             f"- Final model: RandomForest (300 trees, max_features 0.33, min_samples_leaf {report['config']['params']['model__min_samples_leaf']}), "
             f"refitted on {report['fit']['rows']:,} train + validation rows ({report['fit']['users']:,} users).",
             f"- Test split loaded {report['run_count']} time(s).", "", "## Result", "",
             "| Model | ROC-AUC [95% CI] | PR-AUC [95% CI] | Brier | Threshold | P | R | F1 |", "|---|---|---|---:|---:|---:|---:|---:|"]
    for m, r in p.items():
        lines.append(f"| {NAMES[m]} | {r['roc_auc']:.3f} [{r['roc_auc_ci95'][0]:.3f}, {r['roc_auc_ci95'][1]:.3f}] | "
                     f"{r['pr_auc']:.3f} [{r['pr_auc_ci95'][0]:.3f}, {r['pr_auc_ci95'][1]:.3f}] | {r['brier']:.4f} | {r['threshold']:.3f} | "
                     f"{r['precision']:.3f} | {r['recall']:.3f} | {r['f1']:.3f} |")
    pb3, pb2 = report["paired"]["rf-B3"], report["paired"]["rf-B2"]
    lines += ["", f"Paired (same user resamples): RF - B3 ROC-AUC {pb3['roc_auc']['difference']:+.4f} [{pb3['roc_auc']['ci95'][0]:+.4f}, "
              f"{pb3['roc_auc']['ci95'][1]:+.4f}], PR-AUC {pb3['pr_auc']['difference']:+.4f} [{pb3['pr_auc']['ci95'][0]:+.4f}, {pb3['pr_auc']['ci95'][1]:+.4f}]; "
              f"RF - B2 ROC-AUC {pb2['roc_auc']['difference']:+.4f} [{pb2['roc_auc']['ci95'][0]:+.4f}, {pb2['roc_auc']['ci95'][1]:+.4f}].", "",
              f"**Criterion (pre-registered): {c['statement']}**", "",
              "## Calibration on test (RandomForest, 10 equal-count bins)", "", "| Bin | Rows | Mean predicted | Observed |", "|---:|---:|---:|---:|"]
    for i, b in enumerate(s["calibration_rf"], 1):
        lines.append(f"| {i} | {b['rows']:,} | {b['mean_predicted']:.4f} | {b['observed']:.4f} |")
    rb = s["robustness"]
    lines += ["", "## Robustness (show features blanked as on Nirav's unaired shows)", "",
              f"RF ROC-AUC {rb['rf']['normal']['roc_auc']:.3f} -> {rb['rf']['blanked']['roc_auc']:.3f} (PR-AUC {rb['rf']['normal']['pr_auc']:.3f} -> "
              f"{rb['rf']['blanked']['pr_auc']:.3f}); B2 {rb['B2']['normal']['roc_auc']:.3f} / {rb['B2']['normal']['pr_auc']:.3f}. "
              f"RF blanked - B2 ROC-AUC {rb['rf_blanked_minus_B2']['roc_auc']['difference']:+.4f} "
              f"[{rb['rf_blanked_minus_B2']['roc_auc']['ci95'][0]:+.4f}, {rb['rf_blanked_minus_B2']['roc_auc']['ci95'][1]:+.4f}].", "",
              "## README results row", "", "| Model | Metric | Baseline B1 | B2 | B3 | Best model | Test result |",
              "|---|---|---|---|---|---|---|", readme_row(report), ""]
    return "\n".join(lines)
