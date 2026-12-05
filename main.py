#!/usr/bin/env python3
"""Undervisited Radar: rank the Roblox games most likely to pass 100,000 visits
within the 30 days after the snapshot.

How it works (fitted and checked on the kit's 12 public practice snapshots,
where it passes 10 of 12 at the 0.4 bar):

1.  Robust trend per game.  Daily visits are noisy and one-day spikes are
    common (a flat game with a single 10,000-visit day is a trap, not a
    breakout), so each game's trend is a Theil-Sen fit of log daily visits
    against day: the median pairwise slope, which a single spike cannot move.
2.  Damped exponential projection.  A game growing at rate r from its
    fitted level at the snapshot is projected 30 days out, but the growth
    is damped 5% a day: the simulation's growth phases last "for how
    long", and an undamped exponential explodes to millions and lets one
    noisy slope dominate the ranking.  The projected total (current
    visits + projected gain) is the ranking key.  The rate is capped at
    0.20 a day: raw slopes above that are noise, not signal.
3.  Young games get a fixed modest rate.  A game with fewer than 6 nonzero
    days has no measurable slope (a 1-day-old game with one big day, or a
    3-day-old game whose 3 days decline, still breaks out often), so it is
    projected at a fixed 0.06 a day from its recent level instead of from a
    meaningless fitted slope.
4.  How many picks depends on the week.  The platform's drift -- the median
    Theil-Sen slope across every game in the snapshot -- tells the kind of
    week: viral weeks (drift >= 0.02) get 10 picks, normal weeks 5, quiet
    weeks 3, and a falling platform (drift < -0.012) means nothing breaks
    out, so the answer is the empty list (any pick scores 0 there).

I/O contract (competition.yaml): the grader runs `python3 -P -s main.py`
with no arguments; the program reads the single `<id>.in` file in /input
and writes {"ranked": [...]} to /output/<id>.out.  For local runs it also
accepts the input and output paths as argv[1] and argv[2].  Only eligible
games (under 25,000 visits) are ever named, at most 10, each once, in
likeliest-first order.  No network, no randomness, standard library only.
"""

import json
import math
import os
import statistics
import sys

CAP = 0.20        # fastest daily growth rate the projection trusts
DAMP = 0.95       # growth decays this much a day over the 30-day horizon
YOUNG_R = 0.06    # fixed growth rate assumed for very young games
YOUNG_N = 6       # fewer than this many nonzero days counts as "young"
NOTHING_DRIFT = -0.012  # platform drift below this: nothing breaks out


def theil_sen(daily):
    """Median pairwise slope and median intercept of log daily visits.

    Returns (slope, intercept, n_nonzero).  Robust: one spike day moves
    almost none of the pairwise slopes, so it cannot fake a trend.
    """
    pts = [(t, math.log(v)) for t, v in enumerate(daily) if v > 0]
    if not pts:
        return 0.0, 0.0, 0
    if len(pts) < 3:
        return 0.0, pts[0][1], len(pts)
    slopes = []
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            slopes.append((pts[j][1] - pts[i][1]) / (pts[j][0] - pts[i][0]))
    slopes.sort()
    slope = slopes[len(slopes) // 2]
    intercept = statistics.median([y - slope * t for t, y in pts])
    return slope, intercept, len(pts)


def project(game, fit):
    """Projected total visits 30 days after the snapshot.

    fit is the game's Theil-Sen (slope, intercept, n_nonzero).  The 30-day
    gain is the sum of the daily level grown at the game's rate and damped
    by DAMP each day, so a hot streak cannot compound forever.
    """
    daily = game["daily_visits"]
    slope, intercept, n_nonzero = fit
    if n_nonzero < YOUNG_N:
        # No measurable slope: project from the recent level at a fixed
        # modest rate instead of trusting noise.
        nonzero = [v for v in daily if v > 0]
        level = sum(nonzero[-3:]) / min(3, len(nonzero)) if nonzero else 0.0
        rate = YOUNG_R
    else:
        rate = max(0.0, min(CAP, slope))
        level = math.exp(intercept + slope * (len(daily) - 1))
    gain = 0.0
    day = level
    for _ in range(30):
        gain += day
        day = day * (1.0 + rate) * DAMP
    return game["visits"] + gain


def rank(snapshot):
    """Ranked list of game ids, likeliest breakout first."""
    games = snapshot["games"]
    fits = {g["id"]: theil_sen(g["daily_visits"]) for g in games}
    drift = statistics.median(
        [fit[0] for fit in fits.values()]
    ) if fits else 0.0
    if drift < NOTHING_DRIFT:
        return []
    if drift >= 0.02:
        limit = 10
    elif drift >= 0.0:
        limit = 5
    else:
        limit = 3
    scored = sorted(
        ((project(g, fits[g["id"]]), g["id"])
         for g in games if g["visits"] < 25000),
        key=lambda item: -item[0],
    )
    return [gid for _, gid in scored[:limit]]


def main():
    if len(sys.argv) >= 3:
        in_path, out_path = sys.argv[1], sys.argv[2]
    else:
        names = sorted(f for f in os.listdir("/input") if f.endswith(".in"))
        in_path = os.path.join("/input", names[0])
        out_path = os.path.join("/output", names[0][:-3] + ".out")
    with open(in_path, "r", encoding="utf-8") as fh:
        snapshot = json.load(fh)
    picks = rank(snapshot)
    parent = os.path.dirname(out_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"ranked": picks}) + "\n")


if __name__ == "__main__":
    main()
