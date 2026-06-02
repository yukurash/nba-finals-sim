"""2026 NBA Finals simulation engine (deterministic harness).

The engine owns everything that must be exact: clock, shot clock, scoring,
fouls, NBA timeout rules, and best-of-7 series management. LLM agents (coaches,
referee, players) influence it only through structured *plans* passed in at
decision points -- see engine/__main__.py for the orchestration CLI.
"""
