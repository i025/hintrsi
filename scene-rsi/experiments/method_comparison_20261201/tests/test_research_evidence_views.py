"""Offline evidence-view checks with real saved files and no model execution."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
PREVIOUS = ROOT.parent / 'scene-rsi-code-hint-04'
sys.path.insert(0, str(ROOT))
import run_comparison as study
import isolation


def read(path):
    return json.loads(path.read_text())


def control(directory):
    configuration = read(ROOT / 'terra/input.json')
    snapshot = directory / 'source_snapshot/method_prompts'
    snapshot.parent.mkdir(parents=True)
    shutil.copytree(ROOT / 'prompts', snapshot)
    return SimpleNamespace(directory=directory, config=configuration,
        record={'current_library': str(ROOT / 'inputs/K0'), 'research_stages': {}, 'execution_sessions': []},
        save=lambda: None, observe=lambda: None,
        launch=lambda *args: None)


def historical_review(directory):
    """Explicit engineering fixture: reuse a real record, without claiming a new review."""
    original = PREVIOUS / 'terra/study/rounds/H01/review'
    target = directory / 'research/review-B00'
    for name in ['input.json', 'inputs/evidence_index.json', 'session/workspace/result.json']:
        destination = target / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original / name, destination)
    for path in (original / 'inputs').iterdir():
        if path.is_file() and path.name not in {'invocation.json', 'evidence_index.json'}:
            shutil.copy2(path, target / 'inputs' / path.name)
    # The fixture keeps the actual cited original files, not invented scene evidence.
    return original, target


def isolated_read(session, request):
    """Run only a local read check through the actual mount construction."""
    proxy = session / 'offline-proxy-placeholder'
    proxy.write_text('No server or model connection is created.\n')
    command = isolation.command(session, proxy, model_calls=0)
    command = command[:command.index('--')]
    script = '''
import json
from pathlib import Path
request = json.loads(__import__('sys').argv[1])
result = {'engineering_test': True, 'models_called': 0, 'readable': {}, 'inaccessible': {}}
for name in request['readable']:
    data = Path(name).read_bytes()
    result['readable'][name] = {'bytes': len(data), 'prefix_hex': data[:8].hex()}
for name in request['inaccessible']:
    result['inaccessible'][name] = not Path(name).exists()
assert all(result['inaccessible'].values()), result
print(json.dumps(result))
'''
    command += ['--', '/opt/python/bin/python3.12', '-c', script, json.dumps(request)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=30)
    if result.returncode:
        raise RuntimeError(result.stderr)
    observed = json.loads(result.stdout)
    record = ROOT / 'preflight' / ('research-evidence-' + session.parent.name + '.json')
    record.write_text(json.dumps({'kind': 'offline_engineering_isolation_read',
        'sdk_or_model_process_started': False, 'request': request, 'actual_read_result': observed}, indent=2) + '\n')
    return observed


class ResearchEvidenceTests(unittest.TestCase):
    def test_compression_can_read_actual_history_evidence_without_gt(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            prepared = control(directory)
            original, historical = historical_review(directory)
            study.compress(prepared, 1)
            role = directory / 'research/compress-H01'
            old_index = read(original / 'inputs/evidence_index.json')
            new_index = read(role / 'inputs/evidence_index.json')
            source = str(PREVIOUS / 'terra/study/rounds/H01/student/workspace/build.py')
            old = next(row for row in old_index['files'] if row['source'] == source)
            new = next(row for row in new_index['files'] if row['source'] == source)
            self.assertTrue((role / new['path'].lstrip('/')).read_text().startswith('import'))
            self.assertEqual((role / new['path'].lstrip('/')).read_bytes(), Path(source).read_bytes())
            self.assertEqual(new_index['selections']['development_gt'], [])
            self.assertTrue(old_index['selections']['development_gt'])
            self.assertFalse(any(row['scope'] == 'development_gt' for row in new_index['files']))
            manifest = read(role / 'inputs/research.json')
            self.assertIn('GT is never granted', manifest['review_evidence_mapping'][0]['mapping_rule'])
            aliases = {row['original_guest']: row['current_guest']
                       for row in manifest['review_evidence_mapping'][0]['research_input_aliases']}
            for name in ['current.png', 'feedback.json', 'hint_compact.md']:
                self.assertEqual(aliases['/research/' + name], '/research/history/review-B00-inputs/' + name)
                visible = role / 'inputs' / Path(aliases['/research/' + name]).relative_to('/research')
                self.assertEqual(visible.read_bytes(), (original / 'inputs' / name).read_bytes())
            result = isolated_read(role / 'session', {
                'readable': [new['path'], '/research/history/review-B00.json',
                    '/research/history/review-B00-index.json', '/research/hint_full.md',
                    '/research/user_priorities.json',
                    '/research/history/review-B00-inputs/current.png',
                    '/research/history/review-B00-inputs/feedback.json',
                    '/research/history/review-B00-inputs/hint_compact.md'],
                'inaccessible': ['/development_gt', str(ROOT / 'inputs/development_gt/scene.blend'),
                    old_index['selections']['development_gt'][0]['path'], str(PREVIOUS / 'astra')]})
            self.assertTrue(result['readable'][new['path']]['bytes'])
            self.assertTrue(all(result['inaccessible'].values()))

    def test_research_role_has_only_explicit_readonly_gt_and_real_images(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            prepared = control(directory)
            reference = ROOT / 'inputs/reference.png'
            source = PREVIOUS / 'terra/study/rounds/H01/student/workspace/build.py'
            study.stage(prepared, 'offline-gaps', 'gaps',
                {'engineering_test': True, 'reference_image': '/research/reference.png',
                 'user_priorities': '/research/user_priorities.json'}, [source], gt=True,
                copies=[(reference, 'reference.png'),
                        (ROOT / 'inputs/user_priorities.json', 'user_priorities.json')],
                images=[{'path': '/research/reference.png', 'label': 'Reference RGB'}])
            role = directory / 'research/offline-gaps'
            index = read(role / 'inputs/evidence_index.json')
            gt = next(row for row in index['files'] if row['scope'] == 'development_gt'
                      and row['source'].endswith('/GT.json'))
            session = read(role / 'session/inputs/session.json')
            self.assertEqual((session['model'], session['reasoning_effort']), ('gpt-6-astra', 'medium'))
            self.assertEqual(session['initial_images'][0]['path'], '/research/reference.png')
            result = isolated_read(role / 'session', {
                'readable': ['/research/reference.png', '/research/user_priorities.json', gt['path']],
                'inaccessible': [str(ROOT / 'inputs/development_gt'), str(PREVIOUS / 'astra')]})
            self.assertEqual(result['readable']['/research/reference.png']['prefix_hex'], '89504e470d0a1a0a')
            self.assertTrue(result['readable'][gt['path']]['bytes'])

    def test_all_prepared_arms_use_reviewed_prompt_contracts(self):
        for arm in study.MODELS:
            snapshot = ROOT / arm / 'study/source_snapshot/method_prompts'
            for name in ['review.txt', 'compression.txt', 'direct_teacher.txt', 'gaps.txt']:
                self.assertEqual((snapshot / name).read_bytes(), (ROOT / 'prompts' / name).read_bytes())
            self.assertIn('retention_map', (snapshot / 'compression.txt').read_text())
            self.assertIn('500 words TOTAL', (snapshot / 'compression.txt').read_text())
            self.assertIn('assistant_visual_review', (snapshot / 'direct_teacher.txt').read_text())


if __name__ == '__main__':
    unittest.main()
