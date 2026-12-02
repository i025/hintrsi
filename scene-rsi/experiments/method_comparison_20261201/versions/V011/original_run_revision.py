"""One feedback-driven scene revision through the existing research and Student entries."""
import argparse
import copy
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

OLD = WORK / 'scene-rsi-rgb-fixed-view-02-human-gt/study-corrected'
OLD_RUN = OLD / 'rounds/R001/branches/B1'
OLD_EVALUATION = OLD / 'rounds/R001/branches/B1-evaluation'
STUDY = HERE / 'study'


def prepare():
    config = copy.deepcopy(rsi.read(OLD / 'configuration.json'))
    config.update(output_directory=str(STUDY), historical_runs=[], historical_evaluations={}, evidence=[],
                  initial_library=str(OLD / 'versions/V000/library'), use_history=False,
                  study_scope='One new development revision from the second evaluation; not a model ablation, capability promotion or held-out test.')
    config['mechanisms'].update(experience='same_hint', extraction='none', alignment=False)
    config['exploration_control'] = {'initial_state': 'shared_checkpoint', 'hint_type': 'explore',
                                     'hint_diversity': 'same', 'branch_count': 1}
    config['role_models'] = {name: 'gpt-6-astra' for name in config['role_models']}
    config['role_efforts'] = {name: 'medium' for name in config['role_efforts']}
    for index, budget in enumerate(config['budgets']['roles'].values()):
        budget['port'] = 39110 + index
    config['budgets']['roles']['gaps'].update(seconds=600, calls=6)
    config['budgets']['roles']['teacher'].update(seconds=600, calls=8)
    config['budgets']['student'].update(seconds=900, calls=24, port=39101)
    config['budgets']['evaluation']['budget'].update(visual_port=39102)
    config['human_review']['budget']['port'] = 39103
    config['budgets']['total'] = {'wall_seconds': 3600, 'model_calls': 60,
                                  'reported_tokens': 3500000, 'child_cpu_seconds': 30000}
    config['research_focus'] += (
        '\nThis follow-up is an actual corrective iteration driven by the SECOND completed '
        'human-aligned evaluation and the user request to revise those unresolved defects. '
        'Choose investigation and revision priorities by expected final-task value, stating '
        'evidence and uncertainty. The old material-only versus lighting-only experiment is '
        'finished and its student retained the baseline. Its geometry, inventory, layout and '
        'floor-material freezes applied only to that historical comparison. They do not apply '
        'to this revision. The student may revise objects, counts, geometry, layout, parts, '
        'pose, materials, textures and lighting under the frozen official camera and formal '
        'render settings. Do not assume camera error explains away geometry or layout defects. '
        'Do not force another material-versus-lighting comparison or any particular modeling '
        'algorithm. Propose one useful guidance message for autonomous revision from the '
        'actual retained checkpoint, with checks of its intended effects and side effects. '
        'Distinguish an evaluator observation from a confirmed physical intersection or cause. '
        'Keep privileged GT counts, target coordinates, exact answer parameters and assets '
        'out of the student hint. A general RGB-based inspection/revision workflow is allowed. '
        'No new capability library or claim of generalization is requested in this follow-up.')
    task = config['tasks']['development'][0]
    task.update(reference_image=str(OLD_RUN / 'inputs/reference.png'), checkpoint=str(OLD_RUN / 'workspace'),
                frozen_view=str(WORK / 'scene-rsi-rgb-fixed-view-01/formal-view.json'),
                initialization_instructions='This workspace contains the previous RGB-only student '
                    'reconstruction and its completed material/lighting trials. Continue from the '
                    'retained root build.py, scene.blend and final.png. You may revise objects, '
                    'counts, geometry, layout, parts, poses, materials, textures and lighting. '
                    'Preserve the official camera and formal render/color settings. Diagnostic '
                    'views are allowed without replacing the official view. No target GT is available. '
                    'Do not add or run hash/checksum verification.')
    config['tasks']['selection'] = [dict(task)]
    source = HERE / 'input.json'
    write(source, config)
    rsi.prepare(source)
    shutil.copytree(SOURCE / 'human_aligned_evaluator', STUDY / 'source_snapshot/human_aligned_evaluator',
                    ignore=shutil.ignore_patterns('__pycache__', '*.pyc', 'auth.json'))
    shutil.copy2(__file__, STUDY / 'source_snapshot/run_revision.py')
    GlobalBudget(HERE / 'budget.json', calls=60, tokens=3500000, reserved_calls=0, reserved_tokens=0)


def controller():
    os.environ['SCENE_RSI_GLOBAL_BUDGET'] = str(HERE / 'budget.json')
    os.environ['SCENE_RSI_BUDGET_CONDITION'] = 'second_feedback_revision_astra_medium'
    os.environ['SCENE_RSI_BUDGET_PURPOSE'] = 'development'
    return rsi.Controller(STUDY)


def research():
    control = controller()
    if control.record['status'] != 'prepared':
        raise FileExistsError('Retain existing research attempts; do not replay them.')
    root = STUDY / 'rounds/R001'
    old_job = {'job_id': 'previous-B1', 'student_run': str(OLD_RUN),
               'evaluation_directory': str(OLD_EVALUATION), 'task_id': 'D1', 'status': 'historical_reused'}
    record = {'round': 1, 'status': 'started', 'phase': 'gaps', 'jobs': [old_job],
              'modules': {}, 'teacher_plans': [], 'promotion_status': 'not_performed'}
    control.record.update(status='started', rounds=[record])
    bundle = control.learning_sources([str(OLD_RUN)], [old_job])
    record['learning_sources'] = bundle['scope']
    write(root / 'source_selection.json', bundle)
    control.save()
    try:
        gaps, gap_path = control.role(root / 'research', 'gaps', control.record['current_library'],
            {'context': control.context(), 'trajectories': bundle['catalog'], 'evaluations': bundle['evaluations'],
             'previous_teacher': rsi.read(OLD / 'rounds/R001/teachers/T1/teacher/research.json')['output'],
             'purpose': 'Select and investigate unresolved SECOND-evaluation issues for actual scene revision.'},
            bundle['evidence'])
        record['modules']['gaps'] = str(gap_path / 'research.json')
        record['phase'] = 'teacher'
        control.save()
        catalog = bundle['catalog']
        teacher, teacher_path = control.role(root / 'research', 'teacher', control.record['current_library'],
            {'experience_mode': 'same_hint', 'gaps': gaps, 'trajectories': catalog,
             'context': {'study': control.context(), 'evaluations': bundle['evaluations']},
             'task_ids': ['D1'], 'checkpoints': {t['id']: t['checkpoint'] for t in catalog},
             'checkpoint_task_ids': {t['id']: ['D1'] for t in catalog},
             'previous_exploration': [{'job': old_job, 'feedback': bundle['evaluations']}],
             'exploration_control': dict(control.config['exploration_control'],
                  student_budget=control.config['budgets']['student']), 'remaining_branches': 1}, bundle['evidence'])
        record['modules']['teacher'] = str(teacher_path / 'research.json')
        record['teacher_plans'].append({'record': str(teacher_path / 'research.json'), 'output': teacher})
        record['phase'] = 'hint_review_pending'
        record['status'] = 'research_completed'
        control.record['status'] = 'hint_review_pending'
    except BaseException as error:
        record.update(status='stopped', execution_error={'type': type(error).__name__, 'message': str(error)})
        control.record['status'] = 'stopped'
        raise
    finally:
        control.observe()
        control.save()


def student():
    control = controller()
    if control.record['status'] != 'hint_review_pending':
        raise FileExistsError('A new reviewed teacher hint is required.')
    root = STUDY / 'rounds/R001'
    review = rsi.read(HERE / 'hint_review.json')
    if review.get('allowed_for_student') is not True:
        raise ValueError('The actual teacher guidance has not passed the information-boundary review.')
    teacher = rsi.read(root / 'research/teacher/research.json')['output']
    proposal = teacher['branches'][0]
    if proposal['task_id'] != 'D1' or proposal['checkpoint_id'] != 'R1':
        raise ValueError('The proposed revision must start from the actual evaluated checkpoint.')
    task = control.config['tasks']['development'][0]
    record = control.record['rounds'][-1]
    job = control.execute_student(root / 'branches/B1', task, control.record['current_library'],
                                  proposal['hint'], task['checkpoint'])
    job.update(teacher_record=str(root / 'research/teacher/research.json'),
               hypothesis_ids=proposal.get('hypothesis_ids', []))
    record['jobs'].append(job)
    record.update(phase='student_and_independent_evaluation', status='started')
    control.record['status'] = 'started'
    control.save()
    try:
        control.finish_job(job)
        record.update(status='completed', phase='independent_evaluation_completed')
        control.record['status'] = 'completed'
    except BaseException as error:
        record.update(status='stopped', execution_error={'type': type(error).__name__, 'message': str(error)})
        control.record['status'] = 'stopped'
        raise
    finally:
        record['finished_at'] = time.time()
        control.observe()
        control.save()
        write(HERE / 'observed_budget.json', GlobalBudget(HERE / 'budget.json').observe())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['prepare', 'research', 'student'])
    args = parser.parse_args()
    def stopped(number, frame):
        raise SystemExit(128 + number)
    signal.signal(signal.SIGTERM, stopped)
    {'prepare': prepare, 'research': research, 'student': student}[args.stage]()
