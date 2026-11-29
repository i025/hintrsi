"""Synthetic engineering tests, not research results or semantic judgments."""
import copy
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'harness'))
from semantic_functional_review import apply_review


class SemanticFunctionalReview(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.capture = Path(temporary.name) / 'capture'
        self.index = {'selections': {'evidence': [{'path': '/evidence/001/library'}, {'path': '/evidence/002/library'}]}, 'files': []}
        def add(source, path):
            self.index['files'].append({'source': source, 'path': path, 'available': True})
        add('/parent/SKILL.md', '/evidence/001/library/SKILL.md')
        add('/candidate/SKILL.md', '/evidence/002/library/SKILL.md')
        for capture in ('first', 'regression', 'failed'):
            for file in ('code/test.py', 'command.json', 'stdout.log', 'stderr.log', 'result.json'):
                source = self.capture / capture / file
                source.parent.mkdir(parents=True, exist_ok=True)
                source.write_text('PASS')
                add(str(source), '/evidence/004/capture/' + capture + '/' + file)
        add(str(self.capture / 'trajs.json'), '/evidence/004/capture/trajs.json')
        def check(name, tool):
            return {'id': name, 'capability_id': 'claim', 'status': 'passed', 'execution_linked': True,
                    'test_source_recorded': True, 'output_recorded': True, 'observed_result_ids': [tool],
                    'test_source_snapshots': [str(self.capture / name / 'code/test.py')], 'changed_files_linked': ['SKILL.md'],
                    'test_source': '/app/test.py', 'result_marker': 'PASS',
                    'actual_tool_calls': [{'tool_use_id': tool, 'command': 'blender --python /app/test.py', 'result': 'PASS'}],
                    'parent_behavior_linkage': 'same_entry_unchanged', 'separate_execution_from_change_checks': True}
        self.validation = {'recorded_checks_passed': True, 'candidate_unchanged_during_checks': True,
                           'public_content_eligible': True, 'changed_files': ['SKILL.md'], 'changed_capability_ids': ['claim'],
                           'checks': [check('first', 'call-1')], 'regression_checks': [check('regression', 'call-2')]}
        self.execution_links = [{'tool_use_id': 'call-1', 'source_snapshot': str(self.capture / 'first/code/test.py')},
                                {'tool_use_id': 'call-2', 'source_snapshot': str(self.capture / 'regression/code/test.py')}]
        def review(name, tool):
            return {'assessment': 'supported', 'supported_scope': 'finite inputs', 'limitations': 'not exhaustive',
                    'rationale': 'actual output supports finite assertion', 'check_ids': [name], 'tool_use_ids': [tool],
                    'evidence_paths': ['/evidence/001/library/SKILL.md', '/evidence/002/library/SKILL.md', '/evidence/004/capture/trajs.json'] +
                    ['/evidence/004/capture/' + name + '/' + file for file in ('code/test.py', 'command.json', 'stdout.log', 'stderr.log', 'result.json')]}
        change = dict(review('first', 'call-1'), capability_id='claim', changed_file='SKILL.md', claim='new instruction')
        regression = dict(review('regression', 'call-2'), retained_behavior='old behavior')
        self.semantic = {'overall_assessment': 'supported', 'changed_claims': [change], 'regression_reviews': [regression],
                         'public_content': {'assessment': 'supported', 'rationale': 'inspected',
                                            'evidence_paths': ['/evidence/002/library/SKILL.md']}}

    def run_review(self, semantic=None, validation=None, index=None):
        return apply_review(validation or self.validation, semantic or self.semantic, index or self.index, self.execution_links)

    def test_linked_independent_finite_scope_can_pass(self):
        result = self.run_review()
        self.assertIs(result['verified_checks_passed'], True)
        self.assertIn('not exhaustive', result['verified_checks_meaning'])
        self.assertIsNone(self.validation.get('verified_checks_passed'))

    def test_self_report_and_partial_cannot_pass(self):
        for key, value in [('overall_assessment', 'partially_supported'), ('changed_claims', []), ('regression_reviews', [])]:
            semantic = copy.deepcopy(self.semantic)
            semantic[key] = value
            self.assertIsNone(self.run_review(semantic=semantic)['verified_checks_passed'])
        validation = copy.deepcopy(self.validation)
        validation['recorded_checks_passed'] = None
        validation['checks_passed'] = True
        self.assertIsNone(self.run_review(validation=validation)['verified_checks_passed'])

    def test_missing_or_wrong_actual_execution_evidence_cannot_pass(self):
        for replacement in ('call-unrelated', None):
            semantic = copy.deepcopy(self.semantic)
            semantic['changed_claims'][0]['tool_use_ids'] = [replacement]
            self.assertIsNone(self.run_review(semantic=semantic)['verified_checks_passed'])
        for suffix in ('code/test.py', 'command.json', 'stdout.log', 'stderr.log', 'result.json'):
            semantic = copy.deepcopy(self.semantic)
            semantic['changed_claims'][0]['evidence_paths'].remove('/evidence/004/capture/first/' + suffix)
            self.assertIsNone(self.run_review(semantic=semantic)['verified_checks_passed'])
        validation = copy.deepcopy(self.validation)
        validation['regression_checks'][0]['separate_execution_from_change_checks'] = False
        self.assertIsNone(self.run_review(validation=validation)['verified_checks_passed'])
        self.execution_links[0]['tool_use_id'] = 'different-call-with-same-marker'
        self.assertIsNone(self.run_review()['verified_checks_passed'])

    def test_uncovered_change_or_wrong_library_cannot_pass(self):
        validation = copy.deepcopy(self.validation)
        validation['changed_files'].append('other.py')
        self.assertIsNone(self.run_review(validation=validation)['verified_checks_passed'])
        semantic = copy.deepcopy(self.semantic)
        semantic['public_content']['evidence_paths'] = ['/evidence/001/library/SKILL.md']
        self.assertIsNone(self.run_review(semantic=semantic)['verified_checks_passed'])
        semantic = copy.deepcopy(self.semantic)
        semantic['regression_reviews'][0]['evidence_paths'].remove('/evidence/001/library/SKILL.md')
        self.assertIsNone(self.run_review(semantic=semantic)['verified_checks_passed'])

    def test_superseded_failure_requires_independent_evidence_review(self):
        validation = copy.deepcopy(self.validation)
        validation['supersession_review_required'] = True
        validation['checks'].append({'id': 'failed', 'status': 'failed',
            'supersession_status': 'linked_script_revision_diagnosis_requires_semantic_review',
            'supersession_evidence': {'replacement_check_id': 'first', 'failed_tool_use_id': 'call-fail',
                'replacement_tool_use_id': 'call-1', 'failed_test_snapshot': str(self.capture / 'failed/code/test.py'),
                'replacement_test_snapshot': str(self.capture / 'first/code/test.py'),
                'diagnostic_tool_calls': [{'tool_use_id': 'call-diagnose'}]}})
        self.assertIsNone(self.run_review(validation=validation)['verified_checks_passed'])
        semantic = copy.deepcopy(self.semantic)
        failure = {'failed_check_id': 'failed', 'replacement_check_id': 'first', 'assessment': 'supported',
            'conclusion': 'test_script_error', 'rationale': 'independent fixture', 'limitations': 'fixture only',
            'tool_use_ids': ['call-fail', 'call-1', 'call-diagnose'], 'evidence_paths': ['/evidence/004/capture/trajs.json'] +
            ['/evidence/004/capture/' + capture + '/' + name for capture in ('failed', 'first')
             for name in ('code/test.py', 'command.json', 'stdout.log', 'stderr.log', 'result.json')]}
        semantic['failure_reviews'] = [failure]
        self.assertIs(self.run_review(semantic=semantic, validation=validation)['verified_checks_passed'], True)
        failure['evidence_paths'].remove('/evidence/004/capture/failed/stderr.log')
        self.assertIsNone(self.run_review(semantic=semantic, validation=validation)['verified_checks_passed'])


if __name__ == '__main__':
    unittest.main()
