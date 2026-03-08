import streamlit as st
import json
import os
import requests
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# --- Constants ---
TODO_FILE = "data/todo.json"
DEFAULT_LAT, DEFAULT_LON = 43.8011, -70.1879   # Yarmouth, ME coordinates
BALLDONTLIE_API_KEY = os.getenv("BALLDONTLIE_API_KEY", "")

# --- Ensure data directory and todo file exists ---
os.makedirs("data", exist_ok=True)
if not os.path.exists(TODO_FILE):
    with open(TODO_FILE, "w") as f:
        json.dump([], f)

# --- Helper Functions ---
def load_todos():
    try:
        with open(TODO_FILE, "r") as f:
            return json.load(f)
    except json.JSONDecodeError:
        return []

def save_todos(todos):
    with open(TODO_FILE, "w") as f:
        json.dump(todos, f, indent=2)

def get_weather(lat=DEFAULT_LAT, lon=DEFAULT_LON):
    url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current_weather=true&temperature_unit=fahrenheit&windspeed_unit=mph"
    try:
        response = requests.get(url)
        data = response.json()
        weather = data.get("current_weather", {})
        return {
            "temperature": weather.get("temperature"),
            "windspeed": weather.get("windspeed"),
            "time": weather.get("time")
        }
    except Exception as e:
        return {"error": str(e)}

def get_bdl_scores(sport):
    today = datetime.now().strftime("%Y-%m-%d")
    url = f"https://api.balldontlie.io/{sport}/v1/games"
    headers = {
        "Authorization": BALLDONTLIE_API_KEY,
        "User-Agent": "LocalDashboard/1.0"
    }
    params = {"per_page": 25}

    # Hardcoded filter for NFL week 18 in 2024
    if sport == "nfl":
        params["season"] = 2024
        params["week"] = 18

    try:
        response = requests.get(url, headers=headers, params=params)
        if response.status_code != 200:
            return [{"error": f"HTTP {response.status_code}: {response.text}"}]
        return response.json().get("data", [])
    except Exception as e:
        return [{"error": f"Exception: {str(e)}"}]

def format_status(game, sport):
    if sport == "nfl":
        return game.get("status", "Unknown")
    elif sport == "mlb":
        return game.get("status", "").replace("STATUS_", "").title()
    elif sport == "nba":
        return "Final" if game.get("status", "").lower() == "final" else f"Q{game.get('period', '?')}"
    return "Ongoing"

def render_game(game, sport):
    if "error" in game:
        st.error(f"{sport.upper()} Error: {game['error']}")
        return

    status = format_status(game, sport)

    if sport == "nba":
        st.write(f"{game['home_team']['full_name']} {game['home_team_score']} - {game['visitor_team']['full_name']} {game['visitor_team_score']} ({status})")

    elif sport == "nfl":
        st.write(f"{game['home_team']['full_name']} {game['home_team_score']} - {game['visitor_team']['full_name']} {game['visitor_team_score']} ({status})")
        st.caption(f"{game.get('summary', '')}")


    elif sport == "mlb":
        st.write(f"{game['home_team_name']} {game['home_team_data']['runs']} - {game['away_team_name']} {game['away_team_data']['runs']} ({status})")
        st.caption(f"Venue: {game.get('venue', 'Unknown')} | Attendance: {game.get('attendance', 'N/A')}")
        scoring = game.get("scoring_summary", [])
        if scoring:
            # Avoid nested expander due to Streamlit limitations
            st.markdown("**Scoring Summary:**")
            for play in scoring:
                st.markdown(f"**{play['period']} {play['inning']}** — {play['play']}")

# --- Streamlit UI ---
st.set_page_config(page_title="Local Dashboard", layout="wide")
st.markdown("<h1 style='text-align: center;'>📊 Personal Local Dashboard</h1>", unsafe_allow_html=True)

# --- Weather & To-Do Widgets ---
with st.expander("🌤️ Weather"):
    col1, col2 = st.columns(2)
    with col1:
        weather = get_weather()
        if "error" in weather:
            st.error(f"Weather Error: {weather['error']}")
        else:
            st.write(f"**Temperature**: {weather['temperature']} °F")
            st.write(f"**Wind Speed**: {weather['windspeed']} mph")
            st.write(f"**Updated**: {weather['time']}")

with st.expander("📝 To-Do List"):
    todos = load_todos()
    for idx, item in enumerate(todos):
        c1, c2 = st.columns([0.85, 0.15])
        with c1:
            if st.checkbox(item['task'], value=item.get('done', False), key=f"todo_{idx}"):
                item['done'] = True
        with c2:
            if st.button("❌", key=f"delete_{idx}"):
                todos.pop(idx)
                save_todos(todos)
                st.rerun()

    new_task = st.text_input("Add a new task", key="new_task_input_main")
    if st.button("Add", key="add_button_main") and new_task.strip():
        todos.append({"task": new_task.strip(), "done": False})
        save_todos(todos)
        st.session_state["new_task_input_main"] = ""
        st.rerun()

    save_todos(todos)

    new_task = st.text_input("Add a new task", key="new_task_input")
    if st.button("Add") and new_task.strip():
        todos.append({"task": new_task.strip(), "done": False})
        save_todos(todos)
        st.session_state["new_task_input"] = ""
        st.rerun()

    save_todos(todos)

# --- Sports Widgets ---
sports = [
    ("nba", "🏀 NBA"),
    ("mlb", "⚾ MLB"),
    ("nfl", "🏈 NFL")
]

for sport, label in sports:
    if sport == "nfl":
        col1, col2 = st.columns(2)
        with col1:
            selected_season = st.selectbox("Season", options=list(range(2020, 2025))[::-1], index=0, key="nfl_season")
        with col2:
            selected_week = st.selectbox("Week", options=list(range(1, 19)), index=17, key="nfl_week")

        with st.expander(f"{label} Scores – Season {selected_season}, Week {selected_week}"):
            def get_nfl_scores_with_params(season, week):
                url = f"https://api.balldontlie.io/nfl/v1/games"
                headers = {
                    "Authorization": BALLDONTLIE_API_KEY,
                    "User-Agent": "LocalDashboard/1.0"
                }
                params = {"season": season, "week": week, "per_page": 25}
                try:
                    response = requests.get(url, headers=headers, params=params)
                    if response.status_code != 200:
                        return [{"error": f"HTTP {response.status_code}: {response.text}"}]
                    return response.json().get("data", [])
                except Exception as e:
                    return [{"error": f"Exception: {str(e)}"}]

            scores = get_nfl_scores_with_params(selected_season, selected_week)
            for game in scores:
                render_game(game, sport)

    else:
        col1, col2 = st.columns(2)
        with col1:
            selected_season = st.selectbox(f"{label} Season", options=list(range(2020, 2025))[::-1], index=0, key=f"{sport}_season")
        with col2:
            selected_date = st.date_input(f"{label} Date", value=datetime.today(), key=f"{sport}_date")

        with st.expander(f"{label} Scores – {selected_date.strftime('%B %d, %Y')}"):
            def get_scores_with_params(sport, season, date):
                url = f"https://api.balldontlie.io/{sport}/v1/games"
                headers = {
                    "Authorization": BALLDONTLIE_API_KEY,
                    "User-Agent": "LocalDashboard/1.0"
                }
                params = {
                    "season": season,
                    "dates[]": date.strftime("%Y-%m-%d"),
                    "per_page": 25
                }
                try:
                    response = requests.get(url, headers=headers, params=params)
                    if response.status_code != 200:
                        return [{"error": f"HTTP {response.status_code}: {response.text}"}]
                    return response.json().get("data", [])
                except Exception as e:
                    return [{"error": f"Exception: {str(e)}"}]

            scores = get_scores_with_params(sport, selected_season, selected_date)
            for game in scores:
                render_game(game, sport)
