# ElevenMeter

**Get a push notification on your phone when any football match in the
world goes to a penalty shootout.**

`Python` · `REST API` · `SQL (SQLite)` · `Real-time polling` · `Push notifications`

## The idea

A penalty shootout is the most exciting part of a football match, but you
rarely know that one is happening. The original idea was an app that starts
streaming the match the moment a shootout begins.

There was one small problem: streaming live football needs broadcasting
rights, which cost millions, and billions for the biggest leagues. That was
slightly over budget for a student project. So I built the part I could
afford: knowing when a shootout starts, in any match in the world, and
sending a notification in time to find a screen.

## The tricky part

The API does not say which matches can end in a shootout. League games and
first legs of two-legged ties never do, so ElevenMeter works it out from the
round name and, for two-legged ties, the kick-off dates.

## How it works

1. **Watches every live match.** One request to
   [API-Football](https://www.api-football.com/) returns all matches being
   played right now, in every league and cup the service covers live.
2. **Sends one notification per shootout** through [ntfy](https://ntfy.sh/).
   If the notification fails, it tries again.
3. **Saves API requests.** Each request counts against the paid plan, so it
   asks every 60 seconds normally, every 20 when a match is level near the
   end and every 15 during a shootout: up to 75% fewer requests.
4. **Remembers every shootout in a SQLite database**, so a restart never
   sends the same notification twice. The final score is saved when the
   shootout is over.
5. **Shows the matches to look out for.** A dashboard in the terminal lists
   the day's knockout matches with scores, goals and penalties.

<img src="docs/dashboard.png" alt="The ElevenMeter dashboard in the terminal during a penalty shootout" width="340">

*The dashboard during a penalty shootout.*

## Run it

You need Python 3, an API-Football key and the ntfy app, subscribed to a
topic name of your own that is hard to guess.

```
pip install -r requirements.txt
export API_FOOTBALL_KEY="your key"
export NTFY_TOPIC="your topic"
python elevenmeter.py --test   # sends a test notification
python elevenmeter.py
```

To see what it has saved, such as the leagues with the most shootouts and
how often the home team wins:

```
python elevenmeter.py --stats
```

Without a key, you can replay the 2022 World Cup final in the terminal:

```
python simulator.py
```

## Tests

```
python -m unittest
```

The tests use no network. They check, among other things, that a shootout
gives exactly one notification, also after a restart, that a failed one is
sent again and that no match is lost when a request fails.

## Limits

- It can only see matches that API-Football covers live.
- One request a minute is about 1,440 a day, so check that your API plan
  allows it.
- The program has to be running to send notifications.
