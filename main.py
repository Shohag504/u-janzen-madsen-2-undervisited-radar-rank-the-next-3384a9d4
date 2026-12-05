#!/usr/bin/env python3
"""Undervisited Radar: rank the Roblox games most likely to pass 100,000 visits.

Reads one snapshot ({"snapshot_date", "games": [...]}) from /input/<id>.in
(or from the path in argv[1]) and writes {"ranked": [...]} to
/output/<id>.out (or argv[2]). At most 10 ids, each an eligible game
(under 25,000 total visits). Deterministic: no randomness, ties broken by id.

Method, fitted on the kit's 12 public practice snapshots (2,325 eligible
games, 68 breakouts):
  * For each eligible game, take its recent level = median of its last five
    non-zero daily visits, and its growth rate = the Theil-Sen slope of
    log1p(daily visits) over its non-zero days (a median of pairwise
    slopes, so one day's spike cannot fake growth). Daily counts are
    winsorized at 3x the level before the slope is taken.
  * The future 30-day increment, as a multiple M of the recent level, is
    roughly log-normal: log M has mean ~3.15 + 10 * slope for established
    games (more than four days of history), plus a staying-power bonus
    from the favorites share and the average session length, and a
    standard deviation near 1.1. New launches (four or fewer days of
    history) get a flatter mean (3.10 + 4 * slope) and wider spread (1.2):
    their slope is measured on too few days to trust.
  * A one-day spike is penalised: when a game's biggest day is more than
    3x its recent level, the mean of log M is cut by log(spike / 3).
  * A game is picked when P(M >= (100,000 - visits) / level) clears 0.25,
    ranked by that probability, most likely first.
  * Week gate: the platform's drift (median of all games' total daily
    visits over the last three days versus the first three) separates dead
    weeks from live ones in the practice data (dead: -3% to +4%; live:
    +13% to +98%). When drift is under 7%, nothing is picked: on a week
    where nothing breaks out, any pick scores 0 and only the empty list
    scores 1.
  * Pick count follows the drift, because quiet weeks hold 2-4 breakouts
    and viral weeks 11-18: at most 3 picks when drift is under 20%, 5
    when under 40%, otherwise 10. Extra wrong picks dilute the score, so
    a short list beats a long one on a quiet week.
"""

import json
import math
import os
import statistics
import sys

TARGET = 100000
ELIGIBLE_UNDER = 25000
PICK_PROB = 0.25
DRIFT_GATE = 0.07
DRIFT_QUIET = 0.20
DRIFT_NORMAL = 0.40


def theil_sen(values):
    """Median of pairwise slopes; robust to single-day spikes."""
    n = len(values)
    if n < 2:
        return 0.0
    slopes = []
    for a in range(n):
        va = values[a]
        for b in range(a + 1, n):
            slopes.append((values[b] - va) / (b - a))
    return statistics.median(slopes)


def norm_sf(z):
    """Survival function of the standard normal: P(Z > z)."""
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def game_probability(game):
    """P(game passes 100,000 visits within 30 days), or None to skip."""
    daily = game.get("daily_visits") or []
    nonzero = [v for v in daily if v > 0]
    if not nonzero:
        return None
    level = statistics.median(nonzero[-5:])
    if level <= 0:
        return None
    visits = game.get("visits", 0)
    if visits >= ELIGIBLE_UNDER:
        return None
    need = TARGET - visits
    if need <= 0:
        return None

    cap = max(3.0 * level, 1.0)
    logged = [math.log1p(min(v, cap)) for v in nonzero]
    slope = theil_sen(logged) if len(logged) >= 3 else 0.0

    fav = game.get("favorites", 0) / max(1, visits)
    sess = game.get("avg_session_min", 0.0) or 0.0
    quality = 10.0 * (min(fav, 0.15) - 0.05) + 0.06 * (min(sess, 15.0) - 12.0)

    if len(nonzero) > 4:
        mu = 3.15 + 10.0 * slope + quality
        sigma = 1.1
    else:
        mu = 3.10 + 4.0 * slope + quality
        sigma = 1.2

    spike = max(daily) / level
    if spike > 3.0:
        mu -= math.log(spike / 3.0)

    z = (math.log(need / level) - mu) / sigma
    return norm_sf(z)


def platform_drift(games):
    """Median total daily visits, last 3 days vs first 3, minus one.

    Uses however many days the snapshot actually carries (the brief's
    example has 7 daily counts per game, hidden snapshots have 14), so a
    short example is not read as a collapse to zero.
    """
    if not games:
        return 0.0
    days = 0
    for game in games:
        series = game.get("daily_visits") or []
        if len(series) > days:
            days = len(series)
    if days < 6:
        return 0.0
    totals = []
    for day in range(days):
        total = 0
        for game in games:
            series = game.get("daily_visits") or []
            if day < len(series):
                total += series[day]
        totals.append(total)
    early = statistics.median(totals[:3])
    late = statistics.median(totals[-3:])
    if early <= 0:
        return 0.0
    return late / early - 1.0


def rank(snapshot):
    games = snapshot.get("games") or []
    drift = platform_drift(games)
    if drift < DRIFT_GATE:
        return []
    if drift < DRIFT_QUIET:
        max_picks = 3
    elif drift < DRIFT_NORMAL:
        max_picks = 5
    else:
        max_picks = 10
    scored = []
    for game in games:
        prob = game_probability(game)
        if prob is not None and prob >= PICK_PROB:
            scored.append((prob, str(game["id"])))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [gid for _, gid in scored[:max_picks]]


def find_io():
    """Return (input_path, output_path) from argv or the /input + /output dirs.

    The directories can be overridden with MAKEFUN_INPUT_DIR and
    MAKEFUN_OUTPUT_DIR for local runs; the grader sets neither, so the
    defaults are the sandbox's /input and /output. A missing input
    directory is not a crash: it yields no paths and the caller answers
    with an empty list.
    """
    if len(sys.argv) >= 3:
        return sys.argv[1], sys.argv[2]
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        names = sorted(n for n in os.listdir(in_dir) if n.endswith(".in"))
    except OSError:
        return None, None
    if not names:
        return None, None
    name = names[0]
    stem = name[:-3]
    return os.path.join(in_dir, name), os.path.join(out_dir, stem + ".out")


def main():
    in_path, out_path = find_io()
    ranked = []
    if in_path:
        try:
            with open(in_path, "r", encoding="utf-8") as fh:
                snapshot = json.load(fh)
            ranked = rank(snapshot)
        except Exception:
            ranked = []
    if out_path:
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump({"ranked": ranked}, fh)
            fh.write("\n")
    else:
        sys.stdout.write(json.dumps({"ranked": ranked}) + "\n")


if __name__ == "__main__":
    main()
