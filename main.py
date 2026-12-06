"""Undervisited Radar: rank the Roblox games most likely to reach 100,000
total visits within 30 days after the snapshot.

Reads one snapshot from /input/<id>.in and writes {"ranked": [...]} to
/output/<id>.out (falls back to stdin/stdout when those paths are absent).
Standard library only. Deterministic.
"""

import json
import math
import os
import sys

PARAMS = {
    # robust log-linear fit: drop days more than this many log units above fit
    "spike_log": 0.7,
    # expected 30-day multiplier on the fitted level, by archetype
    "m_old_grow": 5.5,    # age > 5, robust slope > old_grow_cut
    "m_old_mild": 1.0,    # age > 5, slope old_mild_cut..old_grow_cut
    "m_old_flat": 0.8,    # age > 5, slope <= old_mild_cut
    "m_young_rise": 4.5,  # age <= 5, slope > young_rise_cut (or very short history)
    "m_young_flat": 0.8,  # age <= 5, slope <= young_rise_cut
    "m_single": 5.0,      # exactly 1 nonzero day
    # slope cutoffs
    "old_grow_cut": 0.06,
    "old_mild_cut": 0.02,
    "young_rise_cut": 0.05,
    "young_age": 5,
    "young_short_nz": 3,  # <= this many nonzero days: slope too noisy to trust
    # ranking weight per archetype (empirical breakout base rate)
    "w_old_grow": 1.0,
    "w_old_mild": 0.10,
    "w_old_flat": 0.05,
    "w_young_rise": 0.3,
    "w_young_flat": 0.10,
    "w_single": 0.9,
    # include a game only when weighted score >= this
    "include": 0.8,
    # a game with weighted score >= this counts as a strong candidate
    "strong": 1.5,
    # quality multipliers (favorites ratio and session length)
    "fav_ref": 0.07,
    "fav_w": 0.4,
    "sess_ref": 18.0,
    "sess_w": 0.1,
    # platform drift (ALL games, last-3 vs first-3 days and last vs first day)
    # cutoffs: empty < 1.10, quiet < 1.28, normal < 1.70 (single-day), else viral
    "drift_empty": 1.10,
    "drift_quiet": 1.28,
    "drift_viral": 1.70,
    # max picks per week type: quiet, normal, viral
    "max_quiet": 3,
    "max_normal": 6,
    "max_viral": 10,
    # include threshold in viral weeks (extra picks are nearly free there)
    "include_viral": 0.5,
}

ELIGIBLE_MAX = 25000
TARGET = 100000


def _median(xs):
    s = sorted(xs)
    n = len(s)
    if n == 0:
        return 0.0
    m = n // 2
    if n % 2:
        return float(s[m])
    return (s[m - 1] + s[m]) / 2.0


def _robust_fit(dv, spike_log=0.7):
    """Iterative outlier-rejecting log-linear fit on days since first nonzero.

    Returns (level, slope, n_nonzero). Level is the fitted daily visits at
    the last day. Days far above the fitted trend (one-day spikes) are
    dropped and the fit is redone.
    """
    first = None
    for i, d in enumerate(dv):
        if d > 0:
            first = i
            break
    if first is None:
        return 0.0, 0.0, 0
    nz = sum(1 for d in dv if d > 0)
    xs = list(range(first, len(dv)))
    ys = [math.log(dv[i] + 1.0) for i in xs]
    keep = list(range(len(xs)))
    slope = 0.0
    inter = 0.0
    for _ in range(3):
        n = len(keep)
        if n < 2:
            break
        xk = [xs[i] for i in keep]
        yk = [ys[i] for i in keep]
        xm = sum(xk) / n
        ym = sum(yk) / n
        den = sum((x - xm) ** 2 for x in xk)
        slope = sum((x - xm) * (y - ym) for x, y in zip(xk, yk)) / den if den else 0.0
        inter = ym - slope * xm
        newkeep = [i for i in keep
                   if ys[i] - (inter + slope * xs[i]) <= spike_log]
        if len(newkeep) == len(keep) or len(newkeep) < 2:
            break
        keep = newkeep
    n = len(keep)
    if n == 0:
        return 0.0, 0.0, nz
    if n == 1:
        return float(dv[xs[keep[0]]]), 0.0, nz
    xk = [xs[i] for i in keep]
    yk = [ys[i] for i in keep]
    xm = sum(xk) / n
    ym = sum(yk) / n
    den = sum((x - xm) ** 2 for x in xk)
    slope = sum((x - xm) * (y - ym) for x, y in zip(xk, yk)) / den if den else 0.0
    inter = ym - slope * xm
    level = math.exp(inter + slope * (len(dv) - 1)) - 1.0
    return max(0.0, level), slope, nz


def score_game(g, p):
    """Return the weighted score for one eligible game (0 if ineligible)."""
    dv = g["daily_visits"]
    visits = g["visits"]
    if visits >= ELIGIBLE_MAX:
        return 0.0
    level, slope, nz = _robust_fit(dv, p["spike_log"])
    if level <= 0 or nz == 0:
        return 0.0
    age = g["days_since_release"]
    if nz == 1:
        mult = p["m_single"]
        w = p["w_single"]
    elif age <= p["young_age"]:
        if nz <= p["young_short_nz"] or slope > p["young_rise_cut"]:
            mult = p["m_young_rise"]
            w = p["w_young_rise"]
        else:
            mult = p["m_young_flat"]
            w = p["w_young_flat"]
    else:
        if slope > p["old_grow_cut"]:
            mult = p["m_old_grow"]
            w = p["w_old_grow"]
        elif slope > p["old_mild_cut"]:
            mult = p["m_old_mild"]
            w = p["w_old_mild"]
        else:
            mult = p["m_old_flat"]
            w = p["w_old_flat"]
    projected = visits + level * 30.0 * mult
    fav = g["favorites"] / visits if visits > 0 else 0.0
    sess = g["avg_session_min"]
    q = 1.0 + p["fav_w"] * (min(fav, p["fav_ref"]) / p["fav_ref"] - 0.5) * 2.0
    q *= 1.0 + p["sess_w"] * (min(sess, p["sess_ref"]) / p["sess_ref"] - 0.5) * 2.0
    q = max(0.6, min(1.5, q))
    return projected * q * w / TARGET


def week_type(games, p=None):
    """Classify the week from platform-wide drift over ALL games.

    Returns (kind, max_picks): kind is 'empty', 'quiet', 'normal' or 'viral'.
    The 3-day drift separates empty (<1.10) from quiet (1.14-1.26) from
    normal (1.31-1.48); the single-day drift separates normal (<=1.61)
    from viral (>=1.78).
    """
    p = p or PARAMS
    if not games:
        return "empty", 0
    first3 = sum(sum(g["daily_visits"][:3]) for g in games)
    last3 = sum(sum(g["daily_visits"][-3:]) for g in games)
    first1 = sum(g["daily_visits"][0] for g in games)
    last1 = sum(g["daily_visits"][-1] for g in games)
    d3 = last3 / first3 if first3 > 0 else 1.0
    d1 = last1 / first1 if first1 > 0 else 1.0
    if d3 < p["drift_empty"]:
        return "empty", 0
    if d3 < p["drift_quiet"]:
        return "quiet", p["max_quiet"]
    if d1 < p["drift_viral"]:
        return "normal", p["max_normal"]
    return "viral", p["max_viral"]


def platform_drift(games):
    """Backwards-compatible drift: 3-day all-games drift."""
    if not games:
        return 1.0
    first = sum(sum(g["daily_visits"][:3]) for g in games)
    last = sum(sum(g["daily_visits"][-3:]) for g in games)
    return last / first if first > 0 else 1.0


def rank(snapshot, p=None):
    p = p or PARAMS
    games = snapshot.get("games", [])
    kind, max_picks = week_type(games, p)
    if kind == "empty":
        return []
    include = p["include_viral"] if kind == "viral" else p["include"]
    scored = []
    for g in games:
        if g["visits"] >= ELIGIBLE_MAX:
            continue
        s = score_game(g, p)
        if s >= include:
            scored.append((s, g["id"]))
    scored.sort(key=lambda t: (-t[0], t[1]))
    return [gid for _, gid in scored[:max_picks]]


def main():
    in_dir = "/input"
    out_dir = "/output"
    if os.path.isdir(in_dir):
        names = sorted(fn for fn in os.listdir(in_dir) if fn.endswith(".in"))
        if not names:
            return 0
        os.makedirs(out_dir, exist_ok=True)
        for fn in names:
            with open(os.path.join(in_dir, fn), "r", encoding="utf-8") as fh:
                snapshot = json.load(fh)
            ranked = rank(snapshot)
            out_path = os.path.join(out_dir, fn[:-3] + ".out")
            with open(out_path, "w", encoding="utf-8") as fh:
                fh.write(json.dumps({"ranked": ranked}) + "\n")
        return 0
    # Local fallback: stdin -> stdout.
    data = sys.stdin.read()
    if not data.strip():
        sys.stdout.write(json.dumps({"ranked": []}) + "\n")
        return 0
    snapshot = json.loads(data)
    sys.stdout.write(json.dumps({"ranked": rank(snapshot)}) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
