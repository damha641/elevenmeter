"""Pushnotis när en fotbollsmatch, var som helst i världen, går till straffläggning."""
import os
import sys
import time
from datetime import datetime

import requests

# Hemligheter läses från miljön, aldrig från koden (se README)
API_KEY = os.environ.get('API_FOOTBALL_KEY', '')
NTFY_TOPIC = os.environ.get('NTFY_TOPIC', '')
HEADERS = {'x-apisports-key': API_KEY}
TIMEOUT = 15  # sekunder

# Statusar där matchen pågår (P = straffläggning, SUSP/INT = avbruten en stund)
LIVE_STATUSES = ['1H', 'HT', '2H', 'ET', 'BT', 'P', 'SUSP', 'INT', 'LIVE']

notified_matches = set()
problems = []  # Fel sedan förra uppdateringen, visas på tavlan

app_data = {
    'upcoming': [],
    'ongoing': [],
    'finished_penalties': []
}

def report_problem(text):
    # Tavlan suddar terminalen, så felen sparas och ritas upp där
    problems.append(text)

def call_api(query):
    """Svaret från /fixtures som en lista, eller None om anropet misslyckades."""
    try:
        response = requests.get(f'https://v3.football.api-sports.io/fixtures?{query}', headers=HEADERS, timeout=TIMEOUT)
        data = response.json()
    except (requests.RequestException, ValueError) as error:
        report_problem(f"Kunde inte ansluta till API:et: {error}")
        return None

    if data.get('errors') or 'response' not in data:
        report_problem(f"Fel från API-Football: {data.get('errors') or data}")
        return None

    return data['response']

def clear_terminal():
    # Kommandot 'clear' suddar terminalen på Mac/Linux ('cls' används för Windows)
    os.system('clear' if os.name == 'posix' else 'cls')

def is_first_leg(match):
    home_id = match['teams']['home']['id']
    away_id = match['teams']['away']['id']
    league_id = match['league']['id']
    season = match['league']['season']
    match_timestamp = match['fixture']['timestamp']

    all_team_matches = call_api(f"league={league_id}&season={season}&team={home_id}")
    if all_team_matches is None:
        return False  # Vid fel: behåll matchen för säkerhets skull

    # Tiderna för de matcher där de möter just dagens motståndare
    head_to_head = [
        m['fixture']['timestamp'] for m in all_team_matches
        if {m['teams']['home']['id'], m['teams']['away']['id']} == {home_id, away_id}
    ]

    # Om de bara möts en gång (t.ex. en final) är det inte ett first leg.
    return len(head_to_head) >= 2 and match_timestamp == min(head_to_head)

def trigger_push_notification(match_name):
    """Skickar notisen. Svarar True om den kom fram till ntfy."""
    try:
        response = requests.post(f"https://ntfy.sh/{NTFY_TOPIC}",
            timeout=TIMEOUT,
            data=match_name.encode('utf-8'),
            headers={
                "Title": "PENALTIES",
                "Priority": "high",  # 'high' gör att den låter och syns tydligt
                "Tags": "soccer" # Lägger till snygga emojis i mobilen
            }
        )
        response.raise_for_status()
    except requests.RequestException as error:
        report_problem(f"Kunde inte skicka push-notis: {error}")
        return False
    return True

def update_live_games():
    clear_terminal() # 1. Sudda hela tavlan

    current_time = datetime.now().strftime('%H:%M:%S')
    print(f"[{current_time}] 🔍 Övervakar live-matcher...")
    print('\n📊 --- ELEVENMETER LIVE DASHBOARD ---')

    for problem in problems:
        print(f"⚠️  {problem}")
    problems.clear()

    # --- HJÄLPARFUNKTION: Ritar upp EN match och dess händelser ---
    def draw_match(m):
        home_goals = m.get('goals', {}).get('home') or 0
        away_goals = m.get('goals', {}).get('away') or 0
        status = m['fixture']['status']['short']
        elapsed = m['fixture']['status'].get('elapsed') or 0
        extra_time = m['fixture']['status'].get('extra')

        # Sätt rätt tid eller text
        if status == 'HT':
            time_display = 'HALF TIME'
        elif status == 'P':
            time_display = 'PENALTIES' # Snygg detalj istället för 120'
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
                        print(f"      ❌ STRAFFAR | {player_name} (Miss!)")
                    else:
                        print(f"      ✅ STRAFFAR | {player_name}")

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
                        player_name = f"{player_name} (Självmål)"

                    print(f"      ⚽ {home_score}-{away_score} | {player_name} ({goal_time})")

    # --- SORTERA MATCHERNA VISUELLT ---
    penalty_matches = [m for m in app_data['ongoing'] if m['fixture']['status']['short'] == 'P']
    regular_matches = [m for m in app_data['ongoing'] if m['fixture']['status']['short'] != 'P']

    # 1. RITA UPP STRAFFAR (Visas bara om det finns några)
    if penalty_matches:
        print(f"\n🚨 PÅGÅENDE STRAFFAR ({len(penalty_matches)}):")
        for m in penalty_matches:
            draw_match(m)

    # 2. RITA UPP VANLIGA LIVE-RYSARE
    print(f"\n⏳ PÅGÅENDE RYSARE ({len(regular_matches)}):")
    for m in regular_matches:
        draw_match(m)

    # 3. RITA UPP KOMMANDE MATCHER
    print(f"\n📅 KOMMANDE RYSARE ({len(app_data['upcoming'])}):")
    for m in app_data['upcoming']:
        match_date = datetime.fromisoformat(m['fixture']['date'])
        time_string = match_date.strftime('%H:%M')
        print(f"   ⏰ ({time_string}) {m['teams']['home']['name']} - {m['teams']['away']['name']} ({m['league']['name']})")

    # 4. RITA UPP AVSLUTADE STRAFFDRAMAN
    if len(app_data['finished_penalties']) > 0:
        print(f"\n✅ AVSLUTADE STRAFFDRAMAN ({len(app_data['finished_penalties'])}):")

        for m in app_data['finished_penalties']:
            home_team = m['teams']['home']['name']
            away_team = m['teams']['away']['name']

            home_goals = m.get('goals', {}).get('home') or 0
            away_goals = m.get('goals', {}).get('away') or 0

            pen_score = (m.get('score') or {}).get('penalty') or {}
            home_pen = pen_score.get('home') or 0
            away_pen = pen_score.get('away') or 0

            print(f"   🏆 {home_team} - {away_team} ({home_goals}-{away_goals}) | Straffar: {home_pen}-{away_pen}")

def fetch_cup_matches(target_date=None):
    # Räkna ut dagens datum om inget anges
    if not target_date:
        target_date = datetime.now().strftime('%Y-%m-%d')

    print(f"\n📅 Hämtar och sorterar data för ({target_date})...")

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
    """Larmar för ALLA live-matcher, inte bara dem på tavlan."""
    followed_ids = {m['fixture']['id'] for m in app_data['ongoing']}

    for match in live_matches:
        m_id = match['fixture']['id']
        status = match['fixture']['status']['short']

        # PEN = redan avgjord. Larma bara om vi följde matchen och missade själva starten.
        is_shootout = status == 'P' or (status == 'PEN' and m_id in followed_ids)

        if is_shootout and m_id not in notified_matches:
            match_name = f"{match['teams']['home']['name']} - {match['teams']['away']['name']}"
            # Misslyckas notisen försöker vi igen nästa varv
            if trigger_push_notification(match_name):
                notified_matches.add(m_id)

def poll_matches():
    live_matches = call_api('live=all')
    if live_matches is None:
        return  # Behåll matcherna och försök igen nästa varv

    notify_about_penalties(live_matches)

    upcoming_ids = {m['fixture']['id'] for m in app_data['upcoming']}
    ongoing_ids = {m['fixture']['id'] for m in app_data['ongoing']}
    finished_ids = {m['fixture']['id'] for m in app_data['finished_penalties']}

    # Bygg om tavlan från det senaste svaret. Matcher som inte är med längre är slut.
    app_data['ongoing'].clear()
    for match in live_matches:
        m_id = match['fixture']['id']
        status = match['fixture']['status']['short']

        # Förlängning betyder att straffar kan komma, även om kalendern missade matchen
        is_interesting = m_id in upcoming_ids | ongoing_ids or status in ['ET', 'BT', 'P']

        if status in LIVE_STATUSES and is_interesting:
            app_data['ongoing'].append(match)
        elif status == 'PEN' and m_id in ongoing_ids - finished_ids:
            app_data['finished_penalties'].append(match)

    live_ids = {m['fixture']['id'] for m in live_matches}
    app_data['upcoming'][:] = [m for m in app_data['upcoming'] if m['fixture']['id'] not in live_ids]

def get_current_gear():
    # Standard: Växel 1 (Cruising)
    sleep_time = 60

    for match in app_data['ongoing']:
        status = match['fixture']['status']['short']
        elapsed = match['fixture']['status'].get('elapsed') or 0
        home_goals = match.get('goals', {}).get('home') or 0
        away_goals = match.get('goals', {}).get('away') or 0

        # --- VÄXEL 3 (Högsta prioritet): Straffläggning pågår! ---
        if status == 'P':
            return 15  # Returnera direkt, vi kan inte köra snabbare än så här

        # --- VÄXEL 2 (Rysare): Sent i matchen och oavgjort! ---
        if status in ['2H', 'ET'] and home_goals == away_goals:
            if (status == '2H' and elapsed >= 88) or (status == 'ET' and elapsed >= 118):
                sleep_time = 20 # Vi lägger i växel 2, men fortsätter kolla om någon match kräver växel 3

    return sleep_time

def start_engine():
    if not API_KEY or not NTFY_TOPIC:
        sys.exit('Sätt API_FOOTBALL_KEY och NTFY_TOPIC först (se README).')

    print("🚀 Startar ElevenMeter...")

    calendar_date = None
    while True:
        # 1. Hämta dagens matcher vid start och sedan en gång per dygn
        today = datetime.now().date()
        if today != calendar_date and fetch_cup_matches():
            calendar_date = today

        # 2. Hämta live-data, larma och uppdatera vår lokala 'app_data'-låda
        poll_matches()

        # 3. Rita upp den nyligen uppdaterade lådan på skärmen
        update_live_games()

        current_sleep = get_current_gear()

        gear_level = "VÄXEL 1" if current_sleep == 60 else ("VÄXEL 2" if current_sleep == 20 else "VÄXEL 3 (MAX)")
        print(f"\n⚙️  {gear_level} ilagd. Nästa uppdatering om {current_sleep} sekunder...")

        time.sleep(current_sleep)

if __name__ == "__main__":
    try:
        if '--test' in sys.argv:
            sent = NTFY_TOPIC and trigger_push_notification('Testnotis från ElevenMeter')
            sys.exit(0 if sent else 'Notisen skickades inte. Kontrollera NTFY_TOPIC och nätet.')
        start_engine()
    except KeyboardInterrupt:
        print('\nAvslutar.')
