"""Load the Model B feature rows (data/processed/model_b_features_v1.parquet) as one DataFrame per split.

The test split is locked: asking for it without allow_test raises TestSplitLocked BEFORE the file is opened, and the
file is read with a filter on `split`, so test rows are never even read into memory. Phase 8's final evaluation is
the only place that may set allow_test.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from episode_three.features import model_b as mb
from episode_three.models.data_a import TestSplitLocked   # one exception class for "test is locked", shared with Model A

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
FEATURES_PATH = PROJECT_ROOT / "data" / "processed" / "model_b_features_v1.parquet"
META_PATH = PROJECT_ROOT / "data" / "processed" / "model_b_features_v1.meta.json"
SPLITS = ("train", "validation", "test")
DEFAULT_SPLITS = ("train", "validation")

__all__ = ["TestSplitLocked", "load_model_b", "load_meta", "assert_users_disjoint", "data_fingerprint", "n_history"]


def load_model_b(splits=DEFAULT_SPLITS, allow_test=False, path=FEATURES_PATH):
    """{split: DataFrame} for the requested splits (train and validation by default), rows sorted by user, anime."""
    splits = tuple(splits)
    unknown = set(splits) - set(SPLITS)
    if unknown:
        raise ValueError(f"unknown split(s): {sorted(unknown)}")
    if "test" in splits and not allow_test:
        raise TestSplitLocked("The Model B test split is locked until the final evaluation (Phase 8): only that script may set allow_test.")
    frame = pd.read_parquet(path, filters=[("split", "in", list(splits))])
    frames = {s: frame[frame["split"] == s].sort_values(["user_key", "anime_id"]).reset_index(drop=True) for s in splits}
    assert_users_disjoint(frames)
    return frames


def load_meta(path=META_PATH):
    """The feature build's settings: show_rate_prior, k, clip, train_max_n_history, data_fingerprint (of all rows)."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def assert_users_disjoint(frames):
    """No user appears in two splits."""
    seen = {}
    for split, frame in frames.items():
        for user in frame["user_key"].unique():
            assert user not in seen, f"{user} is in both {seen[user]} and {split}"
            seen[user] = split


def data_fingerprint(frames):
    """sha256 of the given splits' rows (the same hash function as the feature build)."""
    return mb.data_fingerprint(pd.concat([frames[s] for s in sorted(frames)], ignore_index=True))


def n_history(frame):
    """Each row's user history count, recovered from user_n_history_log = log1p(n) (exact below the clip)."""
    return np.rint(np.expm1(frame["user_n_history_log"].to_numpy())).astype(int)
