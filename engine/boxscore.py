"""Per-player and per-team statline accumulation."""

STAT_KEYS = ["pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta",
             "oreb", "dreb", "ast", "tov", "stl", "blk", "pf", "secs"]


def new_line(name):
    line = {"name": name}
    for k in STAT_KEYS:
        line[k] = 0
    return line


class BoxScore:
    """Holds statlines for every player on a team, plus quarter scoring."""

    def __init__(self, team_id, players):
        self.team_id = team_id
        self.lines = {p["name"]: new_line(p["name"]) for p in players}
        self.quarter_pts = []   # points scored in each quarter/OT period

    def add(self, name, **kw):
        line = self.lines[name]
        for k, v in kw.items():
            line[k] += v

    def total(self, key):
        return sum(l[key] for l in self.lines.values())

    @property
    def points(self):
        return self.total("pts")

    def rebounds(self):
        return self.total("oreb") + self.total("dreb")

    def to_dict(self):
        # only include players who actually saw the floor
        played = [l for l in self.lines.values() if l["secs"] > 0]
        played.sort(key=lambda l: l["pts"], reverse=True)
        for l in played:
            l["min"] = round(l["secs"] / 60.0, 1)
            l["reb"] = l["oreb"] + l["dreb"]
        return {
            "team": self.team_id,
            "points": self.points,
            "quarter_pts": list(self.quarter_pts),
            "players": played,
        }

    def serialize(self):
        return {"team_id": self.team_id, "lines": self.lines,
                "quarter_pts": self.quarter_pts}

    @classmethod
    def deserialize(cls, d):
        obj = cls.__new__(cls)
        obj.team_id = d["team_id"]
        obj.lines = d["lines"]
        obj.quarter_pts = d["quarter_pts"]
        return obj
