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
DEFAULT_LOCATION = "Yarmouth, Maine"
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

# Cached API functions to prevent hammering the API
@st.cache_data(ttl=3600)  # Cache for 1 hour
def get_nfl_scores_cached(season, week):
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

@st.cache_data(ttl=3600)  # Cache for 1 hour
def get_sports_scores_cached(sport, season, date_str):
    url = f"https://api.balldontlie.io/{sport}/v1/games"
    headers = {
        "Authorization": BALLDONTLIE_API_KEY,
        "User-Agent": "LocalDashboard/1.0"
    }
    params = {
        "season": season,
        "dates[]": date_str,
        "per_page": 25
    }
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

# --- Sidebar Theme Toggle ---
with st.sidebar:
    st.title("⚙️ Settings")
    if "theme" not in st.session_state:
        st.session_state.theme = "dark"
    
    theme_toggle = st.toggle("🌙 Dark Mode", value=(st.session_state.theme == "dark"))
    if theme_toggle and st.session_state.theme != "dark":
        st.session_state.theme = "dark"
        st.info("Dark mode enabled! App is already in dark mode.")
    elif not theme_toggle and st.session_state.theme != "light":
        st.session_state.theme = "light"
        st.warning("To switch to light mode, you'll need to manually update `.streamlit/config.toml` and restart the app.")

st.markdown("<h1 style='text-align: center;'>📊 Personal Local Dashboard</h1>", unsafe_allow_html=True)

# --- Weather & To-Do Widgets ---
with st.expander("🌤️ Weather"):
    col1, col2 = st.columns(2)
    with col1:
        st.subheader(f"📍 {DEFAULT_LOCATION}")
        # Custom location input
        with st.form("weather_config"):
            st.write("Change location (optional):")
            lat = st.number_input("Latitude", value=DEFAULT_LAT, format="%.4f")
            lon = st.number_input("Longitude", value=DEFAULT_LON, format="%.4f")
            location_name = st.text_input("Location name", value=DEFAULT_LOCATION)
            submit_weather = st.form_submit_button("Update Weather Location")
            
            if submit_weather:
                st.session_state.weather_lat = lat
                st.session_state.weather_lon = lon
                st.session_state.weather_location = location_name
        
        # Use custom or default coordinates
        weather_lat = st.session_state.get("weather_lat", DEFAULT_LAT)
        weather_lon = st.session_state.get("weather_lon", DEFAULT_LON)
        weather_location = st.session_state.get("weather_location", DEFAULT_LOCATION)
        
        weather = get_weather(weather_lat, weather_lon)
        if "error" in weather:
            st.error(f"Weather Error: {weather['error']}")
        else:
            st.write(f"**Temperature**: {weather['temperature']} °F")
            st.write(f"**Wind Speed**: {weather['windspeed']} mph")
            st.write(f"**Updated**: {weather['time']}")
            st.write(f"**Location**: {weather_location}")

with st.expander("📝 To-Do List"):
    # Initialize session state for the input field
    if "new_task_input" not in st.session_state:
        st.session_state.new_task_input = ""
    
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

    def add_task():
        if st.session_state.new_task_input.strip():
            todos.append({"task": st.session_state.new_task_input.strip(), "done": False})
            save_todos(todos)
        st.session_state.new_task_input = ""

    st.text_input("Add a new task", key="new_task_input")
    st.button("Add", on_click=add_task)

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
            scores = get_nfl_scores_cached(selected_season, selected_week)
            for game in scores:
                render_game(game, sport)

    else:
        col1, col2 = st.columns(2)
        with col1:
            selected_season = st.selectbox(f"{label} Season", options=list(range(2020, 2025))[::-1], index=0, key=f"{sport}_season")
        with col2:
            selected_date = st.date_input(f"{label} Date", value=datetime.today(), key=f"{sport}_date")

        with st.expander(f"{label} Scores – {selected_date.strftime('%B %d, %Y')}"):
            scores = get_sports_scores_cached(sport, selected_season, selected_date.strftime("%Y-%m-%d"))
            for game in scores:
                render_game(game, sport)
