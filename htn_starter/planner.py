"""Recursive HTN planning with backtracking and greedy comparison."""
from .actions import ACTIONS, ActionError, apply_action
from .domain import METHODS
from .world import State
from .trace import Trace

MAX_SEARCH_DEPTH = 100
MAX_SEARCH_NODES = 10_000


def _search(state: State, tasks: list[str], trace: Trace,
            allow_backtracking: bool) -> list[str] | None:
    visited_nodes = 0
    node_limit_reached = False

    def solve(current: State, pending: list[str], depth: int) -> list[str] | None:
        nonlocal visited_nodes, node_limit_reached
        if depth > MAX_SEARCH_DEPTH:
            trace.record("condition_failed", f"search depth limit ({MAX_SEARCH_DEPTH}) reached", depth)
            return None
        if visited_nodes >= MAX_SEARCH_NODES:
            node_limit_reached = True
            trace.record("condition_failed", f"search node limit ({MAX_SEARCH_NODES}) reached", depth)
            return None
        visited_nodes += 1

        if not pending:
            return []

        task = pending[0]
        remaining = pending[1:]
        if task in ACTIONS:
            try:
                next_state = apply_action(current, task)
            except ActionError as exc:
                trace.record("condition_failed", str(exc), depth)
                return None
            rest_plan = solve(next_state, remaining, depth)
            if rest_plan is None:
                return None
            return [task, *rest_plan]

        if task not in METHODS:
            trace.record("condition_failed", f"unknown task: {task}", depth)
            return None

        trace.record("expand", task, depth)
        for method_index, method in enumerate(METHODS[task]):
            trace.record("method", f"{task}: {method.__name__}", depth)
            subtasks = method(current)
            if subtasks is None:
                trace.record("condition_failed", f"{method.__name__} does not apply", depth)
                continue
            branch_plan = solve(current, [*subtasks, *remaining], depth + 1)
            if branch_plan is not None:
                return branch_plan
            if node_limit_reached:
                return None
            if not allow_backtracking:
                return None
            if method_index + 1 < len(METHODS[task]):
                trace.record(
                    "backtrack",
                    f"{task}: {method.__name__} failed; trying the next method",
                    depth,
                )
                continue
            return None
        return None

    result = solve(state, list(tasks), 0)
    trace.record("plan", f"success: {result}" if result is not None else "failure")
    return result


def plan(state: State, tasks: list[str], trace: Trace) -> list[str] | None:
    return _search(state, tasks, trace, allow_backtracking=True)


def greedy_plan(state: State, tasks: list[str], trace: Trace) -> list[str] | None:
    return _search(state, tasks, trace, allow_backtracking=False)
