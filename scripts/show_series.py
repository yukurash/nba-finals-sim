"""Print a human-readable summary of the completed series."""
import json
import os
import sys

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(root, "web", "data", "series.json"), encoding="utf-8") as f:
    d = json.load(f)

print("Champion:", d["champion"], " Wins:", d["wins"], " Games:", len(d["games"]))
m = d["mvp"]
if m:
    print("Finals MVP: {} ({}) -- {} PPG, {} RPG, {} APG".format(
        m["name"], m["team"], m["ppg"], m["rpg"], m["apg"]))
print("-" * 60)
for g in d["games"]:
    ot = " OT" if g["overtime"] else ""
    print("G{} @{}: {} {} - {} {}  -> {}{}".format(
        g["game_no"], g["host"], g["home"], g["home_pts"],
        g["away_pts"], g["away"], g["winner"], ot))
    # count key-moment events
    kinds = {}
    for e in g["pbp"]:
        kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
    print("     events:", kinds, " decisions:", len(g.get("decisions", [])))
