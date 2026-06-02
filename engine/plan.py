"""Defensive sanitization of agent-produced plans / deltas.

LLM coaches don't always honor the schema (wrong types, out-of-range values, extra
keys). Every plan entering the engine is coerced here so a messy agent response can
never crash or distort the simulation. Invalid keys are dropped (so a delta won't
override good state with garbage).
"""

VALID_PACE = {"fast", "normal", "slow"}
VALID_SCHEME = {"drop", "switch", "double"}


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _clamp(x, lo, hi):
    return max(lo, min(hi, x))


def sanitize_plan(raw):
    if not isinstance(raw, dict):
        return {}
    out = {}

    if raw.get("pace") in VALID_PACE:
        out["pace"] = raw["pace"]

    te = _num(raw.get("three_emphasis"))
    if te is not None:
        out["three_emphasis"] = _clamp(te, 0.85, 1.25)

    ub = raw.get("usage_boost")
    if isinstance(ub, dict):
        clean = {}
        for name, v in ub.items():
            val = _num(v)
            if val is not None and isinstance(name, str):
                # agents sometimes send multipliers (~1.2) instead of deltas; treat
                # anything >=0.5 as "they meant a boost" and cap to the max delta.
                if val >= 0.5:
                    val = 0.05
                elif val <= -0.5:
                    val = -0.05
                clean[name] = _clamp(val, -0.06, 0.06)
        if clean:
            out["usage_boost"] = clean

    df = raw.get("defense_focus")
    if isinstance(df, dict) and isinstance(df.get("target"), str):
        scheme = df.get("scheme")
        inten = _num(df.get("intensity"))
        out["defense_focus"] = {
            "target": df["target"],
            "scheme": scheme if scheme in VALID_SCHEME else "drop",
            "intensity": _clamp(inten, 0.85, 1.25) if inten is not None else 1.0,
        }

    tp = raw.get("timeout_policy")
    if isinstance(tp, dict):
        rt = _num(tp.get("run_threshold"))
        mc = _num(tp.get("min_clock_sec"))
        policy = {}
        if rt is not None:
            policy["run_threshold"] = int(_clamp(rt, 6, 12))
        if mc is not None:
            policy["min_clock_sec"] = int(_clamp(mc, 20, 180))
        if policy:
            out["timeout_policy"] = policy

    if isinstance(raw.get("notes"), str):
        out["notes"] = raw["notes"][:240]

    return out
