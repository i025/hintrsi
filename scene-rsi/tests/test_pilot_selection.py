"""Offline selection mechanics using real saved feedback; simulated judgments are not findings."""
import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

from PIL import Image
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'harness'))
import pilot_selection as selection

HISTORICAL = Path('/srv/lab-disks/disk2/users/xymo/scene-rsi')
REVIEW = Path('/srv/lab-disks/disk2/users/xymo/Documents/Codex/2026-11-30/human-aligned-evaluator/acceptance/e2e/E003/feedback.json')
TECHNICAL = HISTORICAL / 'experiments/knowledge_to_capability_20261129/acquisition/old_prompt_low/evidence/130/B1-evaluation/feedback.json'
IMAGES = HISTORICAL / 'experiments/experiment_01_natural_trajectories/runs/S01-R1/workspace'


@unittest.skipUnless(REVIEW.is_file() and TECHNICAL.is_file() and (IMAGES / 'final.png').is_file(),
                     'Real local historical feedback and images are unavailable')
class PilotSelection(unittest.TestCase):
    def pair(self, root, identifier='P1', task='S1'):
        review = json.loads(REVIEW.read_text())
        feedback = json.loads(TECHNICAL.read_text())
        feedback['human_review'] = {'status': 'complete', 'result': review}
        reference = root / (identifier + '-reference.png')
        shutil.copyfile(IMAGES / 'reference.png', reference)
        sides = {}
        for name in ('parent', 'candidate'):
            workspace = root / identifier / name / 'workspace'
            workspace.mkdir(parents=True)
            shutil.copyfile(IMAGES / 'final.png', workspace / 'final.png')
            sides[name] = {'evaluation_feedback': copy.deepcopy(feedback),
                           'attempt': {'student_run': str(workspace.parent)}}
        return {'pair_id': identifier, 'task': {'task_id': task, 'reference_snapshot': str(reference)}, **sides}

    def prepare(self, root, pair, index=0):
        return selection.prepare_pair(root / 'review', pair, index,
            {'seconds': 120, 'calls': 4, 'cpus': [1], 'port': 21000}, 'gpt-6.1-sol', 'medium')

    def test_real_observations_anonymous_and_three_actual_images(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pair = self.pair(root)
            prepared = self.prepare(root, pair)
            self.assertIsNotNone(prepared)
            directory = Path(prepared['directory'])
            invocation = json.loads((directory / 'inputs/invocation.json').read_text())
            self.assertEqual(invocation['session']['model'], 'gpt-6.1-sol')
            self.assertEqual([item['path'] for item in invocation['session']['initial_images']],
                             ['/evidence/001/reference.png', '/evidence/002/A.png', '/evidence/003/B.png'])
            for item in invocation['session']['initial_images']:
                self.assertTrue((directory / item['path'].lstrip('/')).is_file())
            index = json.loads((directory / 'inputs/evidence_index.json').read_text())
            self.assertEqual(len(index['files']), 3)
            self.assertTrue(all(row['source'] == row['path'] for row in index['files']))
            payload = json.loads((directory / 'inputs/research.json').read_text())
            self.assertEqual(payload['A']['main_defects'][0]['id'], 'D1')
            self.assertNotIn('parent', json.dumps(payload).lower())
            self.assertNotIn('candidate', json.dumps(payload).lower())
            self.assertNotIn('capability_version', json.dumps(payload))

    def test_engineering_judgment_and_unknown_gate(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pair = self.pair(root)
            prepared = self.prepare(root, pair)
            output = {'target': 'ENGINEERING FIXTURE', 'direction': 'B_better',
                      'overall_non_regression_for_better': True, 'evidence_refs': ['A:IMAGE', 'B:IMAGE', 'A:main_defects:D1'],
                      'rationale': 'SIMULATED, NOT A RESEARCH FINDING', 'limitations': 'fixture'}
            self.assertEqual(selection.pair_judgment(pair, prepared, output, True)['classification'], 'improved')
            self.assertEqual(selection.pair_judgment(pair, prepared, output, False)['classification'], 'unknown')
            output['evidence_refs'].append('B:main_defects:NONEXISTENT')
            self.assertEqual(selection.pair_judgment(pair, prepared, output, True)['classification'], 'unknown')
            pair['candidate']['evaluation_feedback']['human_review']['status'] = 'partial'
            self.assertIsNone(selection.prepare_pair(root / 'partial', pair, 1,
                {'seconds': 120, 'calls': 4, 'cpus': [1], 'port': 21000}, 'gpt-6.1-sol', 'medium'))

    def test_real_request_record_must_show_three_user_images(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            directory = root / 'review'
            staged = root / 'review-anonymous'
            request = directory / 'session/bridge/request'
            staged.mkdir()
            request.mkdir(parents=True)
            images, content = [], []
            for index, (label, color, name) in enumerate([
                    ('Reference', (100, 100, 100), 'reference.png'),
                    ('A', (200, 0, 0), 'A.png'), ('B', (0, 200, 0), 'B.png')], 1):
                source = Image.new('RGB', (8, 8), color)
                source.save(staged / name)
                received = request / ('image_' + str(index) + ('.jpg' if index == 1 else '.png'))
                source.save(received, quality=95)
                content.extend([{'type': 'text', 'text': label},
                                {'type': 'sdk_image_attachment', 'attachment_index': index}])
                images.append({'attachment_index': index, 'path': str(received),
                    'media_type': 'image/jpeg' if index == 1 else 'image/png',
                    'associations': [{'role': 'user', 'location': f'messages[0].content[{2 * index - 1}]'}]})
            (request / 'image_attachments.json').write_text(json.dumps(images))
            (request / 'model_input.json').write_text(json.dumps({'messages': [{'role': 'user', 'content': content}]}))
            self.assertFalse(selection.images_attached(root))
            (directory / 'session/bridge/model_responses.jsonl').write_text(json.dumps({'request_id': 'other', 'response': { 'choices': [] }}) + '\n')
            self.assertFalse(selection.images_attached(directory))
            (directory / 'session/bridge/model_responses.jsonl').write_text(json.dumps({'request_id': 'request', 'response': { 'choices': [] }}) + '\n')
            self.assertTrue(selection.images_attached(directory))
            content[2]['text'] = 'B'
            content[4]['text'] = 'A'
            (request / 'model_input.json').write_text(json.dumps({'messages': [{'role': 'user', 'content': content}]}))
            self.assertFalse(selection.images_attached(directory))

    def test_two_tasks_need_clear_improvement_no_regression_and_technical_success(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            first, second = self.pair(root, 'P1', 'S1'), self.pair(root, 'P2', 'S2')
            comparison = {'pairs': [first, second]}
            judgments = [{'pair_id': 'P1', 'classification': 'improved', 'overall_non_regression': True},
                         {'pair_id': 'P2', 'classification': 'equal', 'overall_non_regression': None}]
            functional = {'verified_checks_passed': True}
            self.assertEqual(selection.select(comparison, functional, judgments)['decision'], 'accept')
            judgments[1]['classification'] = 'unknown'
            self.assertEqual(selection.select(comparison, functional, judgments)['decision'], 'insufficient')
            judgments[1]['classification'] = 'regressed'
            self.assertEqual(selection.select(comparison, functional, judgments)['decision'], 'reject')
            judgments[1]['classification'] = 'equal'
            self.assertEqual(selection.select(comparison, {'verified_checks_passed': None}, judgments)['decision'], 'insufficient')
            second['candidate']['evaluation_feedback']['student']['delivery']['required_files_present'] = False
            self.assertEqual(selection.select(comparison, functional, judgments)['decision'], 'reject')


if __name__ == '__main__':
    unittest.main()
