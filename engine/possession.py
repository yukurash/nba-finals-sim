"""Single-possession probabilistic model.

Drives one offensive trip (which may include offensive rebounds) and mutates the
Game's score, box score, fouls and play-by-play. All "real-data" inputs come from
the player/team JSON; all psychological context (home court, clutch, form,
fatigue/rust, injuries) is applied here as multipliers/additives.
"""
from . import rules

# ---- calibration knobs (tuned so team scores land in a realistic band) ----
MAKE_GLOBAL = 1.045      # global scalar on make probability
DEF_ONBALL_K = 0.18      # how much an on-ball defender's `def` rating matters
TOV_GLOBAL = 0.92        # global scalar on turnover rate
NONSHOOT_FOUL_P = 0.055  # chance of a non-shooting defensive foul per possession
SHOOT_FOUL_2 = 0.50      # shooting-foul share for 2pt attempts (x ft_rate)
SHOOT_FOUL_3 = 0.12      # shooting-foul share for 3pt attempts (x ft_rate)
BLOCK_GLOBAL = 0.035     # scalar converting team shot-blocking into block chance
DOUBLE_TARGET_MULT = 0.90    # target's make when doubled
DOUBLE_OFF_MULT = 1.035      # teammates' make when their man helps (open looks)
DOUBLE_TOV_ADD = 0.03        # extra turnover risk for a doubled star


def _pick_shooter(game, off):
    players = game.on_court(off)
    plan = game.plan_for(off)
    boosts = plan.get("usage_boost", {}) if plan else {}
    weights = []
    for p in players:
        w = p["usg"] + boosts.get(p["name"], 0.0)
        # clutch: funnel usage to clutch-rated players
        if game.is_clutch():
            w *= (0.6 + 0.4 * p.get("clutch", 1.0)) * (1.0 + (p.get("clutch", 1.0) - 1.0) * 3)
        weights.append(max(0.01, w))
    return game.rng.weighted(players, weights)


def _on_ball_defender(game, deff, shooter):
    players = game.on_court(deff)
    plan = game.plan_for(deff)
    focus = plan.get("defense_focus") if plan else None
    if focus and focus.get("target") == shooter["name"]:
        # the assigned stopper guards the target
        stopper = max(players, key=lambda p: p.get("def", 1.0))
        return stopper, focus
    # otherwise the best available wing/positional defender, lightly randomized
    return game.rng.weighted(players, [p.get("def", 1.0) ** 2 for p in players]), None


def _shot_type(game, off, shooter):
    plan = game.plan_for(off)
    emph = plan.get("three_emphasis", 1.0) if plan else 1.0
    tr = min(0.85, shooter["three_rate"] * emph)
    return "three" if game.rng.chance(tr) else "two"


def _make_prob(game, off, deff, shooter, defender, shot_type, def_focus):
    base = shooter["fg3_pct"] if shot_type == "three" else shooter["fg2_pct"]
    mult = MAKE_GLOBAL * shooter.get("form", 1.0)
    inj = shooter.get("injury")
    if inj:
        mult *= inj.get("efficiency_mult", 1.0)

    # team defense (lower opponent DRTG => tougher shot)
    mult *= rules.LEAGUE_DRTG / game.drtg(deff)
    # on-ball defender quality
    mult *= (1.0 - DEF_ONBALL_K * (defender.get("def", 1.0) - 1.0))
    # double team: the target is smothered, but a teammate is left open
    if def_focus and def_focus.get("scheme") == "double":
        if def_focus.get("target") == shooter["name"]:
            mult *= DOUBLE_TARGET_MULT
        else:
            mult *= DOUBLE_OFF_MULT

    # clutch shooting psychology
    if game.is_clutch():
        mult *= shooter.get("clutch", 1.0)
        mult *= 0.97  # defenses tighten in the clutch

    prob = base * mult

    # home court / road (eFG additive, ~2.5 pts/game)
    mods = game.team_mods(off)
    if game.is_home(off):
        prob += mods.get("home_court_efg_bonus", 0.0)
    else:
        prob -= mods.get("road_efg_penalty", 0.0)

    # fatigue (Q4) and rust (Q1 of designated games)
    if game.quarter == 4:
        prob *= mods.get("q4_fatigue_mult", 1.0)
    if game.quarter == 1 and game.game_no in mods.get("q1_rust_games", []):
        prob *= mods.get("q1_rust_mult", 1.0)

    # garbage time: blowouts in the 4th feature bench units and clock-milking
    if game.quarter >= 4 and abs(game.margin_for(off)) >= 18:
        prob *= 0.95

    return max(0.02, min(0.97, prob))


def _credit_assist(game, off, shooter, shot_type):
    mates = [p for p in game.on_court(off) if p["name"] != shooter["name"]]
    if not mates:
        return
    p_ast = 0.85 if shot_type == "three" else 0.58
    if game.rng.chance(p_ast):
        passer = game.rng.weighted(mates, [m.get("ast", 0.1) + 0.02 for m in mates])
        game.box[off].add(passer["name"], ast=1)


def _free_throws(game, off, shooter, n):
    made = 0
    for _ in range(n):
        if game.rng.chance(shooter["ft_pct"]):
            made += 1
    game.box[off].add(shooter["name"], ftm=made, fta=n, pts=made)
    if made:
        game.record_points(off, made)
    return made


def _rebound(game, off, deff):
    off_w = [(p, p.get("oreb_w", 1.0)) for p in game.on_court(off)]
    def_w = [(p, p.get("dreb_w", 1.0)) for p in game.on_court(deff)]
    so = sum(w for _, w in off_w)
    sd = sum(w for _, w in def_w)
    if game.rng.chance(so / (so + sd)):
        p = game.rng.weighted([x[0] for x in off_w], [x[1] for x in off_w])
        game.box[off].add(p["name"], oreb=1)
        return "oreb"
    p = game.rng.weighted([x[0] for x in def_w], [x[1] for x in def_w])
    game.box[deff].add(p["name"], dreb=1)
    return "dreb"


def _commit_foul(game, deff, shooter_team, drawn_player, shooting, shot_type, made):
    """Charge a foul to a defender; resolve free throws. Returns FTs awarded."""
    defs = game.on_court(deff)
    fouler = game.rng.weighted(defs, [1.0 for _ in defs])
    fouled_out = game.charge_personal_foul(deff, fouler["name"])
    in_bonus = game.add_team_foul(deff)
    fts = 0
    if shooting:
        if shot_type == "three":
            fts = 1 if made else 3
        else:
            fts = 1 if made else 2
    elif in_bonus:
        fts = 2  # bonus free throws on a non-shooting foul
    if fts:
        _free_throws(game, shooter_team, drawn_player, fts)
    if fouled_out:
        game.log(f"{fouler['name']} ({deff}) fouls out.", kind="foulout")
    return fts


def run_possession(game, off, deff):
    """Resolve one offensive possession. Returns (elapsed_seconds, next_offense)."""
    rng = game.rng
    elapsed = max(3.0, rng.uniform(game.mean_poss_secs - 6, game.mean_poss_secs + 6))

    while True:  # loop continues only on an offensive rebound
        shooter = _pick_shooter(game, off)
        defender, focus = _on_ball_defender(game, deff, shooter)
        def_focus = (game.plan_for(deff) or {}).get("defense_focus")

        # turnover?
        tov = shooter.get("tov_rate", 0.12) * TOV_GLOBAL
        tov *= rules.LEAGUE_DRTG / game.drtg(deff)  # better defense forces more TOs
        if (def_focus and def_focus.get("scheme") == "double"
                and def_focus.get("target") == shooter["name"]):
            tov += DOUBLE_TOV_ADD
        if rng.chance(tov):
            game.box[off].add(shooter["name"], tov=1)
            if rng.chance(0.55):
                thief = rng.weighted(game.on_court(deff),
                                     [p.get("stl", 0.5) + 0.1 for p in game.on_court(deff)])
                game.box[deff].add(thief["name"], stl=1)
            game.note_empty(off)
            return elapsed, deff

        # non-shooting defensive foul (drives the bonus)
        if rng.chance(NONSHOOT_FOUL_P):
            drawn = shooter
            fts = _commit_foul(game, deff, off, drawn, shooting=False,
                               shot_type=None, made=False)
            if fts:  # bonus -> free throws, possession ends
                game.note_score_event(off)
                return elapsed, deff
            # not in bonus: ball stays with offense, little time off
            elapsed += rng.uniform(2, 5)
            continue

        # shot attempt
        shot_type = _shot_type(game, off, shooter)
        prob = _make_prob(game, off, deff, shooter, defender, shot_type, def_focus)

        # block (on 2pt attempts mostly)
        blocked = False
        if shot_type == "two":
            blk_strength = sum(p.get("blk", 0.0) for p in game.on_court(deff))
            if rng.chance(min(0.14, blk_strength * BLOCK_GLOBAL)):
                blocked = True
                blocker = rng.weighted(game.on_court(deff),
                                       [p.get("blk", 0.1) + 0.05 for p in game.on_court(deff)])
                game.box[deff].add(blocker["name"], blk=1)

        made = (not blocked) and rng.chance(prob)
        is_three = shot_type == "three"
        game.box[off].add(shooter["name"], fga=1, tpa=1 if is_three else 0)

        # shooting foul?
        foul_p = shooter.get("ft_rate", 0.2) * (SHOOT_FOUL_3 if is_three else SHOOT_FOUL_2)
        shooting_foul = rng.chance(foul_p) and not blocked

        if made:
            pts = 3 if is_three else 2
            game.box[off].add(shooter["name"], fgm=1, tpm=1 if is_three else 0, pts=pts)
            game.record_points(off, pts)
            _credit_assist(game, off, shooter, shot_type)
            if shooting_foul:  # and-1
                _commit_foul(game, deff, off, shooter, shooting=True,
                             shot_type=shot_type, made=True)
            game.note_score_event(off)
            return elapsed, deff

        # missed
        if shooting_foul:
            _commit_foul(game, deff, off, shooter, shooting=True,
                         shot_type=shot_type, made=False)
            game.note_score_event(off)
            return elapsed, deff

        result = _rebound(game, off, deff)
        if result == "dreb":
            game.note_empty(off)
            return elapsed, deff
        # offensive rebound: reset to a 14s "second chance", keep possession
        elapsed += rng.uniform(3, 8)
        # loop again
