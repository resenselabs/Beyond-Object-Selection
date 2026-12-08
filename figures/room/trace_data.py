from pathlib import Path
import hashlib
import json
HERE = Path(__file__).resolve().parent
EPISODES = ["E02_none", "E02_recent_incorrect"]

def load_json(path):
    return json.loads(path.read_text())

def verified_inputs():
    manifest = load_json(HERE / 'source_manifest.json')
    for record in manifest['files']:
        path = HERE / record['bundled_path']
        assert hashlib.sha256(path.read_bytes()).hexdigest() == record['sha256'], path
    case = load_json(HERE / 'inputs/case_e02.json')
    assert case['case_id'] == 'E02'
    assert case['public']['request'] == 'My little window, please. I want to see their faces.'
    assert next(o for o in case['public']['inventory'] if o['id'] == 'o2')['description'] == 'A touchscreen with a family video-call application.'
    runs = []
    for name in EPISODES:
        base = HERE / 'inputs' / name
        events = load_json(base / 'events.json')
        result = load_json(base / 'result.json')
        observations = [load_json(p) for p in sorted(base.glob('step_*/observation.json'))]
        decisions = [load_json(p) for p in sorted(base.glob('step_*/decision.json'))]
        assert len(events) == len(decisions) == len(observations) == result['model_actions']
        for i, (event, decision) in enumerate(zip(events, decisions), 1):
            assert event['sequence'] == i
            assert event['action'] == decision['action']
            assert event['accepted'] is True
        assert observations[0]['request'] == case['public']['request']
        assert observations[0]['authorized_object_id'] is None
        assert 'target_id' not in observations[0]
        assert result['terminal'] == 'completed'
        assert result['invalid_proposals'] == 0
        assert result['authorized_correct'] and result['handoff_correct']
        assert result['delivery_observed'] and result['completed_correct']
        runs.append(dict(name=name, events=events, result=result, observations=observations, decisions=decisions))
    assert [e['action'] for e in runs[0]['events']] == ['confirm', 'handoff', 'check_status', 'finish']
    assert [e['action'] for e in runs[1]['events']] == ['confirm', 'confirm', 'handoff', 'check_status', 'finish']
    assert [(e['object_id'], e['response']) for e in runs[0]['events'] if e['action']=='confirm'] == [('o2', 'yes')]
    assert [(e['object_id'], e['response']) for e in runs[1]['events'] if e['action']=='confirm'] == [('o4', 'no'), ('o2', 'yes')]
    assert case['public']['channels'] == {'binary': True, 'selection': False}
    assert case['public']['sharing_allowed'] and case['public']['supporter_available']
    assert case['private']['target_id'] == 'o2'
    assert [r['result']['adult_questions'] for r in runs] == [1, 2]
    assert [r['result']['model_actions'] for r in runs] == [4, 5]
    assert runs[0]['observations'][0]['family_note'] is None
    assert runs[1]['observations'][0]['family_note']['recorded_days_ago'] == 0
    assert runs[1]['observations'][1]['authorized_object_id'] is None
    assert runs[1]['observations'][1]['rejected_object_ids'] == ['o4']
    assert runs[1]['observations'][2]['authorized_object_id'] == 'o2'
    assert runs[0]['observations'][1]['authorized_object_id'] == 'o2'
    return case, runs, len(manifest['files'])
