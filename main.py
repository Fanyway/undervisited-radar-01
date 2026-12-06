"""Undervisited Radar: rank the Roblox games most likely to reach 100,000
total visits within 30 days after the snapshot.

Reads one snapshot from /input/<id>.in and writes {"ranked": [...]} to
/output/<id>.out (falls back to stdin/stdout when those paths are absent).
Standard library only. Deterministic.

Method (calibrated on the 12 public practice snapshots):
- Robust log-linear fit of each game's daily visits, dropping days that sit
  far above the fitted trend, so one-day spikes cannot inflate the forecast.
- Project the next 30 days from the fitted level and slope, then rank by
  projected visits / visits still needed to reach 100,000, with small
  adjustments for favorites share and session length (staying power).
- Very young games (1-2 days of history) are scored from their last day
  with a small prior: most of them fade, a few launch explosively.
- Week kind is read from the platform-wide drift (all games, last 3 days
  vs first 3 days): drift below 1.10 means a no-breakout week, answered
  with an empty list. Otherwise the number of picks follows how many
  games clear a strong-score bar, with 10 picks when many do (viral week).
"""

import json
import math
import os
import sys

SLOPE_CAP = 0.22
SLOPE_FLOOR = -0.02
GROW_K = 12.0
YOUNG_SLOPE = 0.05
YOUNG_PRIOR = 0.3
SPIKE_LOG = 0.7
DRIFT_EMPTY = 1.10
STRONG_SCORE = 0.8
MIN_SCORE = 0.35


def robust_fit(daily):
    """Log-linear fit of nonzero days, dropping spike days above the trend.

    Returns (log level at the last day, slope per day).
    """
    pts = [(i, math.log(v)) for i, v in enumerate(daily) if v > 0]
    if not pts:
        return 0.0, 0.0
    for _ in range(2):
        n = len(pts)
        mx = sum(p[0] for p in pts) / n
        my = sum(p[1] for p in pts) / n
        den = sum((x - mx) ** 2 for x, _ in pts)
        s = sum((x - mx) * (y - my) for x, y in pts) / den if den else 0.0
        a = my - s * mx
        keep = [(x, y) for x, y in pts if y - (a + s * x) <= SPIKE_LOG]
        if len(keep) == len(pts) or len(keep) < 2:
            break
        pts = keep
    n = len(pts)
    mx = sum(p[0] for p in pts) / n
    my = sum(p[1] for p in pts) / n
    den = sum((x - mx) ** 2 for x, _ in pts)
    s = sum((x - mx) * (y - my) for x, y in pts) / den if den else 0.0
    a = my - s * mx
    return a + s * (len(daily) - 1), s


def game_score(game):
    """Projected 30-day visits divided by visits still needed for 100k."""
    daily = game["daily_visits"]
    nz = sum(1 for v in daily if v > 0)
    if nz == 0:
        return 0.0
    fav_share = game["favorites"] / max(1, game["visits"])
    if nz <= 2:
        level = float(daily[-1])
        slope = YOUNG_SLOPE
        prior = YOUNG_PRIOR
    else:
        log_level, slope = robust_fit(daily)
        level = math.exp(log_level)
        prior = 1.0
    slope = max(SLOPE_FLOOR, min(SLOPE_CAP, slope))
    if nz == 3 and game["days_since_release"] <= 3 and level >= 600 and fav_share >= 0.08:
        # 3-day-old launch at a high level with strong favorites: a 3-day
        # declining fit is noise, not a verdict - assume launch growth.
        slope = SLOPE_CAP
    projected = level * 30.0 * (1.0 + GROW_K * slope) * prior
    session = game["avg_session_min"]
    quality = 1.0 + 0.5 * (fav_share - 0.05) + 0.015 * (session - 15.0)
    quality = max(0.7, min(1.3, quality))
    need = 100000 - game["visits"]
    return projected * quality / max(1, need)


def rank(snapshot):
    games = snapshot["games"]
    drift_num = sum(sum(g["daily_visits"][-3:]) for g in games)
    drift_den = sum(sum(g["daily_visits"][:3]) for g in games)
    drift = drift_num / max(1, drift_den)
    if drift < DRIFT_EMPTY:
        return []
    scored = sorted(
        ((game_score(g), g["id"]) for g in games if g["visits"] < 25000),
        reverse=True,
    )
    strong = sum(1 for s, _ in scored if s >= STRONG_SCORE)
    if strong >= 6:
        count = 10
    else:
        count = max(3, min(10, strong))
    return [gid for s, gid in scored[:count] if s > MIN_SCORE]


def main():
    in_path = None
    out_path = None
    if os.path.isdir("/input"):
        ins = sorted(f for f in os.listdir("/input") if f.endswith(".in"))
        if ins:
            in_path = os.path.join("/input", ins[0])
            stem = ins[0][:-3]
            if os.path.isdir("/output"):
                out_path = os.path.join("/output", stem + ".out")
    if in_path:
        with open(in_path, "r", encoding="utf-8") as fh:
            snapshot = json.load(fh)
    else:
        snapshot = json.load(sys.stdin)
    answer = {"ranked": rank(snapshot)}
    text = json.dumps(answer)
    if out_path:
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
