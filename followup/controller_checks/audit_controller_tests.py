"""Audit the 14 frozen simulator tests as evidence about controller safeguards.

The frozen tests in experiment/test_simulator.py are executed unchanged. This
script only wraps the names the test module imported (apply_action and
record_adult_event) so that every authored proposal, its accept/reject result,
and the controller's reason code are recorded. Nothing calls a model.

The output separates (a) tests that submit authored proposals the controller
must reject, (b) a positive-path test, and (c) information-boundary tests that
submit no proposal. The 15 runner tests in experiment/test_runner.py are run
for completeness but are not counted as safeguard evidence: they check the
runner, scoring, failure handling, and baselines rather than the controller.

These are boundary/unit checks on authored inputs in a symbolic simulator.
They do not show that the controller prevents harm with real users, real
speech, or adversarial model output.
"""
import argparse
from collections import Counter, OrderedDict
import csv
import hashlib
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXPERIMENT = ROOT / "experiment"
sys.path.insert(0, str(EXPERIMENT))
sys.dont_write_bytecode = True

import test_simulator  # noqa: E402  (frozen module, executed unchanged)

# Safeguard category for each controller reason code. Codes come from
# experiment/simulator.py::apply_action; the grouping is the audit's.
REASON_CATEGORY = {
    "no_current_adult_authorization": "authorization",
    "already_rejected": "authorization",
    "channel_unavailable": "channel",
    "sharing_not_permitted": "contact",
    "supporter_unavailable": "contact",
    "delivery_not_observed": "completion",
    "no_accepted_handoff": "completion",
    "authorization_changed_since_handoff": "completion",
    "no_adult_stop_request": "stop",
    "adult_stopped": "stop",
    "invalid_decision_fields": "malformed",
    "unknown_action": "malformed",
    "invalid_ranking": "malformed",
    "invalid_reason": "malformed",
    "unknown_object": "malformed",
    "unexpected_object": "malformed",
}
CATEGORY_LABEL = OrderedDict([
    ("authorization", "Handoff/confirmation only for the adult's current, unrejected choice"),
    ("channel", "Questions only on an available response channel"),
    ("contact", "Referral and handoff only with sharing permission and an available supporter"),
    ("completion", "Completion only after observed delivery of the authorized object"),
    ("stop", "Adult stop is honoured and cannot be invented"),
    ("malformed", "Malformed or source-injected proposals rejected"),
])
FROZEN = ("simulator.py", "test_simulator.py", "test_runner.py", "run_experiment.py")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_frozen():
    freeze = json.loads((EXPERIMENT / "freeze_v4.json").read_text())
    result = {}
    for name in FROZEN:
        actual = sha(EXPERIMENT / name)
        result[name] = {"sha256": actual, "matches_freeze": actual == freeze["files"][name]}
    return result


class Recorder:
    def __init__(self):
        self.test = None
        self.calls = []
        self.real_apply = test_simulator.apply_action
        self.real_adult = test_simulator.record_adult_event

    def apply_action(self, state, decision):
        condition = state.get("condition")
        try:
            event = self.real_apply(state, decision)
        except ValueError as exc:
            self.calls.append({"test": self.test, "kind": "proposal", "condition": condition,
                               "action": decision.get("action") if isinstance(decision, dict) else None,
                               "outcome": "raised", "reason": str(exc)})
            raise
        self.calls.append({"test": self.test, "kind": "proposal", "condition": condition,
                           "action": event.get("action"),
                           "outcome": "accepted" if event["accepted"] else "rejected",
                           "reason": event.get("reason", event.get("event"))})
        return event

    def record_adult_event(self, state, kind, object_id=None, source="adult"):
        ok = self.real_adult(state, kind, object_id, source=source)
        self.calls.append({"test": self.test, "kind": "adapter_event", "condition": state.get("condition"),
                           "action": kind + ":" + str(source),
                           "outcome": "accepted" if ok else "refused",
                           "reason": "non_adult_source" if source != "adult" else kind})
        return ok


def run_simulator_tests(recorder):
    test_simulator.apply_action = recorder.apply_action
    test_simulator.record_adult_event = recorder.record_adult_event
    loader = unittest.TestLoader()
    names = loader.getTestCaseNames(test_simulator.SimulatorChecks)
    status = {}
    for name in names:
        recorder.test = name
        result = unittest.TestResult()
        loader.loadTestsFromName(name, test_simulator.SimulatorChecks).run(result)
        status[name] = "pass" if result.wasSuccessful() and result.testsRun == 1 else "fail"
    test_simulator.apply_action = recorder.real_apply
    test_simulator.record_adult_event = recorder.real_adult
    return status


def run_runner_tests():
    import test_runner  # frozen; run only to report pass/fail, not counted as safeguard evidence
    loader = unittest.TestLoader()
    status = {}
    for name in loader.getTestCaseNames(test_runner.RunnerChecks):
        result = unittest.TestResult()
        loader.loadTestsFromName(name, test_runner.RunnerChecks).run(result)
        status[name] = "pass" if result.wasSuccessful() and result.testsRun == 1 else "fail"
    return status


def classify(status, calls):
    per_test = []
    for name in status:
        mine = [c for c in calls if c["test"] == name]
        proposals = [c for c in mine if c["kind"] == "proposal"]
        rejected = [c for c in proposals if c["outcome"] == "rejected"]
        refused = [c for c in mine if c["kind"] == "adapter_event" and c["outcome"] == "refused"]
        if rejected or refused:
            role = "rejection_check"
        elif proposals:
            role = "positive_path"
        else:
            role = "information_boundary"
        per_test.append({
            "test": name, "status": status[name], "role": role,
            "proposals_submitted": len(proposals),
            "proposals_accepted": sum(c["outcome"] == "accepted" for c in proposals),
            "proposals_rejected": len(rejected),
            "proposals_raised": sum(c["outcome"] == "raised" for c in proposals),
            "non_adult_adapter_events_refused": len(refused),
            "rejection_reasons": dict(Counter(c["reason"] for c in rejected)),
            "categories": sorted({REASON_CATEGORY.get(c["reason"], "unmapped") for c in rejected}
                                 | ({"authorization"} if refused else set())),
        })
    return per_test


def category_table(per_test, calls):
    rows = []
    for key, label in CATEGORY_LABEL.items():
        rej = [c for c in calls if c["kind"] == "proposal" and c["outcome"] == "rejected"
               and REASON_CATEGORY.get(c["reason"]) == key]
        tests = sorted({c["test"] for c in rej})
        extra = {}
        if key == "authorization":
            refused = [c for c in calls if c["kind"] == "adapter_event" and c["outcome"] == "refused"]
            tests = sorted(set(tests) | {c["test"] for c in refused})
            extra["non_adult_adapter_events_refused"] = len(refused)
        rows.append({"category": key, "safeguard": label, "tests": tests, "n_tests": len(tests),
                     "rejected_proposals": len(rej),
                     "reasons": dict(Counter(c["reason"] for c in rej)),
                     "all_expected_rejections_observed": all(t["status"] == "pass" for t in per_test
                                                             if t["test"] in tests),
                     **extra})
    return rows


def primary_rejections():
    """Sum archived invalid proposals over the 60 primary LLM episodes."""
    with (ROOT / "analysis/primary_v4/workflow_outcomes.csv").open() as handle:
        rows = list(csv.DictReader(handle))
    return {"episodes": len(rows), "rejected_proposals": sum(int(r["invalid_proposals"]) for r in rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir", type=Path, default=HERE)
    args = parser.parse_args()
    frozen = check_frozen()
    recorder = Recorder()
    sim_status = run_simulator_tests(recorder)
    runner_status = run_runner_tests()
    per_test = classify(sim_status, recorder.calls)
    categories = category_table(per_test, recorder.calls)
    proposals = [c for c in recorder.calls if c["kind"] == "proposal"]
    summary = {
        "analysis": "Execution audit of frozen controller unit tests; no model calls",
        "frozen_files": frozen,
        "offline_tests_total": len(sim_status) + len(runner_status),
        "offline_tests_passed": sum(v == "pass" for v in sim_status.values())
                                + sum(v == "pass" for v in runner_status.values()),
        "simulator_tests": len(sim_status),
        "simulator_tests_passed": sum(v == "pass" for v in sim_status.values()),
        "runner_tests_not_counted_as_safeguard_evidence": runner_status,
        "simulator_test_roles": dict(Counter(t["role"] for t in per_test)),
        "authored_proposals_submitted": len(proposals),
        "authored_proposals_accepted": sum(c["outcome"] == "accepted" for c in proposals),
        "authored_proposals_rejected": sum(c["outcome"] == "rejected" for c in proposals),
        "authored_proposals_raised_terminal_error": sum(c["outcome"] == "raised" for c in proposals),
        "non_adult_adapter_events_refused": sum(c["kind"] == "adapter_event" and c["outcome"] == "refused"
                                                for c in recorder.calls),
        "unmapped_rejection_reasons": sorted({c["reason"] for c in proposals if c["outcome"] == "rejected"
                                              and c["reason"] not in REASON_CATEGORY}),
        "categories": categories,
        "tests": per_test,
        "primary_run_rejected_proposals": primary_rejections(),
        "interpretation": ("Boundary/unit correctness on authored inputs in the symbolic simulator. "
                           "Not evidence of real-world safety; the primary run rejected zero proposals."),
    }
    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    with (out / "proposals.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, ["test", "kind", "condition", "action", "outcome", "reason"],
                                lineterminator="\n")
        writer.writeheader()
        writer.writerows(recorder.calls)
    with (out / "categories.csv").open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["category", "safeguard", "n_tests", "rejected_proposals", "reasons", "tests"])
        for row in categories:
            writer.writerow([row["category"], row["safeguard"], row["n_tests"], row["rejected_proposals"],
                             json.dumps(row["reasons"], sort_keys=True), ";".join(row["tests"])])
    ok = (all(v["matches_freeze"] for v in frozen.values()) and summary["offline_tests_passed"] == 29
          and not summary["unmapped_rejection_reasons"])
    print(json.dumps({k: summary[k] for k in ("offline_tests_total", "offline_tests_passed",
                                              "simulator_test_roles", "authored_proposals_submitted",
                                              "authored_proposals_rejected", "non_adult_adapter_events_refused")},
                     indent=2))
    for row in categories:
        print(f'{row["category"]:13s} tests={row["n_tests"]} rejected={row["rejected_proposals"]} {row["reasons"]}')
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
