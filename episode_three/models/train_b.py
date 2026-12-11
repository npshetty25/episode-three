"""Train and tune the three Model B candidate families (spec section 7, v1.18 rulings b and c).

Hyperparameters are chosen by 5-fold cross-validation INSIDE the train split, grouped by user: every fold scores
people the model never saw while fitting. Validation rows never reach the search (tune_family refuses them).
No class weights anywhere: the dashboard shows probabilities, and class weights would inflate them.
"""
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, GroupKFold
from sklearn.pipeline import Pipeline

from episode_three.models import features_b

SEED = 42
N_FOLDS = 5
FAMILIES = ("logistic", "rf", "hgb")
GRIDS = {                                       # pre-declared (ruling c); names are Pipeline parameter names
    "logistic": {"model__C": [0.01, 0.1, 1, 10]},
    "rf": {"model__min_samples_leaf": [20, 50, 100], "model__max_features": ["sqrt", 0.33]},
    "hgb": {"model__learning_rate": [0.05, 0.1], "model__max_iter": [200, 500], "model__max_leaf_nodes": [15, 31]},
}


def n_configurations(family):
    count = 1
    for values in GRIDS[family].values():
        count *= len(values)
    return count


def make_estimator(family):
    if family == "logistic":
        return LogisticRegression(max_iter=2000)
    if family == "rf":
        return RandomForestClassifier(n_estimators=300, n_jobs=-1, random_state=SEED)
    if family == "hgb":
        return HistGradientBoostingClassifier(l2_regularization=1.0, early_stopping=False, random_state=SEED)
    raise ValueError(f"unknown family {family!r}; choose from {FAMILIES}")


def make_pipeline(family):
    """Preprocessing and model in one Pipeline: each fit learns the preprocessing from the rows it is given only."""
    return Pipeline([("prep", features_b.make_preprocessor(family)), ("model", make_estimator(family))])


def user_folds(df):
    """[(fit_positions, score_positions)] from GroupKFold(5) grouped by user_key (the default, deterministic version)."""
    groups = df["user_key"].to_numpy()
    folds = list(GroupKFold(n_splits=N_FOLDS).split(np.zeros(len(df)), groups=groups))
    for fit, score in folds:
        assert not set(groups[fit]) & set(groups[score]), "a user is in both parts of a fold"
    return folds


def tune_family(family, train_df, grid=None):
    """Grid search with the user folds, scoring ROC-AUC. Returns the best params, its per-fold scores and every
    configuration's mean and std across folds. Refuses any row that is not from the train split."""
    if not (train_df["split"] == "train").all():
        raise ValueError("tune_family accepts the train split only: validation rows must never reach the search")
    X, y = features_b.build_xy(train_df)
    folds = user_folds(train_df)
    search = GridSearchCV(make_pipeline(family), grid or GRIDS[family], cv=folds, scoring="roc_auc",
                          refit=False, error_score="raise", n_jobs=1)
    search.fit(X, y)
    results = []
    for i, params in enumerate(search.cv_results_["params"]):
        per_fold = [float(search.cv_results_[f"split{k}_test_score"][i]) for k in range(len(folds))]
        results.append({"params": params, "mean_roc_auc": float(np.mean(per_fold)), "std_roc_auc": float(np.std(per_fold)),
                        "per_fold": per_fold})
    best = max(results, key=lambda r: r["mean_roc_auc"])      # ties go to the earlier configuration
    return {"family": family, "best_params": best["params"], "best_mean_roc_auc": best["mean_roc_auc"],
            "best_std_roc_auc": best["std_roc_auc"], "per_fold": best["per_fold"], "results": results,
            "fits": len(results) * len(folds)}


def fit_family(family, params, df):
    """Fit one configuration on df. Returns the fitted Pipeline."""
    X, y = features_b.build_xy(df)
    return make_pipeline(family).set_params(**params).fit(X, y)


def predict_proba_drop(model, X):
    """The predicted probability of 'dropped' for each row of X (build_xy output)."""
    return model.predict_proba(X)[:, 1]
