"""Render a route profile; selecting a profile is not a legal decision."""
import json
import sys
from pathlib import Path

PROFILES = Path(__file__).resolve().parent.parent / "knowledge" / "workflows" / "profiles.json"


def plan(route):
    data = json.loads(PROFILES.read_text(encoding="utf-8"))
    if route not in data["profiles"]:
        raise ValueError("unknown route; human route review required")
    profile = data["profiles"][route]
    return {"route": route, "stages": [{"id": s, "status": "outstanding"} for s in data["stages"]], "references": profile["references"], "specialist_checks": profile["specialist_checks"], "human_review_required": True}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m src.workflow ROUTE")
    try:
        print(json.dumps(plan(sys.argv[1]), indent=2))
    except ValueError as exc:
        raise SystemExit(str(exc))
