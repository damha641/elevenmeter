"""Replays the 2022 World Cup final in the terminal, without an API key."""
import os
import time

from mock_data import match_events  # The script of the match


def clear_terminal():
    os.system('clear' if os.name == 'posix' else 'cls')

def run_time_machine():
    print("🚀 Loading the time machine: Argentina - France (2022 World Cup final)...")
    time.sleep(3)

    simulated_minute = 0
    status = "1H"

    # Runs until the penalties have been taken
    while simulated_minute <= 125:
        clear_terminal()

        # 1. Set the match status from the simulated clock
        if 45 < simulated_minute <= 90:
            status = "2H"
        elif 90 < simulated_minute <= 120:
            status = "ET"
        elif simulated_minute > 120:
            status = "P"

        # 2. Keep only the events up to THIS minute
        visible_events = [e for e in match_events if e['time']['elapsed'] <= simulated_minute]

        # 3. Work out the score from the visible events
        home_goals = 0
        away_goals = 0

        for event in visible_events:
            # Shootout penalties do not count towards the score
            is_shootout = 'Penalty Shootout' in str(event.get('comments', ''))
            if event['type'] == 'Goal' and event['detail'] != 'Missed Penalty' and not is_shootout:
                if event['team']['id'] == 26:
                    home_goals += 1
                else:
                    away_goals += 1

        # 4. Draw a dashboard like the one in elevenmeter.py
        print('\n📊 --- ELEVENMETER TIME MACHINE ---')
        print(f"[{simulated_minute}'] ⏱️ Time machine running (4 match minutes every 1.5 seconds)\n")

        print("⏳ LIVE THRILLERS (1):")

        # Show an extra warning during the shootout
        if status == "P":
            print("   🚨 PENALTY SHOOTOUT IN PROGRESS! (Gear 3) 🚨")

        print(f"   🔥 Argentina - France (Status: {status}) ({home_goals}-{away_goals}) {simulated_minute}'")

        # 5. List the goalscorers, if there are any yet
        if visible_events:
            display_home = 0
            display_away = 0
            for event in visible_events:
                player = event['player']['name']
                minute = event['time']['elapsed']
                is_shootout = 'Penalty Shootout' in str(event.get('comments', ''))

                # Shootout penalties get their own icons
                if is_shootout:
                    if event['detail'] == 'Missed Penalty':
                        print(f"      ❌ PENALTY | {player} (missed)")
                    else:
                        print(f"      ✅ PENALTY | {player}")

                # Goals during the match
                elif event['type'] == 'Goal':
                    if event['team']['id'] == 26:
                        display_home += 1
                    else:
                        display_away += 1
                    print(f"      ⚽ {display_home}-{display_away} | {player} ({minute}')")

        # Move the match forward 4 minutes...
        simulated_minute += 4
        # ...for every 1.5 real seconds
        time.sleep(1.5)

    print("\n🏁 FULL TIME! Argentina win the World Cup!\n")

if __name__ == "__main__":
    run_time_machine()
