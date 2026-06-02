"""Engine CLI -- the surface the lead orchestrator drives.

Per game the orchestrator typically does:
  set-plan (x2, from coach agents)  ->  play --until halftime
  apply-decision (x2)               ->  play --until clutch
  [apply-decision if clutch]        ->  play --until end
  finish-game

Plans/deltas are passed via JSON files (--plan-file) to avoid shell-quoting pain.
"""
import argparse
import json
import os
import sys

from . import rules
from .game import Game
from .series import Series
from .plan import sanitize_plan


def _gpath(n):
    return os.path.join(rules.STATE, f"game{n}.json")


def _plans_path(n):
    return os.path.join(rules.STATE, f"plans_game{n}.json")


def default_plan(tid):
    if tid == "SAS":
        return {
            "pace": "normal", "three_emphasis": 1.0,
            "usage_boost": {"Victor Wembanyama": 0.03, "Stephon Castle": 0.02},
            "defense_focus": {"target": "Jalen Brunson", "scheme": "drop", "intensity": 1.0},
            "timeout_policy": {"run_threshold": 8, "min_clock_sec": 45},
            "notes": "Drop coverage anchored by Wemby; wall up Brunson, contest 3s late.",
        }
    return {
        "pace": "normal", "three_emphasis": 1.05,
        "usage_boost": {"Jalen Brunson": 0.03, "Karl-Anthony Towns": 0.02},
        "defense_focus": {"target": "Victor Wembanyama", "scheme": "drop", "intensity": 1.0},
        "timeout_policy": {"run_threshold": 8, "min_clock_sec": 120},
        "notes": "Pace-and-space, Brunson-Towns PnR, 5-out spacing, switch on the perimeter.",
    }


def _load_or_create_game(series, n):
    if os.path.exists(_gpath(n)):
        with open(_gpath(n), "r", encoding="utf-8") as f:
            return Game.deserialize(json.load(f))
    host = series.host_of(n)
    away = series.other if host == series.home_court else series.home_court
    # actually away = the team that is not host
    away = "NYK" if host == "SAS" else "SAS"
    plans = {}
    if os.path.exists(_plans_path(n)):
        with open(_plans_path(n), "r", encoding="utf-8") as f:
            plans = json.load(f)
    for tid in (host, away):
        plans.setdefault(tid, default_plan(tid))
    return Game(n, host, away, series.seed_for(n), plans=plans)


def _save_game(g, n):
    rules.ensure_dirs()
    with open(_gpath(n), "w", encoding="utf-8") as f:
        json.dump(g.serialize(), f)


def cmd_init_series(args):
    rules.ensure_dirs()
    s = Series(home_court="SAS", base_seed=args.seed)
    s.save()
    print(json.dumps({"ok": True, "home_court": s.home_court,
                      "schedule": [s.host_of(i + 1) for i in range(7)]}))


def cmd_set_plan(args):
    n = args.game
    plans = {}
    if os.path.exists(_plans_path(n)):
        with open(_plans_path(n), "r", encoding="utf-8") as f:
            plans = json.load(f)
    with open(args.plan_file, "r", encoding="utf-8") as f:
        plan = json.load(f)
    plans[args.team] = sanitize_plan(plan)
    rules.ensure_dirs()
    with open(_plans_path(n), "w", encoding="utf-8") as f:
        json.dump(plans, f, indent=2)
    print(json.dumps({"ok": True, "game": n, "team": args.team}))


def cmd_play(args):
    s = Series.load()
    g = _load_or_create_game(s, args.game)
    reached = g.advance(args.until)
    _save_game(g, args.game)
    out = {"reached": reached, "finished": g.finished}
    out["checkpoint"] = g.checkpoint(reached)
    if g.finished:
        out["result"] = {"winner": g.result["winner"],
                         "home_pts": g.result["home_pts"],
                         "away_pts": g.result["away_pts"],
                         "overtime": g.result["overtime"]}
    print(json.dumps(out, ensure_ascii=False))


def cmd_apply_decision(args):
    n = args.game
    with open(_gpath(n), "r", encoding="utf-8") as f:
        g = Game.deserialize(json.load(f))
    with open(args.plan_file, "r", encoding="utf-8") as f:
        delta = json.load(f)
    g.apply_plan_delta(args.team, delta, label=args.label)
    _save_game(g, n)
    print(json.dumps({"ok": True, "game": n, "team": args.team, "label": args.label}))


def cmd_finish_game(args):
    n = args.game
    with open(_gpath(n), "r", encoding="utf-8") as f:
        g = Game.deserialize(json.load(f))
    if not g.finished:
        g.advance("end")
        _save_game(g, n)
    s = Series.load()
    s.record_game(g.result)
    s.save()
    # clean per-game scratch
    for p in (_gpath(n), _plans_path(n)):
        if os.path.exists(p):
            os.remove(p)
    print(json.dumps({"ok": True, "game": n, "winner": g.result["winner"],
                      "score": f"{g.result['home_pts']}-{g.result['away_pts']}",
                      "series": s.wins, "champion": s.champion,
                      "mvp": s.mvp}, ensure_ascii=False))


def cmd_status(args):
    s = Series.load()
    print(json.dumps({"wins": s.wins, "games_played": len(s.games),
                      "champion": s.champion, "mvp": s.mvp,
                      "next_game": s.next_game_no}, ensure_ascii=False))


def cmd_autoseries(args):
    """Run the entire series with default coach plans (no live agents)."""
    rules.ensure_dirs()
    s = Series(home_court="SAS", base_seed=args.seed)
    while not s.is_over():
        n = s.next_game_no
        host = s.host_of(n)
        away = "NYK" if host == "SAS" else "SAS"
        plans = {host: default_plan(host), away: default_plan(away)}
        g = Game(n, host, away, s.seed_for(n), plans=plans)
        g.advance("end")
        s.record_game(g.result)
        ot = " (OT)" if g.result["overtime"] else ""
        print(f"Game {n} @ {host}: {g.teams[g.home_id]['abbr']} {g.result['home_pts']} - "
              f"{g.result['away_pts']} {g.teams[g.away_id]['abbr']}  -> "
              f"{g.teams[g.result['winner']]['abbr']}{ot}   series {s.wins}")
    s.save()
    print(f"\nCHAMPION: {s.champion}  ({s.wins})")
    print(f"Finals MVP: {s.mvp}")


def cmd_calibrate(args):
    import statistics
    scores, paces, threes = [], [], []
    for i in range(args.games):
        g = Game(1, "SAS", "NYK", 1000 + i,
                 plans={"SAS": default_plan("SAS"), "NYK": default_plan("NYK")})
        g.advance("end")
        for tid in g.ids:
            scores.append(g.score_of(tid))
            threes.append(g.box[tid].total("tpa"))
        total_poss = sum(g.box[tid].total("fga") - g.box[tid].total("oreb")
                         + 0.44 * g.box[tid].total("fta")
                         + g.box[tid].total("tov") for tid in g.ids)
        paces.append(total_poss / 2)
    print(json.dumps({
        "games": args.games,
        "avg_team_score": round(statistics.mean(scores), 1),
        "min_score": min(scores), "max_score": max(scores),
        "avg_pace_per_team": round(statistics.mean(paces), 1),
        "avg_3pa_per_team": round(statistics.mean(threes), 1),
    }, indent=2))


def main(argv=None):
    p = argparse.ArgumentParser(prog="engine")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("init-series"); sp.add_argument("--seed", type=int, default=2026)
    sp.set_defaults(func=cmd_init_series)

    sp = sub.add_parser("set-plan")
    sp.add_argument("--game", type=int, required=True)
    sp.add_argument("--team", required=True, choices=["SAS", "NYK"])
    sp.add_argument("--plan-file", required=True)
    sp.set_defaults(func=cmd_set_plan)

    sp = sub.add_parser("play")
    sp.add_argument("--game", type=int, required=True)
    sp.add_argument("--until", required=True, choices=["halftime", "clutch", "end"])
    sp.set_defaults(func=cmd_play)

    sp = sub.add_parser("apply-decision")
    sp.add_argument("--game", type=int, required=True)
    sp.add_argument("--team", required=True, choices=["SAS", "NYK"])
    sp.add_argument("--plan-file", required=True)
    sp.add_argument("--label", default="adjustment")
    sp.set_defaults(func=cmd_apply_decision)

    sp = sub.add_parser("finish-game")
    sp.add_argument("--game", type=int, required=True)
    sp.set_defaults(func=cmd_finish_game)

    sp = sub.add_parser("status"); sp.set_defaults(func=cmd_status)

    sp = sub.add_parser("autoseries"); sp.add_argument("--seed", type=int, default=2026)
    sp.set_defaults(func=cmd_autoseries)

    sp = sub.add_parser("calibrate"); sp.add_argument("--games", type=int, default=1000)
    sp.set_defaults(func=cmd_calibrate)

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
