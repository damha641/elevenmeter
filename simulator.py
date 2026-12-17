# simulator.py
import os
import time

from mock_data import match_events  # Importerar vårt manus!


def clear_terminal():
    os.system('clear' if os.name == 'posix' else 'cls')

def run_time_machine():
    print("🚀 Laddar Tidsmaskinen: Argentina - Frankrike (VM-Final 2022)...")
    time.sleep(3)

    simulated_minute = 0
    status = "1H"

    # Loopen körs tills straffarna är slagna (minut 122)
    while simulated_minute <= 125:
        clear_terminal()

        # 1. Ställ in rätt match-status baserat på vår låtsasklocka
        if 45 < simulated_minute <= 90:
            status = "2H"
        elif 90 < simulated_minute <= 120:
            status = "ET"
        elif simulated_minute > 120:
            status = "PEN"

        # 2. Välj bara ut de händelser som har skett fram till just DENNA minut
        visible_events = [e for e in match_events if e['time']['elapsed'] <= simulated_minute]

        # 3. Räkna ut resultatet dynamiskt baserat på det vi ser just nu
        home_goals = 0
        away_goals = 0

        for event in visible_events:
            # Vi räknar bara vanliga mål (inte straffläggningen) till huvudresultatet
            is_shootout = 'Penalty Shootout' in str(event.get('comments', ''))
            if event['type'] == 'Goal' and event['detail'] != 'Missed Penalty' and not is_shootout:
                if event['team']['id'] == 26:
                    home_goals += 1
                else:
                    away_goals += 1

        # 4. Rita upp vår Dashboard (Exakt samma logik som din riktiga app)
        print('\n📊 --- ELEVENMETER TIME MACHINE ---')
        print(f"[{simulated_minute}'] ⏱️ Tidsmaskinen snurrar (Spolar 4 minuter/sekund)\n")

        print("⏳ PÅGÅENDE RYSARE (1):")

        # Om matchen gått till straffar, visa en extra varning!
        if status == "PEN":
            print("   🚨 STRAFFLÄGGNING PÅGÅR! (Växel 3 är ilagd) 🚨")

        print(f"   🔥 Argentina - France (Status: {status}) ({home_goals}-{away_goals}) {simulated_minute}'")

        # 5. Skriv ut målskyttarna (om det finns några än)
        if visible_events:
            display_home = 0
            display_away = 0
            for event in visible_events:
                player = event['player']['name']
                minute = event['time']['elapsed']
                is_shootout = 'Penalty Shootout' in str(event.get('comments', ''))

                # Hantera straffläggningen separat med snygga ikoner
                if is_shootout:
                    if event['detail'] == 'Missed Penalty':
                        print(f"      ❌ STRAFFAR | {player} (Miss!)")
                    else:
                        print(f"      ✅ STRAFFAR | {player}")

                # Vanliga mål under matchen
                elif event['type'] == 'Goal':
                    if event['team']['id'] == 26:
                        display_home += 1
                    else:
                        display_away += 1
                    print(f"      ⚽ {display_home}-{display_away} | {player} ({minute}')")

        # --- Tidsmaskinens motor ---
        # Spola fram 4 minuter i fotbollsmatchen...
        simulated_minute += 4
        # ...genom att bara vänta 1 sekund i verkligheten
        time.sleep(1.5)

    print("\n🏁 MATCHEN ÄR SLUT! Argentina vinner VM-Guld!\n")

if __name__ == "__main__":
    run_time_machine()
