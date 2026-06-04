"""Best-of-7 series management, scheduling, champion + Finals MVP."""
import json
import os
from . import rules


class Series:
    def __init__(self, home_court="SAS", base_seed=2026):
        self.home_court = home_court            # better record -> home-court advantage
        self.other = "NYK" if home_court == "SAS" else "SAS"
        self.base_seed = base_seed
        self.R = rules.load_rules()
        self.meta = {tid: _team_meta(tid) for tid in (home_court, self.other)}
        self.wins = {home_court: 0, self.other: 0}
        self.games = []
        self.champion = None
        self.mvp = None

    # schedule: pattern entry HOME -> home_court team hosts, AWAY -> other hosts
    def host_of(self, game_no):
        pat = self.R["series"]["home_pattern"][game_no - 1]
        return self.home_court if pat == "HOME" else self.other

    def seed_for(self, game_no):
        return self.base_seed + game_no * 101

    @property
    def next_game_no(self):
        return len(self.games) + 1

    def is_over(self):
        target = self.R["series"]["wins_to_clinch"]
        return max(self.wins.values()) >= target

    def record_game(self, result):
        self.games.append(result)
        self.wins[result["winner"]] += 1
        if self.is_over() and not self.champion:
            self.champion = max(self.wins, key=self.wins.get)
            self.mvp = self._finals_mvp()

    def _finals_mvp(self):
        # シリーズ全体の Hollinger Game Score を集計してファイナルMVPを選出する。
        # 優勝チームが「勝った試合」での貢献を、負け試合での貢献より重く評価する
        # （ファイナルMVPは勝利への貢献を称える賞であって、単なるスタット賞ではない）。
        # 選出根拠が分かるよう、シュート効率（TS%）も併記する。
        agg = {}
        for g in self.games:
            win_w = 1.25 if g["winner"] == self.champion else 0.85
            for line in g["box"][self.champion]["players"]:
                a = agg.setdefault(line["name"], {
                    "pts": 0, "reb": 0, "ast": 0, "fga": 0, "fta": 0,
                    "g": 0, "score": 0.0})
                a["pts"] += line["pts"]
                a["reb"] += line.get("reb", line["oreb"] + line["dreb"])
                a["ast"] += line["ast"]
                a["fga"] += line["fga"]
                a["fta"] += line["fta"]
                a["g"] += 1
                a["score"] += win_w * _game_score(line)
        best = max(agg, key=lambda n: agg[n]["score"])
        a = agg[best]
        g = max(1, a["g"])
        tsa = a["fga"] + 0.44 * a["fta"]
        ts = a["pts"] / (2 * tsa) if tsa else 0.0
        return {"name": best, "team": self.champion,
                "ppg": round(a["pts"] / g, 1), "rpg": round(a["reb"] / g, 1),
                "apg": round(a["ast"] / g, 1),
                "ts_pct": round(100 * ts, 1),
                "gmsc": round(a["score"] / g, 1)}

    # ---------- persistence ----------
    def to_dict(self):
        return {
            "title": "2026 NBA Finals",
            "home_court": self.home_court,
            "home_court_reason": self.R["series"]["home_court_decided_by"],
            "meta": self.meta,
            "schedule": [{"game": i + 1, "host": self.host_of(i + 1)} for i in range(7)],
            "wins": self.wins,
            "games": self.games,
            "champion": self.champion,
            "mvp": self.mvp,
        }

    def save(self):
        rules.ensure_dirs()
        with open(os.path.join(rules.STATE, "series.json"), "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)
        with open(os.path.join(rules.WEB_DATA, "series.json"), "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls):
        path = os.path.join(rules.STATE, "series.json")
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
        obj = cls(home_court=d["home_court"])
        obj.wins = d["wins"]
        obj.games = d["games"]
        obj.champion = d.get("champion")
        obj.mvp = d.get("mvp")
        return obj


def _game_score(l):
    """1スタットラインの Hollinger Game Score。得点・効率・プレーメイク・
    ディフェンス・ミスを1つの数値にまとめたボックススコア指標。"""
    return (l["pts"] + 0.4 * l["fgm"] - 0.7 * l["fga"]
            - 0.4 * (l["fta"] - l["ftm"]) + 0.7 * l["oreb"] + 0.3 * l["dreb"]
            + l["stl"] + 0.7 * l["ast"] + 0.7 * l["blk"] - 0.4 * l["pf"]
            - l["tov"])


def _team_meta(tid):
    t = rules.load_team(tid)
    return {"id": tid, "name": t["name"], "abbr": t["abbr"], "coach": t["coach"],
            "record": t["record"], "seed": t["seed"], "context": t.get("context", {})}
