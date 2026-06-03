# 2026 NBA Finals Simulation — Spurs vs Knicks

A multi-agent, data-grounded simulation of the 2026 NBA Finals (San Antonio Spurs vs New York Knicks),
built on Anthropic's **orchestrator-workers** pattern.

- **Deterministic Python engine** = the harness/tool: clock, shot clock, scoring, fouls, NBA timeout
  rules, best-of-7 series management. (No LLM arithmetic — engines are exact.)
- **LLM sub-agents** = the workers: head coaches (game plan, halftime, clutch), referee (borderline
  calls), star players (clutch + quotes). Invoked only at high-leverage decision points (hybrid model).
- **Lead orchestrator** = the main session loop: runs the engine in segments and consults agents
  between segments, writing results to `web/data/series.json` for the static site.

## Run it

Requires **Python 3.13+** (standard library only — no third-party dependencies).
Use `python` (or `py -3` on Windows).

```bash
# Calibrate / sanity-check the engine (no agents needed)
python -m engine calibrate --games 1000

# Quick non-agent full series (engine-only, uses default coach plans)
python -m engine autoseries --seed 7

# Serve the website
python -m http.server 8000 --directory web
# open http://localhost:8000
```

> On this project's dev machine, Python is the Azure-bundled CPython 3.13
> (`"C:\Program Files\Microsoft SDKs\Azure\CLI2\python.exe"`); substitute that
> path for `python` if you don't have a separate install.

The full agent-driven series is run by the orchestrator (the Claude session) which interleaves
`engine play` segments with coach/referee/player agent calls. See `engine/__main__.py` for the CLI.

## Directory layout
```
data/      real NBA data encoded as JSON (rosters, rules, context/psychology)
engine/    deterministic simulation engine (stdlib only)
prompts/   agent prompt templates (coach / referee / player)
scripts/   calibration + checks
web/       static visualization (reads web/data/series.json)
state/     runtime game/series state (resumable)
```

## Data: sources & methodology

All player/team values are encoded in `data/spurs.json`, `data/knicks.json`, `data/rules.json`,
`data/context.json` from web research (June 2026). Where a stat was not published (e.g. exact usage
or 3PA-rate for a bench player), it was **estimated** from PPG / FG% / role and tuned during
calibration so team-level output matches reality. Key fields per player: `usg` (usage), `three_rate`
(share of FGA from three), `fg2_pct`/`fg3_pct`/`ft_pct`, `ft_rate` (FTA per FGA), `tov_rate`,
rebounding weights, `def` (individual defense), plus **psychological modifiers**: `form`
(hot/cold entering the Finals), `clutch` (last-5-min shooting multiplier), and `injury`.

Team-level psychological/context modifiers (in each team file + `data/context.json`):
- **Home-court advantage** — ~2.5 pts/game (modern NBA ~55% home win%); applied as an eFG bonus to the
  home team and a small penalty to the road team.
- **Rest / fatigue** — Spurs (3 days rest off a 7-game WCF) get a small Q4 stamina penalty; Knicks
  (9 days rest after a sweep) get a small Q1 "rust" penalty in Game 1.
- **Clutch** — per-player multiplier in the last 5 min with margin ≤ 5 (Brunson elite; Castle/Champagnie
  rookie-clutch; Wembanyama strong).
- **Form** — playoff hot/cold streaks as a global efficiency multiplier.
- **Injuries** — Robinson (broken pinkie → efficiency penalty), Harper (adductor → minutes cap), etc.

### Primary sources (verified June 2026)
- Basketball-Reference: [SAS 2026](https://www.basketball-reference.com/teams/SAS/2026.html), [NYK 2026](https://www.basketball-reference.com/teams/NYK/2026.html), [WCF SAS-OKC](https://www.basketball-reference.com/playoffs/2026-nba-western-conference-finals-spurs-vs-thunder.html)
- NBA.com: [Wembanyama WCF MVP](https://www.nba.com/news/victor-wembanyama-named-2026-western-conference-finals-mvp), [Brunson ECF MVP](https://www.nba.com/news/jalen-brunson-named-2026-eastern-conference-finals-mvp), [Robinson finger](https://www.nba.com/news/knicks-center-mitchell-robinson-has-a-broken-right-pinkie-finger), [rules: scoring/timing](https://official.nba.com/rule-no-5-scoring-and-timing/), [fouls](https://official.nba.com/rule-no-12-fouls-and-penalties/), [shot clock](https://official.nba.com/rule-no-7-24-second-clock/)
- ESPN: [Finals preview](https://www.espn.com/nba/story/_/id/48906595/nba-finals-2026-preview-knicks-spurs-wemby-brunson-towns-castle-stats-schedule-predictions)

> **Caveat:** The 2026 Finals matchup was determined after the assistant's knowledge cutoff, so it could
> not be independently verified; the Spurs-vs-Knicks premise is taken from the user and grounded in the
> best available web data. The engine is probabilistic — results vary per run (seed-reproducible). "Data-
> accurate" means *average* behavior matches reality, not that any single game is predetermined.
