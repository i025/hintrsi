"""Offline integration over real retained inputs; session IDs below are engineering fixtures."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'runtime/harness'), str(ROOT / 'runtime/analysis')]
import run_research_agent as research

spec = importlib.util.spec_from_file_location('human_teacher_comparison_test', ROOT / 'run_comparison.py')
comparison = importlib.util.module_from_spec(spec)
spec.loader.exec_module(comparison)
HISTORICAL = ROOT.parent / 'scene-rsi-method-comparison-01/terra/study/runs/B00/student'


def write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2))


def visible(session, path):
    mounts = sorted(session['readonly_mounts'], key=lambda row: len(row['target']), reverse=True)
    for mount in mounts:
        target = mount['target']
        if path == target or path.startswith(target + '/'):
            return Path(mount['source']) / path[len(target):].lstrip('/')
    raise AssertionError('No actual evidence mount for ' + path)


class TeacherIntegration(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.addCleanup(self.temporary.cleanup)

    def config(self, phase, name, branch, previous=None, fork=False):
        settings = {'phase': phase, 'stage_id': name, 'scope': {'scene': 'S01', 'branch': branch},
                    'reference_image': str(ROOT / 'inputs/reference.png'),
                    'knowledge_library': str(ROOT / 'inputs/Jstar')}
        if phase == 'review':
            settings['student_run'] = str(HISTORICAL)
        if previous:
            settings.update(history_session=str(previous / 'session'), fork_session=fork)
        return {'role': 'teacher', 'model': 'gpt-6-astra', 'reasoning_effort': 'medium',
                'budget': {'seconds': 1500, 'calls': 18, 'cpus': [2, 3, 4, 5], 'port': 40001},
                'inputs': {'evidence': '/evidence', 'manifest': '/research/evidence_index.json',
                           'engineering_test': True},
                'evidence': [str(HISTORICAL / 'workspace/build.py')] if phase == 'review' else [],
                'development_gt': [str(ROOT / 'inputs/development_gt/metadata.json')],
                'gt_authorized': True, 'human_aligned_teacher': settings}

    def complete_fixture(self, directory, identifier):
        """Save explicit offline session markers, not a fabricated model response."""
        session = directory / 'session'
        write(session / 'status.json', {'status': 'completed', 'engineering_test': True})
        write(session / 'capture/trajs.json', {'metadata': {'ResultMessage': {'session_id': identifier}, 'engineering_test': True}})
        transcript = session / 'home/.claude/projects/-app' / (identifier + '.jsonl')
        transcript.parent.mkdir(parents=True, exist_ok=True)
        transcript.write_text(json.dumps({'engineering_test': True, 'session_id': identifier}) + '\n')
        (session / 'workspace/result.json').write_text('{"engineering_test":true}')

    def initial(self):
        initial = self.root / 'initial'
        research.prepare(initial, self.config('initial', 'initial-shared', 'shared'))
        self.complete_fixture(initial, 'engineering-initial')
        return initial

    def test_real_inputs_and_every_old_stage_remain_reachable(self):
        initial = self.initial()
        first = self.root / 'terra-review-B00'
        research.prepare(first, self.config('review', 'terra-B00', 'terra', initial, True))
        self.complete_fixture(first, 'engineering-terra')
        second = self.root / 'terra-review-H01'
        research.prepare(second, self.config('review', 'terra-H01', 'terra', first))
        invocation = json.loads((second / 'inputs/invocation.json').read_text())
        session = invocation['session']
        self.assertEqual(session['resume_session_id'], 'engineering-terra')
        self.assertFalse(session['fork_session'])
        self.assertEqual(session['teacher_history_source'], str(first / 'session'))
        self.assertEqual(session['workspace_alias'], '/teacher/terra-H01/workspace')
        for name, stage in [('initial', 'initial-shared'), ('terra-review-B00', 'terra-B00')]:
            source = self.root / name
            self.assertEqual(visible(session, '/teacher/' + stage + '/workspace/result.json').read_text(),
                             (source / 'session/workspace/result.json').read_text())
            self.assertTrue(visible(session, '/teacher/' + stage + '/research/evidence_index.json').is_file())
        index = json.loads((second / 'inputs/evidence_index.json').read_text())
        for row in index['files']:
            self.assertEqual(visible(session, row['path']).read_bytes(), Path(row['source']).read_bytes())
        text = (second / 'session/inputs/prompt.txt').read_text()
        self.assertIn('/teacher/terra-H01/research/evidence_index.json', text)
        self.assertNotIn('Read /research/research.json', text)
        self.assertTrue((second / 'session/home/.claude/projects/-app/engineering-terra.jsonl').exists())
        self.assertFalse((second / 'session/workspace/result.json').exists())

    def test_second_branch_forks_initial_without_first_branch(self):
        initial = self.initial()
        first = self.root / 'terra'
        research.prepare(first, self.config('review', 'terra-B00', 'terra', initial, True))
        self.complete_fixture(first, 'engineering-terra')
        second = self.root / 'astra'
        research.prepare(second, self.config('review', 'astra-B00', 'astra', initial, True))
        session = json.loads((second / 'session/inputs/session.json').read_text())
        self.assertTrue(session['fork_session'])
        self.assertEqual(session['resume_session_id'], 'engineering-initial')
        self.assertFalse(any('terra-B00' in row['target'] for row in session['readonly_mounts']))
        self.assertFalse((second / 'session/home/.claude/projects/-app/engineering-terra.jsonl').exists())
        self.assertTrue((initial / 'session/home/.claude/projects/-app/engineering-initial.jsonl').exists())

    def test_continuation_rejects_scope_and_identity_changes(self):
        initial = self.initial()
        mutations = [('scene', lambda cfg: cfg['human_aligned_teacher']['scope'].update(scene='S02')),
                     ('gt', lambda cfg: cfg.update(development_gt=[], gt_authorized=False)),
                     ('model', lambda cfg: cfg.update(model='gpt-6.1-terra')),
                     ('library', lambda cfg: cfg['human_aligned_teacher'].update(knowledge_library=str(self.root / 'different-J'))),
                     ('missing-fork', lambda cfg: cfg['human_aligned_teacher'].update(fork_session=False))]
        for name, mutate in mutations:
            cfg = self.config('review', name, 'terra', initial, True)
            mutate(cfg)
            if name == 'library':
                import shutil
                shutil.copytree(ROOT / 'inputs/Jstar', self.root / 'different-J')
            with self.subTest(name=name), self.assertRaises(ValueError):
                research.prepare(self.root / name, cfg)
        first = self.root / 'terra'
        research.prepare(first, self.config('review', 'terra-B00', 'terra', initial, True))
        self.complete_fixture(first, 'engineering-terra')
        with self.assertRaisesRegex(ValueError, 'cross student branches'):
            research.prepare(self.root / 'wrong-branch', self.config('review', 'astra-H01', 'astra', first))
        with self.assertRaisesRegex(ValueError, 'Fork only'):
            research.prepare(self.root / 'wrong-fork', self.config('review', 'terra-H01', 'terra', first, True))

    def test_failed_teacher_is_not_a_continuation_source(self):
        initial = self.initial()
        write(initial / 'session/status.json', {'status': 'incomplete', 'engineering_test': True})
        with self.assertRaisesRegex(ValueError, 'did not complete'):
            research.prepare(self.root / 'next', self.config('review', 'terra-B00', 'terra', initial, True))

    def test_same_scene_id_cannot_silently_change_the_reference(self):
        initial = self.initial()
        changed_reference = self.root / 'different-reference.png'
        changed_reference.write_bytes(b'\x89PNG\r\n\x1a\nengineering-different-reference')
        config = self.config('review', 'terra-B00', 'terra', initial, True)
        config['human_aligned_teacher']['reference_image'] = str(changed_reference)
        with self.assertRaisesRegex(ValueError, '[Rr]eference'):
            research.prepare(self.root / 'changed-reference', config)

    def test_replaced_reference_at_same_source_path_is_compared_to_frozen_copy(self):
        source = self.root / 'reference.png'
        source.write_bytes((ROOT / 'inputs/reference.png').read_bytes())
        config = self.config('initial', 'initial-shared', 'shared')
        config['human_aligned_teacher']['reference_image'] = str(source)
        initial = self.root / 'initial'
        research.prepare(initial, config)
        self.complete_fixture(initial, 'engineering-initial')
        original = (initial / 'seed/evidence/REF/reference.png').read_bytes()
        source.write_bytes(b'\x89PNG\r\n\x1a\nengineering-replacement')
        config = self.config('review', 'terra-B00', 'terra', initial, True)
        config['human_aligned_teacher']['reference_image'] = str(source)
        with self.assertRaisesRegex(ValueError, '[Rr]eference'):
            research.prepare(self.root / 'changed-reference', config)
        self.assertEqual((initial / 'seed/evidence/REF/reference.png').read_bytes(), original)

    def test_changed_knowledge_at_same_source_path_requires_fresh_teacher(self):
        import shutil
        library = self.root / 'J'
        shutil.copytree(ROOT / 'inputs/Jstar', library)
        config = self.config('initial', 'initial-shared', 'shared')
        config['human_aligned_teacher']['knowledge_library'] = str(library)
        initial = self.root / 'initial'
        research.prepare(initial, config)
        self.complete_fixture(initial, 'engineering-initial')
        original = (initial / 'knowledge/evaluation_knowledge.md').read_text()
        (library / 'evaluation_knowledge.md').write_text(original + '\nEngineering-test changed knowledge.\n')
        config = self.config('review', 'terra-B00', 'terra', initial, True)
        config['human_aligned_teacher']['knowledge_library'] = str(library)
        with self.assertRaisesRegex(ValueError, 'Changed frozen evaluation knowledge'):
            research.prepare(self.root / 'changed-knowledge', config)
        self.assertEqual((initial / 'knowledge/evaluation_knowledge.md').read_text(), original)

    def test_deferred_independent_evaluation_and_legacy_dispatch(self):
        control = object.__new__(comparison.ComparisonController)
        control.config = {'human_aligned_teacher': {'enabled': True}}
        control.record = {}
        control.save = lambda: None
        job = {}
        with patch.object(comparison.rsi.Controller, 'human_review') as old:
            control.human_review(job, self.root)
            old.assert_not_called()
            self.assertEqual(job['human_review_status'], 'deferred_until_stage_end')
            control.config = {}
            control.human_review(job, self.root)
            old.assert_called_once_with(job, self.root)

    def test_final_evaluation_gate_closes_learning_and_preserves_all_jobs(self):
        control = types.SimpleNamespace(record={'planned_jobs': [{'id': 'B00', 'status': 'not_started'}], 'jobs': {}}, save=lambda: None)
        with self.assertRaisesRegex(ValueError, 'Finish or explicitly close'):
            comparison.final_human_review(control)
        jobs = {}
        for name, status in [('B00', 'completed'), ('H01', 'incomplete'), ('H02', 'stopped')]:
            jobs[name] = {'job_id': name, 'evaluation_directory': str(self.root / name), 'status': status}
        control.record = {'planned_jobs': [{'id': name, 'status': job['status']} for name, job in jobs.items()], 'jobs': jobs}
        seen = []
        def audit(instance, job, directory):
            self.assertTrue(instance.record['learning_closed'])
            seen.append(job['job_id'])
            write(directory / 'human_review/review/integration_result.json', {'status': 'skipped', 'engineering_test': True})
        with patch.object(comparison.rsi.Controller, 'human_review', audit), patch.object(comparison, 'collect'):
            comparison.final_human_review(control)
        self.assertEqual(seen, ['B00', 'H01', 'H02'])
        self.assertTrue(control.record['learning_closed'])
        self.assertTrue(all(job['human_review_status'] == 'skipped' for job in jobs.values()))
        with self.assertRaisesRegex(ValueError, 'closed learning'):
            comparison.student(control, 'H03')
        with self.assertRaisesRegex(ValueError, 'Learning is closed'):
            comparison.stage(control, 'review-H02', 'review', {}, [])


if __name__ == '__main__':
    unittest.main()
