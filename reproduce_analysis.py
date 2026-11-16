"""Reanalyze all retained arms offline and compare scientific results.

This script never calls the model runner. The frozen analyzer reads saved files.
"""
from pathlib import Path
import argparse
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
ARMS = [
    ("primary_v4", "evaluation_primary_v4", "llm"),
    ("baseline_lexical_v4", "engineering_baseline_v4", "lexical_fixed_controller"),
    ("baseline_referral_v4", "engineering_baseline_v4", "always_referral"),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    comparisons = []
    for label, run, method in ARMS:
        target = output / label
        subprocess.run([
            sys.executable, str(ROOT / "analysis/analyze_multiturn.py"),
            "--run-dir", str(ROOT / "experiment/runs" / run),
            "--cases", str(ROOT / "experiment/cases.json"),
            "--method", method, "--output-dir", str(target),
        ], check=True)
        reference = ROOT / "analysis" / label
        csv_comparisons = {
            p.name: p.read_bytes() == (target / p.name).read_bytes()
            for p in sorted(reference.glob("*.csv"))
        }
        expected = json.loads((reference / "analysis_summary.json").read_text())
        actual = json.loads((target / "analysis_summary.json").read_text())
        for key in ("created_utc", "run_dir"):
            expected.pop(key, None)
            actual.pop(key, None)
        comparisons.append({
            "arm": label, "csv_byte_equality": csv_comparisons,
            "scientific_summary_equal": expected == actual,
            "trace_audit_issues": actual["trace_audit_issues"],
            "recorded_episodes": actual["recorded_rows"],
            "successful_cli_invocations": actual["successful_cli_invocations"],
        })
    passed = all(
        all(x["csv_byte_equality"].values()) and x["scientific_summary_equal"]
        and not x["trace_audit_issues"] for x in comparisons
    )
    report = {"offline_only": True, "new_model_calls": 0,
              "passed": passed, "arms": comparisons}
    (output / "comparison.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    if not passed:
        raise SystemExit("Reproduced analysis differs; inspect comparison.json")


if __name__ == "__main__":
    main()
