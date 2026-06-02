"""Data loading + NBA rule constants."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
STATE = os.path.join(ROOT, "state")
WEB_DATA = os.path.join(ROOT, "web", "data")

# League baselines used to normalize defensive impact on shooting.
LEAGUE_DRTG = 113.0
LEAGUE_AVG_PACE = 100.0


def _load(name):
    with open(os.path.join(DATA, name), "r", encoding="utf-8") as f:
        return json.load(f)


def load_rules():
    return _load("rules.json")


def load_team(team_id):
    fname = {"SAS": "spurs.json", "NYK": "knicks.json"}[team_id]
    return _load(fname)


def load_context():
    return _load("context.json")


def ensure_dirs():
    os.makedirs(STATE, exist_ok=True)
    os.makedirs(WEB_DATA, exist_ok=True)
