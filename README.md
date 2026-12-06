# Undervisited Radar — Rank the Next Roblox Breakout

A forecaster for the make.fun bounty "Undervisited Radar: Rank the Next
Roblox Breakout". Given a snapshot of Roblox games (total visits, favorites,
session length, days since release, 14 daily visit counts), it ranks the
eligible games (under 25,000 visits) most likely to pass 100,000 total
visits within the 30 days after the snapshot.

## How it works

- **Robust log-linear fit** of each game's daily visits, dropping days that
  sit far above the fitted trend, so one-day spikes cannot inflate the
  forecast.
- **30-day projection** from the fitted level and slope, ranked by projected
  visits divided by the visits still needed to reach 100,000, with small
  adjustments for favorites share and session length (staying power).
- **Very young games** (1–2 days of history) are scored from their last day
  with a small prior: most fade, a few launch explosively.
- **Week detection** from the platform-wide drift (all games, last 3 days vs
  first 3 days): a drift below 1.10 means a no-breakout week, answered with
  an empty list. Otherwise the number of picks follows how many games clear
  a strong-score bar, with 10 picks when many do (viral week).

## Usage

The program reads one snapshot from `/input/<id>.in` and writes its answer
to `/output/<id>.out` (falling back to stdin/stdout when those paths are
absent). Python 3.13, standard library only, deterministic.

## Badges

https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg
https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Fanyway/undervisited-radar-01/rank.svg
https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Fanyway/undervisited-radar-01/reward.svg
