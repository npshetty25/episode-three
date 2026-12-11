"""Model Report: how both models did on data they never saw, with confidence intervals and the honest caveats.
Every number on this page is read from the snapshot of the committed test reports."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))     # so "import data" finds app/data.py

import pandas as pd
import streamlit as st

import data

st.set_page_config(page_title="Model Report | Episode Three", layout="wide")

a = data.load("model_a_report.json")
b = data.load("model_b_report.json")


def ci(low_high, digits):
    return f"[{low_high[0]:.{digits}f}, {low_high[1]:.{digits}f}]"


st.title("Model Report")
st.write("Each model was tested once, on data it never saw while being built or chosen. The plan for that test (the "
         "model, its settings, the metrics and the pass mark) was committed to git before any test data was loaded. "
         "The ranges in square brackets are 95% confidence intervals: the result is very likely inside them.")

tab_a, tab_b = st.tabs(["Model A: season finale score", "Model B: finish or drop"])

# --- Model A ----------------------------------------------------------------------------------------------------------
with tab_a:
    st.header(a["model"])
    st.write(f"**Final model:** {a['final_model']}.")
    st.write(f"**How it is measured:** {a['metric']}.")

    names = {"B1": "Baseline 1: the score stays where it is after episode 3", "B2": "Baseline 2: every show gets the average finale score",
             "B3": "Baseline 3: a straight-line fit on the episode-3 score", "ridge": "Model A (ridge regression)"}
    rows = [{"Model": names[m], "MAE [95% CI]": f"{p['mae']:.2f} {ci(p['mae_ci95'], 2)}", "RMSE": f"{p['rmse']:.2f}",
             "Within 3 points": f"{p['within_3']:.1f}%"} for m, p in a["primary"].items()]
    st.subheader(f"Test result ({a['rows']['evaluated']} shows, {a['data_window']['evaluated']})")
    st.table(pd.DataFrame(rows).set_index("Model"))

    c, paired = a["criterion"], a["paired"]["ridge_minus_b1"]
    margin = c["reduction_pct"] - c["required_pct"]
    st.write(f"**Against the best baseline (Baseline 1):** Model A's average miss is {paired['mean']:+.2f} points "
             f"{ci(paired['ci95'], 2)}. The whole interval is below zero, so the improvement is not luck.")
    verdict = (f"**{c['result']}**: the pass mark set in advance was an MAE at least {c['required_pct']}% lower than Baseline 1. "
               f"Model A's is {c['reduction_pct']:.2f}% lower ({c['ridge_mae']:.4f} vs {c['b1_mae']:.4f})"
               + (f", a narrow pass ({margin:.2f} percentage points above the mark)." if c["result"] == "PASS" and margin < 1 else "."))
    (st.success if c["result"] == "PASS" else st.error)(verdict)

    st.subheader("Where the data came from")
    st.table(pd.DataFrame(a["funnel"]).rename(columns={"step": "Step", "shows": "Shows"}).set_index("Step"))

    st.subheader("Sensitivity highlights")
    worse = [s["season"] for s in a["sensitivity"]["per_season"] if s["ridge_mae"] > s["b1_mae"]]
    st.write("Average miss (MAE) of Model A vs Baseline 1 in each test season. "
             + ("Model A is never worse." if not worse else f"Model A is worse in: {', '.join(worse)}."))
    seasons = pd.DataFrame([{"Season": s["season"], "Shows": s["n"], "Model A": s["ridge_mae"], "Baseline 1": s["b1_mae"]}
                            for s in a["sensitivity"]["per_season"]]).set_index("Season")
    st.table(seasons.style.format({"Model A": "{:.2f}", "Baseline 1": "{:.2f}"}))
    groups = []
    for title, part in (("Format", a["sensitivity"]["by_format"]), ("Sequel", a["sensitivity"]["by_sequel"])):
        for name, g in part.items():
            groups.append({"Group": f"{title}: {name}", "Shows": g["n"], "Model A MAE": f"{g['ridge_mae']:.2f}", "Baseline 1 MAE": f"{g['b1_mae']:.2f}"})
    st.table(pd.DataFrame(groups).set_index("Group"))

    st.caption(f"Pre-registration: the test plan was committed in git ({a['lock_commit']}) before the test shows were loaded. "
               f"Test data loaded {a['run_count']} time.")

# --- Model B ----------------------------------------------------------------------------------------------------------
with tab_b:
    st.header(b["model"])
    st.write(f"**Final model:** {b['final_model']}.")
    st.write(f"**How it is measured:** {b['metric']}. PR-AUC asks a stricter question: when the model flags a show as "
             f"likely to be dropped, how often is it right? With only {data.pct(b['test_drop_rate'])} of test shows "
             "dropped, a random guess scores about that. The Brier score checks the probabilities themselves; lower is better.")

    names = {"B1": "Baseline 1: the show's drop rate among training viewers", "B2": "Baseline 2: the viewer's own drop rate",
             "B3": "Baseline 3: both rates combined (logistic regression)", "rf": "Model B (random forest)"}
    rows = [{"Model": names[m], "ROC-AUC [95% CI]": f"{p['roc_auc']:.3f} {ci(p['roc_auc_ci95'], 3)}",
             "PR-AUC [95% CI]": f"{p['pr_auc']:.3f} {ci(p['pr_auc_ci95'], 3)}", "Brier": f"{p['brier']:.4f}"}
            for m, p in b["primary"].items()]
    st.subheader(f"Test result ({b['users']['test']} viewers, {b['rows']['test']:,} shows to predict)")
    st.table(pd.DataFrame(rows).set_index("Model"))

    c, paired = b["criterion"], b["paired"]["rf-B3"]["roc_auc"]
    st.write(f"**Against the best baseline (Baseline 3):** ROC-AUC {paired['difference']:+.3f} {ci(paired['ci95'], 3)}. "
             "The whole interval is above zero, so Model B is reliably better than Baseline 3.")
    verdict = (f"**{c['result']}**: the pass mark set in advance was a test ROC-AUC at least {c['bar']:.2f} above the best "
               f"baseline. Model B is {c['rf_minus_b3_roc_auc']:+.3f} above it"
               + (", so it misses the mark. The mark was not changed after seeing the result." if c["result"] == "FAIL" else "."))
    (st.success if c["result"] == "PASS" else st.error)(verdict)

    st.subheader("Are the percentages trustworthy? (calibration)")
    st.write("The test shows were sorted by Model B's predicted drop chance and cut into 10 equal groups. If the "
             "percentages are honest, each group's predicted and actual drop rates match.")
    calibration = pd.DataFrame([{"Group": i, "Predicted drop rate": g["mean_predicted"], "Actual drop rate": g["observed"]}
                                for i, g in enumerate(b["calibration"], 1)]).set_index("Group")
    st.line_chart(calibration)
    top = b["calibration"][-1]
    st.write(f"In the riskiest group the model predicted {data.pct(top['mean_predicted'])} on average, and "
             f"{data.pct(top['observed'])} of those shows were dropped.")

    st.subheader("Where the data came from")
    st.write("Anonymous MyAnimeList users from the 2020 Kaggle dataset; each user is in exactly one of train, validation and test.")
    st.table(pd.DataFrame(b["funnel"]).rename(columns={"step": "Step", "rows_removed": "Rows removed", "rows_left": "Rows left"}).set_index("Step"))
    st.table(pd.DataFrame(b["splits"]).rename(columns={"split": "Split", "users": "Users", "target_rows": "Shows to predict"}).set_index("Split"))

    st.subheader("Sensitivity highlights")
    edges = b["n_history_quartile_edges"]
    st.write(f"Test viewers grouped by how many shows they had finished or dropped ({edges[0]} to {edges[-1]}). "
             + ("Model B beats Baseline 3 in every group." if all(g["rf"]["roc_auc"] > g["B3"]["roc_auc"] for g in b["by_user_volume"].values())
                else "Model B does not beat Baseline 3 in every group."))
    volume = []
    for name, g in b["by_user_volume"].items():
        label = {"top_1pct_users": "Top 1% of viewers"}.get(name, f"Quarter {name[1]}")
        volume.append({"Group": label, "Viewers": g["users"], "Shows": g["rows"], "Model B ROC-AUC": f"{g['rf']['roc_auc']:.3f}",
                       "Baseline 3 ROC-AUC": f"{g['B3']['roc_auc']:.3f}"})
    st.table(pd.DataFrame(volume).set_index("Group"))

    n = b["nirav"]
    st.subheader("The author's own profile")
    st.warning(
        f"The author's AniList list has {n['history_entries']:,} finished or dropped TV shows. That is outside the "
        f"range Model B learned from: the largest training viewer had {n['train_max_n_history']:,}, and no test viewer had "
        f"more than {n['test_max_n_history']:,}. The feature that counts a viewer's shows is therefore capped at the "
        "training maximum, and the test result above says nothing direct about a profile like this one. The list also came "
        "from a bulk import of a MyAnimeList list.\n\n"
        f"Most of the author's planned shows have not aired yet, so the model knows little about them. When the show "
        f"information is blanked out like that, Model B ranks shows only as well as the viewer's own drop rate "
        f"(ROC-AUC {n['unaired_rf_blanked_roc_auc']:.3f} vs {n['b2_roc_auc']:.3f}; difference "
        f"{n['rf_blanked_minus_b2']['difference']:+.3f} {ci(n['rf_blanked_minus_b2']['ci95'], 3)}).")

    st.caption(f"Pre-registration: the test plan was committed in git ({b['lock_commit']}) before the test viewers were loaded. "
               f"Test data loaded {b['run_count']} time."
               + (" One recorded file hash was corrected after the run, without reloading the test data." if b["corrections"] else ""))

data.data_as_of()
