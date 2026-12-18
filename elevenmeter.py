"""Push notification when any football match in the world goes to a penalty shootout."""
import os
import sqlite3
import sys
import time
from datetime import datetime

import requests

# Secrets are read from the environment, never from the code (see README)
API_KEY = os.environ.get('API_FOOTBALL_KEY', '')
NTFY_TOPIC = os.environ.get('NTFY_TOPIC', '')
HEADERS = {'x-apisports-key': API_KEY}
TIMEOUT = 15  # seconds

# The database is a single file next to the program
DB_PATH = os.environ.get('ELEVENMETER_DB', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'elevenmeter.db'))

# Statuses of a match in play (P = penalty shootout, SUSP/INT = paused for a while)
LIVE_STATUSES = ['1H', 'HT', '2H', 'ET', 'BT', 'P', 'SUSP', 'INT', 'LIVE']

database = None  # Opened on first use, see get_database()
problems = []  # Errors since the last update, shown on the dashboard

app_data = {
    'upcoming': [],
    'ongoing': [],
    'finished_penalties': []
}

def report_problem(text):
    # The dashboard clears the terminal, so errors are saved and drawn there
    problems.append(text)

def call_api(query):
    """The response from /fixtures as a list, or None if the request failed."""
    try:
        response = requests.get(f'https://v3.football.api-sports.io/fixtures?{query}', headers=HEADERS, timeout=TIMEOUT)
        data = response.json()
    except (requests.RequestException, ValueError) as error:
        report_problem(f"Could not reach the API: {error}")
        return None

    if data.get('errors') or 'response' not in data:
        report_problem(f"Error from API-Football: {data.get('errors') or data}")
        return None

    return data['response']

def open_database(path):
    """Opens the database and creates the table the first time."""
    connection = sqlite3.connect(path)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS shootouts (
            match_id       INTEGER PRIMARY KEY,  -- the match's id in API-Football
            league         TEXT,
            country        TEXT,
            home_team      TEXT,
            away_team      TEXT,
            notified_at    TEXT,                 -- when the notification was sent
            home_penalties INTEGER,              -- NULL until the shootout is over
            away_penalties INTEGER
        )
    """)
    return connection

def get_database():
    global database
    if database is None:
        database = open_database(DB_PATH)
    return database

def already_notified(match_id):
    row = get_database().execute("SELECT 1 FROM shootouts WHERE match_id = ?", (match_id,)).fetchone()
    return row is not None

def save_shootout(match):
    """Remembers that we sent a notification, even if the program restarts."""
    with get_database() as db:  # 'with' saves the change, or undoes it on an error
        db.execute(
            "INSERT OR IGNORE INTO shootouts (match_id, league, country, home_team, away_team, notified_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (match['fixture']['id'], match['league'].get('name'), match['league'].get('country'),
             match['teams']['home']['name'], match['teams']['away']['name'],
             datetime.now().isoformat(timespec='seconds')))

def save_result(match):
    """Saves the shootout score. Only matches we notified about are in the table."""
    penalties = (match.get('score') or {}).get('penalty') or {}
    with get_database() as db:
        db.execute(
            "UPDATE shootouts SET home_penalties = ?, away_penalties = ? WHERE match_id = ?",
            (penalties.get('home'), penalties.get('away'), match['fixture']['id']))

def print_statistics():
    """Answers a few questions about the saved shootouts with SQL."""
    db = get_database()
    total, decided, home_wins = db.execute("""
        SELECT COUNT(*),
               COUNT(home_penalties),
               SUM(home_penalties > away_penalties)
        FROM shootouts
    """).fetchone()
    print(f"📊 {total} penalty shootouts saved")
    if decided:
        print(f"🏠 The home team won {home_wins} of {decided} finished shootouts ({100 * home_wins // decided}%)")

    print("\n🏆 Leagues with the most shootouts:")
    for league, country, count in db.execute("""
        SELECT league, country, COUNT(*) AS shootouts
        FROM shootouts
        GROUP BY league, country
        ORDER BY shootouts DESC
        LIMIT 5
    """):
        print(f"   {count} | {league} ({country})")

    print("\n🕒 Latest shootouts:")
    for home, away, home_pens, away_pens, notified_at in db.execute("""
        SELECT home_team, away_team, home_penalties, away_penalties, notified_at
        FROM shootouts
        ORDER BY notified_at DESC
        LIMIT 5
    """):
        score = f"{home_pens}-{away_pens}" if home_pens is not None else "not finished"
        print(f"   {notified_at[:16].replace('T', ' ')} | {home} - {away} | Penalties: {score}")

def clear_terminal():
    # 'clear' clears the terminal on Mac/Linux, 'cls' on Windows
    os.system('clear' if os.name == 'posix' else 'cls')

def is_first_leg(match):
    home_id = match['teams']['home']['id']
    away_id = match['teams']['away']['id']
    league_id = match['league']['id']
    season = match['league']['season']
    match_timestamp = match['fixture']['timestamp']

    all_team_matches = call_api(f"league={league_id}&season={season}&team={home_id}")
    if all_team_matches is None:
        return False  # On an error, keep the match to be safe

    # Kick-off times of the matches against today's opponent
    head_to_head = [
        m['fixture']['timestamp'] for m in all_team_matches
        if {m['teams']['home']['id'], m['teams']['away']['id']} == {home_id, away_id}
    ]

    # Teams that meet only once (a final, for example) have no first leg
    return len(head_to_head) >= 2 and match_timestamp == min(head_to_head)

def trigger_push_notification(match_name):
    """Sends the notification. Returns True if ntfy accepted it."""
    try:
        response = requests.post(f"https://ntfy.sh/{NTFY_TOPIC}",
            timeout=TIMEOUT,
            data=match_name.encode('utf-8'),
            headers={
                "Title": "PENALTIES",
                "Priority": "high",  # 'high' makes it sound and stand out
                "Tags": "soccer" # Shown as an emoji on the phone
            }
        )
        response.raise_for_status()
    except requests.RequestException as error:
        report_problem(f"Could not send the push notification: {error}")
        return False
    return True

def update_live_games():
    clear_terminal() # Clear the whole dashboard

    current_time = datetime.now().strftime('%H:%M:%S')
    print(f"[{current_time}] 🔍 Watching live matches...")
    print('\n📊 --- ELEVENMETER LIVE DASHBOARD ---')

    for problem in problems:
        print(f"⚠️  {problem}")
    problems.clear()

    # --- HELPER: draws ONE match and its events ---
    def draw_match(m):
        home_goals = m.get('goals', {}).get('home') or 0
        away_goals = m.get('goals', {}).get('away') or 0
        status = m['fixture']['status']['short']
        elapsed = m['fixture']['status'].get('elapsed') or 0
        extra_time = m['fixture']['status'].get('extra')

        # Pick the right time or text
        if status == 'HT':
            time_display = 'HALF TIME'
        elif status == 'P':
            time_display = 'PENALTIES' # Instead of 120'
        elif status == 'BT':
            time_display = 'BREAK'
        elif extra_time:
            time_display = f"{elapsed}+{extra_time}'"
        else:
            time_display = f"{elapsed}'"

        print(f"\n   🔥 {m['teams']['home']['name']} - {m['teams']['away']['name']} (Status: {status}) ({home_goals}-{away_goals}) {time_display}")

        events = m.get('events', [])
        if events:
            home_score = 0
            away_score = 0

            for event in events:
                is_shootout = event.get('comments') == 'Penalty Shootout'

                if is_shootout:
                    player_name = event['player']['name']
                    if player_name is None:
                        player_name = " "
                    if event['detail'] == 'Missed Penalty':
                        print(f"      ❌ PENALTY | {player_name} (missed)")
                    else:
                        print(f"      ✅ PENALTY | {player_name}")

                if event['type'] == 'Goal' and event['detail'] != 'Missed Penalty' and not is_shootout:
                    player_name = event['player']['name']
                    if player_name is None:
                        player_name = " "
                    minute = event['time']['elapsed']
                    event_extra = event['time'].get('extra')
                    team_id = event['team']['id']

                    goal_time = f"{minute}+{event_extra}'" if event_extra else f"{minute}'"

                    if team_id == m['teams']['home']['id']:
                        home_score += 1
                    else:
                        away_score += 1

                    if event['detail'] == 'Own Goal':
                        player_name = f"{player_name} (own goal)"

                    print(f"      ⚽ {home_score}-{away_score} | {player_name} ({goal_time})")

    # --- SPLIT THE MATCHES INTO SECTIONS ---
    penalty_matches = [m for m in app_data['ongoing'] if m['fixture']['status']['short'] == 'P']
    regular_matches = [m for m in app_data['ongoing'] if m['fixture']['status']['short'] != 'P']

    # 1. SHOOTOUTS IN PROGRESS (shown only if there are any)
    if penalty_matches:
        print(f"\n🚨 SHOOTOUTS IN PROGRESS ({len(penalty_matches)}):")
        for m in penalty_matches:
            draw_match(m)

    # 2. OTHER LIVE MATCHES
    print(f"\n⏳ LIVE THRILLERS ({len(regular_matches)}):")
    for m in regular_matches:
        draw_match(m)

    # 3. UPCOMING MATCHES
    print(f"\n📅 UPCOMING THRILLERS ({len(app_data['upcoming'])}):")
    for m in app_data['upcoming']:
        match_date = datetime.fromisoformat(m['fixture']['date'])
        time_string = match_date.strftime('%H:%M')
        print(f"   ⏰ ({time_string}) {m['teams']['home']['name']} - {m['teams']['away']['name']} ({m['league']['name']})")

    # 4. FINISHED SHOOTOUTS
    if len(app_data['finished_penalties']) > 0:
        print(f"\n✅ FINISHED SHOOTOUTS ({len(app_data['finished_penalties'])}):")

        for m in app_data['finished_penalties']:
            home_team = m['teams']['home']['name']
            away_team = m['teams']['away']['name']

            home_goals = m.get('goals', {}).get('home') or 0
            away_goals = m.get('goals', {}).get('away') or 0

            pen_score = (m.get('score') or {}).get('penalty') or {}
            home_pen = pen_score.get('home') or 0
            away_pen = pen_score.get('away') or 0

            print(f"   🏆 {home_team} - {away_team} ({home_goals}-{away_goals}) | Penalties: {home_pen}-{away_pen}")

def fetch_cup_matches(target_date=None):
    # Use today's date if none is given
    if not target_date:
        target_date = datetime.now().strftime('%Y-%m-%d')

    print(f"\n📅 Fetching and sorting matches for ({target_date})...")

    all_matches_today = call_api(f"date={target_date}&timezone=Europe/Stockholm")
    if all_matches_today is None:
        return False

    knockout_keywords = ['final', 'semi', 'quarter', 'round of', 'play', 'knockout', 'qualify', 'preliminary', 'qualification']

    app_data['upcoming'].clear()
    known_ids = {m['fixture']['id'] for m in app_data['ongoing'] + app_data['finished_penalties']}

    for match in all_matches_today:
        round_info = str(match['league'].get('round', '')).lower()
        status = match['fixture']['status']['short']

        if match['fixture']['id'] in known_ids or not any(keyword in round_info for keyword in knockout_keywords):
            continue

        if status == 'PEN':
            app_data['finished_penalties'].append(match)
        elif status in ['NS', 'TBD', *LIVE_STATUSES] and not is_first_leg(match):
            app_data['upcoming' if status in ['NS', 'TBD'] else 'ongoing'].append(match)

    return True

def notify_about_penalties(live_matches):
    """Alerts for ALL live matches, not only those on the dashboard."""
    followed_ids = {m['fixture']['id'] for m in app_data['ongoing']}

    for match in live_matches:
        m_id = match['fixture']['id']
        status = match['fixture']['status']['short']

        # PEN = already decided. Alert only if we followed the match and missed the start.
        is_shootout = status == 'P' or (status == 'PEN' and m_id in followed_ids)

        if is_shootout and not already_notified(m_id):
            match_name = f"{match['teams']['home']['name']} - {match['teams']['away']['name']}"
            # If the notification fails, try again on the next round
            if trigger_push_notification(match_name):
                save_shootout(match)

        if status == 'PEN':
            save_result(match)

def poll_matches():
    live_matches = call_api('live=all')
    if live_matches is None:
        return  # Keep the matches and try again on the next round

    notify_about_penalties(live_matches)

    upcoming_ids = {m['fixture']['id'] for m in app_data['upcoming']}
    ongoing_ids = {m['fixture']['id'] for m in app_data['ongoing']}
    finished_ids = {m['fixture']['id'] for m in app_data['finished_penalties']}

    # Rebuild the dashboard from the latest response. Matches no longer in it are over.
    app_data['ongoing'].clear()
    for match in live_matches:
        m_id = match['fixture']['id']
        status = match['fixture']['status']['short']

        # Extra time means penalties may follow, even if the calendar missed the match
        is_interesting = m_id in upcoming_ids | ongoing_ids or status in ['ET', 'BT', 'P']

        if status in LIVE_STATUSES and is_interesting:
            app_data['ongoing'].append(match)
        elif status == 'PEN' and m_id in ongoing_ids - finished_ids:
            app_data['finished_penalties'].append(match)

    live_ids = {m['fixture']['id'] for m in live_matches}
    app_data['upcoming'][:] = [m for m in app_data['upcoming'] if m['fixture']['id'] not in live_ids]

def get_current_gear():
    # Default: gear 1 (cruising)
    sleep_time = 60

    for match in app_data['ongoing']:
        status = match['fixture']['status']['short']
        elapsed = match['fixture']['status'].get('elapsed') or 0
        home_goals = match.get('goals', {}).get('home') or 0
        away_goals = match.get('goals', {}).get('away') or 0

        # --- GEAR 3 (top priority): a shootout is in progress ---
        if status == 'P':
            return 15  # Return at once, there is no faster gear

        # --- GEAR 2 (thriller): late in the match and level ---
        if status in ['2H', 'ET'] and home_goals == away_goals:
            if (status == '2H' and elapsed >= 88) or (status == 'ET' and elapsed >= 118):
                sleep_time = 20 # Gear 2, but keep looking for a match that needs gear 3

    return sleep_time

def start_engine():
    if not API_KEY or not NTFY_TOPIC:
        sys.exit('Set API_FOOTBALL_KEY and NTFY_TOPIC first (see README).')

    print("🚀 Starting ElevenMeter...")

    calendar_date = None
    while True:
        # 1. Fetch the day's matches at the start and then once a day
        today = datetime.now().date()
        if today != calendar_date and fetch_cup_matches():
            calendar_date = today

        # 2. Fetch live data, send alerts and update app_data
        poll_matches()

        # 3. Draw the dashboard
        update_live_games()

        current_sleep = get_current_gear()

        gear_level = "GEAR 1" if current_sleep == 60 else ("GEAR 2" if current_sleep == 20 else "GEAR 3 (MAX)")
        print(f"\n⚙️  {gear_level}. Next update in {current_sleep} seconds...")

        time.sleep(current_sleep)

if __name__ == "__main__":
    try:
        if '--stats' in sys.argv:
            print_statistics()
            sys.exit()
        if '--test' in sys.argv:
            sent = NTFY_TOPIC and trigger_push_notification('Test notification from ElevenMeter')
            sys.exit(0 if sent else 'The notification was not sent. Check NTFY_TOPIC and your connection.')
        start_engine()
    except KeyboardInterrupt:
        print('\nStopping.')
