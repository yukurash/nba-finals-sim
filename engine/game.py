"""Single-game state machine: clock, periods, lineups, fouls, NBA timeouts.

Supports segmented execution so the orchestrator can pause at `halftime` / `clutch`
checkpoints, consult coach agents, apply their decisions, then resume -- including
across separate processes via serialize()/deserialize().
"""
from . import rules
from .rng import RNG
from .boxscore import BoxScore
from .possession import run_possession
from .plan import sanitize_plan

POS_BIG = {"C", "PF"}


class Game:
    def __init__(self, game_no, home_id, away_id, seed, plans=None):
        self.rng = RNG(seed=seed)
        self.seed = seed
        self.game_no = game_no
        self.home_id = home_id
        self.away_id = away_id
        self.ids = [home_id, away_id]
        self.R = rules.load_rules()

        self.teams = {tid: rules.load_team(tid) for tid in self.ids}
        # working player dicts (base stats + runtime fields)
        self.players = {}
        for tid in self.ids:
            lst = []
            for p in self.teams[tid]["players"]:
                q = dict(p)
                q["pf"] = 0
                q["secs"] = 0
                q["fouled_out"] = False
                lst.append(q)
            self.players[tid] = lst

        self.box = {tid: BoxScore(tid, self.players[tid]) for tid in self.ids}
        plans = plans or {tid: {} for tid in self.ids}
        self.plans = {tid: sanitize_plan(plans.get(tid, {})) for tid in self.ids}

        self.quarter = 1
        self.clock = self.R["clock"]["quarter_seconds"]
        self.phase = "pre_period"
        self.finished = False
        self.result = None

        self.team_fouls = {tid: 0 for tid in self.ids}
        self.timeouts = {tid: self.R["timeouts"]["per_team_regulation"] for tid in self.ids}
        self.to_last3 = {tid: 0 for tid in self.ids}
        self.mandatory_taken = 0
        self.next_off = home_id           # home team gets first possession
        self.run = {"team": None, "pts": 0}
        self.on = {tid: [] for tid in self.ids}      # on-court names
        self._period_pts_start = {tid: 0 for tid in self.ids}
        self._sub_marks_done = set()
        self._clutch_paused = False
        self.pbp = []
        self.decisions = []

        paces = [self.teams[t]["team"]["pace"] for t in self.ids]
        avg_pace = sum(paces) / 2.0
        for tid in self.ids:
            hint = (self.plans.get(tid) or {}).get("pace")
            if hint == "fast":
                avg_pace += 2.0
            elif hint == "slow":
                avg_pace -= 2.0
        self.mean_poss_secs = 2880.0 / (2.0 * max(90.0, avg_pace))

    # ---------- accessors used by possession.py ----------
    def opp(self, tid):
        return self.away_id if tid == self.home_id else self.home_id

    def is_home(self, tid):
        return tid == self.home_id

    def drtg(self, tid):
        return self.teams[tid]["team"]["drtg"]

    def team_mods(self, tid):
        return self.teams[tid].get("modifiers", {})

    def plan_for(self, tid):
        return self.plans.get(tid, {})

    def on_court(self, tid):
        return [self._pl(tid, n) for n in self.on[tid]]

    def _pl(self, tid, name):
        for p in self.players[tid]:
            if p["name"] == name:
                return p
        raise KeyError(name)

    def score_of(self, tid):
        return self.box[tid].points

    def margin_for(self, tid):
        return self.score_of(tid) - self.score_of(self.opp(tid))

    def is_clutch(self):
        return self.quarter >= 4 and self.clock <= 300 and abs(self.margin_for(self.home_id)) <= 5

    def clock_str(self):
        m, s = divmod(int(max(0, self.clock)), 60)
        return f"{m}:{s:02d}"

    def period_label(self):
        return f"Q{self.quarter}" if self.quarter <= 4 else f"OT{self.quarter - 4}"

    def log(self, text, kind="event"):
        self.pbp.append({"period": self.period_label(), "clock": self.clock_str(),
                         "text": text, "kind": kind})

    # ---------- scoring / run / foul bookkeeping ----------
    def record_points(self, tid, pts):
        if self.run["team"] == tid:
            self.run["pts"] += pts
        else:
            self.run = {"team": tid, "pts": pts}
        r = self.run
        if r["pts"] >= 12 and not r.get("f12"):
            r["f12"] = True
            self.log(f"{self.teams[tid]['abbr']} on a {r['pts']}-0 run!", kind="run")
        elif r["pts"] >= 8 and not r.get("f8"):
            r["f8"] = True
            self.log(f"{self.teams[tid]['abbr']} on an {r['pts']}-0 run.", kind="run")

    def note_score_event(self, scoring_team):
        self._maybe_timeout(scored_on=self.opp(scoring_team))

    def note_empty(self, off_team):
        pass

    def charge_personal_foul(self, tid, name):
        p = self._pl(tid, name)
        p["pf"] += 1
        self.box[tid].add(name, pf=1)
        if p["pf"] >= self.R["fouls"]["personal_foulout"]:
            p["fouled_out"] = True
            if name in self.on[tid]:
                self.on[tid].remove(name)
                self._fill_lineup(tid)
            return True
        return False

    def add_team_foul(self, tid):
        self.team_fouls[tid] += 1
        return self.team_fouls[tid] >= self.R["fouls"]["team_foul_bonus_threshold"]

    # ---------- lineups / substitutions ----------
    def _available(self, tid):
        return [p for p in self.players[tid] if not p["fouled_out"]]

    def _cap_secs(self, p):
        inj = p.get("injury")
        cap = inj.get("minutes_cap") if inj else None
        return (cap or p["min"] + 6) * 60

    def _priority(self, tid, p, closers=False):
        if closers:
            return p["usg"] * 2 + p.get("clutch", 1.0) + p.get("def", 1.0) + p.get("form", 1.0)
        pr = p["min"] * 60 - p["secs"]                 # who is "owed" minutes
        if p["secs"] >= self._cap_secs(p):
            pr -= 100000
        if p["pf"] >= 5 and self.quarter < 4:          # protect foul-troubled starters
            pr -= 600
        return pr

    def _pick_five(self, tid, closers=False):
        avail = self._available(tid)
        avail.sort(key=lambda p: self._priority(tid, p, closers), reverse=True)
        five = avail[:5]
        # guarantee a big man for rebounding realism
        if not any(p["pos"] in POS_BIG for p in five):
            big = next((p for p in avail if p["pos"] in POS_BIG), None)
            if big and big not in five:
                five[-1] = big
        return [p["name"] for p in five]

    def _set_lineup(self, tid, closers=False):
        self.on[tid] = self._pick_five(tid, closers)

    def _fill_lineup(self, tid):
        while len(self.on[tid]) < 5:
            cand = [p for p in self._available(tid) if p["name"] not in self.on[tid]]
            if not cand:
                break
            cand.sort(key=lambda p: self._priority(tid, p), reverse=True)
            self.on[tid].append(cand[0]["name"])

    def _maybe_rotate(self):
        # one rotation pass mid-period (and clutch closers in Q4)
        qsec = self.R["clock"]["quarter_seconds"] if self.quarter <= 4 else self.R["clock"]["ot_seconds"]
        mid = qsec * 0.5
        key = (self.quarter, "mid")
        if self.clock <= mid and key not in self._sub_marks_done:
            self._sub_marks_done.add(key)
            closers = self.quarter >= 4 and self.clock <= 300 and abs(self.margin_for(self.home_id)) <= 8
            for tid in self.ids:
                self._set_lineup(tid, closers=closers)

    # ---------- timeouts ----------
    def _in_last3_q4(self):
        return self.quarter >= 4 and self.clock <= 180

    def _take_timeout(self, tid, reason, kind="timeout"):
        if self.timeouts[tid] <= 0:
            return False
        if self._in_last3_q4() and self.to_last3[tid] >= self.R["timeouts"]["max_in_last_3min_of_q4"]:
            return False
        self.timeouts[tid] -= 1
        if self._in_last3_q4():
            self.to_last3[tid] += 1
        self.run = {"team": None, "pts": 0}     # timeout halts the run
        self.log(f"{self.teams[tid]['abbr']} timeout ({self.timeouts[tid]} left) -- {reason}", kind=kind)
        return True

    def _maybe_timeout(self, scored_on):
        # mandatory TV timeouts
        t1 = self.R["timeouts"]["mandatory_first_trigger_sec"]
        t2 = self.R["timeouts"]["mandatory_second_trigger_sec"]
        if self.mandatory_taken == 0 and self.clock <= t1:
            self.mandatory_taken = 1
            self.log("Official TV timeout.", kind="official")
            return
        if self.mandatory_taken == 1 and self.clock <= t2:
            self.mandatory_taken = 2
            self.log("Official TV timeout.", kind="official")
            return
        # coach run-stopping timeout: the team being scored on may call one
        pol = (self.plan_for(scored_on) or {}).get("timeout_policy", {})
        thresh = pol.get("run_threshold", 8)
        min_clock = pol.get("min_clock_sec", 120)
        if (self.run["team"] == self.opp(scored_on) and self.run["pts"] >= thresh
                and self.clock >= min_clock):
            self._take_timeout(scored_on, f"stop a {self.run['pts']}-0 run")

    # ---------- period flow ----------
    def _start_period(self):
        self.team_fouls = {tid: 0 for tid in self.ids}
        self.mandatory_taken = 0
        if self.quarter <= 4:
            self.clock = self.R["clock"]["quarter_seconds"]
        else:
            self.clock = self.R["clock"]["ot_seconds"]
            self.timeouts = {tid: self.R["timeouts"]["per_team_overtime"] for tid in self.ids}
            self.to_last3 = {tid: 0 for tid in self.ids}
        self._period_pts_start = {tid: self.score_of(tid) for tid in self.ids}
        # possession arrow: alternate who starts each period
        self.next_off = self.home_id if self.quarter % 2 == 1 else self.away_id
        self._set_lineup(self.home_id)
        self._set_lineup(self.away_id)

    def _snapshot_quarter(self):
        for tid in self.ids:
            self.box[tid].quarter_pts.append(self.score_of(tid) - self._period_pts_start[tid])

    def _end_period(self):
        self._snapshot_quarter()
        hs, as_ = self.score_of(self.home_id), self.score_of(self.away_id)
        self.log(f"End {self.period_label()}: {self.teams[self.home_id]['abbr']} {hs}, "
                 f"{self.teams[self.away_id]['abbr']} {as_}.", kind="period")
        if self.quarter >= 4 and hs != as_:
            self._finalize()
            self.phase = "final"
        else:
            self.phase = "between"

    def _finalize(self):
        hs, as_ = self.score_of(self.home_id), self.score_of(self.away_id)
        winner = self.home_id if hs > as_ else self.away_id
        self.finished = True
        self.result = {
            "game_no": self.game_no, "host": self.home_id,
            "home": self.home_id, "away": self.away_id,
            "home_pts": hs, "away_pts": as_, "winner": winner,
            "overtime": self.quarter > 4,
            "box": {tid: self.box[tid].to_dict() for tid in self.ids},
            "pbp": self.pbp, "decisions": self.decisions,
        }
        self.log(f"FINAL: {self.teams[winner]['abbr']} win "
                 f"{max(hs, as_)}-{min(hs, as_)}.", kind="final")

    # ---------- end-game intentional fouling ----------
    def _maybe_intentional_foul(self, off):
        deff = self.opp(off)
        if self.quarter >= 4 and self.clock <= 30 and 1 <= self.margin_for(off) <= 7:
            # defense (deff) trails and fouls to stop the clock
            if self.timeouts[deff] >= 0:  # always allowed
                self.team_fouls[deff] += 1
                in_bonus = self.team_fouls[deff] >= self.R["fouls"]["team_foul_bonus_threshold"]
                shooter = self.rng.weighted(self.on_court(off), [p["usg"] for p in self.on_court(off)])
                fouler = self.rng.weighted(self.on_court(deff), [1.0 for _ in self.on_court(deff)])
                self.charge_personal_foul(deff, fouler["name"])
                if in_bonus:
                    made = sum(1 for _ in range(2) if self.rng.chance(shooter["ft_pct"]))
                    self.box[off].add(shooter["name"], ftm=made, fta=2, pts=made)
                    if made:
                        self.record_points(off, made)
                self.log(f"{fouler['name']} ({deff}) intentional foul, sends "
                         f"{shooter['name']} to the line.", kind="strategy")
                return True
        return False

    def _credit_time(self, elapsed):
        for tid in self.ids:
            for p in self.on_court(tid):
                p["secs"] += elapsed
                self.box[tid].add(p["name"], secs=elapsed)

    def _possession_tick(self):
        off = self.next_off
        self._maybe_rotate()
        if self._maybe_intentional_foul(off):
            elapsed = 3.0
            self._credit_time(elapsed)
            self.clock -= elapsed
            return
        elapsed, nxt = run_possession(self, off, self.opp(off))
        self._credit_time(elapsed)
        self.clock -= elapsed
        self.next_off = nxt

    # ---------- public stepping ----------
    def advance(self, stop_at):
        """Run until `stop_at` ('halftime'|'clutch'|'end') or game over.
        Returns the checkpoint reached: 'halftime' | 'clutch' | 'end'."""
        while True:
            if self.phase == "final":
                return "end"
            if self.phase == "pre_period":
                self._start_period()
                self.phase = "in_period"
            if self.phase == "in_period":
                if (stop_at == "clutch" and not self._clutch_paused
                        and self.quarter == 4 and self.clock <= 180
                        and abs(self.margin_for(self.home_id)) <= 8):
                    self._clutch_paused = True
                    return "clutch"
                self._possession_tick()
                if self.clock <= 0:
                    self._end_period()
                continue
            if self.phase == "between":
                if self.quarter == 2 and stop_at == "halftime":
                    return "halftime"
                self.quarter += 1
                self.phase = "pre_period"
                continue

    # ---------- agent decisions ----------
    def apply_plan_delta(self, tid, delta, label=None):
        """Merge a coach's halftime/clutch adjustment into the team plan."""
        delta = sanitize_plan(delta)
        plan = self.plans.setdefault(tid, {})
        for k, v in delta.items():
            if isinstance(v, dict) and isinstance(plan.get(k), dict):
                plan[k].update(v)
            else:
                plan[k] = v
        self.decisions.append({"period": self.period_label(), "clock": self.clock_str(),
                               "team": tid, "label": label or "adjustment", "delta": delta})
        self.log(f"{self.teams[tid]['abbr']} ({self.teams[tid]['coach']}) adjusts: "
                 f"{label or delta}", kind="coach")

    # ---------- serialization (cross-process resume) ----------
    def serialize(self):
        return {
            "seed": self.seed, "game_no": self.game_no,
            "home_id": self.home_id, "away_id": self.away_id,
            "rng": self.rng.get_state(),
            "players": self.players,
            "box": {tid: self.box[tid].serialize() for tid in self.ids},
            "plans": self.plans, "quarter": self.quarter, "clock": self.clock,
            "phase": self.phase, "finished": self.finished, "result": self.result,
            "team_fouls": self.team_fouls, "timeouts": self.timeouts,
            "to_last3": self.to_last3, "mandatory_taken": self.mandatory_taken,
            "next_off": self.next_off, "run": self.run, "on": self.on,
            "period_pts_start": self._period_pts_start,
            "sub_marks_done": list(self._sub_marks_done),
            "clutch_paused": self._clutch_paused,
            "pbp": self.pbp, "decisions": self.decisions,
            "mean_poss_secs": self.mean_poss_secs,
        }

    @classmethod
    def deserialize(cls, d):
        obj = cls.__new__(cls)
        obj.rng = RNG(state=d["rng"])
        obj.seed = d["seed"]
        obj.game_no = d["game_no"]
        obj.home_id = d["home_id"]
        obj.away_id = d["away_id"]
        obj.ids = [obj.home_id, obj.away_id]
        obj.R = rules.load_rules()
        obj.teams = {tid: rules.load_team(tid) for tid in obj.ids}
        obj.players = d["players"]
        obj.box = {tid: BoxScore.deserialize(d["box"][tid]) for tid in obj.ids}
        obj.plans = d["plans"]
        obj.quarter = d["quarter"]
        obj.clock = d["clock"]
        obj.phase = d["phase"]
        obj.finished = d["finished"]
        obj.result = d["result"]
        obj.team_fouls = d["team_fouls"]
        obj.timeouts = d["timeouts"]
        obj.to_last3 = d["to_last3"]
        obj.mandatory_taken = d["mandatory_taken"]
        obj.next_off = d["next_off"]
        obj.run = d["run"]
        obj.on = d["on"]
        obj._period_pts_start = d["period_pts_start"]
        obj._sub_marks_done = set(tuple(x) for x in d["sub_marks_done"])
        obj._clutch_paused = d["clutch_paused"]
        obj.pbp = d["pbp"]
        obj.decisions = d["decisions"]
        obj.mean_poss_secs = d["mean_poss_secs"]
        return obj

    def checkpoint(self, reached):
        """Compact state summary handed to coach agents at a pause."""
        h, a = self.home_id, self.away_id
        def leaders(tid):
            ps = sorted([l for l in self.box[tid].lines.values() if l["secs"] > 0],
                        key=lambda l: l["pts"], reverse=True)[:3]
            return [f"{l['name']} {l['pts']}p" for l in ps]
        return {
            "reached": reached, "game_no": self.game_no,
            "period": self.period_label(), "clock": self.clock_str(),
            "score": {h: self.score_of(h), a: self.score_of(a)},
            "margin_home": self.margin_for(h),
            "timeouts": dict(self.timeouts),
            "team_fouls": dict(self.team_fouls),
            "run": self.run,
            "leaders": {h: leaders(h), a: leaders(a)},
            "foul_trouble": {tid: [p["name"] for p in self.players[tid]
                                   if p["pf"] >= 4 and not p["fouled_out"]] for tid in self.ids},
            "is_clutch": self.is_clutch(),
        }
