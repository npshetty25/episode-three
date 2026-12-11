"""About & Credits: data sources, the non-affiliation notice, limitations and design decisions."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))     # so "import data" finds app/data.py

import streamlit as st

import data

st.set_page_config(page_title="About & Credits | Episode Three", layout="wide")
model_a = data.load("model_a_report.json")      # also shows the "snapshot missing" message if needed
nirav = data.load("model_b_report.json")["nirav"]

st.title("About & Credits")

st.header("Data credits")
st.markdown(
    "- **AniList API** (anilist.co): show details, score history and the author's own list, read through AniList's "
    "public GraphQL API.\n"
    "- **Anime Recommendation Database 2020** by hernan4444 on Kaggle (CC0 public domain), scraped from MyAnimeList. "
    "Model B learns from 5,000 of its anonymous users (numeric IDs only).")
st.info("Not affiliated with or endorsed by AniList or MyAnimeList.")

st.header("What this project is, and is not")
st.markdown(
    "- A portfolio project with two machine-learning models and the data pipeline behind them.\n"
    "- Not a tracker and not a replacement for AniList: the author's list is a read-only copy, and AniList stays the "
    "source of truth.\n"
    "- Not live: every page reads a snapshot exported at the time shown at the bottom of the page.")

st.header("Limitations")
st.markdown(
    "- **Model B learned from 2020 MyAnimeList users** and is shown on 2026 AniList data. Viewing habits and the two "
    "sites' users may differ.\n"
    "- **Snapshots, not live data.** Scores, lists and predictions are as of the export time.\n"
    f"- **The author's profile is unusual.** The author's list has {nirav['history_entries']:,} finished-or-dropped TV "
    f"entries, more than any user Model B was trained on (the largest had {nirav['train_max_n_history']:,}), and it came "
    "from a bulk import of a MyAnimeList list. "
    "Predictions for this profile go beyond what the model has seen.\n"
    "- **Model A was trained on seasons from Fall 2018 to 2023** (and refitted on "
    f"{model_a['data_window']['fit']} before its final test on {model_a['data_window']['evaluated']}). "
    "Shows that behave unlike those seasons may be predicted worse.\n"
    "- **Model A's episode count is a mild look-ahead.** For the training shows, the planned number of episodes was read "
    "from finished shows, so it is the final count, which a viewer at episode 3 may not know for sure. This is "
    "disclosed, not changed: the Season Forecast uses the count AniList lists while a show airs.\n"
    "- **Model B missed its pre-set target** on the test users (see the Model Report), although it beat every simple "
    "baseline reliably.")

st.header("Design decisions")
st.write("Each alternative below was investigated and rejected for a recorded reason.")
st.table([
    {"Alternative": "Trakt (TV and movie history)", "Why not": "Free-account limits that keep changing, and extra OAuth work."},
    {"Alternative": "TMDB (TV and movie data)", "Why not": "Its API terms prohibit use in machine-learning applications."},
    {"Alternative": "TVMaze (TV data)", "Why not": "Not needed once the project dropped TV and movies."},
    {"Alternative": "MyAnimeList as the list source", "Why not": "API terms unverified, and the same competing-service risk as AniList."},
    {"Alternative": "Building our own anime tracker", "Why not": "AniList's terms prohibit competing list services; this is a dashboard on top of AniList."},
    {"Alternative": "Collecting other AniList users' lists", "Why not": "AniList's terms prohibit mass collection; the anonymous Kaggle data is used instead."},
    {"Alternative": "A TV/movie tracker feature", "Why not": "A portfolio piece gains more from ML and data-engineering depth."},
    {"Alternative": "Music (YouTube Music, AnimeThemes)", "Why not": "Not part of the story; the unofficial YouTube Music library breaks often."},
])

data.data_as_of()
