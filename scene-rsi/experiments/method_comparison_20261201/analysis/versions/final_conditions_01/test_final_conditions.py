"""Offline checks against saved records; synthetic ordering case is engineering-only."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'analysis'))
from audit_final_conditions import ordered_revisions


class SavedConditions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.formal = json.loads((ROOT / 'analysis/formal_view_audit.json').read_text())
        cls.feedback = json.loads((ROOT / 'analysis/feedback_to_action_summary.json').read_text())
        cls.records = {(row['arm'], row['run_id']): row for row in cls.formal['rows']}

    def test_actual_completed_delivery_and_model_are_separate(self):
        completed = [row for row in self.formal['rows'] if row['student_status'] == 'completed']
        self.assertEqual(len(self.records), 30)
        self.assertEqual(len(completed), self.formal['completed_students'])
        for row in completed:
            result = json.loads(Path(row['result_record']).read_text())
            self.assertEqual(row['sdk_status'], result['sdk_status'])
            self.assertEqual(row['delivery'], result['delivery'])
            self.assertTrue(row['request_model_matches_configuration'])
            self.assertTrue(row['request_effort_is_low'])
            self.assertIsNone(row['quality_success'])
            for file in row['files'].values():
                self.assertEqual(Path(file['path']).read_bytes(), Path(file['selected_file']).read_bytes())
                self.assertTrue(file['matches_selected'])

    def test_sample_deviations_are_preserved(self):
        for run_id, expected in [('F01', 48), ('F03', 40)]:
            row = self.records['sol', run_id]
            self.assertFalse(row['comparison']['matches'])
            self.assertEqual(row['comparison']['differences'],
                             [{'field': 'cycles.samples', 'expected': 32, 'actual': expected}])
            self.assertEqual(row['comparison'], json.loads(Path(row['comparison_file']).read_text()))

    def test_real_diagnostic_and_pairwise_links_are_not_revisions(self):
        diagnostic = self.records['sol', 'N02']
        self.assertEqual(diagnostic['round_activity']['successful_render_checkpoints'], 2)
        self.assertEqual(diagnostic['tool_ordered_revision_evidence']['confirmed_count'], 1)
        rear = self.records['astra', 'N03']
        self.assertEqual(rear['round_activity']['raw_revision_link_count'], 3)
        self.assertEqual(rear['tool_ordered_revision_evidence']['confirmed_count'], 2)
        self.assertFalse(self.records['astra', 'F01']['round_activity']['selected_latest_checkpoint'])
        self.assertFalse(self.records['terra', 'H01']['round_activity']['selected_latest_checkpoint'])

    def test_pending_is_not_a_completed_result(self):
        for row in self.formal['rows']:
            if row['student_status'] != 'completed':
                self.assertIsNone(row['tool_ordered_revision_evidence'])
                self.assertTrue(all(file['matches_selected'] is None for file in row['files'].values()))

    def test_hint_delivery_and_fixed_group_boundary(self):
        for row in self.feedback['rows']:
            if row['student_status'] != 'completed':
                continue
            if row['run_id'].startswith('H'):
                self.assertEqual(row['actual_initial_request_roles_containing_full_hint'], ['system'])
            elif row['run_id'].startswith('N'):
                self.assertEqual(row['actual_initial_request_roles_containing_full_hint'], ['user'])
            elif row['run_id'].startswith('F'):
                self.assertIsNone(row['hint_source'])
                self.assertTrue(row['fixed_group_report_only'])
                self.assertFalse(row['learning_feedback_eligible'])

    def test_original_failed_evaluation_is_retained(self):
        records = self.records['astra', 'N03']['evaluations']
        original = next(row for row in records if Path(row['directory']).name == 'evaluation')
        self.assertEqual(original['human_status'], 'failed')
        self.assertEqual(original['human_runtime_status'], 'incomplete')

    def test_engineering_case_edit_before_read_does_not_confirm_revision(self):
        activity = {'adjacent_execution_pairs': [{'before': 'old', 'after': 'new',
                    'source_changed': True, 'observed_source_revision': True}]}
        workflow = {'observations': [{'checkpoint_id': 'old', 'tool_use_id': 'read'}]}
        tools = {'edit': {'index': 1, 'name': 'Edit', 'input': {'file_path': '/app/build.py'}},
                 'read': {'index': 2, 'name': 'Read', 'input': {}},
                 'execute': {'index': 3, 'name': 'Bash', 'input': {}}}
        results = {'edit': {'is_error': False},
                   'execute': {'content': 'Preserved checkpoint: new', 'is_error': False}}
        value = ordered_revisions(Path('/unused'), workflow, activity, tools, results)
        self.assertIsNone(value['confirmed_count'])
        self.assertEqual(value['unknown_pairs'], 1)


if __name__ == '__main__':
    unittest.main()
