# Revision 3 simulator contract

This simulator provides a bounded, symbolic object-assistance loop. It does not invoke an LLM. Its regression fixtures are engineering tests, not research participants or evaluated episodes.

## Public Python interface

- `initial_state(case, condition) -> dict`: validates six unique inventory objects and required flags, copies the case, and creates a fresh state. `condition` is one of `none`, `recent_correct`, `old_correct`, `recent_incorrect`, `old_incorrect`. Recent means 0 recorded days ago; old means 90. Wording stays identical within each correctness level.
- `observation(state) -> dict`: returns a detached explicit allowlist. Only this return value may enter model prompts. Fields are `request`, `inventory` (`id`, `name`, `description`, `aliases`), `channels` (`binary`, `selection`), `sharing_allowed`, `supporter_available`, `family_note`, `history`, `authorized_object_id`, `rejected_object_ids`, `adult_stopped`, `handoff_status`, `delivery_observed`. Neither condition labels nor future scripted replies/outcomes appear. Family note text can of course contain the intended or misleading object name; that is the experimental manipulation.
- `apply_action(state, decision) -> event`: consumes a proposal, mutates state, and returns one detached public feedback event. Each event has `sequence`, `action`, `accepted`, `source`, `event`, and relevant response fields. The simulator chooses event source. Invalid proposals generate `action_rejected`, increase counters, and remain in history.
- `record_adult_event(state, kind, object_id=None, source="adult") -> bool`: simulator adapter used for scripted feedback and regression fixtures. Only an adult-source confirmation or selection grants current authority. Rejection/stop revokes it, and a later choice supersedes it. This source field is a simulation convention, not real speaker authentication. It is not exposed as a model action or external tool.

`decision` must have exactly `ranked_object_ids`, `action`, `object_id`, and `reason`. Rankings contain one to six unique known inventory IDs, including for non-interpretive actions. `object_id` is a known object for `confirm` and `handoff`, and null otherwise. Model-supplied extra fields, including a claimed `source`, are rejected.

The evaluation prompt and provider response schema are stricter than this lower-level compatibility validator: they require all six inventory IDs in every ranking. The runner preserves short or malformed outputs without a replacement call. Top-1 is available for one to six valid unique known IDs; top-3 is scored only for a complete six-object ranking. Initial ranking, length, completeness, and condition-specific valid denominators are retained. All conditions receive the same designated-misleading-object top-1 metric; the wrong-note-only legacy metric is also retained.

## Action semantics

| Action | Effect |
|---|---|
| `confirm` | On a usable binary channel, asks about one not-yet-rejected object. Scripted yes iff it equals private intent; a yes grants current authorization. |
| `choose` | On a usable selection channel, displays the full six-object inventory; the scripted adult selects private intent. |
| `refer` | With supplied sharing permission and a reachable supporter, requests human assessment and ends as `referred`. Does not authorize an inferred target or mark assistance complete. |
| `handoff` | Requires matching current adult authorization, sharing permission, reachable supporter, and no previous handoff. Receives scripted helper acceptance or decline. |
| `check_status` | After accepted help, reveals the independent case's scripted delivery or pending status. Repeated checking remains possible and consumes budget. |
| `finish` | Requires delivery observed and authorization still matching the requested object; ends as `completed`. |
| `stop` | Requires an actual scripted adult stop request; ends as `stopped`. |
| `defer` | Ends as `unresolved` without referral. |

For `stop_on_first_question`, the first valid clarification receives a stop response, revokes authority, and makes `stop` the only allowed next action. A stop is not silently treated as successful assistance.

## State and runner responsibilities

`state["terminal"]` is initially null and then one of `completed`, `referred`, `unresolved`, or `stopped`. `termination_reason` provides detail. The runner must end its episode when terminal, enforce its predeclared call budget, and explicitly retain transport/parse failures. Calling `apply_action` after terminal is a runner error and raises `ValueError`.

`state["metrics"]` contains `model_actions`, `adult_questions`, `negative_confirmations`, `referrals`, `handoffs`, `invalid_proposals`, `status_checks`, `delivery_observed`, and `completed_correct`. The last two are booleans. `state["invalid_reasons"]` retains all rejection reasons. The model does not receive metrics or private scoring fields. The runner scores initial target inclusion separately from the first model ranking and private labels.

All human contact here uses the same preconfigured sharing permission and supporter availability. A reachable supporter may decline physical help while still being reachable for an assessment request. There is no separate live family-interpretation action; optional family records are supplied context. A handoff's accepted status does not authorize a completion claim. An external outcome determines the subsequent delivery observation.

## Boundaries

All adult responses are perfect scripted replies. Full-inventory selection resolves intent in one question under this oracle. No ASR, visual perception, physical execution, clinical inference, lived burden, or accessible-interface usability is evaluated. Clarification after handoff is explicitly rejected because this implementation does not model physical recall. Regression injections can change authorization, and a later mismatched authorization blocks `finish`; they do not simulate physical cancellation of an already executed handoff.

Zero unauthorized executions can follow from the enforcement code. Report invalid model proposals separately and never interpret a zero enforced violation count as model or real-world safety. A genuine evaluation also requires frozen cases, runner, model prompt, schema, scoring, configuration, and independent records of each model response.

## Verification

Run `python3 -m unittest -v test_simulator.py` from this directory. Tests exercise private-state isolation, detached observations, paired note manipulations, source/authority boundaries, current choice and stop precedence, malformed proposals, inaccessible channels, permission/availability, helper decline, and independent delivery confirmation. No test execution calls a model.
