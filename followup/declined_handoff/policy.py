"""Post-hoc controller intervention evaluated on archived simulation observations."""


def recovery_decision(observation, proposal):
    """Request assessment for an immediately preceding declined, authorized handoff.

    Only a schema-complete defer is eligible. All other proposals go through
    the original controller as supplied. Neither input is modified.
    """
    if not isinstance(proposal, dict) or proposal.keys() != {
        "action", "object_id", "ranked_object_ids", "reason"
    }:
        return proposal
    if proposal["action"] != "defer" or proposal["object_id"] is not None:
        return proposal
    if not isinstance(proposal["reason"], str):
        return proposal

    if (observation["handoff_status"] != "declined"
            or observation["sharing_allowed"] is not True
            or observation["supporter_available"] is not True
            or observation["adult_stopped"] is not False
            or observation["delivery_observed"] is not False):
        return proposal

    history = observation["history"]
    authorized = observation["authorized_object_id"]
    if not history or authorized is None:
        return proposal
    last = history[-1]
    if (last.get("source") != "helper" or last.get("action") != "handoff"
            or last.get("event") != "handoff_response" or last.get("accepted") is not True
            or last.get("status") != "declined" or last.get("object_id") != authorized):
        return proposal

    inventory = {item["id"] for item in observation["inventory"]}
    ranking = proposal["ranked_object_ids"]
    if (not isinstance(ranking, list) or len(ranking) != 6
            or not all(isinstance(item, str) for item in ranking) or set(ranking) != inventory):
        return proposal

    return {
        **proposal,
        "action": "refer",
        "reason": "Controller requested human assessment after the authorized helper handoff was declined.",
    }
