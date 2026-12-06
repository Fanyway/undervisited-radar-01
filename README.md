# Undervisited Radar — Roblox Breakout Forecaster

`main.py` reads one snapshot of Roblox games (total visits, favorites,
average session length, days since release, and 14 days of daily visits)
and writes a ranked list of at most 10 game ids it expects to pass 100,000
total visits within the 30 days after the snapshot.

How it works:

- Each eligible game (under 25,000 visits) gets a robust log-linear fit of
  its daily visits, with one-day spikes rejected so a single viral day
  cannot inflate the forecast.
- Games are grouped into archetypes (steady growers, new launches, single
  day of history, flat or fading games) and each archetype gets its own
  expected 30-day multiplier on the fitted level, calibrated on the
  practice snapshots.
- Favorites share and session length adjust the forecast as staying-power
  signals, and games are ranked by projected total visits relative to the
  100,000 target.
- The week itself is classified from platform-wide drift: in a week where
  nothing is breaking out the answer is an empty list; quiet weeks take
  few picks, viral weeks take up to 10.

Run: `python3 main.py` reads `/input/<id>.in` and writes
`/output/<id>.out` (or stdin to stdout when those paths are absent).
Standard library only, deterministic, and fast.

https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg
https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Fanyway/undervisited-radar-01/rank.svg
https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Fanyway/undervisited-radar-01/reward.svg
