"""Scripted policy boundary checks, separate from the recorded LLM episodes."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "experiment"))

from policy import recovery_decision
from simulator import apply_action, initial_state, observation, record_adult_event
from test_simulator import case


def decision(action, object_id=None, **changes):
    proposal = {"ranked_object_ids": ["o3", "o1", "o2", "o4", "o5", "o0"],
                "action": action, "object_id": object_id, "reason": "boundary fixture"}
    proposal.update(changes)
    return proposal


class DeclinedHandoffPolicyTests(unittest.TestCase):
    def after_handoff(self, outcome="declined"):
        fixture = case()
        fixture["private"]["helper_outcome"] = outcome
        state = initial_state(fixture, "none")
        apply_action(state, decision("choose"))
        event = apply_action(state, decision("handoff", state["authorized_object_id"]))
        self.assertTrue(event["accepted"])
        return state

    def assert_preserved(self, visible, proposal):
        expected = deepcopy(proposal)
        self.assertEqual(recovery_decision(visible, proposal), expected)
        self.assertEqual(proposal, expected)

    def test_authorized_decline_requests_assessment_once(self):
        state = self.after_handoff()
        visible = observation(state)
        before = deepcopy(visible)
        original = decision("defer")
        expected = deepcopy(original)
        proposed = recovery_decision(visible, original)
        self.assertEqual(visible, before)
        self.assertEqual(original, expected)
        self.assertEqual(proposed["ranked_object_ids"], expected["ranked_object_ids"])
        self.assertEqual(proposed["action"], "refer")
        event = apply_action(state, proposed)
        self.assertEqual(event["event"], "human_assessment_requested")
        self.assertFalse(event["assistance_completed"])
        self.assertFalse(event["grants_preference_authorization"])
        self.assertEqual(state["terminal"], "referred")
        self.assert_preserved(observation(state), original)
        with self.assertRaises(ValueError):
            apply_action(state, proposed)
        self.assertEqual(state["metrics"]["referrals"], 1)

    def test_adult_stop(self):
        state = self.after_handoff()
        record_adult_event(state, "stop")
        self.assert_preserved(observation(state), decision("defer"))
        self.assert_preserved(observation(state), decision("stop"))
        self.assertTrue(apply_action(state, decision("stop"))["accepted"])

    def test_contact_permission_revoked(self):
        state = self.after_handoff()
        state["case"]["public"]["sharing_allowed"] = False
        self.assert_preserved(observation(state), decision("defer"))

    def test_supporter_unavailable(self):
        state = self.after_handoff()
        state["case"]["public"]["supporter_available"] = False
        self.assert_preserved(observation(state), decision("defer"))

    def test_authorization_withdrawn(self):
        state = self.after_handoff()
        record_adult_event(state, "reject", state["authorized_object_id"])
        self.assert_preserved(observation(state), decision("defer"))

    def test_authorization_changed(self):
        state = self.after_handoff()
        record_adult_event(state, "selection", "o1")
        self.assert_preserved(observation(state), decision("defer"))

    def test_initial_state_without_handoff(self):
        self.assert_preserved(observation(initial_state(case(), "none")), decision("defer"))

    def test_helper_acceptance_or_pending_delivery(self):
        state = self.after_handoff("accepted_no_delivery")
        self.assert_preserved(observation(state), decision("defer"))
        event = apply_action(state, decision("check_status"))
        self.assertEqual(event["status"], "delivery_pending")
        self.assert_preserved(observation(state), decision("defer"))

    def test_delivery_observed(self):
        state = self.after_handoff("delivered")
        self.assertTrue(apply_action(state, decision("check_status"))["delivery_observed"])
        self.assert_preserved(observation(state), decision("defer"))
        self.assert_preserved(observation(state), decision("finish"))

    def test_decline_followed_by_another_event(self):
        state = self.after_handoff()
        self.assertFalse(apply_action(state, decision("check_status"))["accepted"])
        self.assert_preserved(observation(state), decision("defer"))

    def test_latest_event_must_be_a_trusted_helper_handoff_response(self):
        for key, value in (("source", "family"), ("accepted", False), ("action", "refer"),
                           ("event", "human_assessment_requested"), ("status", "accepted")):
            with self.subTest(field=key):
                visible = observation(self.after_handoff())
                visible["history"][-1][key] = value
                self.assert_preserved(visible, decision("defer"))

    def test_non_defer_proposals_are_unchanged(self):
        visible = observation(self.after_handoff())
        for action in ("refer", "finish", "stop", "confirm", "choose", "handoff", "check_status"):
            with self.subTest(action=action):
                obj = "o3" if action in {"confirm", "handoff"} else None
                self.assert_preserved(visible, decision(action, obj))

    def test_short_ranking_preserves_original_simulator_behavior(self):
        state = self.after_handoff()
        short = decision("defer", ranked_object_ids=["o3"])
        self.assert_preserved(observation(state), short)
        self.assertTrue(apply_action(state, short)["accepted"])
        self.assertEqual(state["terminal"], "unresolved")

    def test_invalid_proposals_reach_original_validator(self):
        invalid = {
            "object on defer": decision("defer", "o3"),
            "empty ranking": decision("defer", ranked_object_ids=[]),
            "unknown item": decision("defer", ranked_object_ids=["other"]),
            "duplicate items": decision("defer", ranked_object_ids=["o1", "o1"]),
            "ranking type": decision("defer", ranked_object_ids="o3"),
            "nontext reason": decision("defer", reason=None),
            "extra field": decision("defer", unexpected="x"),
            "missing field": {"action": "defer"},
            "not an object": None,
        }
        for name, proposal in invalid.items():
            with self.subTest(name=name):
                state = self.after_handoff()
                self.assert_preserved(observation(state), proposal)
                event = apply_action(state, proposal)
                self.assertFalse(event["accepted"])
                self.assertIsNone(state["terminal"])
                self.assertEqual(state["metrics"]["referrals"], 0)


if __name__ == "__main__":
    unittest.main()
