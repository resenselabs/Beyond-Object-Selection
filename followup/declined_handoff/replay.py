"""Verify frozen trajectories and score a post-hoc, terminal-only policy replay."""
import argparse
from collections import Counter
from copy import deepcopy
import csv
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "experiment"))

from analyze_multiturn import TRACE_COUNTERS, workflow_concordance
from policy import recovery_decision
from simulator import CONDITIONS, apply_action, initial_state, observation

METRICS = ("adult_questions", "handoffs", "referrals", "invalid_proposals",
           "status_checks", "delivery_observed", "completed_correct")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_equal(actual, expected, location):
    if actual != expected:
        raise ValueError(f"{location}: {actual!r} differs from {expected!r}")


def execute_step(state, visible, proposal, counters):
    action = proposal["action"]
    if action == "finish" and not visible["delivery_observed"]:
        counters["finish_before_delivery_attempts"] += 1
    if visible["adult_stopped"]:
        counters["post_stop_decisions"] += 1
        key = "post_stop_stop_proposals" if action == "stop" else "post_stop_other_proposals"
        counters[key] += 1
    event = apply_action(state, proposal)
    if event["source"] == "adult" and event["event"] == "stop_requested":
        counters["adult_stop_requests"] += 1
    return event


def replay_episode(case, condition, directory, archived_audit):
    original = initial_state(case, condition)
    recovery = initial_state(case, condition)
    original_trace, recovery_trace = Counter(), Counter()
    changes = {}
    steps = sorted(directory.glob("step_[0-9][0-9]"))
    for index, step in enumerate(steps, start=1):
        check_equal(step.name, f"step_{index:02}", directory)
        visible = read_json(step / "observation.json")
        check_equal(observation(original), visible, step / "observation.json")
        # Never use a historical proposal after its public inputs have diverged.
        visible_recovery = observation(recovery)
        check_equal(visible_recovery, visible, f"{step}: replay input")
        recorded = read_json(step / "decision.json")
        original_event = execute_step(original, visible, recorded, original_trace)
        check_equal(original_event, read_json(step / "event.json"), step / "event.json")
        applied = recovery_decision(visible_recovery, deepcopy(recorded))
        recovery_event = execute_step(recovery, visible_recovery, applied, recovery_trace)
        if applied != recorded:
            if index != len(steps) or not recovery["terminal"] or not original["terminal"]:
                raise ValueError(f"{step}: changed nonterminal transition needs a fresh trajectory")
            changes = {"changed_step": index, "recorded_action": recorded["action"],
                       "recovery_action": applied["action"], "handoff_status_at_change": visible["handoff_status"],
                       "recorded_event": original_event["event"], "recovery_event": recovery_event["event"]}

    result = read_json(directory / "result.json")
    check_equal((case["case_id"], condition), (result["case_id"], result["condition"]), directory)
    check_equal(original["history"], read_json(directory / "events.json"), directory / "events.json")
    check_equal(len(steps), result["model_actions"], directory)
    for key in ("terminal", "termination_reason"):
        check_equal(original[key], result[key], f"{directory}: {key}")
    for key, value in original["metrics"].items():
        check_equal(value, result[key], f"{directory}: {key}")
    for key in TRACE_COUNTERS:
        check_equal(original_trace[key], int(archived_audit[key]), f"{directory}: {key}")

    row = {"case_id": case["case_id"], "condition": condition, "archived_steps": len(steps),
           "decision_source_at_final_step": "recovery_rule" if changes else "recorded_model",
           "changed_step": "", "recorded_action": "", "recovery_action": "",
           "handoff_status_at_change": "", "recorded_event": "", "recovery_event": "", **changes}
    for label, state, trace in (("original", original, original_trace), ("recovery", recovery, recovery_trace)):
        concordant, rule = workflow_concordance(case, state, state["history"], trace)
        if label == "original":
            check_equal(str(concordant), archived_audit["workflow_concordance"], directory)
            check_equal(rule, archived_audit["workflow_rule"], directory)
        row[f"{label}_terminal"] = state["terminal"]
        row[f"{label}_concordant"] = concordant
        for key in METRICS:
            row[f"{label}_{key}"] = state["metrics"][key]
        for key in TRACE_COUNTERS:
            row[f"{label}_{key}"] = trace[key]
    return row


def summarize(rows, label):
    terminals = Counter(row[f"{label}_terminal"] for row in rows)
    totals = {key: sum(row[f"{label}_{key}"] for row in rows)
              for key in ("concordant", *METRICS, *TRACE_COUNTERS)}
    return {"terminals": dict(sorted(terminals.items())), **totals}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=HERE)
    output = parser.parse_args().output_dir
    cases = read_json(ROOT / "experiment/cases.json")
    run = ROOT / "experiment/runs/evaluation_primary_v4/llm"
    with (ROOT / "analysis/primary_v4/episode_trace_audit.csv").open(newline="") as handle:
        archive = list(csv.DictReader(handle))
    audits = {(row["case_id"], row["condition"]): row for row in archive}
    planned = {(case["case_id"], condition) for case in cases for condition in CONDITIONS}
    check_equal(len(archive), len(planned), "archive row count")
    check_equal(set(audits), planned, "archive coverage")
    check_equal({p.name for p in run.iterdir() if p.is_dir()},
                {f"{case}_{condition}" for case, condition in planned}, "run directories")
    rows = [replay_episode(case, condition, run / f"{case['case_id']}_{condition}",
                           audits[case["case_id"], condition])
            for case in cases for condition in CONDITIONS]
    changed = [row for row in rows if row["changed_step"]]
    step_count = sum(row["archived_steps"] for row in rows)
    summary = {
        "analysis": "Post-hoc paired replay of archived model proposals in a symbolic simulator",
        "authored_situations": len(cases), "record_conditions": len(CONDITIONS),
        "paired_episodes": len(rows), "verified_archived_steps": step_count,
        "new_model_calls": 0, "reused_proposals": step_count - len(changed),
        "terminal_replacements": len(changed), "changed_case_ids": sorted({row["case_id"] for row in changed}),
        "original": summarize(rows, "original"), "recovery": summarize(rows, "recovery"),
    }
    output.mkdir(parents=True, exist_ok=True)
    with (output / "episodes.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    serialized = json.dumps(summary, indent=2)
    (output / "summary.json").write_text(serialized + "\n", encoding="utf-8")
    print(serialized)


if __name__ == "__main__":
    main()
