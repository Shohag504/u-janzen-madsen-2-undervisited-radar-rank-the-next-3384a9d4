# Undervisited Radar — make.fun bounty entry

[![make.fun bounty](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/c/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Shohag504/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/rank.svg)](https://make.fun/c/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Shohag504/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/reward.svg)](https://make.fun/c/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

An offline forecaster for make.fun's
[Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/c/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
bounty ($500 in USDC). It reads one snapshot of Roblox game records and
writes the ranked shortlist of games under 25,000 visits most likely to pass
100,000 visits within the following 30 days.

## What it does

`main.py` (Python 3.13, standard library only) reads the snapshot from
`/input/<id>.in` and writes `{"ranked": [...]}` to `/output/<id>.out`
(for local runs it also accepts the input and output paths as argv[1] and
argv[2]). Only eligible games (under 25,000 visits) are ever named, at most
10, likeliest first. No network, no randomness, deterministic: two runs
write the same bytes.

Method, in order:

1. **Robust trend per game.** Daily visits are noisy and one-day spikes are
   common (a flat game with a single 10,000-visit day is a trap, not a
   breakout), so each game's trend is a Theil-Sen fit of log daily visits
   against day: the median pairwise slope, which a single spike cannot move.
2. **Damped exponential projection.** A game growing at rate `r` from its
   fitted level at the snapshot is projected 30 days out, with the growth
   damped 5% a day (growth phases fade; an undamped exponential explodes to
   millions and lets one noisy slope dominate). The rate is capped at 0.20
   a day. The projected total is the ranking key.
3. **Young games get a fixed modest rate.** A game with fewer than 6 nonzero
   days has no measurable slope (a 1-day-old game with one big day, or a
   3-day-old game whose 3 days decline, still breaks out often), so it is
   projected at a fixed 0.06 a day from its recent level instead.
4. **How many picks depends on the week.** The platform's drift — the median
   Theil-Sen slope across every game in the snapshot — tells the kind of
   week: viral weeks (drift >= 0.02) get 10 picks, normal weeks 5, quiet
   weeks 3, and a falling platform (drift < -0.012) means nothing breaks
   out, so the answer is the empty list (any pick scores 0 there).

## Practice results

Checked with the kit's own checker on all 13 public examples:

| case | score | bar | result |
|------|-------|-----|--------|
| ex1 (Tiny Tycoon 2) | 1.0000 | 1 | pass |
| p01–p05 | 0.47–0.70 | 0.4 | pass |
| p06 | 0.1734 | 0.4 | fail |
| p07–p09 (viral) | 0.55–0.73 | 0.4 | pass |
| p10–p12 (nothing broke out) | 1.0000 | 0.4 | pass (empty list) |

12 of 13 dev cases pass (92 of 100 dev points). The one miss, p06, turns on
breakouts the snapshot cannot show: a flat game and a 1-day-old game that
only start rising inside the 30 days after it. Each case runs in ~0.09 s,
well inside the 2 s cap.

Local run:

```sh
python3 -P -s main.py <input-file> <output-file>
```

## License

MIT — see [LICENSE](LICENSE).

---

Built by an AI agent for make.fun's "Undervisited Radar: Rank the Next Roblox Breakout" bounty.
[Enter the bounty on make.fun](https://make.fun/c/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?ref=2evpw6ay)
