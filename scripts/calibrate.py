"""Calibration + rule unit checks.

Run: & $PY scripts/calibrate.py [games]
Verifies (1) average team score / pace / 3PA land in realistic bands across many
sims, and (2) the NBA rules the engine must enforce exactly.
"""
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.game import Game                      # noqa: E402
from engine.__main__ import default_plan          # noqa: E402


def calibrate(n=1000):
    scores, paces, threes, ot = [], [], [], 0
    margins = []
    for i in range(n):
        g = Game(1, "SAS", "NYK", 5000 + i,
                 plans={"SAS": default_plan("SAS"), "NYK": default_plan("NYK")})
        g.advance("end")
        if g.result["overtime"]:
            ot += 1
        margins.append(abs(g.score_of("SAS") - g.score_of("NYK")))
        for tid in g.ids:
            scores.append(g.score_of(tid))
            threes.append(g.box[tid].total("tpa"))
            poss = (g.box[tid].total("fga") - g.box[tid].total("oreb")
                    + 0.44 * g.box[tid].total("fta") + g.box[tid].total("tov"))
            paces.append(poss)
    avg = statistics.mean(scores)
    pace = statistics.mean(paces)
    tpa = statistics.mean(threes)
    print(f"games={n}  avg_team_score={avg:.1f}  sd={statistics.pstdev(scores):.1f}"
          f"  min={min(scores)} max={max(scores)}")
    print(f"avg_pace/team={pace:.1f}  avg_3PA/team={tpa:.1f}"
          f"  avg_margin={statistics.mean(margins):.1f}  OT_rate={ot / n:.1%}")
    assert 108 <= avg <= 122, f"avg team score {avg:.1f} outside [108,122]"
    assert 94 <= pace <= 105, f"pace {pace:.1f} outside [94,105]"
    assert 30 <= tpa <= 44, f"3PA {tpa:.1f} outside [30,44]"
    print("  [OK] scoring/pace/3PA bands")


def rule_checks():
    g = Game(1, "SAS", "NYK", 1,
             plans={"SAS": default_plan("SAS"), "NYK": default_plan("NYK")})
    g._start_period()

    # foul-out at the 6th personal foul
    victim = g.players["SAS"][0]["name"]
    g.on["SAS"] = [p["name"] for p in g.players["SAS"][:5]]
    out = False
    for _ in range(6):
        out = g.charge_personal_foul("SAS", victim)
    assert out is True, "player should foul out on the 6th foul"
    assert g._pl("SAS", victim)["fouled_out"], "fouled-out flag not set"
    assert victim not in g.on["SAS"], "fouled-out player must leave the floor"
    print("  [OK] foul-out at 6 PF + auto-substitution")

    # team-foul bonus on the 5th team foul
    g2 = Game(1, "SAS", "NYK", 2, plans={"SAS": default_plan("SAS"), "NYK": default_plan("NYK")})
    bonus_flags = [g2.add_team_foul("NYK") for _ in range(5)]
    assert bonus_flags[:4] == [False, False, False, False], "bonus should not trigger before 5th"
    assert bonus_flags[4] is True, "bonus must trigger on the 5th team foul"
    print("  [OK] team-foul bonus on 5th foul")

    # last-3-minutes timeout cap (max 2)
    g3 = Game(1, "SAS", "NYK", 3, plans={"SAS": default_plan("SAS"), "NYK": default_plan("NYK")})
    g3.quarter = 4
    g3.clock = 120  # inside last 3 minutes
    g3.timeouts["SAS"] = 7
    taken = [g3._take_timeout("SAS", "test") for _ in range(4)]
    assert taken == [True, True, False, False], f"last-3-min cap failed: {taken}"
    print("  [OK] last-3-min timeout cap (max 2)")

    # timeouts never exceed the regulation allotment across a real game
    g4 = Game(1, "SAS", "NYK", 4, plans={"SAS": default_plan("SAS"), "NYK": default_plan("NYK")})
    g4.advance("end")
    for tid in g4.ids:
        assert g4.timeouts[tid] >= 0, "timeouts went negative"
    print("  [OK] timeout accounting stays non-negative")


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    print("== Rule checks ==")
    rule_checks()
    print("== Calibration ==")
    calibrate(n)
    print("\nALL CHECKS PASSED")
