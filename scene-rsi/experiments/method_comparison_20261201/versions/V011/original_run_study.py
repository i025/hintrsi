"""One bounded fixed-view study through the existing RSI controller entries."""
import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import sys
import time

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
SOURCE = WORK / 'scene-rsi-integration-pilot/scene-rsi'
sys.path[:0] = [str(SOURCE / 'harness'), str(SOURCE / 'analysis')]
import run_rsi as rsi
from run_capability_acquisition import write
from global_budget import GlobalBudget
from contrast_evidence import teacher_evidence, link_ctcd_evidence
from trajectory_execution import link_semantic_evidence
from rsi_evidence import contrast_input, library_form, read


def prepare(directory, baseline_evaluation=None):
    previous = WORK / 'scene-rsi-rgb-fixed-view-01'
    gt = WORK / 'scene-rsi-new-gt/office_s1612374791'
    cpus = [1, 2, 4, 5]
    budgets = {'gaps': (600, 10), 'teacher': (600, 10), 'states': (720, 12),
               'alignment': (600, 10), 'ctcd': (720, 12), 'acquisition': (1200, 20),
               'functional_validation': (1200, 20), 'semantic_functional_review': (720, 12),
               'selection': (300, 4)}
    focus = (
        'The final task is editable 3D reconstruction from reference RGB. Use actual '
        'human-aligned evaluator observations as provisional evidence, not human labels '
        'or proof of a cause. Investigate valuable problems autonomously. Authorized raw '
        'development GT may be inspected to test hypotheses about visible objects, counts, '
        'geometry, layout, parts, pose, materials, textures and transferable construction '
        'workflows. Clearly distinguish student RGB observations, evaluator operations, '
        'GT queries, teacher prior and new experiments. GT is privileged research evidence: '
        'do not transmit GT assets, complete target implementations, target-specific answer '
        'parameters, GT camera or GT world coordinates through student hints or public '
        'capability files. The official camera and formal render settings come from the '
        'RGB-only initial student and remain frozen. Diagnostic cameras are allowed but '
        'must not replace the official view. Camera estimation, projection optimization, '
        'lens search and camera residual tools are excluded as acquisition targets. '
        'Keep public capability content transferable; record private investigation '
        'provenance in result.json and update_report.json outside the public library. '
        'No improvement is presumed; retain failures and insufficient evidence.')
    task = {'id': 'D1', 'reference_image': str(previous / 'initial-student-retry1/inputs/reference.png'),
            'checkpoint': str(previous / 'camera-initialization'),
            'frozen_view': str(previous / 'formal-view.json'),
            'initialization_instructions': read(previous / 'paired-input.json')['tasks'][0]['initialization_instructions']}
    config = {
        'output_directory': str(directory), 'mode': 'capability',
        'initial_library': str(WORK / 'scene-rsi-new-gt/frozen_inputs/K0'),
        'model': 'gpt-6.1-terra', 'reasoning_effort': 'low',
        'research_organization': 'modular', 'research_focus': focus,
        'editable_scope': 'capability_library_only', 'without_library': False,
        'evidence': [], 'historical_runs': [], 'historical_evaluations': {},
        'development_gt': [str(gt / name) for name in ['scene.blend', 'GT.json',
            'objects_in_view.json', 'metadata.json', 'instance_segmentation.png']],
        'gt_roles': ['gaps', 'teacher', 'ctcd', 'acquisition'],
        'use_history': False, 'single_scene_development_validation': True,
        'require_semantic_validation': True, 'allow_candidate_revision': False,
        'mechanisms': {'experience': 'internal_comparison', 'extraction': 'ctcd',
            'alignment': True, 'gt': True, 'knowledge_source': 'joint', 'representation': 'executable'},
        'exploration_control': {'initial_state': 'shared_checkpoint', 'hint_type': 'explore',
            'hint_diversity': 'internal', 'branch_count': 1},
        'limits': dict.fromkeys(['rounds', 'candidates_per_round', 'total_candidates',
            'branches_per_round', 'teacher_rounds', 'natural_repeats', 'selection_repeats'], 1),
        'role_models': {name: 'gpt-6.1-sol' for name in budgets},
        'role_efforts': {name: 'medium' for name in budgets},
        'budgets': {
            'student': {'seconds': 900, 'calls': 16, 'cpus': cpus, 'port': 38901},
            'evaluation': {'items': ['reproduction', 'scene', 'images', 'evidence', 'visual'],
                'budget': {'cpus': cpus, 'stage_seconds': 180, 'visual_seconds': 360,
                           'visual_calls': 4, 'visual_port': 38902}},
            'roles': {name: {'seconds': seconds, 'calls': calls, 'cpus': cpus, 'port': 38910 + i}
                      for i, (name, (seconds, calls)) in enumerate(budgets.items())},
            'total': {'wall_seconds': 7200, 'model_calls': 220,
                      'reported_tokens': 5000000, 'child_cpu_seconds': 60000}},
        'human_review': {'family': 'Jstar',
            'library': str(WORK / 'scene-rsi-new-gt/frozen_inputs/Jstar'),
            'budget': {'model': 'gpt-6.1-terra', 'reasoning_effort': 'low', 'model_calls': 8,
                'seconds': 600, 'tool_timeout_seconds': 120, 'max_extra_views': 2,
                'render_max_dimension': 640, 'cpu_affinity': cpus, 'threads': 4, 'port': 38903}},
        'selection_protocol': {'mode': 'pairwise_model', 'candidate_order': 'first_acceptable',
            'requirements': [{'path': 'student.delivery.required_files_present', 'equals': True},
                {'path': 'technical.reproduction.result.source_portable_deliverables', 'equals': True}],
            'note': 'No automatic selection or promotion is run in this pilot.'},
        'tasks': {'development': [dict(task,
            checkpoint=str(previous / 'initial-student-retry1/workspace'),
            initialization_instructions='This exploratory workspace starts from the complete '
                'RGB-only student baseline, including its code, scene and render. You may revise '
                'objects, geometry, layout, parts, poses, materials and lighting. Preserve the '
                'baseline official camera and formal render/color settings. Diagnostic cameras '
                'may be used without replacing the official view. No target GT is available.')],
            'selection': [dict(task)], 'final': []},
        'study_scope': 'One development scene; reuses the historical RGB-only initial student, '
                       'not an independent held-out study or a controlled attribution to GT versus J.'}
    if baseline_evaluation:
        config['reuse_baseline_evaluation'] = str(baseline_evaluation)
    source = HERE / (Path(directory).name + '-input.json')
    write(source, config)
    directory = rsi.prepare(source)
    shutil.copytree(SOURCE / 'human_aligned_evaluator', directory / 'source_snapshot/human_aligned_evaluator',
                    ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    shutil.copy2(__file__, directory / 'source_snapshot/run_study.py')
    GlobalBudget(HERE / 'budget.json', calls=160, tokens=4000000, reserved_calls=0, reserved_tokens=0)
    return directory


def run(directory):
    os.environ['SCENE_RSI_GLOBAL_BUDGET'] = str(HERE / 'budget.json')
    os.environ['SCENE_RSI_BUDGET_CONDITION'] = 'human_review_raw_gt_fixed_view'
    os.environ['SCENE_RSI_BUDGET_PURPOSE'] = 'development'
    controller = rsi.Controller(directory)
    if controller.record['status'] != 'prepared':
        raise FileExistsError('Retain existing study attempts; do not rerun them.')
    root = controller.directory / 'rounds/R001'
    root.mkdir(parents=True)
    library = controller.record['current_library']
    previous = WORK / 'scene-rsi-rgb-fixed-view-01/initial-student-retry1'
    record = {'round': 1, 'status': 'started', 'jobs': [], 'teacher_plans': [],
              'candidates': [], 'modules': {}, 'promotion_status': 'not_performed'}
    controller.record.update(status='started', rounds=[record])

    def phase(name):
        record['phase'] = name
        controller.save()
        print(json.dumps({'phase': name, 'at': time.time()}, ensure_ascii=False), flush=True)

    def role(name, inputs, evidence, destination=None, current_library=library):
        phase(name)
        output, path = controller.role(destination or root / 'research', name, current_library, inputs, evidence)
        record['modules'][name] = str(path / 'research.json')
        controller.save()
        return output, path

    try:
        phase('baseline_evaluation_with_human_review')
        reused_evaluation = controller.config.get('reuse_baseline_evaluation')
        baseline = {'job_id': 'baseline-reused', 'student_run': str(previous), 'task_id': 'D1',
            'evaluation_directory': reused_evaluation or str(root / 'baseline-evaluation'), 'errors': [],
            'status': 'historical_student_reused_no_new_student_calls'}
        record['jobs'].append(baseline)
        if reused_evaluation:
            if not read(Path(reused_evaluation) / 'feedback.json', {}).get('human_review'):
                raise ValueError('The selected existing baseline evaluation needs its actual human review.')
            record['baseline_evaluation_reuse'] = reused_evaluation
        else:
            controller.evaluate_job(baseline)
        bundle = controller.learning_sources([str(previous)], record['jobs'])
        record['learning_sources'] = bundle['scope']
        write(root / 'source_selection_initial.json', bundle)
        inputs = {'context': controller.context(), 'trajectories': bundle['catalog'],
                  'evaluations': bundle['evaluations'], 'budget_observation': controller.observe()}
        gaps, _ = role('gaps', inputs, bundle['evidence'])
        phase('teacher_and_guided_student')
        teacher, branches = controller.explore(root, library, gaps, bundle['catalog'], inputs, bundle['evidence'], record)
        record['modules']['teacher'] = teacher[0]['record'] if teacher else None
        runs = [str(previous)] + [job['student_run'] for job in branches]
        bundle = controller.learning_sources(runs, record['jobs'])
        record['learning_sources'] = bundle['scope']
        write(root / 'source_selection_after_exploration.json', bundle)
        catalog, evidence = bundle['catalog'], bundle['evidence']
        states, state_path = role('states', {'trajectories': catalog, 'gaps': gaps}, evidence)
        states = link_semantic_evidence(states, catalog)
        states, posthoc, posthoc_sources = rsi.states_posthoc_evidence(states, catalog, state_path)
        evidence = list(dict.fromkeys(evidence + posthoc))
        write(state_path / 'evidence_linkage.json', states)
        alignment, _ = role('alignment', {'states': states, 'trajectories': catalog}, evidence)
        expanded = contrast_input(states, alignment, catalog, posthoc_sources)
        expanded['teacher_evidence'] = teacher_evidence(teacher)
        write(root / 'expanded_comparisons.json', expanded)
        extracted, ctcd_path = role('ctcd', {'gaps': gaps, 'comparisons': expanded, 'teacher': teacher}, evidence)
        ctcd_index = read(ctcd_path / 'inputs/evidence_index.json', {})
        cited_library = rsi.library_evidence_index(ctcd_path, ctcd_index, extracted)
        extracted = link_ctcd_evidence(extracted, expanded, ctcd_index)
        write(ctcd_path / 'evidence_linkage.json', extracted)
        acquisition_inputs = {'context': controller.context(), 'gaps': gaps, 'teacher': teacher,
            'teacher_evidence': teacher_evidence(teacher), 'knowledge': extracted,
            'knowledge_source': 'joint', 'evaluations': bundle['evaluations'],
            'comparison_evidence': str(root / 'expanded_comparisons.json'),
            'retention_requirements': controller.config['selection_protocol']['requirements'],
            'total_costs': controller.observe(),
            'module_outcomes': {name: rsi.module_outcome(name, path) for name, path in record['modules'].items()}}
        attempt = root / 'candidates/C01'
        output, acquisition = role('acquisition', acquisition_inputs,
            evidence + [str(root / 'expanded_comparisons.json')] + cited_library, attempt)
        actual = acquisition / 'candidate/library'
        candidate = {'record': str(acquisition / 'research.json'), 'output': output,
                     'library': str(actual) if actual.is_dir() else None, 'promotion_status': 'not_performed'}
        record['candidates'].append(candidate)
        if not output or output.get('decision') != 'modify' or not actual.is_dir():
            candidate['status'] = 'no_declared_written_update'
            return
        form = library_form(actual)
        write(attempt / 'form_check.json', form)
        if not form['eligible']:
            candidate['status'] = 'form_ineligible'
            return
        functional, function_path = role('functional_validation', {
            'acquisition': output, 'parent_library': library, 'candidate_library': str(actual),
            'representation': 'executable', 'paired_full_library': str(actual),
            'retention_requirements': controller.config['selection_protocol']['requirements']},
            [str(actual), library], attempt, str(actual))
        candidate['functional_record'] = str(function_path / 'research.json')
        phase('semantic_functional_review')
        reviewed, review_path = controller.review_functional(attempt, function_path)
        candidate['reviewed_functional_record'] = str(review_path / 'reviewed_functional.json')
        if not reviewed or reviewed.get('verified_checks_passed') is not True:
            candidate['status'] = 'functional_not_admitted'
            return
        phase('paired_development_validation_with_human_review')
        comparison = controller.pairs(attempt / 'paired_validation', library, str(actual))
        candidate.update(status='paired_development_completed', comparison=str(attempt / 'paired_validation/comparison.json'))
        write(root / 'paired_feedback.json', comparison)
    except BaseException as error:
        record.update(status='interrupted_or_failed', execution_error={'type': type(error).__name__, 'message': str(error)})
        raise
    finally:
        record['finished_at'] = time.time()
        if record['status'] == 'started':
            record['status'] = 'completed'
        controller.record.update(status=record['status'], final_test_status='not_opened')
        controller.observe()
        controller.save()
        write(HERE / 'observed_budget.json', GlobalBudget(HERE / 'budget.json').observe())
        print(json.dumps({'status': record['status'], 'candidates': record['candidates']}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['prepare', 'run'])
    parser.add_argument('--directory', type=Path, default=HERE / 'study')
    parser.add_argument('--baseline-evaluation', type=Path)
    args = parser.parse_args()
    if args.stage == 'prepare':
        print(prepare(args.directory, args.baseline_evaluation))
    else:
        def stopped(number, frame):
            raise SystemExit(128 + number)
        signal.signal(signal.SIGTERM, stopped)
        run(args.directory)
