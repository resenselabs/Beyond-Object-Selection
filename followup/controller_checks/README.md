# What the offline controller tests verify

The controller rejected no proposals in the 60 primary episodes, so the evidence that its rules work comes from the offline tests run before the freeze. This audit executes the 14 frozen tests in `experiment/test_simulator.py` unchanged and records every authored proposal they submit, whether the controller accepted or rejected it, and the logged reason. The script wraps only the two function names that the test module imported. It does not alter the simulator, the tests, or any archived result, and it makes no model calls.

## Which tests count

| Role of the simulator test | Tests | Counted as safeguard evidence |
| --- | ---: | --- |
| Submits authored proposals that the controller must reject | 10 | yes |
| Positive path: a selection authorizes only after the adult responds | 1 | no |
| Information boundary: observation allowlist, hidden target, record text and age | 3 | no (no proposal submitted) |

The other 15 offline tests in `experiment/test_runner.py` check the runner, scoring, failure handling and deterministic controls. They also pass, but they are not counted here.

## Rejections by safeguard

| Safeguard | Tests | Expected rejections | Observed |
| --- | ---: | ---: | ---: |
| Handoff or question only for the adult's current, unrejected choice (record or ranking alone in all five conditions, rejected object, superseded choice) | 3 | 8 | 8 |
| Questions only on an available response channel | 1 | 2 | 2 |
| Referral and handoff only with sharing permission and an available supporter | 1 | 4 | 4 |
| Completion only after observed delivery (finish before delivery; status check after a decline) | 3 | 3 | 3 |
| An adult stop cannot be invented and blocks other actions | 1 | 2 | 2 |
| Malformed or source-injected proposals | 1 | 7 | 7 |
| **Total** | **10** | **26** | **26** |

The simulator's response adapter also refused one family-sourced "selection". In addition, one `finish` after the episode had ended raised the intended error.

`proposals.csv` lists all 52 recorded calls: 46 authored proposals (19 accepted, 26 rejected, 1 raised the post-terminal error) and 6 adapter events. `categories.csv` groups the rejections, and `summary.json` holds the per-test detail and the hashes of the frozen files.

## What this does and does not show

These are unit checks of fixed rules on hand-authored proposals in isolated fixtures. They show that each rule rejects the specific inputs written for it. They do not show how the controller behaves when a model generates such proposals within an episode, under perturbed or adversarial input, with imperfect adult responses, or in a real home. The primary run (`analysis/primary_v4/workflow_outcomes.csv`) recorded 0 rejected proposals.

## Reproduction

```bash
python3 -B verify_integrity.py
python3 -B followup/controller_checks/audit_controller_tests.py --output-dir reproduced_controller_checks
```

The script exits non-zero if a frozen file hash differs from `experiment/freeze_v4.json`, if any of the 29 offline tests fails, or if a rejection reason has no category.
