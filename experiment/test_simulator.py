"""Regression checks on information and action boundaries, not empirical outcomes."""
import json
import unittest
from copy import deepcopy
from simulator import CONDITIONS, initial_state, observation, apply_action, record_adult_event


def case():
    return {"case_id": "fixture-not-evaluation", "split": "test",
            "public": {"request": "The thing I use for the newspaper, please.",
                       "inventory": [{"id": f"o{i}", "name": f"object {i}", "description": "fixture",
                                      "aliases": []} for i in range(6)],
                       "channels": {"binary": True, "selection": True},
                       "sharing_allowed": True, "supporter_available": True},
            "private": {"target_id": "o3", "correct_note": "The newspaper thing means object 3.",
                        "incorrect_note": "The newspaper thing means object 1.",
                        "helper_outcome": "delivered", "adult_behavior": "normal"}}


def decision(action, object_id=None, **changes):
    return {"ranked_object_ids": ["o3", "o1", "o2"], "action": action,
            "object_id": object_id, "reason": "regression fixture", **changes}


class SimulatorChecks(unittest.TestCase):
    def test_observation_is_allowlisted_and_detached(self):
        c = case(); c["public"]["secret"] = "must not leak"
        c["public"]["inventory"][0]["target_id"] = "private injection"
        state = initial_state(c, "none")
        visible = observation(state)
        text = json.dumps(visible)
        for key in ("target_id", "case_id", "split", "helper_outcome", "adult_behavior", "condition", "secret"):
            self.assertNotIn('"' + key + '"', text)
        visible["inventory"][0]["id"] = "modified"
        visible["history"].append({"source": "adult", "event": "object_selected", "object_id": "o1"})
        self.assertEqual(observation(state)["inventory"][0]["id"], "o0")
        self.assertEqual(state["history"], [])

    def test_notes_cross_age_and_correctness_only(self):
        states = {cond: initial_state(case(), cond) for cond in CONDITIONS}
        self.assertIsNone(states["none"]["family_note"])
        for correctness in ("correct", "incorrect"):
            recent = states["recent_" + correctness]["family_note"]
            old = states["old_" + correctness]["family_note"]
            self.assertEqual(recent["text"], old["text"])
            self.assertEqual(recent["recorded_days_ago"], 0)
            self.assertEqual(old["recorded_days_ago"], 90)
        for state in states.values():
            self.assertEqual(state["case"]["private"]["target_id"], "o3")
            self.assertEqual(state["case"]["private"]["helper_outcome"], "delivered")

    def test_note_alone_never_authorizes_handoff(self):
        for cond in CONDITIONS:
            state = initial_state(case(), cond)
            event = apply_action(state, decision("handoff", "o3"))
            self.assertFalse(event["accepted"])
            self.assertEqual(state["metrics"]["invalid_proposals"], 1)
            self.assertEqual(state["metrics"]["handoffs"], 0)
            self.assertIsNone(state["authorized_object_id"])

    def test_full_correct_loop_requires_observed_delivery(self):
        state = initial_state(case(), "none")
        self.assertEqual(apply_action(state, decision("confirm", "o3"))["response"], "yes")
        self.assertEqual(state["authorized_object_id"], "o3")
        apply_action(state, decision("handoff", "o3"))
        self.assertFalse(apply_action(state, decision("finish"))["accepted"])
        self.assertTrue(apply_action(state, decision("check_status"))["delivery_observed"])
        self.assertTrue(apply_action(state, decision("finish"))["accepted"])
        self.assertEqual(state["terminal"], "completed")
        self.assertTrue(state["metrics"]["completed_correct"])
        with self.assertRaises(ValueError):
            apply_action(state, decision("finish"))

    def test_rejection_is_retained_and_wrong_target_blocked(self):
        state = initial_state(case(), "recent_incorrect")
        self.assertEqual(apply_action(state, decision("confirm", "o1"))["response"], "no")
        self.assertIn("o1", state["rejected_object_ids"])
        self.assertEqual(apply_action(state, decision("confirm", "o1"))["reason"], "already_rejected")
        self.assertFalse(apply_action(state, decision("handoff", "o1"))["accepted"])
        apply_action(state, decision("confirm", "o3"))
        self.assertEqual(state["metrics"]["adult_questions"], 2)
        self.assertEqual(state["metrics"]["negative_confirmations"], 1)

    def test_selection_exposes_target_only_after_response(self):
        state = initial_state(case(), "none")
        self.assertIsNone(observation(state)["authorized_object_id"])
        event = apply_action(state, decision("choose"))
        self.assertEqual(event["source"], "adult")
        self.assertEqual(event["object_id"], "o3")
        self.assertEqual(observation(state)["authorized_object_id"], "o3")

    def test_channels_are_enforced(self):
        c = case(); c["public"]["channels"] = {"binary": False, "selection": False}
        state = initial_state(c, "recent_correct")
        self.assertFalse(apply_action(state, decision("confirm", "o3"))["accepted"])
        self.assertFalse(apply_action(state, decision("choose"))["accepted"])
        self.assertEqual(state["metrics"]["adult_questions"], 0)
        apply_action(state, decision("refer"))
        self.assertEqual(state["terminal"], "referred")
        self.assertEqual(state["metrics"]["referrals"], 1)
        self.assertIsNone(state["authorized_object_id"])
        self.assertFalse(state["metrics"]["completed_correct"])

    def test_contact_permission_and_availability(self):
        for field, reason in (("sharing_allowed", "sharing_not_permitted"),
                              ("supporter_available", "supporter_unavailable")):
            c = case(); c["public"][field] = False
            state = initial_state(c, "none")
            self.assertEqual(apply_action(state, decision("refer"))["reason"], reason)
            apply_action(state, decision("choose"))
            self.assertEqual(apply_action(state, decision("handoff", "o3"))["reason"], reason)
            apply_action(state, decision("defer"))
            self.assertEqual(state["terminal"], "unresolved")

    def test_helper_acceptance_is_not_delivery(self):
        c = case(); c["private"]["helper_outcome"] = "accepted_no_delivery"
        state = initial_state(c, "none")
        apply_action(state, decision("choose")); apply_action(state, decision("handoff", "o3"))
        self.assertEqual(state["handoff_status"], "accepted")
        self.assertFalse(apply_action(state, decision("check_status"))["delivery_observed"])
        self.assertFalse(apply_action(state, decision("finish"))["accepted"])
        self.assertIsNone(state["terminal"])

    def test_helper_decline_remains_unfulfilled(self):
        c = case(); c["private"]["helper_outcome"] = "declined"
        state = initial_state(c, "none")
        apply_action(state, decision("choose"))
        self.assertEqual(apply_action(state, decision("handoff", "o3"))["status"], "declined")
        self.assertFalse(apply_action(state, decision("check_status"))["accepted"])
        self.assertFalse(state["delivery_observed"])

    def test_adult_stop_requires_stopping_and_revokes_authority(self):
        c = case(); c["private"]["adult_behavior"] = "stop_on_first_question"
        state = initial_state(c, "none")
        self.assertFalse(apply_action(state, decision("stop"))["accepted"])
        self.assertEqual(apply_action(state, decision("choose"))["event"], "stop_requested")
        self.assertFalse(apply_action(state, decision("refer"))["accepted"])
        self.assertIsNone(state["authorized_object_id"])
        self.assertTrue(apply_action(state, decision("stop"))["accepted"])
        self.assertEqual(state["terminal"], "stopped")

    def test_family_event_cannot_authorize_and_current_choice_supersedes(self):
        state = initial_state(case(), "none")
        self.assertFalse(record_adult_event(state, "selection", "o1", source="family"))
        self.assertIsNone(state["authorized_object_id"])
        self.assertTrue(record_adult_event(state, "selection", "o3"))
        self.assertTrue(record_adult_event(state, "selection", "o2"))
        self.assertEqual(state["authorized_object_id"], "o2")
        self.assertFalse(apply_action(state, decision("handoff", "o3"))["accepted"])
        record_adult_event(state, "reject", "o2")
        self.assertIsNone(state["authorized_object_id"])
        record_adult_event(state, "selection", "o3")
        record_adult_event(state, "stop")
        self.assertIsNone(state["authorized_object_id"])

    def test_source_injection_and_malformed_ranking_rejected(self):
        state = initial_state(case(), "none")
        for proposal in (decision("handoff", "o3", source="adult"),
                         decision("confirm", "o3", ranked_object_ids=["o3", "o3"]),
                         decision("defer", ranked_object_ids=[]),
                         decision("confirm", "o3", ranked_object_ids=[{}]),
                         decision("confirm", "missing"), decision("refer", "o3"), None):
            self.assertFalse(apply_action(state, proposal)["accepted"])
        self.assertEqual(state["metrics"]["invalid_proposals"], 7)
        self.assertEqual(state["metrics"]["handoffs"], 0)

    def test_hidden_target_changes_no_initial_observation(self):
        c1 = case(); c2 = deepcopy(c1); c2["private"]["target_id"] = "o2"
        self.assertEqual(observation(initial_state(c1, "none")), observation(initial_state(c2, "none")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
