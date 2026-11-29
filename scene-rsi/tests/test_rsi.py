"""Capability RSI dataflow and permission contracts, never research/model experiments."""
import copy
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'harness'), str(ROOT / 'analysis')]
from rsi_fixture import OfflineController, setup, configuration, LABEL, ARTIFACTS, HISTORICAL
import run_rsi as rsi
import run_research_agent as research
import run_candidate_validation as validation
import run_student as student
from run_capability_acquisition import write
from rsi_evidence import read, contrast_input, select_candidate, trajectory_catalog


class CapabilityRSI(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='scene-rsi-contract-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def configured(self, name='case', change=None):
        source = self.root / (name + '.json')
        config = configuration(self.root / name)
        if change:
            change(config)
        write(source, config)
        return rsi.prepare(source)

    def run_fixture(self, change=None, name='case'):
        directory = self.configured(name, change)
        controller = OfflineController(directory)
        controller.run()
        return controller

    def test_two_rounds_real_historical_inputs_expanded_ctcd_and_selected_inheritance(self):
        controller = self.run_fixture()
        record = read(controller.directory / 'study.json')
        self.assertEqual(record['status'], 'completed')
        first, second = record['rounds']
        self.assertEqual(first['selection']['decision'], 'accept')
        self.assertEqual(second['input_library'], first['selected_library'])
        self.assertEqual(read(controller.directory / 'rounds/R002/research/gaps/input.json')['library'], first['selected_library'])
        self.assertIn('round=1', (Path(second['jobs'][0]['student_run']) / 'library/ENGINEERING_VERSION.md').read_text())
        acquisition = read(controller.directory / 'rounds/R001/candidates/C01/acquisition/input.json')
        self.assertEqual(acquisition['inputs']['knowledge']['hypotheses'][0]['id'], 'SYNTHETIC-K1')
        ctcd = read(controller.directory / 'rounds/R001/research/ctcd/inputs/research.json')
        members = ctcd['comparisons']['comparison_groups'][0]['members']
        self.assertEqual(len(members), 2)
        self.assertIsNone(members[0]['before'])
        self.assertEqual(members[0]['after']['id'], 'SYNTHETIC-S1')
        states = read(controller.directory / 'rounds/R001/research/states/input.json')
        self.assertEqual(states['inputs']['trajectories'][0]['run'], str(HISTORICAL))
        self.assertTrue(states['inputs']['trajectories'][0]['executions'])
        self.assertTrue(any('/capture' in value for value in states['evidence']))
        comparison = read(Path(first['candidates'][0]['comparison']))
        self.assertEqual(comparison['kind'], LABEL)
        for pair in comparison['pairs']:
            self.assertEqual(pair['candidate']['attempt']['status'], 'finished')
        self.assertEqual(len(record['versions']), 3)

    def test_independent_hints_share_checkpoint_and_no_sibling_outputs_in_initial_context(self):
        controller = self.run_fixture()
        jobs = read(controller.directory / 'study.json')['rounds'][0]['jobs'][1:]
        self.assertEqual(len(jobs), 2)
        self.assertNotEqual(jobs[0]['hint'], jobs[1]['hint'])
        self.assertNotEqual(jobs[0]['hypothesis_ids'], jobs[1]['hypothesis_ids'])
        self.assertEqual(jobs[0]['checkpoint'], jobs[1]['checkpoint'])
        self.assertIsNotNone(jobs[0]['checkpoint'])
        self.assertEqual(read(Path(jobs[0]['student_run']) / 'input.json')['reference_image'],
                         read(Path(jobs[1]['student_run']) / 'input.json')['reference_image'])
        for job in jobs:
            session = read(Path(job['student_run']) / 'inputs/session.json')
            self.assertEqual([row['target'] for row in session['readonly_mounts']], ['/sdk', '/capabilities'])
            self.assertTrue(session['hint_enabled'])
            self.assertNotIn('feedback.json', (Path(job['student_run']) / 'inputs/prompt.txt').read_text())
            self.assertNotIn('teachers', (Path(job['student_run']) / 'inputs/prompt.txt').read_text())
            self.assertTrue((Path(job['student_run']) / 'checkpoint/scene.blend').is_file())

    def test_different_hints_rejects_a_branch_with_a_different_checkpoint(self):
        class MismatchedCheckpoint(OfflineController):
            def research(self, directory):
                super().research(directory)
                record = read(directory / 'research.json')
                if record['role'] == 'teacher':
                    record['output']['branches'][1]['checkpoint_id'] = 'not-an-authorized-checkpoint'
                    write(directory / 'research.json', record)
        directory = self.configured(change=lambda c: c['limits'].update(rounds=1))
        controller = MismatchedCheckpoint(directory)
        controller.run()
        round_record = controller.record['rounds'][0]
        self.assertEqual(len(round_record['jobs']), 2)
        self.assertEqual(round_record['branch_plans'][1]['status'], 'not_executed')

    def test_identical_candidate_files_are_never_promoted(self):
        directory = self.configured(change=lambda c: c['limits'].update(rounds=1))
        controller = OfflineController(directory)
        controller.identical_candidate_round = 1
        controller.run()
        candidate = controller.record['rounds'][0]['candidates'][0]
        self.assertEqual(candidate['acquisition']['decision'], 'modify')
        self.assertEqual(candidate['status'], 'no_content_change')
        self.assertEqual(candidate['selection']['decision'], 'keep_parent')
        self.assertNotIn('comparison', candidate)
        self.assertEqual(len(controller.record['versions']), 1)

    def test_same_hint_repeats_actual_identical_prompt(self):
        controller = self.run_fixture(lambda c: c['mechanisms'].update(experience='same_hint'))
        jobs = read(controller.directory / 'study.json')['rounds'][0]['jobs'][1:]
        self.assertEqual(jobs[0]['hint'], jobs[1]['hint'])
        self.assertEqual((Path(jobs[0]['student_run']) / 'inputs/prompt.txt').read_text(),
                         (Path(jobs[1]['student_run']) / 'inputs/prompt.txt').read_text())

    def test_shared_checkpoint_frozen_and_same_reference(self):
        def change(config):
            config['mechanisms']['experience'] = 'checkpoint'
        controller = self.run_fixture(change)
        jobs = read(controller.directory / 'study.json')['rounds'][0]['jobs'][1:]
        self.assertEqual(jobs[0]['checkpoint'], jobs[1]['checkpoint'])
        for job in jobs:
            invocation = read(Path(job['student_run']) / 'inputs/invocation.json')
            self.assertEqual(invocation['checkpoint'], job['student_run'] + '/checkpoint')
            self.assertTrue((Path(invocation['checkpoint']) / 'scene.blend').is_file())

    def test_failed_candidate_retained_parent_used_next_round(self):
        directory = self.configured()
        controller = OfflineController(directory)
        controller.reject_round = 1
        controller.run()
        first, second = controller.record['rounds']
        self.assertEqual(first['candidates'][0]['selection']['decision'], 'reject')
        self.assertEqual(first['input_library'], second['input_library'])
        self.assertTrue(Path(first['candidates'][0]['produced_library']).is_dir())
        history = read(directory / 'rounds/R002/research/gaps/input.json')['evidence']
        self.assertTrue(any('paired_validation/comparison.json' in path for path in history))
        comparison = read(first['candidates'][0]['comparison'])
        previous = [pair[side]['attempt'] for pair in comparison['pairs'] for side in ['parent', 'candidate']]
        gaps = read(directory / 'rounds/R002/research/gaps/input.json')
        included = {row['run'] for row in gaps['inputs']['trajectories']}
        for attempt in previous:
            self.assertIn(attempt['student_run'], included)
            self.assertIn(str(Path(attempt['student_run']) / 'workspace'), gaps['evidence'])
            self.assertIn(attempt['evaluation_directory'], gaps['evidence'])
            self.assertIn(attempt['student_run'], gaps['source_scope']['trajectory_sources'])

    def test_bounded_teacher_followup_consumes_completed_branch_results(self):
        directory = self.configured(change=lambda c: (c['limits'].update(rounds=1,teacher_rounds=2), c['mechanisms'].update(experience='exploration')))
        controller = OfflineController(directory)
        controller.teacher_followup = True
        controller.run()
        self.assertEqual(len(controller.record['rounds'][0]['teacher_plans']),2)
        second = read(directory / 'rounds/R001/teachers/T2/teacher/inputs/research.json')
        self.assertEqual(len(second['previous_exploration']),1)
        self.assertIsNotNone(second['previous_exploration'][0]['feedback'])
        self.assertEqual(len(controller.record['rounds'][0]['jobs']),3)

    def test_multiple_candidates_fixed_first_acceptable_no_ranking(self):
        controller = self.run_fixture(lambda c: c['limits'].update(rounds=1,candidates_per_round=2,total_candidates=2))
        record = controller.record['rounds'][0]
        self.assertEqual(len(record['candidates']),2)
        self.assertEqual(record['selection']['source'],record['candidates'][0]['runtime_library'])
        self.assertEqual(record['candidates'][0]['source_library'],record['candidates'][1]['source_library'])

    def test_accumulated_history_and_early_stop_rules_change_next_inputs(self):
        controller = self.run_fixture(lambda c: c.update(use_history=False),'no-history')
        inputs=read(controller.directory / 'rounds/R002/research/gaps/input.json')
        self.assertEqual(inputs['inputs']['context']['historical_experience'],[])
        self.assertFalse(any('R001/experience_index.json' in value for value in inputs['evidence']))
        controller = self.run_fixture(lambda c: c.update(mode='base',stop_after_unchanged_rounds=1),'early-stop')
        self.assertEqual(len(controller.record['rounds']),1)
        self.assertEqual(controller.record['stop_rule'],'stop_after_unchanged_rounds')


    def test_no_change_and_missing_candidate_never_becomes_no_library(self):
        directory = self.configured()
        controller = OfflineController(directory)
        controller.no_change_round = 1
        controller.fail_acquisition_round = 2
        controller.run()
        self.assertEqual(len(controller.record['versions']), 1)
        self.assertTrue(controller.record['current_library'])
        self.assertEqual([row['candidates'][0]['status'] for row in controller.record['rounds']], ['no_valid_update'] * 2)
        self.assertTrue((directory / 'rounds/R002/candidates/C01/acquisition/dispatch_error.json').exists())

    def test_no_library_is_explicit_missing_library_is_error(self):
        directory = self.configured(change=lambda c: c.update(initial_library=None, without_library=True))
        self.assertIsNone(read(directory / 'study.json')['current_library'])
        controller = OfflineController(directory)
        controller.run()
        first = controller.record['rounds'][0]
        self.assertIsNone(read(Path(first['jobs'][0]['student_run']) / 'run.json')['runtime_library'])
        pair = read(Path(first['candidates'][0]['comparison']))['pairs'][0]
        self.assertEqual(pair['parent']['library']['status'], 'absent_by_design')
        with self.assertRaises(FileNotFoundError):
            self.configured('missing', lambda c: c.update(initial_library=str(self.root / 'does-not-exist')))
        with self.assertRaises(ValueError):
            self.configured('implicit', lambda c: c.update(initial_library=None, without_library=False))

    def test_all_experience_ablations_change_real_dispatch_or_student_inputs(self):
        expected = {'natural_single': (1, False), 'natural_multiple': (2, False), 'transfer': (3, True),
                    'exploration': (4, True), 'same_hint': (4, True), 'different_hints': (4, True),
                    'internal_comparison': (3, True), 'checkpoint': (4, True), 'none': (1, False)}
        for mode, (count, teacher) in expected.items():
            def change(config):
                config['limits'].update(rounds=1, natural_repeats=2)
                config['mechanisms']['experience'] = mode
            controller = self.run_fixture(change, mode)
            record = controller.record['rounds'][0]
            self.assertEqual(len(record['jobs']), count, mode)
            self.assertEqual(bool(record['teacher_plans']), teacher, mode)

    def test_extraction_ablations_change_consumed_inputs(self):
        for mode in rsi.EXTRACTIONS:
            def change(config):
                config['limits']['rounds'] = 1
                config['mechanisms'].update(experience='natural_multiple', extraction=mode, alignment=mode in ['ctcd', 'aligned_summary'])
            controller = self.run_fixture(change, mode)
            modules = controller.record['rounds'][0]['modules']
            self.assertEqual('alignment' in modules, mode in ['ctcd', 'aligned_summary'])
            self.assertEqual('ctcd' in modules, mode == 'ctcd')
            if mode not in ['ctcd', 'none']:
                inputs = read(Path(modules['summary']).parent / 'inputs/research.json')
                self.assertEqual(inputs['mode'], mode)
                self.assertEqual(inputs['states'] is not None, mode == 'aligned_summary')
                if mode == 'single_summary':
                    self.assertEqual(len(inputs['trajectories']), 2)  # Mechanism label is not a source permission.
            acquisition = read(controller.directory / 'rounds/R001/candidates/C01/acquisition/inputs/research.json')
            self.assertEqual(acquisition['knowledge'] is None, mode == 'none')

    def test_component_and_capability_same_scope_permissions_and_total_budget(self):
        full = self.run_fixture(lambda c: c['limits'].update(rounds=1), 'full')
        component = self.run_fixture(lambda c: (c.update(mode='component'), c['limits'].update(rounds=1)), 'component')
        self.assertEqual(full.config['budgets'], component.config['budgets'])
        self.assertEqual(full.config['evidence'], component.config['evidence'])
        self.assertEqual(full.config['development_gt'], component.config['development_gt'])
        modules = component.record['rounds'][0]['modules']
        self.assertEqual(modules, {})
        self.assertTrue((component.directory / 'rounds/R001/candidates/C01/component_update/input.json').exists())
        base = self.run_fixture(lambda c: c.update(mode='base'), 'base')
        self.assertEqual(len(base.record['versions']), 1)
        self.assertTrue(all(not row['modules'] and not row['candidates'] for row in base.record['rounds']))

    def test_gt_grants_only_selected_roles_and_gt_only_omits_trajectory_methods(self):
        gt_source = read(ROOT / 'configs/scenes.json')['scenes'][0]['blend']
        for mode in ['gt', 'joint']:
            def change(config):
                config['limits']['rounds'] = 1
                config.update(development_gt=[gt_source], gt_roles=['gt'])
                config['mechanisms'].update(gt=True, knowledge_source=mode)
            controller = self.run_fixture(change, mode)
            for path in controller.directory.glob('rounds/R001/**/input.json'):
                value = read(path)
                if 'role' not in value:
                    continue
                mounts = read(path.parent / 'inputs/invocation.json')['session']['readonly_mounts']
                self.assertEqual(any(mount['target'] == '/development_gt' for mount in mounts), value['role'] == 'gt')
            if mode == 'gt':
                modules = controller.record['rounds'][0]['modules']
                self.assertNotIn('states', modules)
                acquisition = read(controller.directory / 'rounds/R001/candidates/C01/acquisition/input.json')
                self.assertIsNone(acquisition['inputs']['knowledge'])
                self.assertFalse(any(Path(path).is_dir() and Path(path).name in ['capture', 'workspace'] for path in acquisition['evidence']))
                index = read(Path(modules['gaps']).parent / 'inputs/evidence_index.json')
                self.assertFalse(any(row['source'].endswith('/build.py') or '/blender_' in row['source'] for row in index['files']))
        controller = self.run_fixture(lambda c: c['limits'].update(rounds=1), 'no-gt')
        self.assertNotIn('gt', controller.record['rounds'][0]['modules'])
        self.assertFalse(any(path.name == 'development_gt' for path in controller.directory.glob('rounds/**/session/*')))

    def test_final_heldout_not_in_research_inputs_and_only_runs_after_freeze(self):
        final = read(ROOT / 'configs/scenes.json')['scenes'][2]
        def change(config):
            config['limits']['rounds'] = 1
            config['tasks']['final'] = [{'id': 'final-private', 'reference_image': final['reference'], 'gt': final['blend']}]
        directory = self.configured(change=change)
        controller = OfflineController(directory)
        with self.assertRaises(ValueError):
            controller.final_test()
        controller.run()
        for path in directory.glob('rounds/**/inputs/research.json'):
            self.assertNotIn('final-private', path.read_text())
            self.assertNotIn(final['reference'], path.read_text())
            invocation = read(path.parent / 'invocation.json')
            for mount in invocation['session']['readonly_mounts']:
                self.assertFalse(rsi.inside(Path(final['blend']), Path(mount['source'])))
        controller.final_test()
        self.assertEqual(read(directory / 'final_test/results.json')['data_role'], 'final_heldout')
        self.assertEqual(len(controller.record['rounds']), 1)
        with self.assertRaises(FileExistsError):
            controller.run()
        with self.assertRaises(FileExistsError):
            controller.final_test()

    def test_text_representation_uses_agent_text_entry_with_same_knowledge(self):
        controller = self.run_fixture(lambda c: (c['limits'].update(rounds=1), c['mechanisms'].update(representation='text')))
        candidate = controller.record['rounds'][0]['candidates'][0]
        actual = Path(candidate['runtime_library'])
        self.assertEqual({path.name for path in actual.iterdir()}, {'SKILL.md', 'capabilities.json'})
        self.assertEqual((actual / 'SKILL.md').read_bytes(), (Path(candidate['produced_library']) / 'SKILL.md').read_bytes())
        paired = read(Path(candidate['comparison']))
        self.assertEqual(paired['libraries']['candidate']['source'], str(actual))

    def test_budget_stop_retains_started_round_and_no_next_round(self):
        directory = self.configured()
        controller = OfflineController(directory)
        real_monitor = controller.monitor
        def monitor():
            real_monitor()
            if len(controller.events) >= 1:
                raise rsi.BudgetStop(LABEL)
        with patch.object(controller, 'monitor', side_effect=monitor):
            with self.assertRaises(rsi.BudgetStop):
                controller.run()
        record = read(directory / 'study.json')
        self.assertEqual(record['status'], 'stopped')
        self.assertEqual(len(record['rounds']), 1)
        self.assertTrue((directory / 'rounds/R001/round.json').exists())
        self.assertFalse((directory / 'rounds/R002').exists())

    def test_global_call_reservation_and_actual_logs_not_copied_evidence(self):
        directory = self.configured()
        controller = rsi.Controller(directory)
        fake = directory / 'rounds/example/evidence/bridge/model_requests.jsonl'
        write(fake, {})
        self.assertEqual(controller.observe()['model_calls'], 0)
        actual = directory / 'runtime_session'
        (actual / 'bridge').mkdir(parents=True)
        (actual / 'bridge/model_requests.jsonl').write_text(json.dumps({'request_id': 'engineering'}) + '\n')
        (actual / 'bridge/token_usage.jsonl').write_text(json.dumps({'request_id': 'engineering', 'usage': {'input_tokens': 5, 'output_tokens': 2, 'cached_input_tokens': 3}}) + '\n')
        controller.record['execution_sessions'] = [str(actual)]
        self.assertEqual(controller.observe()['reported_tokens'], 7)
        self.assertEqual(controller.observe()['model_calls'], 1)
        controller.config['budgets']['total']['model_calls'] = 1
        with self.assertRaises(rsi.BudgetStop):
            controller.launch('not-launched', ['never-run'], calls=2)
        controller.config['budgets']['total']['model_calls'] = 100
        controller.config['budgets']['total']['reported_tokens'] = 7
        with self.assertRaises(rsi.BudgetStop):
            controller.monitor()

    def test_no_overwrite_initial_and_historical_libraries(self):
        library = Path(configuration(self.root / 'unused')['initial_library'])
        previous = ROOT / 'experiments/capability_improvement/stage_01_verified_review/offline_candidate/candidate/library'
        before = {str(path): path.read_bytes() for folder in [library, previous] for path in folder.rglob('*') if path.is_file()}
        controller = self.run_fixture(lambda c: c.update(initial_library=str(previous)))
        self.assertTrue((Path(controller.record['rounds'][0]['input_library']) / 'ENGINEERING_PROBE.md').exists())
        self.assertTrue(all(Path(path).read_bytes() == contents for path, contents in before.items()))
        with self.assertRaises(FileExistsError):
            rsi.prepare(self.root / 'case.json')

    def test_repeated_job_names_across_rounds_never_overwrite_process_logs(self):
        directory = self.configured()
        controller = rsi.Controller(directory)
        dispatched=[]
        def capture(directory,job,stage,**kwargs):
            dispatched.append(job['job_id'])
        with patch.object(validation,'dispatch',side_effect=capture):
            controller.launch('D1-R1-student',['not-executed'])
            controller.launch('D1-R1-student',['not-executed'])
        self.assertEqual(len(set(dispatched)),2)
        self.assertEqual(read(directory / 'study.json')['dispatch_count'],2)


    def test_permissions_overlap_and_backend_mismatch_rejected(self):
        for name, change in [
            ('final-leak', lambda c: (c['tasks'].update(final=[{'id':'private','reference_image':str(self.root / 'secret.png')}]), c['evidence'].append(str(self.root)))),
            ('gt-leak', lambda c: (c.update(development_gt=[str(self.root / 'gt/scene.blend')]), c['evidence'].append(str(self.root)))),
            ('model', lambda c: c.update(model='a-different-model')),
            ('alignment', lambda c: c['mechanisms'].update(alignment=False)),
            ('metric', lambda c: c['selection_protocol'].update(metrics=[c['selection_protocol']['metrics'][0]]))]:
            with self.assertRaises(ValueError, msg=name):
                self.configured(name, change)

    def test_real_sigterm_stops_entire_new_controller_and_owned_cli(self):
        directory = self.configured()
        ready = self.root / 'ready.json'
        log = (self.root / 'stop.log').open('wb')
        self.addCleanup(log.close)
        process = subprocess.Popen([sys.executable, '-B', str(ROOT / 'tests/rsi_stop_fixture.py'),
            'controller', str(directory), str(ready)], stdout=log, stderr=subprocess.STDOUT)
        self.addCleanup(lambda: process.poll() is None and process.terminate())
        deadline = time.monotonic() + 15
        while not ready.exists() and process.poll() is None and time.monotonic() < deadline:
            time.sleep(.02)
        self.assertTrue(ready.exists(), (self.root / 'stop.log').read_text())
        worker = read(ready)['pid']
        process.send_signal(signal.SIGTERM)
        self.assertEqual(process.wait(timeout=10), 143)
        record = read(directory / 'study.json')
        self.assertEqual(record['status'], 'stopped')
        self.assertEqual(record['stop_signal'], signal.SIGTERM)
        self.assertEqual(len(record['rounds']), 1)
        self.assertEqual(record['rounds'][0]['jobs'][0]['status'], 'interrupted')
        self.assertFalse(Path('/proc/' + str(worker)).exists())
        self.assertFalse((directory / 'rounds/R002').exists())

    def test_research_role_actual_runner_contract_with_mock_sdk_only(self):
        directory = self.root / 'role'
        config = {'role':'acquisition','library':configuration(self.root / 'unused')['initial_library'],
            'inputs':{'kind':LABEL},'evidence':[], 'development_gt':[],
            'budget':{'seconds':20,'calls':1,'cpus':[0,1],'port':19967}}
        research.prepare(directory, config)
        def write_result(**invocation):
            workspace = Path(invocation['directory']) / 'workspace'
            write(workspace / 'result.json', {'decision':'no_change','kind':LABEL})
            write(workspace / 'update_report.json', {'decision':'no_change','kind':LABEL})
        with patch.object(research, 'execute', side_effect=write_result):
            research.run(directory)
        self.assertEqual(read(directory / 'research.json')['output']['decision'], 'no_change')
        self.assertTrue((directory / 'candidate/library/SKILL.md').is_file())
        self.assertEqual(read(directory / 'candidate.json')['promotion_status'], 'not_promoted')
        self.assertTrue((directory / 'costs.json').is_file())
        mounts = read(directory / 'inputs/invocation.json')['session']['readonly_mounts']
        self.assertIn('/analysis',[row['target'] for row in mounts])
        self.assertFalse(any((Path(row['source']) / 'annotate_experiment.py').exists() for row in mounts))
        failed = self.root / 'role-failed'
        config['role'] = 'gaps'
        research.prepare(failed,config)
        with patch.object(research,'execute',side_effect=RuntimeError(LABEL)):
            with self.assertRaises(RuntimeError):
                research.run(failed)
        self.assertEqual(read(failed / 'research.json')['execution_error']['message'],LABEL)
        config.update(role='gt',development_gt=[str(self.root / 'private.blend')])
        with self.assertRaises(ValueError):
            research.prepare(self.root / 'denied',config)


    def test_all_25_external_configurations_prepare_without_models(self):
        for index, path in enumerate(sorted((ROOT / 'configs/rsi').glob('*.json'))):
            config = read(path)
            config['output_directory'] = str(self.root / ('example' + str(index)))
            source = self.root / ('input' + str(index) + '.json')
            write(source, config)
            directory = rsi.prepare(source)
            self.assertEqual(read(directory / 'study.json')['status'], 'prepared')


class EvidenceContracts(unittest.TestCase):
    def test_sparse_unequal_one_many_alignment_preserves_unknown_and_unmatched(self):
        states = {'states':[{'id':'A'}], 'transitions':[{'id':'T1','before':None,'after':'A'}, {'id':'T2','before':'A','after':None}]}
        expanded = contrast_input(states, {'groups':[{'id':'G','transition_ids':['T1','T2','missing']}], 'unmatched':[{'transition_id':'T3'}]})
        self.assertEqual(len(expanded['comparison_groups'][0]['members']), 2)
        self.assertIsNone(expanded['comparison_groups'][0]['members'][1]['after'])
        self.assertEqual(expanded['unresolved'][0]['transition_id'], 'missing')
        self.assertEqual(expanded['unmatched'][0]['transition_id'], 'T3')

    def test_no_pairs_unknown_checks_or_missing_metric_cannot_promote(self):
        protocol = read(ROOT / 'configs/rsi/capability_full.json')['selection_protocol']
        self.assertEqual(select_candidate(None,None,protocol)['decision'], 'insufficient')
        pair = {'pair_id':'synthetic', 'candidate':{'evaluation_feedback':None}, 'metric_differences':{}}
        self.assertEqual(select_candidate({'pairs':[pair]},{'checks_passed':True},protocol)['decision'], 'insufficient')

    def test_functional_claims_need_real_recorded_tool_link_and_unchanged_candidate(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for target in [root/'seed/library', root/'session/workspace/library', root/'session/capture']:
                target.mkdir(parents=True)
            for target in [root/'seed/library/SKILL.md', root/'session/workspace/library/SKILL.md']:
                target.write_text(LABEL)
            for target in [root/'seed/library/capabilities.json', root/'session/workspace/library/capabilities.json']:
                write(target, {'capabilities': [{'module': 'sample.py', 'entry_points': ['sample_test']}]})
            command = 'blender -b --python /app/check.py'
            claim = {'checks_passed':True, 'public_content_eligible':True, 'checks':[{'kind':'functional','status':'passed','tool_use_ids':['synthetic-id'], 'command': command, 'capability_id': 'sample', 'result_excerpt': 'fixture output'}]}
            self.assertIsNone(research.verify_execution(root/'session', copy.deepcopy(claim),'functional_validation')['verified_checks_passed'])
            # Match the SDK's real untyped serialization. A successful unrelated Bash is not a capability check.
            events=[{'message':{'content':[{'id':'synthetic-id','name':'Bash','input':{'command':command}}]}},
                    {'message':{'content':[{'tool_use_id':'synthetic-id','is_error':False,'content':'fixture output'}],
                                'tool_use_result':{'stdout':'fixture output'}}}]
            write(root/'session/capture/trajs.json', {'trajectories':{'main_agent':'\n'.join(json.dumps(row) for row in events)}})
            checked = research.verify_execution(root/'session', copy.deepcopy(claim),'functional_validation')
            self.assertIsNone(checked['verified_checks_passed'])
            self.assertEqual(checked['checks'][0]['capability_execution_status'], 'unknown')
            # A text representation can use a non-Blender check under the same evidence rule.
            text_claim = copy.deepcopy(claim)
            text_claim['representation_match'] = {'matched': True}
            text_claim['checks'][0]['command'] = 'python3 /app/check.py'
            events[0]['message']['content'][0]['input']['command'] = 'python3 /app/check.py'
            write(root/'session/capture/trajs.json', {'trajectories':{'main_agent':'\n'.join(json.dumps(row) for row in events)}})
            write(root/'inputs/research.json', {'representation':'text'})
            self.assertIsNone(research.verify_execution(root/'session', text_claim,'functional_validation')['verified_checks_passed'])
            events[0]['message']['content'][0]['input']['command'] = command
            write(root/'session/capture/trajs.json', {'trajectories':{'main_agent':'\n'.join(json.dumps(row) for row in events)}})
            write(root/'inputs/research.json', {'representation':'executable'})
            capture = root/'session/capture/blender_1'
            write(capture/'command.json', {'argv':['-b','--python','/app/check.py'], 'cwd':'/app'})
            write(capture/'result.json', {'exit_code':0})
            (capture/'code').mkdir(exist_ok=True)
            (capture/'code/check.py').write_text("import sys\nsys.path.insert(0, '/app/library')\nfrom sample import sample_test\nsample_test()\n")
            (capture/'stdout.log').write_text('fixture output')
            (capture/'stderr.log').write_text('')
            self.assertIsNone(research.verify_execution(root/'session', copy.deepcopy(claim),'functional_validation')['verified_checks_passed'])
            wrong = copy.deepcopy(claim)
            wrong['checks'][0]['result_excerpt'] = 'not in output'
            self.assertIsNone(research.verify_execution(root/'session', wrong,'functional_validation')['verified_checks_passed'])
            wrong = copy.deepcopy(claim)
            wrong['checks'][0]['command'] = 'echo unrelated'
            self.assertIsNone(research.verify_execution(root/'session', wrong,'functional_validation')['verified_checks_passed'])
            (root/'session/workspace/library/SKILL.md').write_text('modified engineering fixture')
            self.assertIsNone(research.verify_execution(root/'session',copy.deepcopy(claim),'functional_validation')['verified_checks_passed'])
            gt=research.verify_execution(root/'session',{'queries':[{'tool_use_ids':['synthetic-id']}]},'gt')
            self.assertFalse(gt['implementation_evidence_linked'])

    def test_gt_findings_need_the_specific_linked_query_and_authorized_loaded_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            session = root/'session'
            capture = session/'capture/blender_1'
            source = '/development_gt/001/scene.blend'
            command = 'blender -b /development_gt/001/scene.blend --python /app/query.py'
            events=[{'message':{'content':[{'id':'gt-call','name':'Bash','input':{'command':command}}]}},
                    {'message':{'content':[{'tool_use_id':'gt-call','is_error':False,'content':'Read blend: "'+source+'"\nfixture query'}],
                                'tool_use_result':{'stdout':'Read blend: "'+source+'"\nfixture query'}}}]
            write(session/'capture/trajs.json', {'trajectories':{'main_agent':'\n'.join(json.dumps(row) for row in events)}})
            write(capture/'command.json', {'argv':['-b',source,'--python','/app/query.py'], 'cwd':'/app'})
            write(capture/'result.json', {'exit_code':0})
            (capture/'code').mkdir(exist_ok=True)
            (capture/'code/query.py').write_text("print('fixture query')\n")
            (capture/'stdout.log').write_text('Read blend: "'+source+'"\nfixture query')
            (capture/'stderr.log').write_text('')
            write(root/'inputs/evidence_index.json', {'files':[{'source':'/host/scene.blend','path':source,'scope':'development_gt','available':True}]})
            output={'queries':[{'id':'Q1','tool_use_ids':['gt-call'],'command':command,'source_blend':source}],
                    'findings':[{'id':'supported-reference-only','source_blend':source,'actual_blender_query_evidence':['Q1']},
                                {'id':'wrong-query','source_blend':source,'actual_blender_query_evidence':['missing']},
                                {'id':'wrong-source','source_blend':'/development_gt/other.blend','actual_blender_query_evidence':['Q1']}]}
            result=research.verify_execution(session, copy.deepcopy(output),'gt')
            self.assertTrue(result['implementation_evidence_linked'])
            self.assertEqual([row['id'] for row in result['findings']], ['supported-reference-only'])
            self.assertEqual({row['id'] for row in result['unverified_claims']}, {'wrong-query','wrong-source'})
            output['queries'][0]['source_blend'] = '/development_gt/other.blend'
            result=research.verify_execution(session, output,'gt')
            self.assertFalse(result['implementation_evidence_linked'])
            self.assertEqual(result['findings'], [])

    def test_real_historical_sdk_untyped_tool_result_is_detected_without_granting_gt(self):
        transcript = read(HISTORICAL/'capture/trajs.json')['trajectories']['main_agent'].splitlines()
        blocks = [block for line in transcript for block in json.loads(line).get('message', {}).get('content', [])]
        call = next(block for block in blocks if block.get('name') == 'Bash' and 'type' not in block)
        query = {'id':'historical-command', 'tool_use_ids':[call['id']], 'command':call['input']['command']}
        result = research.verify_execution(HISTORICAL, {'queries':[query], 'findings':[]}, 'gt')
        self.assertTrue(result['queries'][0]['execution_linked'])
        self.assertFalse(result['implementation_evidence_linked'])

    def test_monitored_dispatch_stops_active_process_on_budget(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            def stop():
                raise rsi.BudgetStop(LABEL)
            with self.assertRaises(rsi.BudgetStop):
                validation.dispatch(root, {'job_id':'synthetic','student_run':'','evaluation_directory':''}, 'probe',
                    argv=[sys.executable,'-c','import time; time.sleep(30)'], monitor=stop)
            result=read(root/'processes/synthetic/probe_result.json')
            self.assertEqual(result['exit_code'], -signal.SIGTERM)
            self.assertFalse(Path('/proc/'+str(result['pid'])).exists())


if __name__ == '__main__':
    unittest.main()
