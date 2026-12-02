"""CLI for the unfinished HTN planner and independent plan validation."""
import argparse
from pathlib import Path
from .domain import repair_bridge_and_return_goal
from .planner import plan
from .scenarios import load_scenario
from .trace import Trace
from .validation import PlanValidationError, validate_plan
from .world import display

DEFAULT = Path(__file__).resolve().parent.parent / "scenarios/02_bridge_repair.json"
MISSION_GOALS = {
    "retrieve_supplies": None,
    "repair_bridge_and_return": repair_bridge_and_return_goal,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", nargs="?", type=Path, default=DEFAULT)
    parser.add_argument(
        "--mission",
        choices=("retrieve_supplies", "repair_bridge_and_return"),
        default="retrieve_supplies",
        help="mission to plan (default: retrieve_supplies)",
    )
    args = parser.parse_args()
    try:
        scenario = load_scenario(args.scenario)
    except (OSError, ValueError, TypeError) as exc:
        print(f"Scenario error: {exc}")
        return 1
    mission_goal = MISSION_GOALS[args.mission]
    if mission_goal is None:
        print(f"Scenario: {scenario.name} (expected solvable: {scenario.expected_solvable})")
    else:
        print(f"Scenario: {scenario.name} (mission: {args.mission}; expected_solvable is not used)")
    print(display(scenario.state))
    trace = Trace()
    try:
        result = plan(scenario.state, [args.mission], trace)
    except NotImplementedError as exc:
        print(f"\nUNFINISHED — {exc}")
        print("Simulator is ready. Passing simulator tests does not verify the unfinished planner.")
        return 2
    finally:
        print(f"\nPlanning trace:\n{trace.render()}")
    if result is None:
        print("Planner reported failure (None).")
        if mission_goal is not None:
            return 1
        return 1 if scenario.expected_solvable else 0
    try:
        if mission_goal is None:
            final = validate_plan(scenario.state, result)
        else:
            final = validate_plan(scenario.state, result, goal=mission_goal)
    except PlanValidationError as exc:
        print(f"Invalid plan: {exc}")
        return 1
    print(f"Validated plan: {result}\n{display(final)}")
    if mission_goal is None and not scenario.expected_solvable:
        print("Unexpected success: inspect the scenario's expected result.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
