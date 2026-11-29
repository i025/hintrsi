"""Offline orchestration contracts; fixture outputs are not research results."""
import json
from pathlib import Path
import tempfile
import unittest

from rsi_fixture import OfflineController, configuration, write
import run_rsi


class IntegratedController(unittest.TestCase):
    def prepare(self, root, **updates):
        config = configuration(root / 'study')
        config['limits'].update(rounds=1, candidates_per_round=1, total_candidates=1)
        config['research_organization'] = 'integrated'
        config['budgets']['roles']['integrated'] = dict(config['budgets']['roles']['acquisition'])
        config['role_efforts'] = {'integrated': 'high'}
        config.update(updates)
        source = root / 'config.json'
        write(source, config)
        return run_rsi.prepare(source)

    def test_integrated_candidate_gets_same_sources_and_no_raw_gt(self):
        with tempfile.TemporaryDirectory() as temporary:
            study = self.prepare(Path(temporary))
            controller = OfflineController(study)
            controller.run()
            record = controller.record['rounds'][0]
            candidate = record['candidates'][0]
            role = Path(candidate['record']).parent
            invocation = json.loads((role / 'input.json').read_text())
            self.assertEqual(invocation['role'], 'integrated')
            self.assertEqual(invocation['reasoning_effort'], 'high')
            self.assertEqual(json.loads((role / 'inputs/invocation.json').read_text())['session']['reasoning_effort'], 'high')
            self.assertEqual(json.loads((Path(record['jobs'][0]['student_run']) / 'inputs/session.json').read_text()).get('reasoning_effort', 'low'), 'low')
            self.assertEqual(invocation['development_gt'], [])
            self.assertFalse(invocation['gt_authorized'])
            self.assertTrue(invocation['inputs']['trajectories'])
            self.assertTrue(invocation['inputs']['teacher'])
            self.assertEqual(invocation['inputs']['module_outcomes']['ctcd']['status'], 'delegated_to_integrated')
            self.assertNotIn('ctcd', record['modules'])
            self.assertIn('integrated_artifacts', candidate)
            self.assertTrue(all(value is None for value in candidate['integrated_artifacts'].values()))
            self.assertIsNone(candidate['integrated_checks'])
            self.assertTrue(Path(candidate['produced_library']).is_dir())

    def test_incompatible_or_raw_gt_role_is_rejected(self):
        for change in ('raw_gt', 'extraction'):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                config = configuration(root / 'study')
                config['research_organization'] = 'integrated'
                config['budgets']['roles']['integrated'] = dict(config['budgets']['roles']['acquisition'])
                if change == 'raw_gt':
                    config['gt_roles'] = ['integrated']
                else:
                    config['mechanisms']['extraction'] = 'multi_summary'
                source = root / 'config.json'
                write(source, config)
                with self.assertRaises(ValueError):
                    run_rsi.prepare(source)

    def test_joint_role_receives_gt_findings_but_not_raw_gt_mount(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            gt = root / 'engineering-fixture-gt.blend'
            gt.write_text('ENGINEERING FIXTURE ONLY, NOT A BLENDER SCENE')
            config = configuration(root / 'study')
            config['limits'].update(rounds=1, candidates_per_round=1, total_candidates=1)
            config['research_organization'] = 'integrated'
            config['budgets']['roles']['integrated'] = dict(config['budgets']['roles']['acquisition'])
            config['mechanisms'].update(knowledge_source='joint', gt=True)
            config.update(gt_roles=['gt'], development_gt=[str(gt)])
            source = root / 'config.json'
            write(source, config)
            controller = OfflineController(run_rsi.prepare(source))
            controller.run()
            record = controller.record['rounds'][0]
            gt_record = json.loads(Path(record['modules']['gt']).read_text())
            self.assertTrue(gt_record['configuration']['gt_authorized'])
            candidate = record['candidates'][0]
            role = Path(candidate['record']).parent
            invocation = json.loads((role / 'input.json').read_text())
            self.assertIsInstance(invocation['inputs']['gt'], dict)
            self.assertFalse(invocation['gt_authorized'])
            self.assertEqual(invocation['development_gt'], [])
            self.assertNotIn(str(gt), invocation['evidence'])


if __name__ == '__main__':
    unittest.main()
