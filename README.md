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
| `figures/` | Source code and specifications for all paper figures (room renderer, Graphviz framework, figure-to-code map) |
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

## Follow-up replay

The post-hoc declined-handoff recovery study is in [`followup/declined_handoff/`](followup/declined_handoff/). It replays 200 archived decisions across the same 60 episodes without new model calls. The recovery rule changes only the five E07 terminal decisions, increasing workflow concordance from 55/60 to 60/60; completed assistance remains 30/60. The rule was designed after inspecting E07 and is an illustration, not an independent validation. Reproduction commands, paired results, 18 scripted probes, and 14 policy boundary tests are included in that directory. The original evaluation records and frozen scientific inputs remain unchanged.

## Controller unit checks

[`followup/controller_checks/`](followup/controller_checks/) audits what the frozen offline tests verify about the controller. The primary run rejected no proposals, so these tests are the only evidence of rejection behaviour. Of the 29 offline tests, 14 target the simulator. Ten of those submit authored proposals that the controller must reject. All 26 expected rejections occur, along with one refused family-sourced adult event. Three of the 14 tests check information boundaries without submitting a proposal, and one checks the positive selection path. The audit runs the frozen tests unchanged and makes no model calls. Its results show unit-level rule correctness on hand-authored inputs, not real-world safety.

## Figures

[`figures/`](figures/) maps each paper figure to the code and data that draw it. `figures/reproduce_figures.py --output DIR` regenerates them into a new directory and checks each output against a reference SHA-256. The room illustration is authored geometry rendered with Matplotlib, and only its annotations come from the E02 records. The framework diagram is rendered from a Graphviz DOT file. Figures 3 and 4 come from `analysis/analyze_multiturn.py`. No image-generation model was used. The published images are crops of these outputs; see the figures README for details.
