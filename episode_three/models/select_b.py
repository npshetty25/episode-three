"""Choose the Model B configuration on validation (spec section 7, v1.18 rulings d, e, g).

1. Each family is tuned by user-grouped CV inside train (train_b.tune_family).
2. Each family's best configuration is fitted on train and scored ONCE on validation, next to B1, B2 and B3.
3. The family with the highest validation ROC-AUC is chosen. It "beats B3" only if the paired user-bootstrap 95% CI of
   (its ROC-AUC - B3's) lies entirely above 0.
The test split is never an input here.
"""
import json

import numpy as np

from episode_three.models import baselines_b, features_b, metrics, report_b, train_b

LIBRARIES = ("numpy", "pandas", "scikit-learn", "pyarrow", "joblib")
BASELINES = ("B1", "B2", "B3")
NAMES = {**baselines_b.NAMES, "logistic": "Logistic (all features)", "rf": "RandomForest", "hgb": "HistGradientBoosting"}


def _r(x):
    return round(float(x), 6)


def _ci(pair):
    return [_r(pair[0]), _r(pair[1])]


def validation_row(y, score, groups, n_boot, threshold=None):
    """ROC-AUC [CI], PR-AUC [CI], Brier, and P/R/F1 at the best-F1 threshold on these (validation) rows."""
    threshold, p, r, f1 = metrics.best_f1_threshold(y, score) if threshold is None else (threshold, *metrics.precision_recall_f1(y, score, threshold))
    return {"roc_auc": _r(metrics.roc_auc(y, score)), "roc_auc_ci95": _ci(metrics.cluster_bootstrap_ci(metrics.roc_auc, y, score, groups, n_boot)),
            "pr_auc": _r(metrics.pr_auc(y, score)), "pr_auc_ci95": _ci(metrics.cluster_bootstrap_ci(metrics.pr_auc, y, score, groups, n_boot)),
            "brier": _r(metrics.brier(y, score)), "threshold": _r(threshold), "precision": _r(p), "recall": _r(r), "f1": _r(f1)}


def paired_vs(y, score, reference, groups, n_boot):
    """(model - reference) on ROC-AUC and PR-AUC with paired user-bootstrap CIs."""
    out = {}
    for name, metric in (("roc_auc", metrics.roc_auc), ("pr_auc", metrics.pr_auc)):
        out[name] = {"difference": _r(metric(y, score) - metric(y, reference)),
                     "ci95": _ci(metrics.paired_cluster_bootstrap_ci(metric, y, score, reference, groups, n_boot))}
    return out


def choose(validation_table, paired_b3):
    """The family with the highest validation ROC-AUC (ties keep FAMILIES order); 'beats B3' needs a CI above 0."""
    chosen = max(train_b.FAMILIES, key=lambda f: (validation_table[f]["roc_auc"], -train_b.FAMILIES.index(f)))
    low = paired_b3[chosen]["roc_auc"]["ci95"][0]
    return chosen, bool(low > 0)


def nirav_unaired_rule(y, blanked_chosen, b2, groups, n_boot):
    """Ruling g: if the chosen model's blanked ROC-AUC is below B2's by a paired CI entirely below 0, Nirav's unaired
    shows are scored with B2 (his own history rate) in Phase 9."""
    paired = paired_vs(y, blanked_chosen, b2, groups, n_boot)["roc_auc"]
    use_b2 = paired["ci95"][1] < 0
    return {"chosen_blanked_minus_b2_roc_auc": paired, "score_unaired_with": "B2" if use_b2 else "model",
            "reason": ("the model's ROC-AUC without show information is below B2's beyond sampling noise" if use_b2 else
                       "the model's ROC-AUC without show information is not below B2's beyond sampling noise")}


# --- The chosen family only: calibration and importance (ruling f; descriptive) -------------------------------------

def calibration_bins(y, score, n_bins=10):
    """Sort rows by predicted probability and cut them into n_bins groups of (as near as possible) equal size.
    For each: rows, mean predicted probability, observed drop rate. Calibrated means the two columns agree."""
    y, score = np.asarray(y, dtype=float), np.asarray(score, dtype=float)
    order = np.argsort(score, kind="mergesort")
    out = []
    for chunk in np.array_split(order, n_bins):
        out.append({"rows": int(len(chunk)), "mean_predicted": _r(score[chunk].mean()), "observed": _r(y[chunk].mean()),
                    "score_min": _r(score[chunk].min()), "score_max": _r(score[chunk].max())})
    return out


def permutation_importance_table(model, X, y, top=10):
    """Drop in validation ROC-AUC when one INPUT column is shuffled (n_repeats 10, random_state 42), top `top`.

    Inputs are the stored columns, so genres (one list per row) and source_material are each shuffled as one group,
    and shuffling episodes or user_avg_episodes_completed also moves the derived episodes_vs_user."""
    from sklearn.inspection import permutation_importance
    result = permutation_importance(model, X, y, scoring="roc_auc", n_repeats=10, random_state=42, n_jobs=1)
    rows = [{"feature": name, "mean_drop_roc_auc": _r(mean), "std": _r(std)}
            for name, mean, std in zip(X.columns, result.importances_mean, result.importances_std)]
    return sorted(rows, key=lambda r: (-r["mean_drop_roc_auc"], r["feature"]))[:top]


def run_selection(train, validation, meta, code_commit, fingerprint, versions, grids=None, n_boot=1000, progress=print):
    """Returns (report, {family: fitted pipeline}). `grids` overrides the declared grids (tests only)."""
    grids = grids or train_b.GRIDS
    cv = {}
    for family in train_b.FAMILIES:
        n_configs = int(np.prod([len(v) for v in grids[family].values()]))
        progress(f"Tuning {family} ({n_configs} configurations x {train_b.N_FOLDS} folds) ...")
        cv[family] = train_b.tune_family(family, train, grid=grids[family])
    models = {f: train_b.fit_family(f, cv[f]["best_params"], train) for f in train_b.FAMILIES}
    b3_model = baselines_b.fit_b3(train)

    y, groups = validation["label"].to_numpy(dtype=float), validation["user_key"].to_numpy()
    X_val, _ = features_b.build_xy(validation)
    scores = baselines_b.all_scores(b3_model, validation)
    for f in train_b.FAMILIES:
        scores[f] = train_b.predict_proba_drop(models[f], X_val)
    table = {m: validation_row(y, scores[m], groups, n_boot) for m in BASELINES + train_b.FAMILIES}
    paired_b3 = {f: paired_vs(y, scores[f], scores["B3"], groups, n_boot) for f in train_b.FAMILIES}
    chosen, beats_b3 = choose(table, paired_b3)

    prior = meta["show_rate_prior"]
    blanked_frame = report_b.blank_show_features(validation, prior)
    X_blank, _ = features_b.build_xy(blanked_frame)
    blanked = baselines_b.all_scores(b3_model, blanked_frame)
    for f in train_b.FAMILIES:
        blanked[f] = train_b.predict_proba_drop(models[f], X_blank)
    robustness = {m: {"normal": {"roc_auc": _r(metrics.roc_auc(y, scores[m])), "pr_auc": _r(metrics.pr_auc(y, scores[m]))},
                      "blanked": {"roc_auc": _r(metrics.roc_auc(y, blanked[m])), "pr_auc": _r(metrics.pr_auc(y, blanked[m]))}}
                  for m in BASELINES + train_b.FAMILIES}

    report = {
        "task": "TASK 019", "model": "Model B candidates", "splits_loaded": ["train", "validation"], "test_split_loaded": False,
        "code_commit": code_commit, "data_fingerprint_train_validation": fingerprint, "versions": versions,
        "n_bootstrap": n_boot, "cv": f"GroupKFold({train_b.N_FOLDS}) by user inside train, scoring ROC-AUC",
        "rows": {"train": int(len(train)), "validation": int(len(validation))},
        "total_fits": {"cv": sum(cv[f]["fits"] for f in cv), "final_on_train": len(train_b.FAMILIES) + 1},
        "cv_results": {f: {"best_params": _params(cv[f]["best_params"]), "best_mean_roc_auc": _r(cv[f]["best_mean_roc_auc"]),
                           "best_std_roc_auc": _r(cv[f]["best_std_roc_auc"]), "per_fold": [_r(v) for v in cv[f]["per_fold"]],
                           "configurations": [{"params": _params(r["params"]), "mean_roc_auc": _r(r["mean_roc_auc"]),
                                               "std_roc_auc": _r(r["std_roc_auc"])} for r in cv[f]["results"]]}
                       for f in train_b.FAMILIES},
        "validation": table, "paired_vs_B3_validation": paired_b3,
        "chosen": {"family": chosen, "params": _params(cv[chosen]["best_params"]), "beats_B3": beats_b3,
                   "statement": (f"{NAMES[chosen]} has the highest validation ROC-AUC and beats B3: the paired 95% CI of the "
                                 "difference lies entirely above 0." if beats_b3 else
                                 f"{NAMES[chosen]} has the highest validation ROC-AUC but does NOT beat B3: the paired 95% CI "
                                 "of the difference includes 0 or lies below it."),
                   "validation_threshold": table[chosen]["threshold"]},
        "robustness_validation": robustness,
        "nirav_unaired_rule": nirav_unaired_rule(y, blanked[chosen], scores["B2"], groups, n_boot),
        "calibration_chosen_validation": calibration_bins(y, scores[chosen]),
        "importance_chosen_validation": permutation_importance_table(models[chosen], X_val, validation["label"].to_numpy()),
        "fixed_for_task_020": "the chosen configuration, B3 and the validation threshold are refitted on train + validation "
                              "and scored on test once, under a committed pre-registration lock",
    }
    return report, models


def _params(params):
    return {k.replace("model__", ""): v for k, v in sorted(params.items())}


def render(report):
    return json.dumps(report, indent=2, sort_keys=True) + "\n"


def lines(report):
    out = ["CV inside train (GroupKFold 5 by user), ROC-AUC mean +- std across folds:"]
    for f, r in report["cv_results"].items():
        for c in r["configurations"]:
            mark = "  <- best" if c["params"] == r["best_params"] else ""
            out.append(f"  {f:<9}{json.dumps(c["params"], sort_keys=True):<66}{c['mean_roc_auc']:.4f} +- {c['std_roc_auc']:.4f}{mark}")
    out += ["", f"{'Validation':<26}{'ROC-AUC [95% CI]':>24}{'PR-AUC [95% CI]':>24}{'Brier':>8}{'thr':>7}{'P':>7}{'R':>7}{'F1':>7}"]
    for m, s in report["validation"].items():
        out.append(f"{NAMES[m]:<26}{s['roc_auc']:.3f} [{s['roc_auc_ci95'][0]:.3f}, {s['roc_auc_ci95'][1]:.3f}]"
                   f"{s['pr_auc']:>10.3f} [{s['pr_auc_ci95'][0]:.3f}, {s['pr_auc_ci95'][1]:.3f}]{s['brier']:>8.4f}{s['threshold']:>7.3f}"
                   f"{s['precision']:>7.3f}{s['recall']:>7.3f}{s['f1']:>7.3f}")
    out += ["", "Paired vs B3 on validation (same user resamples):"]
    for f, p in report["paired_vs_B3_validation"].items():
        out.append(f"  {NAMES[f]:<26}ROC-AUC {p['roc_auc']['difference']:+.4f} [{p['roc_auc']['ci95'][0]:+.4f}, {p['roc_auc']['ci95'][1]:+.4f}]"
                   f"   PR-AUC {p['pr_auc']['difference']:+.4f} [{p['pr_auc']['ci95'][0]:+.4f}, {p['pr_auc']['ci95'][1]:+.4f}]")
    c = report["chosen"]
    out += ["", f"Chosen: {c['family']} {json.dumps(c['params'], sort_keys=True)}", f"  {c['statement']}"]
    out += ["", "Robustness: show features blanked as on Nirav's unaired shows (ROC-AUC / PR-AUC):", f"  {'':<26}{'normal':>16}{'blanked':>16}"]
    for m, r in report["robustness_validation"].items():
        out.append(f"  {NAMES[m]:<26}{r['normal']['roc_auc']:>9.3f} / {r['normal']['pr_auc']:.3f}{r['blanked']['roc_auc']:>9.3f} / {r['blanked']['pr_auc']:.3f}")
    g = report["nirav_unaired_rule"]
    d = g["chosen_blanked_minus_b2_roc_auc"]
    out.append(f"  Ruling g: chosen (blanked) - B2 ROC-AUC {d['difference']:+.4f} [{d['ci95'][0]:+.4f}, {d['ci95'][1]:+.4f}] -> "
               f"Nirav's unaired shows are scored with: {g['score_unaired_with']} ({g['reason']})")
    out += ["", f"Calibration of {report['chosen']['family']} on validation (10 equal-count bins):",
            f"  {'bin':>4}{'rows':>7}{'mean predicted':>16}{'observed':>10}"]
    for i, b in enumerate(report["calibration_chosen_validation"], 1):
        out.append(f"  {i:>4}{b['rows']:>7,}{b['mean_predicted']:>16.4f}{b['observed']:>10.4f}")
    out += ["", f"Permutation importance of {report['chosen']['family']} on validation (drop in ROC-AUC when shuffled), top 10:"]
    for r in report["importance_chosen_validation"]:
        out.append(f"  {r['feature']:<30}{r['mean_drop_roc_auc']:>8.4f} +- {r['std']:.4f}")
    return out


# --- TASK 020 ruling a: RandomForest leaf-size boundary extension (before the test lock) -----------------------------

LEAF_GRID = [20, 50, 100, 200, 400]


def extend_rf_leaf(train, validation, code_commit, n_boot=1000, progress=print):
    """RF-only user-grouped CV on train over min_samples_leaf (max_features 0.33 fixed; family not reopened), then the
    CV-best leaf size fitted on train and re-reported on validation (threshold re-chosen there by best F1), with the
    paired CI vs B3."""
    progress(f"RF leaf extension: {len(LEAF_GRID)} leaf sizes x {train_b.N_FOLDS} folds ...")
    cv = train_b.tune_family("rf", train, grid={"model__max_features": [0.33], "model__min_samples_leaf": LEAF_GRID})
    curve = {int(r["params"]["model__min_samples_leaf"]): {"mean_roc_auc": _r(r["mean_roc_auc"]), "std_roc_auc": _r(r["std_roc_auc"])}
             for r in cv["results"]}
    best_leaf = int(cv["best_params"]["model__min_samples_leaf"])
    model = train_b.fit_family("rf", cv["best_params"], train)
    y, groups = validation["label"].to_numpy(dtype=float), validation["user_key"].to_numpy()
    X_val, _ = features_b.build_xy(validation)
    score = train_b.predict_proba_drop(model, X_val)
    b3 = baselines_b.b3(baselines_b.fit_b3(train), validation)
    return {"grid": LEAF_GRID, "max_features": 0.33, "cv_curve": {str(k): v for k, v in sorted(curve.items())},
            "chosen_leaf": best_leaf, "chosen_at_boundary": best_leaf in (LEAF_GRID[0], LEAF_GRID[-1]),
            "rule": "highest mean GroupKFold(5) ROC-AUC inside train; RF and max_features not reopened",
            "validation": validation_row(y, score, groups, n_boot), "paired_vs_B3_validation": paired_vs(y, score, b3, groups, n_boot),
            "fits": cv["fits"] + 2, "code_commit": code_commit}


def extension_lines(ext):
    out = [f"RF leaf extension (max_features 0.33), GroupKFold(5) ROC-AUC inside train:"]
    for leaf, c in ext["cv_curve"].items():
        mark = "  <- CV best" if int(leaf) == ext["chosen_leaf"] else ""
        out.append(f"  min_samples_leaf {leaf:>4}: {c['mean_roc_auc']:.4f} +- {c['std_roc_auc']:.4f}{mark}")
    where = f"boundary: {ext['chosen_leaf']}" if ext["chosen_at_boundary"] else "interior"
    v, p = ext["validation"], ext["paired_vs_B3_validation"]
    out += [f"Chosen leaf size: {ext['chosen_leaf']} ({where}).",
            f"Validation: ROC-AUC {v['roc_auc']:.4f} [{v['roc_auc_ci95'][0]:.4f}, {v['roc_auc_ci95'][1]:.4f}], PR-AUC {v['pr_auc']:.4f} "
            f"[{v['pr_auc_ci95'][0]:.4f}, {v['pr_auc_ci95'][1]:.4f}], Brier {v['brier']:.4f}, threshold {v['threshold']:.4f} "
            f"(P {v['precision']:.3f}, R {v['recall']:.3f}, F1 {v['f1']:.3f})",
            f"Paired vs B3: ROC-AUC {p['roc_auc']['difference']:+.4f} [{p['roc_auc']['ci95'][0]:+.4f}, {p['roc_auc']['ci95'][1]:+.4f}], "
            f"PR-AUC {p['pr_auc']['difference']:+.4f} [{p['pr_auc']['ci95'][0]:+.4f}, {p['pr_auc']['ci95'][1]:+.4f}]"]
    return out
