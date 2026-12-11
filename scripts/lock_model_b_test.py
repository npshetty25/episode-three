"""Write the pre-registration lock for the Model B final evaluation. The test split is NOT loaded. 0 requests.

Run from the episode-three folder:
    python -m scripts.lock_model_b_test
    git add reports/model_b_test_lock.json
    git commit -m "TASK 020: test lock (pre-registration)"

The lock holds the final configuration, features, preprocessing, the locked thresholds, the planned metrics and
sensitivity analyses, the code commit and the train + validation data fingerprint. The final evaluation refuses to
run unless this file exists and is committed. An existing lock is never overwritten.
"""
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from episode_three.models import data_b, final_b, run_info

SELECTION = PROJECT_ROOT / "reports" / "model_b_selection_v1.json"
BASELINES = PROJECT_ROOT / "reports" / "model_b_baselines_v1.json"


def main():
    if final_b.LOCK_PATH.exists():
        print(f"{final_b.LOCK_PATH.relative_to(PROJECT_ROOT)} already exists: a lock is never overwritten. Nothing changed.")
        return
    commit = run_info.code_commit()
    if commit.endswith("-dirty"):
        raise SystemExit("Stopped: code has uncommitted changes. Commit them first: the lock is tied to a committed code state.")
    frames = data_b.load_model_b(("train", "validation"))          # the test split is never requested
    rows = {"train": len(frames["train"]), "validation": len(frames["validation"])}
    rows["total"] = rows["train"] + rows["validation"]
    users = {s: int(frames[s]["user_key"].nunique()) for s in ("train", "validation")}
    users["total"] = users["train"] + users["validation"]
    lock = final_b.build_lock(json.loads(SELECTION.read_text(encoding="utf-8")), json.loads(BASELINES.read_text(encoding="utf-8")),
                              data_b.data_fingerprint(frames), rows, users, commit)
    final_b.LOCK_PATH.write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"Locked: RandomForest {json.dumps(lock['params'], sort_keys=True)}")
    print(f"Thresholds (from validation): {json.dumps(lock['thresholds'], sort_keys=True)}")
    print(f"Final fit: {rows['total']:,} rows ({rows['train']:,} train + {rows['validation']:,} validation), {users['total']:,} users.")
    print(f"code_commit {commit[:10]}, train+validation fingerprint {lock['trainval_data_fingerprint'][:12]}...")
    print(f"Wrote {final_b.LOCK_PATH.relative_to(PROJECT_ROOT)}. Now commit it, unchanged, BEFORE running the evaluation.")
    print("Test split not loaded. 0 AniList requests used.")


if __name__ == "__main__":
    main()
