"""Offline controller checks; simulated reviews are not research findings."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rsi_fixture import OfflineController, configuration, write
import run_rsi


class SemanticAdmission(unittest.TestCase):
    def run_study(self, root, reviewed, no_change=False, enabled=True):
        config = configuration(root / 'study')
        config['limits'].update(rounds=1, candidates_per_round=1, total_candidates=1)
        config['require_semantic_validation'] = enabled
        source = root / 'input.json'
        write(source, config)
        controller = OfflineController(run_rsi.prepare(source))
        if no_change:
            controller.no_change_round = 1
        calls = []
        def review(attempt, functional):
            calls.append(functional)
            path = attempt / 'semantic_functional_review'
            path.mkdir()
            if reviewed is not None:
                write(path / 'reviewed_functional.json', reviewed)
            return reviewed, path
        controller.review_functional = review
        controller.run()
        return controller, calls

    def test_only_explicit_semantic_pass_reaches_pairs(self):
        for value in (True, False, None):
            with self.subTest(verified=value), tempfile.TemporaryDirectory() as temp:
                reviewed = {'verified_checks_passed': value, 'kind': 'ENGINEERING_FIXTURE'}
                controller, calls = self.run_study(Path(temp), reviewed)
                candidate = controller.record['rounds'][0]['candidates'][0]
                self.assertEqual(len(calls), 1)
                self.assertEqual(candidate['status'], 'validated' if value is True else 'functional_not_admitted')
                self.assertEqual('comparison' in candidate, value is True)
                if value is not True:
                    self.assertEqual(controller.record['rounds'][0]['selection']['decision'], 'keep_parent')

    def test_missing_review_and_no_change_do_not_enter_pairs(self):
        with tempfile.TemporaryDirectory() as temp:
            controller, calls = self.run_study(Path(temp), None)
            self.assertEqual(len(calls), 1)
            self.assertEqual(controller.record['rounds'][0]['candidates'][0]['status'], 'functional_not_admitted')
        with tempfile.TemporaryDirectory() as temp:
            controller, calls = self.run_study(Path(temp), None, no_change=True)
            self.assertEqual(calls, [])
            self.assertEqual(controller.record['rounds'][0]['candidates'][0]['status'], 'no_valid_update')

    def test_disabled_preserves_existing_path(self):
        with tempfile.TemporaryDirectory() as temp:
            controller, calls = self.run_study(Path(temp), None, enabled=False)
            self.assertEqual(calls, [])
            self.assertEqual(controller.record['rounds'][0]['candidates'][0]['status'], 'validated')

    def test_actual_dispatch_uses_configured_budget_and_session(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            controller = run_rsi.Controller.__new__(run_rsi.Controller)
            controller.directory = root
            controller.config = {'budgets': {'roles': {'semantic_functional_review': {'calls': 8, 'seconds': 200}}},
                                 'role_efforts': {'semantic_functional_review': 'high'},
                                 'role_models': {'semantic_functional_review': 'gpt-6.1-sol'}}
            controller.record = {}
            controller.save = lambda: None
            calls = []
            def launch(label, argv, count, seconds):
                calls.append((label, argv, count, seconds))
                write(Path(argv[-1]) / 'reviewed_functional.json', {'verified_checks_passed': True})
            controller.launch = launch
            with patch.object(run_rsi.semantic_review, 'prepare') as prepare:
                result, path = controller.review_functional(root / 'candidate', root / 'functional_validation')
            prepare.assert_called_once_with(path, root / 'functional_validation', {'calls': 8, 'seconds': 200}, 'high', 'gpt-6.1-sol')
            self.assertTrue(result['verified_checks_passed'])
            self.assertEqual(controller.record['execution_sessions'], [str(path / 'session')])
            self.assertEqual(calls[0][2:], (8, 200))
            self.assertEqual(Path(calls[0][1][2]).name, 'semantic_functional_review.py')

    def test_one_recorded_failure_allows_one_revision_and_revalidation(self):
        for revised_passes in (True, False):
            with self.subTest(revised_passes=revised_passes), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                config = configuration(root / 'study')
                config['limits'].update(rounds=1, candidates_per_round=1, total_candidates=1)
                config.update(require_semantic_validation=True, allow_candidate_revision=True)
                source = root / 'input.json'
                write(source, config)

                class RevisionFixture(OfflineController):
                    validations = 0
                    revisions = 0
                    def role(self, path, role, library, inputs, evidence):
                        output, result_path = super().role(path, role, library, inputs, evidence)
                        if role == 'functional_validation':
                            self.validations += 1
                            output['recorded_checks_passed'] = False
                        if role == 'acquisition' and path.name == 'revision':
                            self.revisions += 1
                            (result_path / 'candidate/library/REVISION_FIXTURE.md').write_text('ENGINEERING FIXTURE ONLY')
                        return output, result_path
                    def review_functional(self, path, validation):
                        review = path / 'semantic_functional_review'
                        review.mkdir()
                        return ({'verified_checks_passed': True} if self.validations == 2 and revised_passes else None), review

                controller = RevisionFixture(run_rsi.prepare(source))
                controller.run()
                candidate = controller.record['rounds'][0]['candidates'][0]
                self.assertEqual(controller.validations, 2)
                self.assertEqual(controller.revisions, 1)
                self.assertEqual(len(candidate['validation_attempts']), 2)
                self.assertEqual(candidate['revision']['reason'], 'recorded_functional_failure')
                self.assertEqual('comparison' in candidate, revised_passes)
                if not revised_passes:
                    self.assertEqual(candidate['status'], 'functional_not_admitted')


if __name__ == '__main__':
    unittest.main()
