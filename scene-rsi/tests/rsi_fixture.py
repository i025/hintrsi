"""Offline controller fixture: copied historical artifacts and opaque synthetic decisions only.

Nothing in this module is a discovered semantic state, CTCD finding, learned
capability, real functional validation, new evaluation score or research result.
"""
import copy
import json
from pathlib import Path
import shutil
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'harness'), str(ROOT / 'analysis')]
import run_rsi as rsi
import run_research_agent as research
import run_capability_improvement as improvement
import run_student as student
import evaluate_student as evaluation
from run_capability_acquisition import write
from rsi_evidence import read

HISTORICAL = ROOT / 'experiments/experiment_01_natural_trajectories/runs/S01-R1'
ARTIFACTS = ROOT / 'experiments/experiment_03a_capability_acquisition/runs/A-T01-A3/workspace'
LABEL = 'ENGINEERING_FIXTURE_ONLY_NOT_RESEARCH'


def configuration(output, **changes):
    config = read(ROOT / 'configs/rsi/capability_full.json')
    config.update(output_directory=str(output), **changes)
    config['limits'].update(rounds=2, candidates_per_round=1, total_candidates=2,
                            natural_repeats=1, selection_repeats=1, branches_per_round=2, teacher_rounds=1)
    config['historical_runs'] = [str(HISTORICAL)]
    # Keep only one real historical feedback as an explicit additional input.
    config['evidence'] = [str(ROOT / 'experiments/experiment_03a_capability_acquisition/analysis/observed_results.json')]
    config['purpose'] = LABEL
    return config


def setup(root, **changes):
    root.mkdir(parents=True, exist_ok=True)
    source = root / 'input.json'
    write(source, configuration(root / 'study', **changes))
    return rsi.prepare(source)


class OfflineController(rsi.Controller):
    """Override model/service launches; retain real preparation, saving and selection code."""
    def __init__(self, directory):
        super().__init__(directory)
        self.events = []
        self.reject_round = None
        self.no_change_round = None
        self.identical_candidate_round = None
        self.fail_acquisition_round = None
        self.teacher_followup = False

    def launch(self, label, argv, calls=0, seconds=0):
        self.monitor()
        self.allocated_calls += calls
        script, stage, directory = Path(argv[2]).name, argv[3], Path(argv[-1])
        self.events.append({'label': label, 'script': script, 'stage': stage, 'directory': str(directory),
                            'kind': LABEL, 'new_model_calls': 0})
        write(self.directory / 'offline_dispatches.json', self.events)
        if script == 'run_research_agent.py':
            self.research(directory)
        elif script == 'run_student.py':
            def copy_only(**invocation):
                for name in ['build.py', 'scene.blend', 'final.png']:
                    shutil.copy2(ARTIFACTS / name, directory / 'workspace' / name)
                write(directory / 'status.json', {'status': LABEL, 'sdk_status': 'not_executed',
                    'artifacts_copied_not_generated': True, 'artifact_source': str(ARTIFACTS), 'new_model_calls': 0})
            with patch.object(student, 'execute', side_effect=copy_only):
                student.run(directory)
        elif stage == 'technical':
            # Deliberately simulated gates, to test control flow; no Blender or metric evaluation.
            write(directory / 'technical.json', {'reproduction': {'status': LABEL,
                'result': {'source_portable_deliverables': True, 'kind': LABEL}},
                'images': {'status': LABEL, 'result': {'reference_comparison': {
                    'ssim_rgb_gaussian_auxiliary': 0.5, 'kind': LABEL}}},
                'scene': {'status': 'not_run', 'result': None}, 'evidence': {'status': 'not_run', 'result': None}})
        elif stage == 'visual':
            # Synthetic decision thresholds only; explicitly not model/human visual judgment.
            state = read(directory / 'evaluation.json')
            state['visual']['status'] = 'attempted'
            write(directory / 'evaluation.json', state)
            write(directory / 'visual/session/workspace/visual_evaluation.json',
                  {'kind': LABEL, 'overall_fidelity_estimate_0_100': 50, 'not_an_actual_rating': True})

    def evaluate_job(self, job):
        super().evaluate_job(job)
        path = Path(job['evaluation_directory']) / 'feedback.json'
        if path.exists():
            record = read(path)
            record.update(kind=LABEL, not_an_actual_model_evaluation=True, artifacts_copied_not_generated=True)
            write(path, record)


    def research(self, directory):
        config = read(directory / 'input.json')
        role, inputs = config['role'], config['inputs']
        marker = {'kind': LABEL, 'new_model_calls': 0}
        output = dict(marker)
        if role == 'gaps':
            output.update(gaps=[], request_gt=True, limitations=LABEL)
        elif role == 'teacher':
            output.update(decision='transfer' if inputs['experience_mode'] == 'transfer' else 'explore',
                hypotheses=[{'id': 'SYNTHETIC-H1', 'claim': LABEL}, {'id': 'SYNTHETIC-H2', 'claim': LABEL}],
                branches=[{'task_id': inputs['task_ids'][0], 'hint': LABEL + ' branch ' + str(number),
                           'hypothesis_ids': ['SYNTHETIC-H' + str(number)],
                           'checkpoint_id': next(iter(inputs['checkpoints']), None)} for number in [1, 2]],
                request_followup=self.teacher_followup)
            if self.teacher_followup:
                output['branches'] = output['branches'][:1]
        elif role == 'states':
            output.update(states=[{'id': 'SYNTHETIC-S1', 'evidence': 'Opaque test ID; not a semantic annotation.'}],
                transitions=[{'id': 'SYNTHETIC-T1', 'before': None, 'action': LABEL, 'after': 'SYNTHETIC-S1'},
                             {'id': 'SYNTHETIC-T2', 'before': None, 'action': LABEL, 'after': None},
                             {'id': 'SYNTHETIC-T3', 'before': None, 'action': LABEL, 'after': None}], limitations=LABEL)
        elif role == 'alignment':
            output.update(groups=[{'id': 'SYNTHETIC-G1', 'transition_ids': ['SYNTHETIC-T1', 'SYNTHETIC-T2'],
                                   'comparison_scope': LABEL}], unmatched=[{'transition_id': 'SYNTHETIC-T3', 'reason': LABEL}])
        elif role == 'ctcd':
            assert inputs['comparisons']['comparison_groups'][0]['members'][0]['before'] is None
            output.update(hypotheses=[{'id': 'SYNTHETIC-K1', 'capability_hypothesis': LABEL,
                         'alignment_group_ids': ['SYNTHETIC-G1'], 'not_a_knowledge_claim': True}])
        elif role == 'summary':
            output.update(hypotheses=[], mode=inputs['mode'])
        elif role == 'gt':
            output.update(findings=[], queries=[], implementation_evidence_linked=False)
        elif role in ['acquisition', 'component_update']:
            if self.fail_acquisition_round == len(self.record['rounds']):
                raise RuntimeError(LABEL + ' acquisition service failure')
            workspace = directory / 'session/workspace'
            library = workspace / 'library'
            library.mkdir(exist_ok=True)
            # Only an inert marker is added. All capabilities are unchanged historical input.
            if not (library / 'SKILL.md').exists():
                (library / 'SKILL.md').write_text(LABEL + '\n')
            if not (library / 'capabilities.json').exists():
                write(library / 'capabilities.json', {'kind':LABEL, 'capabilities':[]})
            if self.identical_candidate_round != len(self.record['rounds']):
                (library / 'ENGINEERING_VERSION.md').write_text(LABEL + ' round=' + str(len(self.record['rounds'])))
            shutil.copytree(library, workspace / 'text_library', ignore=shutil.ignore_patterns('*.py', 'ENGINEERING_VERSION.md'))
            # Text fixture keeps exactly one shared entry; no newly authored knowledge.
            for path in list((workspace / 'text_library').iterdir()):
                if path.name != 'SKILL.md':
                    if path.is_dir():
                        shutil.rmtree(path)
                    else:
                        path.unlink()
            write(workspace / 'text_library/capabilities.json', {'representation':'text','entry_point':'SKILL.md','kind':LABEL})
            decision = 'no_change' if self.no_change_round == len(self.record['rounds']) else 'modify'
            output.update(decision=decision, capabilities=[], consumed_knowledge=inputs.get('knowledge'))
            write(workspace / 'update_report.json', output)
            initial = directory / 'initial/library'
            initial.mkdir(parents=True)
            if config['library']:
                shutil.copytree(config['library'], initial, dirs_exist_ok=True)
            write(directory / 'candidate.json', {'status': LABEL, 'source_library': config['library']})
            improvement.collect(directory, allow_external=True)
        elif role == 'functional_validation':
            output.update(checks_passed=True, verified_checks_passed=True, checks=[],
                verification_is_simulated=True, limits=LABEL)
        record = read(directory / 'research.json')
        record.update(status='collected', output=output, output_status='engineering_fixture', kind=LABEL)
        write(directory / 'research.json', record)

    def pairs(self, root, parent, candidate):
        result = super().pairs(root, parent, candidate)
        # Inject only synthetic differences to exercise accept/reject/version routing.
        # Raw copied artifacts above are not claimed to have improved.
        for pair in result['pairs']:
            for name, row in pair['metric_differences'].items():
                row['candidate_minus_parent'] = (-100 if self.reject_round == len(self.record['rounds']) else 100)
                row['kind'] = LABEL
            pair['kind'] = LABEL
        result['kind'] = LABEL
        write(root / 'comparison.json', result)
        write(root / 'feedback.json', result)
        return result
