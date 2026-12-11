"""Episode Three: home page. Run from the episode-three folder:  streamlit run app/Home.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))     # so "import data" finds app/data.py

import streamlit as st

import data

st.set_page_config(page_title="Episode Three", layout="wide")

STATUS_NAMES = {"CURRENT": "Watching", "PLANNING": "Planning", "COMPLETED": "Completed", "DROPPED": "Dropped",
                "PAUSED": "Paused", "REPEATING": "Rewatching"}

home = data.load("home.json")
model_a = data.load("model_a_report.json")
model_b = data.load("model_b_report.json")

st.title("Episode Three")
st.markdown("**Two ML models on anime data: one predicts a new anime season's final score after only three episodes, "
            "the other predicts whether a viewer will finish or drop a show. A read-only copy of the author's AniList "
            "list demonstrates them on a real profile.**")

left, right = st.columns(2)
with left:
    st.subheader("Model A: the season's final score")
    st.write("Looks at a show's AniList score after episode 3 and predicts its score when the season ends.")
    c = model_a["criterion"]
    st.write(f"Tested on {model_a['rows']['evaluated']} shows it never saw: on average {c['ridge_mae']:.2f} points off on the "
             f"0-100 scale, {c['reduction_pct']:.0f}% better than assuming the score stays where it is after episode 3.")
with right:
    st.subheader("Model B: finish or drop")
    st.write("Predicts the chance that a viewer drops a show, from their own history and the show's details.")
    c, rf = model_b["criterion"], model_b["primary"]["rf"]
    st.write(f"Tested on {model_b['users']['test']} viewers it never saw: ROC-AUC {rf['roc_auc']:.2f} "
             "(0.5 would be a coin flip), reliably better than the simple baselines but short of the improvement "
             f"set as the target in advance ({c['result']}).")

st.divider()
st.subheader(f"The author's AniList list ({home['username']})")
st.write(f"{home['total']:,} entries, last synced from AniList on {home['last_synced_at']}. "
         "This is a read-only copy: AniList stays the source of truth, and this project is not a tracker.")
counts = home["status_counts"]          # stored with sorted keys: show them in a fixed, meaningful order
ordered = [(s, counts[s]) for s in STATUS_NAMES if s in counts] + [(s, n) for s, n in counts.items() if s not in STATUS_NAMES]
columns = st.columns(len(ordered))
for column, (status, count) in zip(columns, ordered):
    column.metric(STATUS_NAMES.get(status, status.title()), f"{count:,}")

st.divider()
st.subheader("Pages")
st.page_link("pages/2_Season_Forecast.py", label="Season Forecast: this season's shows, with Model A's predicted finale score")
st.page_link("pages/3_Will_It_Be_Dropped.py", label="Will It Be Dropped?: Model B's drop chance for test viewers and the author's list")
st.page_link("pages/1_Model_Report.py", label="Model Report: how well both models did on held-out data, with the honest caveats")
st.page_link("pages/9_About_and_Credits.py", label="About & Credits: data sources, limitations and design decisions")
st.write("My List is planned for a later phase.")

data.data_as_of()
