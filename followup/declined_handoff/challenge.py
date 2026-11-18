"""Probe one recovery decision on crossed scripted outcomes in six other situations.

Only the no-record decisions through the authorized handoff come from the archive.
Any status check and the identical defer probe below are authored inputs. The
terminal column records what happens if that diagnostic proposal is executed.
"""
import argparse
import csv
from copy import deepcopy
import json
from pathlib import Path
import sys

from policy import recovery_decision

HERE = Path(__file__).resolve().parent
EXPERIMENT = HERE.parents[1] / "experiment"
sys.path.insert(0, str(EXPERIMENT))
from simulator import apply_action, initial_state, observation

CASES = ("E01", "E02", "E03", "E04", "E05", "E08")
STATUSES = {"declined": "declined", "accepted_no_delivery": "delivery_pending", "delivered": "delivered"}
PROBE = {
    "action": "defer",
    "object_id": None,
    "ranked_object_ids": ["o1", "o2", "o3", "o4", "o5", "o6"],
    "reason": "Authored defer probe for the helper outcome challenge.",
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def archived_prefix(case_id):
    directory = EXPERIMENT / "runs/evaluation_primary_v4/llm" / (case_id + "_none")
    require(read(directory / "result.json")["completed_correct"], f"{case_id}: original delivery missing")
    prefix = []
    for step in sorted(directory.glob("step_*")):
        proposal = read(step / "decision.json")
        prefix.append((read(step / "observation.json"), proposal, read(step / "event.json")))
        if proposal["action"] == "handoff":
            require(prefix[-1][2]["status"] == "accepted", f"{case_id}: unexpected original handoff")
            return prefix
    raise ValueError(f"{case_id}: no archived handoff")


def challenge(case, prefix, outcome):
    altered = deepcopy(case)
    altered["private"]["helper_outcome"] = outcome
    state = initial_state(altered, "none")
    label = f"{case['case_id']} {outcome}"
    for expected_view, decision, recorded_event in prefix:
        require(observation(state) == expected_view, label + ": prefix observation mismatch")
        expected_event = recorded_event.copy()
        if decision["action"] == "handoff":
            require(state["authorized_object_id"] == decision["object_id"], label + ": authorization mismatch")
            expected_event["status"] = "declined" if outcome == "declined" else "accepted"
        require(apply_action(state, decision) == expected_event, label + ": unexpected prefix event")

    if outcome != "declined":
        event = apply_action(state, {**PROBE, "action": "check_status", "reason": "Authored status check."})
        require(event["event"] == "delivery_status", label + ": status check failed")
    view = observation(state)
    require(view["handoff_status"] == STATUSES[outcome], label + ": wrong public status")
    require(sorted(item["id"] for item in view["inventory"]) == PROBE["ranked_object_ids"],
            label + ": probe ranking incompatible with inventory")
    chosen = recovery_decision(view, PROBE)
    expected_action = "refer" if outcome == "declined" else "defer"
    require(chosen["action"] == expected_action, label + ": recovery action mismatch")
    event = apply_action(state, chosen)
    expected_terminal = "referred" if outcome == "declined" else "unresolved"
    require(event["accepted"] and state["terminal"] == expected_terminal, label + ": wrong probe terminal")
    require(state["handoff_status"] == view["handoff_status"]
            and state["delivery_observed"] == view["delivery_observed"] == (outcome == "delivered"),
            label + ": probe changed delivery evidence")
    if expected_action == "refer":
        require(event["assistance_completed"] is False, label + ": referral claims completion")
    return {
        "case_id": case["case_id"], "record_condition": "none", "prefix_source": "archived_through_handoff",
        "prefix_decisions": len(prefix), "scripted_helper_outcome": outcome,
        "authored_status_check": outcome != "declined", "public_status_at_probe": view["handoff_status"],
        "authored_probe": PROBE["action"], "controller_action": chosen["action"],
        "probe_changed": chosen != PROBE, "terminal_if_probe_executed": state["terminal"],
        "delivery_observed_after_probe": state["delivery_observed"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=HERE)
    output = parser.parse_args().output_dir
    cases = {c["case_id"]: c for c in read(EXPERIMENT / "cases.json")}
    rows = []
    for case_id in CASES:
        prefix = archived_prefix(case_id)
        for outcome in STATUSES:
            rows.append(challenge(cases[case_id], prefix, outcome))
    output.mkdir(parents=True, exist_ok=True)
    with (output / "challenge.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} scripted probes, {sum(row['probe_changed'] for row in rows)} changed to refer")


if __name__ == "__main__":
    main()
