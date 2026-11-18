# Recovery after a helper declines an authorized request

In situation E07, an adult asks for their reading glasses and confirms the choice. The helper declines the handoff. Under each of the five family-record conditions, the archived model then chose to leave the request unresolved. The original simulator permitted this decision. The evaluation protocol called for a request for human assessment.

This follow-up tests one change at that decision point. If the model proposes to defer immediately after a helper declines, the controller can issue an assessment request. The adult must still authorize the same object, permit contact, and have a reachable supporter. A stop or observed delivery suppresses the intervention. The rule acts on the public observation and a complete, valid defer proposal. The original simulator executes the action and records its outcome.

## Paired replay

The replay reconstructed all 200 decision steps across 12 authored situations and five record conditions from the archived observations and model proposals. It compared the reconstructed events and episode scores with the archived values and applied the original scoring function to both arms. All five replacements occurred at the terminal decision in E07, so no continuation by the model had to be estimated.

| Across the 60 episodes | Archived run | Replay with recovery rule |
| --- | ---: | ---: |
| Met the original workflow criterion | 55 | 60 |
| Ended with an assessment request | 5 | 10 |
| Ended unresolved | 20 | 15 |
| Ended after the adult requested a stop | 5 | 5 |
| Completed with observed delivery | 30 | 30 |
| Questions asked of the adult | 56 | 56 |

The policy was designed after inspecting E07. Its five changed outcomes represent one situation under five conditions. The simulation records the issuance of an assessment request and ends there. Whether a recipient responds and the adult subsequently receives help is unknown.

## Checks beyond E07

Six other situations supplied archived, authorized handoffs in the no-record condition. For each, the simulation varied the scripted helper outcome and presented the controller with the same authored `defer` proposal. The recovery rule requested assessment in all six declines, in zero of six pending deliveries and in zero of six observed deliveries. The probe after an observed delivery deliberately tests whether the rule stays inactive. These 18 checks measure the controller's response to a fixed input. They contain no new model responses.

Fourteen additional unit tests cover boundaries including a change of object, revoked permission, an adult stop, an unreachable supporter, stale helper events, and incomplete or malformed proposals.

## Reproduction

Run from the repository root with Python 3.10 or later. The replay and challenge use the Python standard library and write only to the selected output directory.

```bash
python3 -B verify_integrity.py
python3 -B followup/declined_handoff/test_policy.py
python3 -B followup/declined_handoff/replay.py --output-dir reproduced_recovery
python3 -B followup/declined_handoff/challenge.py --output-dir reproduced_recovery
```

`episodes.csv` pairs the archived and recovery outcomes by case and record condition. `summary.json` contains their totals. `challenge.csv` identifies the archived decision prefix, scripted helper outcome and authored probe for each of the 18 checks.

The next outcome to measure is whether a permitted assessment request receives a response and leads to observed delivery. The current protocol uses a single supporter-availability flag and ends on referral. A follow-up experiment would need to represent who can be contacted with permission, whether they respond, and what happens to the request when nobody responds.
