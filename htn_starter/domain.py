"""Compound tasks and ordered methods; broken-bridge repair starts at camp or riverbank."""
from typing import Callable
from .world import State

Method = Callable[[State], list[str] | None]


def repair_bridge_and_return_goal(state: State) -> bool:
    return state.bridge_usable and state.location == "camp"


def already_complete(state: State) -> list[str] | None:
    if state.location == "camp" and state.supplies_collected:
        return []
    return None


def complete_mission(state: State) -> list[str] | None:
    if state.location == "camp" and state.supplies_collected:
        return None
    if state.supplies_collected:
        return ["return_to_camp"]
    return ["prepare_resources", "reach_island", "collect_supplies", "return_to_camp"]


def gather_store(state: State) -> list[str] | None:
    if state.location == "camp" and (state.store_wood > 0 or state.store_rope > 0):
        return ["gather_materials"]
    return None


def no_store_materials(state: State) -> list[str] | None:
    if state.store_wood == 0 and state.store_rope == 0:
        return []
    return None


def reach_by_raft(state: State) -> list[str] | None:
    if state.location == "island":
        return []
    if state.location not in ("camp", "riverbank"):
        return None
    subtasks = ["move_to_riverbank"] if state.location == "camp" else []
    if state.raft_location is None:
        if state.wood < 1 or state.rope < 1:
            return None
        subtasks.append("build_raft")
    elif state.raft_location != "riverbank":
        return None
    subtasks.append("cross_raft")
    return subtasks


def reach_by_bridge(state: State) -> list[str] | None:
    if state.location == "island":
        return []
    if state.location not in ("camp", "riverbank"):
        return None
    subtasks = ["move_to_riverbank"] if state.location == "camp" else []
    if not state.bridge_usable:
        if state.wood < 2:
            return None
        subtasks.append("repair_bridge")
    subtasks.append("cross_bridge")
    return subtasks


def return_by_bridge(state: State) -> list[str] | None:
    if state.location == "camp":
        return []
    if state.location == "riverbank":
        return ["move_to_camp"]
    if state.location == "island" and state.bridge_usable:
        return ["cross_bridge", "move_to_camp"]
    return None


def return_by_raft(state: State) -> list[str] | None:
    if state.location == "camp":
        return []
    if state.location == "riverbank":
        return ["move_to_camp"]
    if state.location == "island" and state.raft_location == "island":
        return ["cross_raft", "move_to_camp"]
    return None


def bridge_already_usable(state: State) -> list[str] | None:
    if state.bridge_usable:
        return ["return_to_camp"]
    return None


def bridge_needs_repair(state: State) -> list[str] | None:
    if not state.bridge_usable:
        return ["prepare_resources", "repair_bridge_at_riverbank", "return_to_camp"]
    return None


def repair_from_camp(state: State) -> list[str] | None:
    if state.location == "camp" and not state.bridge_usable and state.wood >= 2:
        return ["move_to_riverbank", "repair_bridge"]
    return None


def repair_from_riverbank(state: State) -> list[str] | None:
    if state.location == "riverbank" and not state.bridge_usable and state.wood >= 2:
        return ["repair_bridge"]
    return None


METHODS: dict[str, list[Method]] = {
    "retrieve_supplies": [already_complete, complete_mission],
    "reach_island": [reach_by_raft, reach_by_bridge],
    "prepare_resources": [gather_store, no_store_materials],
    "return_to_camp": [return_by_bridge, return_by_raft],
    "repair_bridge_and_return": [bridge_already_usable, bridge_needs_repair],
    "repair_bridge_at_riverbank": [repair_from_camp, repair_from_riverbank],
}
