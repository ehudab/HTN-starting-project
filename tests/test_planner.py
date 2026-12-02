"""Acceptance tests for the HTN planner."""
from dataclasses import asdict
from pathlib import Path
import unittest
from unittest.mock import patch

from htn_starter.domain import METHODS, repair_bridge_and_return_goal
from htn_starter.planner import greedy_plan, plan
from htn_starter.scenarios import load_scenario
from htn_starter.trace import Trace
from htn_starter.validation import PlanValidationError, validate_plan
from htn_starter.world import State


class PlannerTests(unittest.TestCase):
    def test_public_scenarios(self):
        scenario_paths = sorted((Path(__file__).resolve().parents[1] / 'scenarios').glob('*.json'))
        self.assertEqual(len(scenario_paths), 7)
        for path in scenario_paths:
            scenario = load_scenario(path)
            with self.subTest(scenario=scenario.name):
                result = plan(scenario.state, ['retrieve_supplies'], Trace())
                if scenario.expected_solvable:
                    self.assertIsNotNone(result)
                    validate_plan(scenario.state, result)
                else:
                    self.assertIsNone(result)

    def test_backtracking_trace(self):
        path = Path(__file__).resolve().parents[1] / 'scenarios' / '02_bridge_repair.json'
        scenario = load_scenario(path)
        trace = Trace()
        result = plan(scenario.state, ['retrieve_supplies'], trace)

        self.assertIsNotNone(result)
        validate_plan(scenario.state, result)
        self.assertIn('repair_bridge', result)

        raft_index = next(i for i, line in enumerate(trace.lines)
                          if '[method] reach_island: reach_by_raft' in line)
        failure_index = next(i for i, line in enumerate(trace.lines)
                             if '[condition_failed] collect_supplies:' in line)
        backtrack_index = next(i for i, line in enumerate(trace.lines)
                               if '[backtrack] reach_island: reach_by_raft failed' in line)
        bridge_index = next(i for i, line in enumerate(trace.lines)
                            if '[method] reach_island: reach_by_bridge' in line)
        self.assertLess(raft_index, failure_index)
        self.assertLess(failure_index, backtrack_index)
        self.assertLess(backtrack_index, bridge_index)

    def test_greedy_comparison(self):
        scenarios_dir = Path(__file__).resolve().parents[1] / 'scenarios'
        bridge_repair = load_scenario(scenarios_dir / '02_bridge_repair.json')
        greedy_trace = Trace()
        greedy_result = greedy_plan(bridge_repair.state, ['retrieve_supplies'], greedy_trace)
        self.assertIsNone(greedy_result)
        self.assertTrue(any('[method] reach_island: reach_by_raft' in line
                            for line in greedy_trace.lines))
        self.assertTrue(any('[condition_failed] collect_supplies:' in line
                            for line in greedy_trace.lines))
        self.assertFalse(any('[backtrack]' in line for line in greedy_trace.lines))
        self.assertFalse(any('reach_by_bridge' in line for line in greedy_trace.lines))

        htn_trace = Trace()
        htn_result = plan(bridge_repair.state, ['retrieve_supplies'], htn_trace)
        self.assertIsNotNone(htn_result)
        validate_plan(bridge_repair.state, htn_result)
        self.assertTrue(any('[backtrack] reach_island: reach_by_raft failed' in line
                            for line in htn_trace.lines))

        new_raft = load_scenario(scenarios_dir / '03_new_raft.json')
        greedy_success = greedy_plan(new_raft.state, ['retrieve_supplies'], Trace())
        self.assertIsNotNone(greedy_success)
        validate_plan(new_raft.state, greedy_success)

    def test_planner_contract(self):
        self.assertEqual(plan(State(), [], Trace()), [])
        self.assertEqual(
            plan(State(supplies_collected=True), ['retrieve_supplies'], Trace()), []
        )
        self.assertIsNone(plan(State(), ['unknown_task'], Trace()))

    def test_inputs_never_mutated(self):
        cases = [(State(wood=2, rope=1), True), (State(), False)]
        for state, expected_success in cases:
            tasks = ['retrieve_supplies']
            state_before = asdict(state)
            tasks_before = tasks.copy()
            result = plan(state, tasks, Trace())
            with self.subTest(state=state):
                if expected_success:
                    self.assertIsNotNone(result)
                else:
                    self.assertIsNone(result)
                self.assertEqual(asdict(state), state_before)
                self.assertEqual(tasks, tasks_before)

    def test_search_limits_stop_cyclic_methods(self):
        def repeat_cycle(state):
            return ['_cycle_for_limit_test']

        with patch.dict(METHODS, {'_cycle_for_limit_test': [repeat_cycle]}):
            with patch('htn_starter.planner.MAX_SEARCH_DEPTH', 3):
                depth_trace = Trace()
                self.assertIsNone(plan(State(), ['_cycle_for_limit_test'], depth_trace))
                self.assertIn('search depth limit', '\n'.join(depth_trace.lines))

            with patch('htn_starter.planner.MAX_SEARCH_DEPTH', 100):
                with patch('htn_starter.planner.MAX_SEARCH_NODES', 3):
                    node_trace = Trace()
                    self.assertIsNone(plan(State(), ['_cycle_for_limit_test'], node_trace))
                    self.assertIn('search node limit', '\n'.join(node_trace.lines))

    def test_bonus_already_complete_scenario(self):
        path = Path(__file__).resolve().parents[1] / 'scenarios' / 'bonus' / '08_supplies_already_collected.json'
        scenario = load_scenario(path)
        result = plan(scenario.state, ['retrieve_supplies'], Trace())
        self.assertEqual(result, [])
        validate_plan(scenario.state, result)

    def test_bonus_starting_island_scenario(self):
        path = Path(__file__).resolve().parents[1] / 'scenarios' / 'bonus' / '09_starting_on_island.json'
        scenario = load_scenario(path)
        result = plan(scenario.state, ['retrieve_supplies'], Trace())
        self.assertIsNotNone(result)
        final = validate_plan(scenario.state, result)
        self.assertEqual(final.location, 'camp')

    def test_bonus_starting_riverbank_scenario(self):
        path = Path(__file__).resolve().parents[1] / 'scenarios' / 'bonus' / '10_starting_at_riverbank.json'
        scenario = load_scenario(path)
        trace = Trace()
        result = plan(scenario.state, ['retrieve_supplies'], trace)
        self.assertIsNotNone(result)
        final = validate_plan(scenario.state, result)
        self.assertEqual(final.location, 'camp')
        self.assertIn('repair_bridge', result)
        self.assertNotIn('move_to_riverbank', result)
        self.assertTrue(any('[backtrack] reach_island: reach_by_raft failed' in line
                            for line in trace.lines))

    def test_repair_bridge_mission_with_usable_bridge(self):
        state = State(bridge_usable=True)
        result = plan(state, ['repair_bridge_and_return'], Trace())
        self.assertEqual(result, [])
        with self.assertRaises(PlanValidationError):
            validate_plan(state, result)
        validate_plan(state, result, goal=repair_bridge_and_return_goal)

    def test_repair_bridge_mission_gathers_store_materials(self):
        state = State(store_wood=2)
        result = plan(state, ['repair_bridge_and_return'], Trace())
        self.assertIsNotNone(result)
        self.assertIn('gather_materials', result)
        self.assertIn('repair_bridge', result)
        self.assertLess(result.index('gather_materials'), result.index('repair_bridge'))
        final = validate_plan(state, result, goal=repair_bridge_and_return_goal)
        self.assertTrue(final.bridge_usable)
        self.assertEqual(final.location, 'camp')

    def test_repair_bridge_mission_fails_with_insufficient_wood(self):
        state = State(wood=1)
        result = plan(state, ['repair_bridge_and_return'], Trace())
        self.assertIsNone(result)
