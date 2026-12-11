"""The Model B baseline report: metrics with user-level CIs on train and validation. Deterministic (no timestamps).

The F1 threshold for each baseline is chosen on VALIDATION rows only, recorded, and applied unchanged to train here
(and to test in Phase 8). The test split is never an input to anything in this module.
"""
import json

import numpy as np

from episode_three.models import baselines_b, metrics

LIBRARIES = ("numpy", "pandas", "scikit-learn", "pyarrow")
MODELS = ("B1", "B2", "B3")


def _ci(values):
    return [round(values[0], 6), round(values[1], 6)]


def choose_thresholds(validation, scores_validation):
    """{model: (threshold, precision, recall, f1)} maximising F1 on validation. Train is not an argument on purpose."""
    y = validation["label"].to_numpy(dtype=float)
    return {m: metrics.best_f1_threshold(y, scores_validation[m]) for m in MODELS}


def split_table(frame, scores, thresholds, n_boot, seed=42):
    """Per model: ROC-AUC [CI], PR-AUC [CI], Brier, and P/R/F1 at the validation threshold, on these rows."""
    y, groups = frame["label"].to_numpy(dtype=float), frame["user_key"].to_numpy()
    out = {}
    for m in MODELS:
        s = scores[m]
        p, r, f1 = metrics.precision_recall_f1(y, s, thresholds[m][0])
        out[m] = {"roc_auc": round(metrics.roc_auc(y, s), 6),
                  "roc_auc_ci95": _ci(metrics.cluster_bootstrap_ci(metrics.roc_auc, y, s, groups, n_boot, seed)),
                  "pr_auc": round(metrics.pr_auc(y, s), 6),
                  "pr_auc_ci95": _ci(metrics.cluster_bootstrap_ci(metrics.pr_auc, y, s, groups, n_boot, seed)),
                  "brier": round(metrics.brier(y, s), 6), "threshold": round(thresholds[m][0], 6),
                  "precision": round(p, 6), "recall": round(r, 6), "f1": round(f1, 6)}
    return out


def paired(frame, scores, n_boot, seed=42):
    """B3 - B1 and B3 - B2 on ROC-AUC and PR-AUC, same user resamples for both sides."""
    y, groups = frame["label"].to_numpy(dtype=float), frame["user_key"].to_numpy()
    out = {}
    for a, b in (("B3", "B1"), ("B3", "B2")):
        for name, metric in (("roc_auc", metrics.roc_auc), ("pr_auc", metrics.pr_auc)):
            diff = metric(y, scores[a]) - metric(y, scores[b])
            ci = metrics.paired_cluster_bootstrap_ci(metric, y, scores[a], scores[b], groups, n_boot, seed)
            out[f"{a}-{b} {name}"] = {"difference": round(diff, 6), "ci95": _ci(ci)}
    return out


def row_vs_cluster(frame, score, n_boot, seed=42):
    """Width of the ROC-AUC CI when resampling users vs resampling rows (the teaching number)."""
    y = frame["label"].to_numpy(dtype=float)
    cluster = metrics.cluster_bootstrap_ci(metrics.roc_auc, y, score, frame["user_key"].to_numpy(), n_boot, seed)
    rows = metrics.cluster_bootstrap_ci(metrics.roc_auc, y, score, np.arange(len(y)), n_boot, seed)
    return {"cluster_ci95": _ci(cluster), "row_ci95": _ci(rows), "width_ratio": round((cluster[1] - cluster[0]) / (rows[1] - rows[0]), 4)}


def build_report(train, validation, meta, code_commit, fingerprint, versions, n_boot=1000):
    model = baselines_b.fit_b3(train)
    scores = {"train": baselines_b.all_scores(model, train), "validation": baselines_b.all_scores(model, validation)}
    thresholds = choose_thresholds(validation, scores["validation"])
    frames = {"train": train, "validation": validation}
    report = {
        "task": "TASK 018", "model": "Model B baselines", "splits_loaded": ["train", "validation"], "test_split_loaded": False,
        "code_commit": code_commit, "data_fingerprint_train_validation": fingerprint, "versions": versions,
        "n_bootstrap": n_boot, "bootstrap": "cluster (users resampled with replacement), seed 42, percentile 95% CI",
        "rows": {s: int(len(f)) for s, f in frames.items()}, "users": {s: int(f["user_key"].nunique()) for s, f in frames.items()},
        "positive_rate": {s: round(float(f["label"].mean()), 6) for s, f in frames.items()},
        "show_rate_prior": meta["show_rate_prior"],
        "b3_coefficients": {k: round(v, 6) for k, v in baselines_b.coefficients(model).items()},
        "thresholds_chosen_on": "validation",
        "metrics": {s: split_table(frames[s], scores[s], thresholds, n_boot) for s in frames},
        "paired_validation": paired(validation, scores["validation"], n_boot),
        "row_vs_cluster_validation_B3": row_vs_cluster(validation, scores["validation"]["B3"], n_boot),
    }
    return report, model, scores


def render(report):
    return json.dumps(report, indent=2, sort_keys=True) + "\n"


def table_lines(report):
    lines = [f"{'model':<22}{'split':<12}{'ROC-AUC [95% CI]':>26}{'PR-AUC [95% CI]':>26}{'Brier':>9}{'thr':>8}{'P':>7}{'R':>7}{'F1':>7}"]
    for m in MODELS:
        for split in ("train", "validation"):
            s = report["metrics"][split][m]
            roc = f"{s['roc_auc']:.3f} [{s['roc_auc_ci95'][0]:.3f}, {s['roc_auc_ci95'][1]:.3f}]"
            pr = f"{s['pr_auc']:.3f} [{s['pr_auc_ci95'][0]:.3f}, {s['pr_auc_ci95'][1]:.3f}]"
            lines.append(f"{baselines_b.NAMES[m]:<22}{split:<12}{roc:>26}{pr:>26}{s['brier']:>9.4f}{s['threshold']:>8.3f}"
                         f"{s['precision']:>7.3f}{s['recall']:>7.3f}{s['f1']:>7.3f}")
    return lines


def extra_lines(report):
    """Printable lines for the breakdowns and robustness sections (empty until those sections exist)."""
    return []
