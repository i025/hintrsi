"""Offline checks of independent hint and starting-state controls."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'harness')]
from rsi_fixture import OfflineController, configuration, LABEL
import run_rsi
from run_capability_acquisition import write
from rsi_evidence import read


class HintControl(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='scene-rsi-hint-control-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def run_control(self, name, state, diversity, controller_type=OfflineController, hint_type='explore'):
        config = configuration(self.root / name)
        config['limits'].update(rounds=1, teacher_rounds=1)
        config['mechanisms']['experience'] = 'transfer' if hint_type == 'transfer' else 'different_hints'
        config['exploration_control'] = {'initial_state': state, 'hint_type': hint_type,
                                         'hint_diversity': diversity, 'branch_count': 1 if diversity == 'internal' else 2}
        source = self.root / (name + '.json')
        write(source, config)
        controller = controller_type(run_rsi.prepare(source))
        controller.run()
        return controller, config

    def test_fresh_and_shared_control_same_and_distinct_hints(self):
        for state in ['fresh', 'shared_checkpoint']:
            for diversity in ['same', 'different']:
                controller, config = self.run_control(state + diversity, state, diversity)
                round_record = controller.record['rounds'][0]
                jobs = round_record['jobs'][1:]
                self.assertEqual(len(jobs), 2)
                self.assertEqual(jobs[0]['hint'] == jobs[1]['hint'], diversity == 'same')
                self.assertEqual(jobs[0]['checkpoint'], jobs[1]['checkpoint'])
                self.assertEqual(jobs[0]['checkpoint'] is None, state == 'fresh')
                control = round_record['exploration_control']
                self.assertEqual(control['student_budget'], config['budgets']['student'])
                self.assertEqual(control['total_budget'], config['budgets']['total'])
                teacher = read(controller.directory / 'rounds/R001/teachers/T1/teacher/inputs/research.json')
                self.assertEqual(teacher['exploration_control'], control)
                self.assertEqual(teacher['remaining_branches'], 2)
                self.assertEqual(read(Path(jobs[0]['student_run']) / 'inputs/session.json')['hint_enabled'], True)

    def test_shared_checkpoint_rejects_mismatched_branch(self):
        class Mismatch(OfflineController):
            def research(self, directory):
                super().research(directory)
                record = read(directory / 'research.json')
                if record['role'] == 'teacher':
                    record['output']['branches'][1]['checkpoint_id'] = 'not-a-real-checkpoint'
                    write(directory / 'research.json', record)
        controller, _ = self.run_control('bad', 'shared_checkpoint', 'different', Mismatch)
        self.assertEqual(len(controller.record['rounds'][0]['jobs']), 2)
        self.assertEqual(controller.record['rounds'][0]['branch_plans'][1]['status'], 'not_executed')

    def test_transfer_type_and_internal_branch_can_be_selected_independently(self):
        transfer, _ = self.run_control('transfer', 'shared_checkpoint', 'different', hint_type='transfer')
        self.assertEqual(len(transfer.record['rounds'][0]['jobs'][1:]), 2)
        self.assertEqual(transfer.record['rounds'][0]['teacher_plans'][0]['output']['decision'], 'transfer')
        internal, _ = self.run_control('internal', 'fresh', 'internal')
        self.assertEqual(len(internal.record['rounds'][0]['jobs'][1:]), 1)

    def test_invalid_control_is_not_silently_ignored(self):
        config = configuration(self.root / 'bad-config')
        config['mechanisms']['experience'] = 'natural_multiple'
        config['exploration_control'] = {'initial_state': 'fresh', 'hint_type': 'explore',
                                         'hint_diversity': 'same', 'branch_count': 2}
        source = self.root / 'bad-config.json'
        write(source, config)
        with self.assertRaises(ValueError):
            run_rsi.prepare(source)


if __name__ == '__main__':
    unittest.main()
