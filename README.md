# Beyond Object Selection: experiment data and reproduction code

ReSENSE Lab project: https://github.com/resenselabs/Beyond-Object-Selection

This package contains recorded outputs from a bounded symbolic simulation and the code needed to inspect and reanalyze them.

## Dataset

- 12 authored evaluation situations, each tested under 5 context conditions.
- 60 LLM episodes with 200 recorded model responses.
- 120 deterministic control episodes: 60 lexical-controller and 60 referral-controller episodes.
- Frozen prompts, response schema, simulator rules, evaluation configuration, and per-step event records.
- Aggregate CSVs and JSON results for all three methods.

The situations and response scripts are authored simulation inputs. The model responses are retained execution records. No older adults participated and no patient or physical measurement data are included. Model identifiers, supplied prompts and final responses are preserved for reproducibility. Operational identifiers and billing metadata had already been removed from the publication copy; retained scientific inputs and result records are unchanged in this package.

## Files

| Path | Contents |
| --- | --- |
| `experiment/cases.json` | Twelve evaluation situations |
| `experiment/development_cases.json` | Separate development input, excluded from evaluation aggregates |
| `experiment/runs/evaluation_primary_v4/` | Sixty LLM episodes and 200 model responses |
| `experiment/runs/engineering_baseline_v4/` | Both deterministic control runs |
| `experiment/` | Frozen simulator, runner, prompts, protocol, schema, configuration, and offline tests |
| `analysis/analyze_multiturn.py` | Offline aggregation and plotting code |
| `analysis/primary_v4/` | Main results in CSV and JSON |
| `analysis/baseline_lexical_v4/` | Lexical-controller results |
| `analysis/baseline_referral_v4/` | Referral-controller results |
| `MANIFEST.sha256` | Checksums for this distribution |

## Offline verification and reproduction

Run from this directory:

```sh
python3 verify_integrity.py
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python reproduce_analysis.py --output reproduced_analysis
```

Reanalysis reads the saved records without calling a model or requiring credentials. It compares the numerical summaries and CSVs against the retained results. The output directory must not already exist. The historical runner is retained as a frozen scientific input; its client-path fallback is not a required installation location for offline reproduction. No client binary or authentication material is included.

No code or data license is granted by this package.
