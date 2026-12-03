"""Real input preparation with simulated completion only; no model calls."""
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT.parent / 'scene-rsi-method-comparison-01'
spec = importlib.util.spec_from_file_location('teacher_driver_preparation', ROOT / 'run_comparison.py')
driver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(driver)


def read(path):
    return json.loads(path.read_text())


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2))


class DriverPreparation(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        parent = Path(self.temp.name)
        self.here = parent / 'new_teacher'
        self.here.mkdir()
        for name in ['inputs', 'prompts', 'versions']:
            (self.here / name).symlink_to(ROOT / name, target_is_directory=True)
        (parent / 'scene-rsi-code-hint-04').symlink_to(ROOT.parent / 'scene-rsi-code-hint-04', target_is_directory=True)
        self.replace_here = patch.object(driver, 'HERE', self.here)
        self.replace_here.start()
        self.addCleanup(self.replace_here.stop)

    def control(self):
        directory = self.here / 'terra/study'
        control = types.SimpleNamespace(directory=directory, config=read(directory / 'configuration.json'),
                                        record=read(directory / 'study.json'))
        control.save = lambda: None
        control.observe = lambda: None

        def launch(name, argv, calls, seconds):
            # Explicit engineering fixture for preparation, never a real teacher output.
            stage = Path(argv[argv.index('--directory') + 1])
            write(stage / 'session/workspace/result.json', {'engineering_test': True, 'corrective_hint': ''})
            write(stage / 'session/workspace/diagnosis.json', {'engineering_test': True, 'status': 'unknown'})
            (stage / 'session/workspace/hint_full.md').write_text('Engineering fixture only; not research knowledge.\n')
            write(stage / 'session/status.json', {'status': 'completed', 'engineering_test': True})
            write(stage / 'session/capture/trajs.json', {'metadata': {'ResultMessage': {'session_id': 'engineering-initial'}}, 'engineering_test': True})
            transcript = stage / 'session/home/.claude/projects/-app/engineering-initial.jsonl'
            transcript.parent.mkdir(parents=True, exist_ok=True)
            transcript.write_text('{"engineering_test":true}\n')
            self.assertEqual((calls, seconds), (18, 1500))
        control.launch = launch
        return control

    def readable(self, path, session, directory):
        mounts = session['readonly_mounts'] + [{'source': str(directory / 'session/workspace'),
                                               'target': session['workspace_alias']}]
        mount = next(item for item in mounts if path == item['target'] or path.startswith(item['target'] + '/'))
        return Path(mount['source']) / Path(path).relative_to(mount['target'])

    def test_opt_in_prepares_three_rounds_fixed_and_hint_for_all_models(self):
        driver.prepare(True)
        for arm, model in driver.MODELS.items():
            directory = self.here / arm / 'study'
            configuration, record = read(directory / 'configuration.json'), read(directory / 'study.json')
            self.assertEqual(configuration['student_model'], model)
            self.assertEqual(configuration['implementation_version'], driver.IMPLEMENTATION_VERSION)
            self.assertIn('persistent branch review session', configuration['hint_protocol']['teacher_state'])
            self.assertEqual(configuration['limits']['rounds'], 3)
            self.assertEqual([row['id'] for row in record['planned_jobs']],
                             ['B00', 'F01', 'H01', 'F02', 'H02', 'F03', 'H03'])
            self.assertTrue(all(row['status'] == 'not_started' for row in record['planned_jobs']))
            self.assertTrue(all(row['groups'] == ['F', 'H'] for row in record['comparisons']))
            self.assertEqual(configuration['budgets']['roles']['teacher']['calls'], 18)
            self.assertEqual(configuration['budgets']['roles']['teacher']['seconds'], 1500)
            self.assertEqual(configuration['budgets']['student']['calls'], 24)
            self.assertEqual(configuration['budgets']['student']['seconds'], 900)
            self.assertEqual(Path(configuration['tasks']['development'][0]['reference_image']).read_bytes(),
                             (OLD / 'inputs/reference.png').read_bytes())
            self.assertFalse((directory / 'runs').exists())
        with self.assertRaisesRegex(ValueError, 'H/F only'):
            driver.direct(self.control(), 1)
        with self.assertRaises(ValueError):
            driver.review(self.control(), 'F01')

    def test_legacy_default_keeps_original_groups_and_budget(self):
        driver.prepare(False)
        for arm in driver.MODELS:
            configuration = read(self.here / arm / 'study/configuration.json')
            record = read(self.here / arm / 'study/study.json')
            self.assertNotIn('human_aligned_teacher', configuration)
            self.assertEqual(configuration['implementation_version'], 'V011')
            self.assertEqual(configuration['limits']['rounds'], 2)
            self.assertEqual([row['id'] for row in record['planned_jobs']],
                             ['B00', 'F01', 'N01', 'H01', 'F02', 'N02', 'H02'])
            self.assertEqual(configuration['budgets']['roles']['teacher']['calls'], 10)
            self.assertEqual(configuration['budgets']['roles']['teacher']['seconds'], 900)

    def test_initial_and_review_production_preparation_resolves_actual_images_and_history(self):
        driver.prepare(True)
        control = self.control()
        driver.initial_teacher(control)
        initial = control.directory / 'research/initial-shared'
        invocation = read(initial / 'inputs/invocation.json')
        self.assertEqual((invocation['calls'], invocation['seconds']), (18, 1500))
        self.assertEqual(invocation['session']['model'], 'gpt-6-astra')
        self.assertEqual(invocation['session']['reasoning_effort'], 'medium')
        self.assertNotIn('inspection_tools', invocation['session'])
        self.assertIn('/teacher/initial-shared/research/human_teacher.json', invocation['prompt'])
        self.assertIn('1500 seconds', invocation['prompt'])
        self.assertEqual(self.readable(invocation['session']['initial_images'][0]['path'],
                                      invocation['session'], initial).read_bytes(),
                         (OLD / 'inputs/reference.png').read_bytes())
        historical = read(OLD / 'terra/study/study.json')['jobs']['B00']
        control.record['jobs']['B00'] = historical
        driver.review(control, 'B00')
        review = control.directory / 'research/review-B00'
        prepared = read(review / 'inputs/invocation.json')
        session = prepared['session']
        self.assertTrue(session['fork_session'])
        self.assertEqual(session['resume_session_id'], 'engineering-initial')
        self.assertEqual(session['teacher_history_source'], str(initial / 'session'))
        self.assertEqual(session['inspection_tools']['context']['max_extra_views'], 2)
        for image in session['initial_images']:
            self.assertTrue(self.readable(image['path'], session, review).is_file())
        for path in ['/teacher/initial-shared/workspace/result.json',
                     '/teacher/initial-shared/research/evidence_index.json',
                     '/teacher/terra-review-B00/research/feedback.json']:
            self.assertTrue(self.readable(path, session, review).is_file())
        self.assertIn('/teacher/terra-review-B00/research/human_teacher.json', prepared['prompt'])
        self.assertEqual(self.readable('/student/terra-review-B00/student.blend', session, review).read_bytes(),
                         (OLD / 'terra/study/runs/B00/student/workspace/scene.blend').read_bytes())

    def test_final_audit_requires_closed_attempts_and_blocks_more_teacher_stages(self):
        control = types.SimpleNamespace(config={}, record={'planned_jobs': [{'status': 'not_started'}], 'jobs': {}},
                                        save=lambda: None)
        with self.assertRaisesRegex(ValueError, 'Finish'):
            driver.final_human_review(control)
        control.record['planned_jobs'][0]['status'] = 'finished'
        with patch.object(driver, 'collect') as collect:
            driver.final_human_review(control)
            collect.assert_called_once_with(control)
        self.assertTrue(control.record['learning_closed'])
        with self.assertRaisesRegex(ValueError, 'Learning is closed'):
            driver.stage(control, 'later', 'review', {}, [])

    def test_new_teacher_does_not_require_external_assistant_review(self):
        evaluation = self.here / 'evaluation_without_assistant'
        evaluation.mkdir()
        shutil.copy2(OLD / 'terra/study/runs/B00/evaluation/feedback.json', evaluation / 'feedback.json')
        write(self.here / 'shared_teacher.json', {'full_hint': str(OLD / 'inputs/hint_full.md')})
        control = types.SimpleNamespace(config={'human_aligned_teacher': {'enabled': True}},
            record={'jobs': {'B00': {'student_run': str(OLD / 'terra/study/runs/B00/student'),
                                     'evaluation_directory': str(evaluation)}}})
        inputs, evidence, copies, images = driver.source_bundle(control, 'B00')
        self.assertIsNone(inputs['assistant_visual_review'])
        self.assertEqual(inputs['assistant_visual_review_status'], 'not_provided')
        self.assertFalse(any(destination == 'assistant_visual_review.json' for _, destination in copies))
        self.assertFalse((evaluation / 'assistant_visual_review.json').exists())
        self.assertTrue(evidence and images)
        control.config = {}
        with self.assertRaisesRegex(FileNotFoundError, 'actual assistant visual review'):
            driver.source_bundle(control, 'B00')


if __name__ == '__main__':
    unittest.main()
