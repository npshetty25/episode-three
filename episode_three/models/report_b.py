"""The Model B baseline report: metrics with user-level CIs on train and validation. Deterministic (no timestamps).

The F1 threshold for each baseline is chosen on VALIDATION rows only, recorded, and applied unchanged to train here
(and to test in Phase 8). The test split is never an input to anything in this module.
"""
import json
import math

import numpy as np
import pandas as pd

from episode_three.models import baselines_b, data_b, metrics

LIBRARIES = ("numpy", "pandas", "scikit-learn", "pyarrow")
MODELS = ("B1", "B2", "B3")
MIN_ROWS = 50                     # a group's metrics are reported only with at least this many rows (and both labels)
BLANKED_TO_MISSING = ("average_score", "episodes", "drop_share")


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


# --- Breakdowns (descriptive; nothing is tuned on them) ------------------------------------------------------------

def group_metrics(frame, scores, mask):
    """Rows, users, drop rate and each model's ROC-AUC / PR-AUC on the rows in mask (metrics only if n >= MIN_ROWS)."""
    mask = np.asarray(mask, dtype=bool)
    y = frame["label"].to_numpy(dtype=float)[mask]
    out = {"rows": int(mask.sum()), "users": int(frame.loc[mask, "user_key"].nunique()),
           "drop_rate": round(float(y.mean()), 6) if mask.any() else None}
    usable = mask.sum() >= MIN_ROWS and 0 < y.sum() < len(y)
    for m in MODELS:
        out[m] = ({"roc_auc": round(metrics.roc_auc(y, scores[m][mask]), 6), "pr_auc": round(metrics.pr_auc(y, scores[m][mask]), 6)}
                  if usable else None)
    return out


def breakdowns(validation, scores, prior):
    """Validation by user volume (n_history quartiles of users + the top 1% of users), the share of rows from the top
    10% of users, and the rows whose show has no training history (show_drop_rate_train is exactly the prior)."""
    n_hist = pd.Series(data_b.n_history(validation), index=validation.index)
    per_user = n_hist.groupby(validation["user_key"]).first().sort_index()
    quartile, edges = pd.qcut(per_user, 4, labels=["Q1", "Q2", "Q3", "Q4"], retbins=True)
    row_quartile = validation["user_key"].map(quartile).astype(str)
    ranked = per_user.sort_values(ascending=False, kind="mergesort")   # stable: equal counts keep user_key order
    top1 = set(ranked.index[:math.ceil(0.01 * len(ranked))])
    top10 = set(ranked.index[:math.ceil(0.10 * len(ranked))])
    no_history = validation["show_drop_rate_train"].to_numpy() == prior
    return {
        "n_history_quartile_edges": [int(round(e)) for e in edges],
        "by_user_volume": {q: group_metrics(validation, scores, (row_quartile == q).to_numpy()) for q in ("Q1", "Q2", "Q3", "Q4")}
                          | {"top_1pct_users": group_metrics(validation, scores, validation["user_key"].isin(top1).to_numpy())},
        "top_10pct_users": {"users": len(top10), "row_share": round(float(validation["user_key"].isin(top10).mean()), 6)},
        "no_training_history": group_metrics(validation, scores, no_history),
    }


# --- Robustness: rows that look like Nirav's unaired shows --------------------------------------------------------

def blank_show_features(frame, prior):
    """A copy with the show features blanked as on Nirav's unaired shows: show_drop_rate_train -> the prior,
    average_score / episodes / drop_share -> missing. User features are not touched."""
    out = frame.copy()
    out["show_drop_rate_train"] = prior
    for column in BLANKED_TO_MISSING:
        out[column] = np.nan
    return out


def robustness(validation, model, scores, prior):
    """Each baseline's ROC-AUC and PR-AUC on normal vs blanked validation rows (same model, nothing refitted)."""
    blanked = baselines_b.all_scores(model, blank_show_features(validation, prior))
    y = validation["label"].to_numpy(dtype=float)
    out = {}
    for m in MODELS:
        out[m] = {"normal": {"roc_auc": round(metrics.roc_auc(y, scores[m]), 6), "pr_auc": round(metrics.pr_auc(y, scores[m]), 6)},
                  "blanked": {"roc_auc": round(metrics.roc_auc(y, blanked[m]), 6), "pr_auc": round(metrics.pr_auc(y, blanked[m]), 6)}}
    return out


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
        "breakdowns_validation": breakdowns(validation, scores["validation"], meta["show_rate_prior"]),
        "robustness_validation": robustness(validation, model, scores["validation"], meta["show_rate_prior"]),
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


def _pair(group, m):
    g = group[m]
    return "      -        " if g is None else f"{g['roc_auc']:.3f} / {g['pr_auc']:.3f}"


def extra_lines(report):
    """Printable lines for the breakdowns and robustness sections."""
    b = report["breakdowns_validation"]
    e = b["n_history_quartile_edges"]
    lines = ["", f"Validation by user volume (n_history quartile edges {e}); ROC-AUC / PR-AUC:",
             f"  {'group':<16}{'users':>6}{'rows':>8}{'drop':>8}   " + "".join(f"{m:<17}" for m in MODELS)]
    for name, g in b["by_user_volume"].items():
        lines.append(f"  {name:<16}{g['users']:>6}{g['rows']:>8,}{100 * g['drop_rate']:>7.2f}%   " + "".join(f"{_pair(g, m):<17}" for m in MODELS))
    t = b["top_10pct_users"]
    lines.append(f"  The top 10% of users ({t['users']}) contribute {100 * t['row_share']:.1f}% of validation rows.")
    g = b["no_training_history"]
    lines.append(f"  Rows whose show has no training history: {g['rows']:,} ({g['users']} users)"
                 + ("" if g["B1"] is None else "; " + ", ".join(f"{m} {_pair(g, m)}" for m in MODELS))
                 + ("" if g["B1"] is not None else f" (fewer than {MIN_ROWS} rows or one label only: no metrics)"))
    lines += ["", "Robustness: validation with the show features blanked as on Nirav's unaired shows (ROC-AUC / PR-AUC):",
              f"  {'model':<22}{'normal':>18}{'blanked':>18}"]
    for m, r in report["robustness_validation"].items():
        lines.append(f"  {baselines_b.NAMES[m]:<22}{r['normal']['roc_auc']:>9.3f} / {r['normal']['pr_auc']:.3f}"
                     f"{r['blanked']['roc_auc']:>9.3f} / {r['blanked']['pr_auc']:.3f}")
    return lines
