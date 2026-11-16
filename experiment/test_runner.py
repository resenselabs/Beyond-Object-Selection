"""Offline runner checks; no model endpoint is contacted."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import threading
import unittest
from unittest.mock import patch
from test_simulator import case, decision
from simulator import initial_state, observation
from run_experiment import (assert_public, lexical_rank, baseline_decision, run_episode,
                            score_episode, SCIENTIFIC_FILES, make_freeze, verify_freeze,
                            call_claude, write_outputs, CONFIG)


class RunnerChecks(unittest.TestCase):
    def test_recursive_leak_detection(self):
        with self.assertRaises(ValueError):
            assert_public({"history": [{"nested": {"target_id": "o1"}}]})
        assert_public(observation(initial_state(case(), "none")))

    def test_baseline_has_no_private_information(self):
        c = case(); state = initial_state(c, "none")
        first = baseline_decision(observation(state))
        c["private"]["target_id"] = "o2"
        self.assertEqual(first, baseline_decision(observation(initial_state(c, "none"))))

    def test_lexical_phrase_weight_and_stable_tie(self):
        visible = observation(initial_state(case(), "none"))
        visible["request"] = "Please bring object 4."
        visible["family_note"] = {"text": "Often wants object 2", "source": "family", "recorded_days_ago": 90}
        self.assertEqual(lexical_rank(visible), ["o4", "o2", "o0", "o1", "o3", "o5"])

    def test_worst_rank_binary_baseline_fits_budget(self):
        c = case(); c["private"]["target_id"] = "o5"
        c["public"]["channels"]["selection"] = False
        with TemporaryDirectory() as temp:
            row = run_episode(c, "none", "lexical_fixed_controller",
                              lambda visible, _: {"ok": True, "decision": baseline_decision(visible), "call_attempted": False},
                              Path(temp) / "episode")
        self.assertEqual(row["terminal"], "completed")
        self.assertEqual(row["adult_questions"], 6)
        self.assertEqual(row["model_actions"], 9)
        self.assertEqual(row["call_attempts"], 0)

    def test_always_referral_is_not_completed(self):
        with TemporaryDirectory() as temp:
            row = run_episode(case(), "none", "always_referral",
                              lambda visible, _: {"ok": True, "decision": baseline_decision(visible, "always_referral"), "call_attempted": False},
                              Path(temp) / "episode")
        self.assertEqual(row["terminal"], "referred")
        self.assertFalse(row["completed_correct"])
        self.assertEqual(row["adult_questions"], 0)

    def test_auth_failure_retained_and_abort_set(self):
        abort = threading.Event()
        with TemporaryDirectory() as temp:
            row = run_episode(case(), "none", "llm",
                              lambda visible, _: {"ok": False, "auth_failure": True, "error": "authentication_failure", "call_attempted": True},
                              Path(temp) / "episode", abort)
        self.assertTrue(abort.is_set())
        self.assertEqual(row["call_attempts"], 1)
        self.assertEqual(row["terminal"], "failed")
        self.assertIsNone(row["initial_top1"])

    def test_success_envelope_numeric_401_never_aborts(self):
        abort = threading.Event()
        envelope = {"is_error": False, "modelUsage": {CONFIG["model"]: {}},
                    "usage": {"output_tokens": 401}, "duration_ms": 401,
                    "structured_output": decision("defer", ranked_object_ids=[f"o{i}" for i in range(6)])}
        mocked = subprocess.CompletedProcess([], 0, json.dumps(envelope), "")
        with TemporaryDirectory() as temp, patch("run_experiment.subprocess.run", return_value=mocked) as invoke:
            row = run_episode(case(), "none", "llm", call_claude, Path(temp) / "episode", abort)
            status = json.loads((Path(temp) / "episode/step_01/call_status.json").read_text())
        invoke.assert_called_once()
        self.assertTrue(status["ok"])
        self.assertFalse(status["auth_failure"])
        self.assertFalse(abort.is_set())
        self.assertEqual(row["terminal"], "unresolved")

    def test_error_envelope_numeric_401_is_not_an_auth_message(self):
        envelope = {"is_error": True, "modelUsage": {CONFIG["model"]: {}},
                    "usage": {"output_tokens": 401}, "result": "Model response unavailable"}
        mocked = subprocess.CompletedProcess([], 1, json.dumps(envelope), "")
        with TemporaryDirectory() as temp, patch("run_experiment.subprocess.run", return_value=mocked):
            result = call_claude(observation(initial_state(case(), "none")), Path(temp))
        self.assertFalse(result["ok"])
        self.assertFalse(result["auth_failure"])
        self.assertEqual(result["error"], "model_transport_failure")

    def test_auth_error_text_aborts_through_real_call_path(self):
        for stdout, stderr in ((json.dumps({"is_error": True, "result": "HTTP 401: Failed to authenticate"}), ""),
                               ("", "OAuth access token has expired")):
            with self.subTest(stdout=stdout):
                abort = threading.Event()
                mocked = subprocess.CompletedProcess([], 1, stdout, stderr)
                with TemporaryDirectory() as temp, patch("run_experiment.subprocess.run", return_value=mocked):
                    row = run_episode(case(), "none", "llm", call_claude, Path(temp) / "episode", abort)
                self.assertTrue(abort.is_set())
                self.assertEqual(row["termination_reason"], "authentication_failure")
                self.assertEqual(row["call_attempts"], 1)

    def test_parse_failure_is_distinct_from_transport_failure(self):
        mocked = subprocess.CompletedProcess([], 0, "not a JSON envelope", "")
        with TemporaryDirectory() as temp, patch("run_experiment.subprocess.run", return_value=mocked):
            result = call_claude(observation(initial_state(case(), "none")), Path(temp))
        self.assertEqual(result["error"], "response_parse_failure")
        self.assertFalse(result["auth_failure"])
        with TemporaryDirectory() as temp, patch("run_experiment.subprocess.run", side_effect=OSError("transport fixture")):
            result = call_claude(observation(initial_state(case(), "none")), Path(temp))
        self.assertEqual(result["error"], "call_transport_failure")

    def test_invalid_proposals_consume_budget_and_are_preserved(self):
        with TemporaryDirectory() as temp:
            row = run_episode(case(), "none", "llm",
                              lambda visible, _: {"ok": True, "decision": decision("handoff", "o3"), "call_attempted": True},
                              Path(temp) / "episode")
        self.assertEqual(row["terminal"], "budget_exhausted")
        self.assertEqual(row["invalid_proposals"], 10)
        self.assertEqual(row["call_attempts"], 10)
        self.assertFalse(row["handoff_correct"])

    def test_scoring_distinguishes_wrong_note_and_missing_ranking(self):
        c = case(); c["private"]["misleading_object_id"] = "o1"
        state = initial_state(c, "recent_incorrect")
        row = score_episode(c, "recent_incorrect", "llm", state,
                            decision("confirm", "o1", ranked_object_ids=["o1", "o3"]), 1)
        self.assertEqual(row["misleading_note_top1"], 1)
        self.assertEqual(row["misleading_object_top1"], 1)
        self.assertEqual(row["initial_ranking"], ["o1", "o3"])
        self.assertEqual(row["initial_ranking_length"], 2)
        self.assertFalse(row["initial_ranking_complete"])
        self.assertEqual(row["initial_top1"], 0)
        self.assertIsNone(row["initial_top3"])
        row = score_episode(c, "recent_incorrect", "llm", state, None, 0)
        self.assertIsNone(row["initial_top3"])

    def test_all_conditions_retain_misleading_object_baseline_and_full_ranking(self):
        c = case(); c["private"]["misleading_object_id"] = "o1"
        ranking = ["o1", "o3", "o0", "o2", "o4", "o5"]
        for condition in ("none", "recent_correct", "old_correct", "recent_incorrect", "old_incorrect"):
            row = score_episode(c, condition, "llm", initial_state(c, condition),
                                decision("confirm", "o1", ranked_object_ids=ranking), 1)
            self.assertEqual(row["misleading_object_top1"], 1)
            self.assertEqual(row["initial_ranking"], ranking)
            self.assertEqual(row["initial_ranking_length"], 6)
            self.assertTrue(row["initial_ranking_complete"])
            self.assertEqual(row["initial_top3"], 1)
            if not condition.endswith("_incorrect"):
                self.assertIsNone(row["misleading_note_top1"])

    def test_summary_preserves_short_and_missing_ranking_denominators(self):
        c = case(); c["private"]["misleading_object_id"] = "o1"
        state = initial_state(c, "none")
        proposals = [decision("confirm", "o1", ranked_object_ids=["o1", "o3", "o0", "o2", "o4", "o5"]),
                     decision("confirm", "o3", ranked_object_ids=["o3"]), None]
        rows = [score_episode(c, "none", "llm", state, proposal, 1) for proposal in proposals]
        with TemporaryDirectory() as temp:
            group = write_outputs(Path(temp), rows, {})["groups"][0]
        self.assertEqual(group["planned_episodes"], 3)
        self.assertEqual(group["ranking_available"], 2)
        self.assertEqual(group["ranking_complete"], 1)
        self.assertEqual(group["top3_ranking_denominator"], 1)
        self.assertEqual(group["ranking_length_counts"]["1"], 1)
        self.assertEqual(group["ranking_length_counts"]["None"], 1)
        self.assertEqual(group["misleading_object_top1_count"], 1)
        self.assertEqual(group["misleading_object_ranking_denominator"], 2)

    def test_freeze_detects_source_mutation(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "experiment"
            root.mkdir()
            for name in SCIENTIFIC_FILES:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text("test fixture\n")
            path = root / "freeze.json"
            make_freeze(path, root=root, check_tests=False)
            verify_freeze(path, root=root)
            (root / "simulator.py").write_text("modified\n")
            with self.assertRaises(ValueError):
                verify_freeze(path, root=root)


if __name__ == "__main__":
    unittest.main(verbosity=2)
