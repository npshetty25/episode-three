"""Metrics. Model A: regression (points on the 0-100 scale). Model B: classification (drop probabilities). Pure functions."""
import numpy as np


def _arrays(y_true, y_pred):
    y_true, y_pred = np.asarray(y_true, dtype=float), np.asarray(y_pred, dtype=float)
    if y_true.shape != y_pred.shape or y_true.ndim != 1 or y_true.size == 0:
        raise ValueError("y_true and y_pred must be non-empty 1-D arrays of the same length")
    return y_true, y_pred


def mae(y_true, y_pred):
    """Mean absolute error: the average miss, in score points. The primary metric."""
    y_true, y_pred = _arrays(y_true, y_pred)
    return float(np.mean(np.abs(y_true - y_pred)))


def rmse(y_true, y_pred):
    """Root mean squared error: like MAE but punishes big misses more."""
    y_true, y_pred = _arrays(y_true, y_pred)
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


def pct_within(y_true, y_pred, k=3):
    """Share of predictions within +-k points of the truth, as a percentage (a miss of exactly k counts)."""
    y_true, y_pred = _arrays(y_true, y_pred)
    return float(100 * np.mean(np.abs(y_true - y_pred) <= k))


def bootstrap_ci(metric, y_true, y_pred, n=1000, seed=42, level=95):
    """Percentile bootstrap confidence interval for a metric.

    Resamples the SHOWS (row pairs) with replacement n times, recomputes the metric each time, and returns
    (low, high) = the middle `level` percent of those values. Seeded, numpy only, so it is reproducible.
    """
    y_true, y_pred = _arrays(y_true, y_pred)
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(y_true), size=(n, len(y_true)))
    values = np.array([metric(y_true[i], y_pred[i]) for i in indices])
    tail = (100 - level) / 2
    low, high = np.percentile(values, [tail, 100 - tail])
    return float(low), float(high)


def paired_bootstrap_ci(err_model, err_baseline, n=1000, seed=42, level=95):
    """Percentile bootstrap CI for the mean per-show difference (model error - baseline error).

    Both error arrays are the absolute errors on the SAME shows, in the same order. Shows are resampled
    together, so a show that is hard for both models counts the same on both sides. Returns (low, high):
    entirely below 0 means the model is better than the baseline beyond sampling noise.
    """
    err_model, err_baseline = _arrays(err_model, err_baseline)
    difference = err_model - err_baseline
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(difference), size=(n, len(difference)))
    means = difference[indices].mean(axis=1)
    tail = (100 - level) / 2
    low, high = np.percentile(means, [tail, 100 - tail])
    return float(low), float(high)


# --- Classification metrics (Model B: label 1 = dropped, score = predicted drop probability) ------------------------
# Each takes an optional sample_weight. The cluster bootstrap uses it: a user drawn twice gets weight 2 on each of
# their rows, which gives exactly the same result as copying those rows (a test checks this), without the copies.

def _binary(y_true, score):
    y_true, score = np.asarray(y_true, dtype=float), np.asarray(score, dtype=float)
    if y_true.shape != score.shape or y_true.ndim != 1 or y_true.size == 0:
        raise ValueError("y_true and score must be non-empty 1-D arrays of the same length")
    return y_true, score


class _Ranked:
    """Rows sorted once by score (highest first), with the last row of each group of tied scores.

    ROC-AUC and PR-AUC only need, at each distinct score, the (weighted) number of drops and non-drops scored at or
    above it: running totals over the sorted rows. Sorting once lets the bootstrap re-weight 1,000 times without
    re-sorting 100,000 rows each time. Same results as sklearn's roc_auc_score / average_precision_score (tested).
    """

    def __init__(self, y_true, score):
        self.order = np.argsort(-score, kind="mergesort")
        self.y = y_true[self.order]
        self.ends = np.r_[np.nonzero(np.diff(score[self.order]))[0], len(score) - 1]

    def totals(self, weights=None):
        w = np.ones_like(self.y) if weights is None else np.asarray(weights, dtype=float)[self.order]
        tp = np.cumsum(w * self.y)[self.ends]
        fp = np.cumsum(w * (1 - self.y))[self.ends]
        if tp[-1] == 0 or fp[-1] == 0:
            raise ValueError("ROC-AUC / PR-AUC need at least one dropped and one completed row")
        return tp, fp

    def roc_auc(self, weights=None):
        tp, fp = self.totals(weights)
        tp0, fp0 = np.r_[0.0, tp], np.r_[0.0, fp]
        return float(np.sum(np.diff(fp0) * (tp0[1:] + tp0[:-1])) / (2 * tp[-1] * fp[-1]))   # trapezoids; ties count half

    def pr_auc(self, weights=None):
        tp, fp = self.totals(weights)
        precision = np.divide(tp, tp + fp, out=np.zeros_like(tp), where=(tp + fp) > 0)
        return float(np.sum(np.diff(np.r_[0.0, tp / tp[-1]]) * precision))                   # sum of (recall step x precision)


def roc_auc(y_true, score, sample_weight=None):
    """ROC-AUC: the chance a random dropped entry scores higher than a random completed one (0.5 = coin flip)."""
    y_true, score = _binary(y_true, score)
    return _Ranked(y_true, score).roc_auc(sample_weight)


def pr_auc(y_true, score, sample_weight=None):
    """PR-AUC as average precision: how precise the "will drop" flags are, averaged over recall levels.
    A random score gets about the positive rate (~0.07 here), not 0.5."""
    y_true, score = _binary(y_true, score)
    return _Ranked(y_true, score).pr_auc(sample_weight)


def brier(y_true, score, sample_weight=None):
    """Brier score: mean squared gap between the predicted probability and what happened (0/1). Lower is better."""
    y_true, score = _binary(y_true, score)
    return float(np.average((score - y_true) ** 2, weights=sample_weight))


def precision_recall_f1(y_true, score, threshold):
    """(precision, recall, F1) when every score >= threshold is flagged as a drop."""
    y_true, score = _binary(y_true, score)
    flagged = score >= threshold
    tp = float(np.sum(flagged & (y_true == 1)))
    precision = tp / flagged.sum() if flagged.any() else 0.0
    recall = tp / np.sum(y_true == 1) if np.any(y_true == 1) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall > 0 else 0.0
    return float(precision), float(recall), float(f1)


def best_f1_threshold(y_true, score):
    """The threshold (one of the scores) that maximises F1 on these rows; ties go to the lowest threshold.
    Returns (threshold, precision, recall, f1). Call it on VALIDATION rows only."""
    from sklearn.metrics import precision_recall_curve
    y_true, score = _binary(y_true, score)
    precision, recall, thresholds = precision_recall_curve(y_true, score)
    precision, recall = precision[:-1], recall[:-1]                     # the last point has no threshold
    with np.errstate(invalid="ignore", divide="ignore"):
        f1 = np.where(precision + recall > 0, 2 * precision * recall / (precision + recall), 0.0)
    best = int(np.argmax(f1))                                            # thresholds are increasing: first max = lowest
    threshold = float(thresholds[best])
    return (threshold, *precision_recall_f1(y_true, score, threshold))


def _cluster_weights(groups, n, seed):
    """Yield n weight vectors: each resample draws as many groups as there are, with replacement; a row's weight is
    how many times its group was drawn. Same groups + same seed -> the same resamples."""
    _, group_index = np.unique(np.asarray(groups), return_inverse=True)
    n_groups = group_index.max() + 1
    rng = np.random.default_rng(seed)
    for _ in range(n):
        counts = np.bincount(rng.integers(0, n_groups, size=n_groups), minlength=n_groups)
        yield counts[group_index].astype(float)


def _weighted(metric, y_true, score, weights):
    return metric(y_true, score, sample_weight=weights)


def _scorer(metric, y_true, score):
    """weights -> metric value. For ROC-AUC and PR-AUC the rows are sorted once, not once per resample."""
    if metric is roc_auc or metric is pr_auc:
        ranked = _Ranked(y_true, score)
        return ranked.roc_auc if metric is roc_auc else ranked.pr_auc
    return lambda w: metric(y_true, score, sample_weight=w)


def _percentiles(values, level):
    tail = (100 - level) / 2
    low, high = np.percentile(np.asarray(values), [tail, 100 - tail])
    return float(low), float(high)


def cluster_bootstrap_ci(metric, y_true, score, groups, n=1000, seed=42, level=95):
    """Percentile CI that resamples GROUPS (users), keeping all of a user's rows together.

    Rows from one user are correlated (a heavy dropper's rows move together), so resampling rows would pretend there
    is more independent evidence than there is and give too narrow an interval. Pass groups = row numbers to get the
    ordinary row bootstrap.
    """
    y_true, score = _binary(y_true, score)
    scorer = _scorer(metric, y_true, score)
    return _percentiles([scorer(w) for w in _cluster_weights(groups, n, seed)], level)


def paired_cluster_bootstrap_ci(metric, y_true, score_a, score_b, groups, n=1000, seed=42, level=95):
    """CI for metric(a) - metric(b) where both models are scored on the SAME user resamples.
    Entirely above 0 (for ROC-AUC / PR-AUC) means a beats b beyond sampling noise."""
    y_true, score_a = _binary(y_true, score_a)
    _, score_b = _binary(y_true, score_b)
    scorer_a, scorer_b = _scorer(metric, y_true, score_a), _scorer(metric, y_true, score_b)
    diffs = [scorer_a(w) - scorer_b(w) for w in _cluster_weights(groups, n, seed)]
    return _percentiles(diffs, level)
