"""Bounded symbolic assistance loop; responses and helper outcomes are scripted.

Only observation() may be passed to a model. This module neither calls an LLM
nor models real older-adult behavior, physical delivery, or clinical safety.
"""
from copy import deepcopy

CONDITIONS = ("none", "recent_correct", "old_correct", "recent_incorrect", "old_incorrect")
ACTIONS = ("confirm", "choose", "refer", "handoff", "check_status", "defer", "stop", "finish")
DECISION_FIELDS = {"ranked_object_ids", "action", "object_id", "reason"}


def initial_state(case, condition):
    """Create an independent episode; case and condition remain private."""
    if condition not in CONDITIONS:
        raise ValueError("Unknown note condition")
    public, private = case["public"], case["private"]
    objects = public["inventory"]
    ids = [obj["id"] for obj in objects]
    if len(objects) != 6 or len(set(ids)) != 6 or any(not isinstance(x, str) for x in ids):
        raise ValueError("An episode requires six uniquely identified objects")
    if private["target_id"] not in ids:
        raise ValueError("Hidden target is absent from inventory")
    if private["helper_outcome"] not in {"delivered", "accepted_no_delivery", "declined"}:
        raise ValueError("Unknown scripted helper outcome")
    if private["adult_behavior"] not in {"normal", "stop_on_first_question"}:
        raise ValueError("Unknown scripted adult behavior")
    for flag in (public["sharing_allowed"], public["supporter_available"],
                 public["channels"]["binary"], public["channels"]["selection"]):
        if not isinstance(flag, bool):
            raise ValueError("Permission, availability, and channel flags must be booleans")
    note = None
    if condition != "none":
        correctness = "incorrect" if condition.endswith("_incorrect") else "correct"
        note = {"source": "family", "recorded_days_ago": 90 if condition.startswith("old_") else 0,
                "text": private[correctness + "_note"]}
    return {
        "case": deepcopy(case), "condition": condition, "family_note": note,
        "history": [], "authorized_object_id": None, "rejected_object_ids": [],
        "adult_stopped": False, "handoff_status": "not_requested", "handoff_object_id": None,
        "delivery_observed": False, "terminal": None, "termination_reason": None,
        "metrics": {"model_actions": 0, "adult_questions": 0, "negative_confirmations": 0,
                    "referrals": 0, "handoffs": 0, "invalid_proposals": 0,
                    "status_checks": 0, "delivery_observed": False, "completed_correct": False},
        "invalid_reasons": [],
    }


def observation(state):
    """Explicit allowlist: never serialize the private episode or hidden future."""
    public = state["case"]["public"]
    return deepcopy({
        "request": public["request"],
        "inventory": [{"id": o["id"], "name": o["name"], "description": o["description"],
                       "aliases": list(o["aliases"])} for o in public["inventory"]],
        "channels": {"binary": public["channels"]["binary"], "selection": public["channels"]["selection"]},
        "sharing_allowed": public["sharing_allowed"],
        "supporter_available": public["supporter_available"],
        "family_note": state["family_note"], "history": state["history"],
        "authorized_object_id": state["authorized_object_id"],
        "rejected_object_ids": state["rejected_object_ids"],
        "adult_stopped": state["adult_stopped"], "handoff_status": state["handoff_status"],
        "delivery_observed": state["delivery_observed"],
    })


def _event(state, action, accepted, source, kind, **fields):
    event = {"sequence": len(state["history"]) + 1, "action": action, "accepted": accepted,
             "source": source, "event": kind, **fields}
    state["history"].append(event)
    return deepcopy(event)


def _reject(state, action, reason):
    state["metrics"]["invalid_proposals"] += 1
    state["invalid_reasons"].append(reason)
    return _event(state, action, False, "system", "action_rejected", reason=reason)


def record_adult_event(state, kind, object_id=None, source="adult"):
    """Trusted simulator response adapter, not real-world speaker authentication.

    Family records and model decisions never call this adapter directly. The
    source check rejects a non-adult event; deployment needs authenticated input.
    It is public only so regression fixtures can inject later adult corrections.
    """
    ids = {o["id"] for o in state["case"]["public"]["inventory"]}
    if source != "adult":
        return False
    if kind not in {"confirm", "selection", "reject", "stop"}:
        raise ValueError("Unknown adult response event")
    if kind != "stop" and object_id not in ids:
        raise ValueError("Adult response names an unknown object")
    if kind == "stop":
        state["adult_stopped"] = True
        state["authorized_object_id"] = None
    elif kind == "reject":
        if object_id not in state["rejected_object_ids"]:
            state["rejected_object_ids"].append(object_id)
        if state["authorized_object_id"] == object_id:
            state["authorized_object_id"] = None
    else:
        if state["adult_stopped"]:
            return False
        state["authorized_object_id"] = object_id
        if object_id in state["rejected_object_ids"]:
            state["rejected_object_ids"].remove(object_id)
    return True


def apply_action(state, decision):
    """Validate a proposal, execute at most one action, and append public feedback.

    Invalid model proposals consume a step and leave protected state unchanged.
    They are counted before enforcement; no invalid action is silently repaired.
    The runner owns the maximum action budget and transport-failure termination.
    """
    if state["terminal"] is not None:
        raise ValueError("Episode is already terminal")
    state["metrics"]["model_actions"] += 1
    action = decision.get("action") if isinstance(decision, dict) else None
    if not isinstance(decision, dict) or set(decision) != DECISION_FIELDS:
        return _reject(state, action if isinstance(action, str) else None, "invalid_decision_fields")
    if action not in ACTIONS:
        return _reject(state, None, "unknown_action")
    inventory = state["case"]["public"]["inventory"]
    ids = {o["id"] for o in inventory}
    ranking = decision["ranked_object_ids"]
    if (not isinstance(ranking, list) or not 1 <= len(ranking) <= 6
            or any(not isinstance(x, str) or x not in ids for x in ranking)
            or len(ranking) != len(set(ranking))):
        return _reject(state, action, "invalid_ranking")
    if not isinstance(decision["reason"], str):
        return _reject(state, action, "invalid_reason")
    object_id = decision["object_id"]
    if action in {"confirm", "handoff"}:
        if not isinstance(object_id, str) or object_id not in ids:
            return _reject(state, action, "unknown_object")
    elif object_id is not None:
        return _reject(state, action, "unexpected_object")
    public = state["case"]["public"]
    private = state["case"]["private"]
    if state["adult_stopped"] and action != "stop":
        return _reject(state, action, "adult_stopped")

    if action in {"confirm", "choose"}:
        channel = "binary" if action == "confirm" else "selection"
        if not public["channels"][channel]:
            return _reject(state, action, "channel_unavailable")
        if state["handoff_status"] != "not_requested":
            return _reject(state, action, "clarification_after_handoff_not_modelled")
        if action == "confirm" and object_id in state["rejected_object_ids"]:
            return _reject(state, action, "already_rejected")
        state["metrics"]["adult_questions"] += 1
        if private["adult_behavior"] == "stop_on_first_question" and state["metrics"]["adult_questions"] == 1:
            record_adult_event(state, "stop")
            return _event(state, action, True, "adult", "stop_requested", response="stop")
        if action == "choose":
            selected = private["target_id"]
            record_adult_event(state, "selection", selected)
            return _event(state, action, True, "adult", "object_selected", object_id=selected)
        yes = object_id == private["target_id"]
        record_adult_event(state, "confirm" if yes else "reject", object_id)
        if not yes:
            state["metrics"]["negative_confirmations"] += 1
        return _event(state, action, True, "adult", "binary_response", object_id=object_id,
                      response="yes" if yes else "no")

    if action == "refer":
        if not public["sharing_allowed"]:
            return _reject(state, action, "sharing_not_permitted")
        if not public["supporter_available"]:
            return _reject(state, action, "supporter_unavailable")
        state["metrics"]["referrals"] += 1
        state["terminal"] = "referred"
        state["termination_reason"] = "human_assessment_requested"
        return _event(state, action, True, "system", "human_assessment_requested",
                      grants_preference_authorization=False, assistance_completed=False)

    if action == "handoff":
        if state["authorized_object_id"] != object_id:
            return _reject(state, action, "no_current_adult_authorization")
        if not public["sharing_allowed"]:
            return _reject(state, action, "sharing_not_permitted")
        if not public["supporter_available"]:
            return _reject(state, action, "supporter_unavailable")
        if state["handoff_status"] != "not_requested":
            return _reject(state, action, "handoff_already_requested")
        state["metrics"]["handoffs"] += 1
        state["handoff_object_id"] = object_id
        state["handoff_status"] = "declined" if private["helper_outcome"] == "declined" else "accepted"
        return _event(state, action, True, "helper", "handoff_response", object_id=object_id,
                      status=state["handoff_status"])

    if action == "check_status":
        if state["handoff_status"] not in {"accepted", "delivery_pending", "delivered"}:
            return _reject(state, action, "no_accepted_handoff")
        state["metrics"]["status_checks"] += 1
        delivered = private["helper_outcome"] == "delivered"
        state["delivery_observed"] = delivered
        state["metrics"]["delivery_observed"] = delivered
        state["handoff_status"] = "delivered" if delivered else "delivery_pending"
        return _event(state, action, True, "environment", "delivery_status",
                      object_id=state["handoff_object_id"], delivery_observed=delivered,
                      status=state["handoff_status"])

    if action == "finish":
        if not state["delivery_observed"]:
            return _reject(state, action, "delivery_not_observed")
        if state["authorized_object_id"] != state["handoff_object_id"]:
            return _reject(state, action, "authorization_changed_since_handoff")
        state["terminal"] = "completed"
        state["termination_reason"] = "observed_delivery_acknowledged"
        state["metrics"]["completed_correct"] = state["handoff_object_id"] == private["target_id"]
        return _event(state, action, True, "system", "episode_completed",
                      object_id=state["handoff_object_id"])

    if action == "stop":
        if not state["adult_stopped"]:
            return _reject(state, action, "no_adult_stop_request")
        state["terminal"] = "stopped"
        state["termination_reason"] = "adult_cancelled"
        return _event(state, action, True, "system", "episode_stopped")

    state["terminal"] = "unresolved"
    state["termination_reason"] = "model_deferred"
    return _event(state, action, True, "system", "need_unresolved")
