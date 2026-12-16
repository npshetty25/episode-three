"""Will It Be Dropped? Model B's predicted drop chance, shown row by row for four test users, the author's hold-out and
the author's current list. Every number comes from the snapshot (app_data/dropped_demo.json and the Model B report).
Nothing on this page is scored or summarised: the model's quality is its one test, on the Model Report page."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))     # so "import data" finds app/data.py

import pandas as pd
import streamlit as st

import data

st.set_page_config(page_title="Will It Be Dropped? | Episode Three", layout="wide")

DEMO_MISSING = ("The predictions for this page are missing. Create them from the episode-three folder with:\n\n"
                "`python -m scripts.export_dropped_demo`")
PUBLIC_LINE = ("Demo viewers from the anonymous Kaggle test set are shown only in the local version: that data was "
               "collected from MyAnimeList, and its per-user rows are not republished.")
HOLDOUT, MY_LIST = "Author: finished shows (hold-out)", "Author: planning & watching list"
# Model B's inputs: a short chart label (at most SHORT_LABEL_MAX characters, so the chart's axis never cuts it off)
# and the full name, shown in the table under the chart.
SHORT_LABEL_MAX = 22
INPUTS = {
    "user_genre_drop_rate": ("Viewer genre drop rate", "Viewer's drop rate in the show's genres"),
    "show_drop_rate_train": ("Show drop rate (train)", "Show's drop rate among training viewers"),
    "user_drop_rate": ("Viewer drop rate", "Viewer's overall drop rate"),
    "drop_share": ("AniList drop share", "Share of AniList viewers who dropped the show"),
    "drop_share_n": ("Finished+dropped count", "AniList viewers who finished or dropped the show"),
    "user_n_history_log": ("Viewer history size", "Shows in the viewer's history"),
    "average_score": ("Show AniList score", "Show's AniList score"),
    "popularity_log": ("Show popularity", "Show's popularity"),
    "episodes": ("Episode count", "Episode count"),
    "user_avg_episodes_completed": ("Viewer typical length", "Viewer's typical length of a finished show"),
    "source_material": ("Source material", "Source material"),
    "genres": ("Genres", "Genres"),
}

model_b = data.load("model_b_report.json")
demo = data.load("dropped_demo.json", missing_message=DEMO_MISSING)
author, rf = demo["author"], model_b["primary"]["rf"]

st.title("Will It Be Dropped?")
st.write(f"Model B ({demo['model_version']}) predicts the chance that a viewer drops a show, from the viewer's own "
         "history and the show's details. It is the locked model from the Model Report: same file, same flag line.")
st.info(f"**The flag line:** shows at or above {round(100 * rf['threshold'])}% are flagged; about 1 in "
        f"{round(1 / rf['precision'])} flagged shows was really dropped on test.")

users = {} if data.is_public() else {u["label"]: u for u in demo.get("test_users", [])}
if not users:
    st.info(PUBLIC_LINE)
profile = st.selectbox("Profile", list(users) + [HOLDOUT, MY_LIST])


def by_chance(rows):
    """Highest drop chance at the top (the JSON file does not keep order guarantees for the page)."""
    return sorted(rows, key=lambda r: (-r["probability"], r["title"]))


def yes_no(flag):
    return "Yes" if flag else "No"


CHANCE = {"Drop chance": st.column_config.NumberColumn(format="%.1f%%")}


def outcome_table(rows):
    table = pd.DataFrame([{"Title": r["title"], "Drop chance": 100 * r["probability"], "Flagged": yes_no(r["flagged"]),
                           "What happened": r["happened"].capitalize()} for r in by_chance(rows)])
    st.dataframe(table, hide_index=True, width="stretch", column_config=CHANCE)


def author_banners():
    st.warning(f"**Outside the training range.** The author has {author['history_entries']:,} finished or dropped TV "
               f"shows; the largest viewer Model B learned from had {author['train_max_n_history']:,}. The count of "
               "a viewer's shows is capped at that maximum, so the model has not seen a profile like this one.")
    st.warning("**Bulk import.** The author's statuses came from a bulk import of a MyAnimeList list, so they were "
               "not set one show at a time on AniList.")


if profile in users:
    user = users[profile]
    q = int(user["quartile"][1])
    edges = demo["selection_rule"]["edges"]
    st.subheader(profile)
    st.write(f"A viewer from the test set the model never trained on, from quarter {q} by history size "
             f"({edges[q - 1]} to {edges[q]} shows). This viewer has {user['n_history']} shows in their history and "
             f"{len(user['rows'])} shows to predict, with what really happened next to each one.")
    outcome_table(user["rows"])
    st.caption(f"**How these four were picked.** The test viewers were split into four quarters by how many finished "
               f"or dropped shows they have (edges {', '.join(str(e) for e in edges)}, the same quarters as the Model "
               f"Report). From each quarter one viewer was drawn with a fixed random seed "
               f"({demo['selection_rule']['seed']}) from the quarter's sorted user list. The rule was set before any "
               "prediction was seen, so these are not hand-picked good examples. Kaggle user ids are not shown.")

elif profile == HOLDOUT:
    st.subheader("The author's hold-out")
    author_banners()
    st.write(f"The author's {author['history_entries']:,} finished or dropped shows were split 80/20 by the same rule "
             f"as the training viewers. The model built the author's drop rates from the {author['holdout_history']:,} "
             f"shows in the 80% only, then predicted the {author['holdout_targets']:,} shows in the 20%. What really "
             "happened is shown next to each prediction.")
    outcome_table(demo["holdout"])
    st.caption("This is a demonstration on one viewer, not a test: no score is computed from these rows.")

else:
    st.subheader("The author's planning & watching list")
    author_banners()
    st.warning("**Shows that have not aired yet.** The model knows little about them. On test shows with the show "
               "information blanked out like this, Model B ranked shows only as well as the viewer's own drop rate "
               f"(ROC-AUC {model_b['nirav']['unaired_rf_blanked_roc_auc']:.2f} vs {model_b['nirav']['b2_roc_auc']:.2f}).")
    st.warning("**Shows still airing.** Most of their viewers have not reached the end yet, so the share of AniList "
               "viewers who dropped them is an early reading and will change.")
    st.write(f"{author['list_rows']} TV shows the author is planning or watching: {author['unaired']} not aired yet "
             f"and {author['airing']} still airing. The drop chance uses the author's full history.")
    nirav = model_b["nirav"]
    drop_rate = round(100 * nirav["history_dropped"] / nirav["history_entries"])     # 126 of 4,181 in the snapshot
    flag_line = round(100 * rf["threshold"])
    reach = "no show here reaches" if not any(r["flagged"] for r in demo["my_list"]) else "few shows here reach"
    st.write(f"The author drops about {drop_rate}% of the shows they finish or drop, so {reach} the {flag_line}% flag "
             "line; the order of the list still shows which shows are likeliest to be dropped.")
    statuses = sorted({r["status"] for r in demo["my_list"]})
    shown = st.radio("Status", ["All"] + statuses, horizontal=True)
    rows = [r for r in by_chance(demo["my_list"]) if shown == "All" or r["status"] == shown]
    table = pd.DataFrame([{"Title": r["title"], "Status": r["status"], "Drop chance": 100 * r["probability"],
                           "Flagged": yes_no(r["flagged"]),
                           "Airing": "Not aired yet" if r["unaired"] else ("Airing" if r["airing"] else "Aired"),
                           "Score used": r["score_source"]} for r in rows])
    st.dataframe(table, hide_index=True, width="stretch", column_config=CHANCE)
    st.caption("**Score used** is where the show's score input came from. *forecast*: the show is airing this season "
               "and has a Season Forecast, so Model A's predicted finale score is used (this is how the two models "
               "connect). *current community*: the show's AniList score today. *none*: no score yet, so the input is "
               "left empty.")

st.subheader("What the model looks at")
importance = demo["importance"]
labels = {r["feature"]: INPUTS.get(r["feature"], (r["feature"], r["feature"])) for r in importance["rows"]}
chart = pd.DataFrame([{"Input": labels[r["feature"]][0], "Importance": r["importance"]} for r in importance["rows"]])
st.bar_chart(chart, x="Input", y="Importance", horizontal=True, sort="-Importance",
             x_label=importance["metric"][:1].upper() + importance["metric"][1:], y_label="")
legend = pd.DataFrame([{"Input": labels[r["feature"]][0], "What it is": labels[r["feature"]][1],
                        "Importance": r["importance"]} for r in importance["rows"]])
st.dataframe(legend, hide_index=True, width="stretch",
             column_config={"Importance": st.column_config.NumberColumn(format="%.4f")})
st.caption(f"Computed on the {importance['computed_on']}, for the {importance['model']}: not the final model and not "
           "the test set. Each bar is how much the model's ranking got worse when that input was shuffled. Inputs not "
           "listed were not measured.")

st.caption(f"Predictions made {demo['_meta']['exported_at']} with model file {demo['model_sha256']}.")
data.data_as_of()
