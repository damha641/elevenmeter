# ElevenMeter

**Get a push notification on your phone when a football match goes to a
penalty shootout.**

`Python` · `REST API` · `Real-time polling` · `Push notifications`

## How it works

1. **Finds the matches that matter.** It fetches the day's fixtures from
   [API-Football](https://www.api-football.com/) and keeps cup and knockout
   matches. The first leg of a two-legged tie is left out, since it cannot
   end in a shootout.
2. **Follows them live.** A dashboard in the terminal shows scores, goals
   and penalties.
3. **Checks more often when it matters.** Every 60 seconds normally, every
   20 seconds when a match is level near the end, and every 15 seconds
   during a shootout. This saves API calls.
4. **Sends one notification per shootout** through [ntfy](https://ntfy.sh/).

## Run it

You need Python 3, an API-Football key and the ntfy app, subscribed to a
topic name of your own that is hard to guess.

```
pip install -r requirements.txt
export API_FOOTBALL_KEY="your key"
export NTFY_TOPIC="your topic"
python elevenmeter.py
```

Without a key, you can replay the 2022 World Cup final in the terminal:

```
python simulator.py
```

## Tests

```
python -m unittest
```

The tests use no network. They check that a shootout gives exactly one
notification, that first legs are left out and that the polling speeds up.

## Limits

It follows the matches found when it starts, so restart it each day. The
interface is the terminal, in Swedish.
