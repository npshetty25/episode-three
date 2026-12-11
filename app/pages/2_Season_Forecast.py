"""Season Forecast: Model A's predicted finale score for this season's shows, with the uncertainty from its test.
Every number comes from the snapshot. Each show is shown on its own: nothing here is computed across shows."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))     # so "import data" finds app/data.py

import pandas as pd
import streamlit as st

import data

st.set_page_config(page_title="Season Forecast | Episode Three", layout="wide")

forecast = data.load("forecast.json")
model_a = data.load("model_a_report.json")

st.title("Season Forecast")
if not forecast["season"]:
    st.info("No forecast yet. Create one with `python -m scripts.forecast_season`, then export the snapshot again.")
    data.data_as_of()
    st.stop()

season = f"{forecast['season'].title()} {forecast['season_year']}"
counts = forecast["counts"]
st.write(f"Predicted final AniList scores for **{counts['forecast']} {season} shows** that are past episode 4, from "
         f"Model A ({forecast['model_version']}), the same model that was tested and locked. AniList scores run from 0 to 100.")

# The uncertainty is Model A's own test result (reports/model_a_v1.json), never a number measured on these shows.
test = model_a["primary"]["ridge"]
st.info(f"**How far off it can be:** typical error ±{test['mae']:.1f} points (MAE); about {round(test['within_3'] / 10)} "
        f"in 10 test shows finished within 3 points. These come from the model's one test on "
        f"{model_a['rows']['evaluated']} past shows, not from this season.")

st.subheader("How this works")
st.write("For each show we take its AniList score in the days just before episode 4 aired: the episode-3 score. "
         "Model A predicts how much that score will move by the finale, from the score, its change since episode 1, "
         "popularity, episode count, format, source material, genres and a prequel's final score. "
         "The predicted finale score is the episode-3 score plus that predicted change.")

st.subheader(f"{season} shows")
choice = st.radio("Show", ["All", "Still airing", "Finished"], horizontal=True)
wanted = {"All": ("RELEASING", "FINISHED"), "Still airing": ("RELEASING",), "Finished": ("FINISHED",)}[choice]


def aired(row):
    if row["episodes_aired"] is None:
        return "?"
    return f"{row['episodes_aired']} of {row['episodes']}" if row["episodes"] else str(row["episodes_aired"])


def actual(row):
    if row["status"] != "FINISHED":
        return ""
    return "not settled yet" if row["actual_not_settled"] else str(row["actual_finale"])


table = pd.DataFrame([{
    "Title": row["title_english"] or row["title_romaji"],
    "Status": "Finished" if row["status"] == "FINISHED" else "Airing",
    "Episodes aired": aired(row),
    "Episode-3 score": row["ep3_score"],
    "Predicted finale": row["predicted_finale"],
    "Actual finale": actual(row),
} for row in forecast["rows"] if row["status"] in wanted])
if table.empty:
    st.write("No shows in this group.")
else:
    st.dataframe(table, hide_index=True, width="stretch",
                 column_config={"Predicted finale": st.column_config.NumberColumn(format="%.1f")})
st.caption("Sorted by predicted finale score. For a finished show, its actual finale score (the score on the day the "
           "last episode aired) is shown next to the prediction, one show at a time. A few fresh results say little "
           "about the model, so they are not summarised: the model's quality is the test result above.")

st.subheader("Shows without a forecast")
MEANINGS = {
    "episodes_unknown": "AniList lists no planned episode count yet",
    "episodes_out_of_range": "fewer than 8 or more than 30 episodes",
    "duration_unknown": "no episode length listed",
    "duration_short": "episodes shorter than 10 minutes",
    "format": "not a TV or web series",
    "country": "not from Japan",
    "adult": "adult content",
    "not_airing_or_finished": "not started yet, on hiatus or cancelled",
    "episode_4_not_aired": "episode 4 has not aired yet",
    "no_markers": "no episode dates found",
    "no_w1_records": "no daily scores while airing (for example, all episodes released on one day)",
    "m3_not_before_m4": "episodes 3 and 4 came out on the same day",
    "no_ep1_4_trends": "episode 3 or 4 dates missing",
    "no_ep3_snapshot": "no score recorded in the days before episode 4",
    "ep3_popularity_low": "fewer than 2,000 AniList users had it on their list at episode 3",
}
st.write(f"AniList listed {counts['listed']} {season} shows (TV or web series from Japan with at least 2,000 users "
         f"listing them). The same rules as Model A's training data decide which get a forecast; each show is counted "
         "once, under the earliest rule it fails.")
largest_first = sorted(forecast["exclusions"].items(), key=lambda item: (-item[1], item[0]))   # the JSON keys are sorted by name
st.table(pd.DataFrame([{"Reason": MEANINGS.get(code, code), "Shows": n} for code, n in largest_first]).set_index("Reason"))

st.caption(f"Shows and episode counts as of {forecast['listed_at']}; forecast made {forecast['predicted_at']} "
           f"with model file {forecast['model_sha256']}.")
data.data_as_of()
