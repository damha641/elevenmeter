"""Pushnotiser när en fotbollsmatch går till straffläggning."""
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

notified_matches = []

app_data = {
    'upcoming': [],
    'ongoing': [],
    'finished_penalties': []
}

def fetch_live_matches_from_api():
    """Alla matcher som spelas just nu, eller None om anropet misslyckades."""
    url = 'https://v3.football.api-sports.io/fixtures?live=all'

    try:
        response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        data = response.json()
    except Exception as error:
        print(f"Kunde inte ansluta till API:et: {error}")
        return None

    if data.get('errors'):
        print("❌ FEL FRÅN API-FOOTBALL:", data['errors'])
        return None

    return data.get('response', [])

def clear_terminal():
    # Kommandot 'clear' suddar terminalen på Mac/Linux ('cls' används för Windows)
    os.system('clear' if os.name == 'posix' else 'cls')

def is_first_leg(match):
    home_id = match['teams']['home']['id']
    away_id = match['teams']['away']['id']
    league_id = match['league']['id']
    season = match['league']['season']
    match_timestamp = match['fixture']['timestamp']

    url = f"https://v3.football.api-sports.io/fixtures?league={league_id}&season={season}&team={home_id}"

    try:
        response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        all_team_matches = response.json().get('response', [])

        # Hitta de matcher där de möter just dagens motståndare
        head_to_head = [
            m for m in all_team_matches
            if (m['teams']['home']['id'] == home_id and m['teams']['away']['id'] == away_id) or
               (m['teams']['home']['id'] == away_id and m['teams']['away']['id'] == home_id)
        ]

        # Om de bara möts en gång (t.ex. en final) är det inte ett first leg.
        if len(head_to_head) < 2:
            return False

        # Sortera dubbelmötet i tidsordning (äldst först)
        head_to_head.sort(key=lambda x: x['fixture']['timestamp'])

        # Hämta tiden för den absolut första matchen
        first_match_timestamp = head_to_head[0]['fixture']['timestamp']

        # Om dagens match-tid är samma som den första matchens tid -> First Leg.
        if match_timestamp == first_match_timestamp:
            return True # ❌ Kasta matchen
        else:
            return False # ✅ Returmöte!

    except Exception as error:
        print(f"Fel vid First Leg-koll: {error}")
        return False

def trigger_push_notification(match_name, status):
    print(f"\n📱 🚨 SKICKAR LARM TILL MOBILEN: {match_name} har gått till straffar!")

    url = f"https://ntfy.sh/{NTFY_TOPIC}"
    message = f"{match_name}"

    try:
        requests.post(url,
            timeout=TIMEOUT,
            data=message.encode('utf-8'),
            headers={
                "Title": "PENALTIES",
                "Priority": "high",  # 'high' gör att den låter och syns tydligt
                "Tags": "soccer" # Lägger till snygga emojis i mobilen
            }
        )
    except Exception as e:
        print(f"Kunde inte skicka push-notis: {e}")

def update_live_games():
    clear_terminal() # 1. Sudda hela tavlan

    current_time = datetime.now().strftime('%H:%M:%S')
    print(f"[{current_time}] 🔍 Övervakar live-matcher...")
    print('\n📊 --- ELEVENMETER LIVE DASHBOARD ---')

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

            pen_score = m.get('score', {}).get('penalty', {})
            home_pen = pen_score.get('home') or 0
            away_pen = pen_score.get('away') or 0

            print(f"   🏆 {home_team} - {away_team} ({home_goals}-{away_goals}) | Straffar: {home_pen}-{away_pen}")

def fetch_cup_matches(target_date=None):
    # Räkna ut dagens datum om inget anges
    if not target_date:
        target_date = datetime.now().strftime('%Y-%m-%d')

    print(f"\n📅 Hämtar och sorterar data för ({target_date})...")

    url = f"https://v3.football.api-sports.io/fixtures?date={target_date}&timezone=Europe/Stockholm"

    try:
        response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        all_matches_today = response.json().get('response', [])

        knockout_keywords = ['final', 'semi', 'quarter', 'round of 16', 'round of 32', 'play', 'knockout', 'qualify', 'preliminary', 'qualification']

        valid_cup_matches = []

        # 1. Filtrera fram alla slutspelsmatcher
        for match in all_matches_today:
            round_info = str(match['league'].get('round', '')).lower()
            match_type = match['league'].get('type', '')

            is_knockout_round = any(keyword in round_info for keyword in knockout_keywords)
            is_cup = (match_type == 'Cup' and 'group' not in round_info)

            if is_knockout_round or is_cup:

                if not is_first_leg(match):
                    valid_cup_matches.append(match)


        # 2. Sortera matcherna
        for match in valid_cup_matches:
            status = match['fixture']['status']['short']

            pen_score_home = None
            if match.get('score') and match['score'].get('penalty'):
                pen_score_home = match['score']['penalty']['home']

            if status in ['NS', 'TBD']:
                app_data['upcoming'].append(match)
            elif status in ['1H', 'HT', '2H', 'ET', 'BT', 'P', 'LIVE']:
                app_data['ongoing'].append(match)
            elif status == 'PEN' and pen_score_home is not None:
                app_data['finished_penalties'].append(match)

        return app_data

    except Exception as error:
        print(f"Kunde inte hämta dagens matcher: {error}")

def poll_matches():
    try:
        live_matches = fetch_live_matches_from_api()
        if live_matches is None:
            return  # Behåll matcherna och försök igen nästa varv

        # Vi gör en smart liten ordbok av live-matcherna för att snabbt kunna slå upp dem
        live_ids = {m['fixture']['id']: m for m in live_matches}

        # 1. KOLLA KOMMANDE MATCHER: Har någon börjat?
        # Vi loopar igenom en kopia ([:]) för att kunna radera i originalet säkert
        for match in app_data['upcoming'][:]:
            m_id = match['fixture']['id']
            if m_id in live_ids:
                app_data['upcoming'].remove(match) # Ta bort från kommande
                app_data['ongoing'].append(live_ids[m_id]) # Lägg in i pågående!

        # 2. UPPDATERA ELLER STÄDA BORT PÅGÅENDE MATCHER
        # VIKTIGT: Vi loopar igenom en kopia ([:]) för att kunna radera säkert
        for match in app_data['ongoing'][:]:
            m_id = match['fixture']['id']

            # Finns matchen fortfarande kvar i API:ets live-lista?
            if m_id in live_ids:
                latest_data = live_ids[m_id]
                status = latest_data['fixture']['status']['short']

                # KONTROLL 1: Har domaren blåst av matchen? (FT, AET, AWD eller Avslutade Straffar)
                if status in ['FT', 'AET', 'AWD', 'PEN']:

                    # --- NYTT: Fånga upp straffläggningar innan vi raderar matchen ---
                    if status == 'PEN':
                        # Kolla så vi inte råkar lägga till samma match två gånger
                        if not any(saved_m['fixture']['id'] == m_id for saved_m in app_data['finished_penalties']):
                            app_data['finished_penalties'].append(latest_data)

                    app_data['ongoing'].remove(match) # Kasta ut den från live-lådan!
                else:
                    # Matchen lever fortfarande! Vi uppdaterar poängen och klockan.
                    index = app_data['ongoing'].index(match)
                    app_data['ongoing'][index] = latest_data

                    # --- Larm vid straffar

                    match_name = f"{latest_data['teams']['home']['name']} - {latest_data['teams']['away']['name']}"

                    if status == 'P' and m_id not in notified_matches:
                        trigger_push_notification(match_name, status)
                        notified_matches.append(m_id)


            else:
                # KONTROLL 2: Matchen är helt borta från API:ets live-feed. Den är garanterat slut.
                app_data['ongoing'].remove(match)

    except Exception as error:
        print(f"Ett fel uppstod i poll_matches: {error}")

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

    # Kör din kalenderuppdatering EN gång vid start
    fetch_cup_matches()

    print("\n🔍 Övervakar nu live-matcher...")
    while True:
        # 1. Hämta live-data och uppdatera vår lokala 'app_data'-låda
        poll_matches()

        # 2. Rita upp den nyligen uppdaterade lådan på skärmen
        update_live_games()

        current_sleep = get_current_gear()

        gear_level = "VÄXEL 1" if current_sleep == 60 else ("VÄXEL 2" if current_sleep == 20 else "VÄXEL 3 (MAX)")
        print(f"\n⚙️  {gear_level} ilagd. Nästa uppdatering om {current_sleep} sekunder...")

        time.sleep(current_sleep)

if __name__ == "__main__":
    start_engine()
