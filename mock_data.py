# mock_data.py
# Vår låtsas-databas med VM-finalen 2022

match_events = [
    {"time": {"elapsed": 23, "extra": None}, "team": {"id": 26}, "player": {"name": "L. Messi"}, "type": "Goal", "detail": "Penalty", "comments": None},
    {"time": {"elapsed": 36, "extra": None}, "team": {"id": 26}, "player": {"name": "Á. Di María"}, "type": "Goal", "detail": "Normal Goal", "comments": None},
    {"time": {"elapsed": 80, "extra": None}, "team": {"id": 2}, "player": {"name": "K. Mbappé"}, "type": "Goal", "detail": "Penalty", "comments": None},
    {"time": {"elapsed": 81, "extra": None}, "team": {"id": 2}, "player": {"name": "K. Mbappé"}, "type": "Goal", "detail": "Normal Goal", "comments": None},
    {"time": {"elapsed": 108, "extra": None}, "team": {"id": 26}, "player": {"name": "L. Messi"}, "type": "Goal", "detail": "Normal Goal", "comments": None},
    {"time": {"elapsed": 118, "extra": None}, "team": {"id": 2}, "player": {"name": "K. Mbappé"}, "type": "Goal", "detail": "Penalty", "comments": None},

    # STRAFFLÄGGNINGEN (Alla får "elapsed: 121" i vår simulator för att de ska ske i slutet)
    {"time": {"elapsed": 121, "extra": None}, "team": {"id": 2}, "player": {"name": "K. Mbappé"}, "type": "Goal", "detail": "Penalty", "comments": "Penalty Shootout"},
    {"time": {"elapsed": 121, "extra": None}, "team": {"id": 26}, "player": {"name": "L. Messi"}, "type": "Goal", "detail": "Penalty", "comments": "Penalty Shootout"},
    {"time": {"elapsed": 121, "extra": None}, "team": {"id": 2}, "player": {"name": "K. Coman"}, "type": "Goal", "detail": "Missed Penalty", "comments": "Penalty Shootout"},
    {"time": {"elapsed": 121, "extra": None}, "team": {"id": 26}, "player": {"name": "P. Dybala"}, "type": "Goal", "detail": "Penalty", "comments": "Penalty Shootout"},
    {"time": {"elapsed": 121, "extra": None}, "team": {"id": 2}, "player": {"name": "A. Tchouaméni"}, "type": "Goal", "detail": "Missed Penalty", "comments": "Penalty Shootout"},
    {"time": {"elapsed": 121, "extra": None}, "team": {"id": 26}, "player": {"name": "L. Paredes"}, "type": "Goal", "detail": "Penalty", "comments": "Penalty Shootout"},
    {"time": {"elapsed": 121, "extra": None}, "team": {"id": 2}, "player": {"name": "R. Kolo Muani"}, "type": "Goal", "detail": "Penalty", "comments": "Penalty Shootout"},
    {"time": {"elapsed": 121, "extra": None}, "team": {"id": 26}, "player": {"name": "G. Montiel"}, "type": "Goal", "detail": "Penalty", "comments": "Penalty Shootout"}
]
