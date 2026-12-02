"""Code-task-style language Hint retries on the existing Scene SDK and evaluation entries."""
import argparse
import copy
import json
import os
from pathlib import Path
import shutil
import signal
import sys

HERE = Path(__file__).resolve().parent
SOURCE = HERE / 'runtime'
sys.path[:0] = [str(SOURCE / 'harness'), str(SOURCE / 'analysis')]
import run_rsi as rsi
import run_research_agent as research
import run_student
from run_candidate_validation import metrics
from global_budget import GlobalBudget
from run_capability_acquisition import copy_tree, write

STUDY = HERE / 'study'
STUDENT_LOCATIONS = {'capability_library': '/capabilities', 'capability_entry': '/capabilities/SKILL.md',
    'reference_image': '/app/reference.png', 'camera_only_scene': '/app/initial.blend',
    'deliverables': ['/app/build.py', '/app/scene.blend', '/app/final.png'],
    'teacher_workspace_library_is_not_a_student_path': '/app/library'}


def prepare(input_file):
    """Prepare a new paired study; prior Hint results are not baseline repetitions."""
    source = Path(input_file).resolve()
    config = copy.deepcopy(rsi.read(source))
    global STUDY
    STUDY = (source.parent / config['output_directory']).resolve()
    config['output_directory'] = str(STUDY)
    full_hint = (source.parent / config.pop('initial_full_hint')).resolve()
    config['implementation_version'] = 'V009'
    write(HERE / 'prepared-input.json', config)
    rsi.prepare(HERE / 'prepared-input.json')
    copy_tree(SOURCE / 'human_aligned_evaluator', STUDY / 'source_snapshot/human_aligned_evaluator')
    copy_tree(HERE / 'prompts', STUDY / 'source_snapshot/hint_prompts')
    shutil.copy2(__file__, STUDY / 'source_snapshot/run_hint_loop.py')
    saved = STUDY / 'inputs/hint_full.md'
    saved.parent.mkdir()
    shutil.copy2(full_hint, saved)
    record = rsi.read(STUDY / 'study.json')
    record.update(status='full_hint_available', full_hint=str(saved), full_hint_source=str(full_hint),
                  model=config.get('student_model', 'gpt-6.1-terra'),
                  student_model=config.get('student_model', 'gpt-6.1-terra'),
                  full_hint_history=[str(saved)], reviews=[], hint_versions=[],
                  planned_pairs=[{'round': number, 'status': 'not_started',
                                  'fixed': None, 'adaptive': None}
                                 for number in range(1, config['hint_protocol']['max_rounds'] + 1)])
    write(STUDY / 'study.json', record)
    GlobalBudget(HERE / 'budget.json', calls=config['budgets']['total']['model_calls'],
                 tokens=config['budgets']['total']['reported_tokens'], reserved_calls=0, reserved_tokens=0)


def controller():
    control = rsi.Controller(STUDY)
    os.environ['SCENE_RSI_GLOBAL_BUDGET'] = control.config.get('shared_budget', str(HERE / 'budget.json'))
    os.environ['SCENE_RSI_BUDGET_CONDITION'] = control.config.get('student_model', 'gpt-6.1-terra') + '_paired_hint'
    os.environ['SCENE_RSI_BUDGET_PURPOSE'] = 'development'
    return control


def review_result(control, number):
    return STUDY / f'rounds/H{number:02d}/review/session/workspace/result.json'


def stage(control, path, prompt_name, inputs, evidence, gt=False, images=(), copies=()):
    role = 'summary' if prompt_name == 'compression' else 'teacher'
    budget = dict(control.config['budgets']['roles'][role])
    if prompt_name == 'review':
        budget.update(seconds=900, calls=10)
    config = {'role': role, 'model': 'gpt-6-astra', 'reasoning_effort': 'medium',
        'library': None if prompt_name == 'compression' else control.record['current_library'],
        'budget': budget, 'inputs': inputs,
        'evidence': list(dict.fromkeys(map(str, evidence))),
        'development_gt': control.config['development_gt'] if gt else [], 'gt_authorized': gt,
        'source_scope': {'purpose': prompt_name, 'task': 'S01',
            'trajectory_sources': inputs.get('student_run', []), 'GT_granted': gt}}
    research.prepare(path, config)
    for source, destination in copies:
        target = path / 'inputs' / destination
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    session = rsi.read(path / 'session/inputs/session.json')
    session['initial_images'] = list(images)
    write(path / 'session/inputs/session.json', session)
    write(path / 'session/inputs/images.json', images)
    prompt_file = STUDY / 'source_snapshot/hint_prompts' / (prompt_name + '.txt')
    prompt = prompt_file.read_text()
    prompt += ('\nThe execution budget is ' + str(budget['seconds']) + ' seconds and at most '
               + str(budget['calls']) + ' model requests. Do not add or run hash/checksum verification.\n')
    (path / 'session/inputs/prompt.txt').write_text(prompt)
    invocation = rsi.read(path / 'inputs/invocation.json')
    invocation.update(prompt=prompt, session=session)
    write(path / 'inputs/invocation.json', invocation)
    shutil.copy2(prompt_file, path / 'adapted_prompt.txt')
    control.record.setdefault('execution_sessions', []).append(str(path / 'session'))
    control.save()
    try:
        control.launch(str(path.relative_to(STUDY)).replace('/', '-'),
            [sys.executable, '-B', str(SOURCE / 'harness/run_research_agent.py'), 'run', '--directory', str(path)],
            budget['calls'], budget['seconds'])
    finally:
        control.observe()
        control.save()
    return path / 'session/workspace'


def compress(number):
    control = controller()
    protocol = control.config['hint_protocol']
    if number < protocol.get('first_round', 1) or number > protocol['max_rounds']:
        raise ValueError('Use a configured round number.')
    if number > 1 and not review_result(control, number - 1).is_file():
        raise FileNotFoundError('The preceding real corrective review is required.')
    root = STUDY / f'rounds/H{number:02d}'
    full = Path(control.record['full_hint'])
    reviews = [review_result(control, i) for i in range(1, number)]
    copies = [(full, 'hint_full.md')] + [(p, f'reviews/H{i:02d}.json') for i, p in enumerate(reviews, 1)]
    output = stage(control, root / 'compression', 'compression', {
        'full_hint': '/research/hint_full.md',
        'all_previous_reviews': [f'/research/reviews/H{i:02d}.json' for i in range(1, number)],
        'student_visible_locations': STUDENT_LOCATIONS,
        'round': number, 'maximum_words': 500, 'output': '/app/hint_compact.md'}, [], copies=copies)
    hint = output / 'hint_compact.md'
    if not hint.is_file() or not hint.read_text().strip():
        raise RuntimeError('No compact Hint delivered; preserve the failed compression.')
    write(root / 'hint_version.json', {'round': number, 'initial_full_hint': str(full),
        'cumulative_reviews': list(map(str, reviews)), 'compact_hint': str(hint),
        'words': len(hint.read_text().split()), 'student_state_carried_over': False,
        'admission': 'information-boundary review pending; not evidence of effectiveness'})
    control.record['hint_versions'].append(str(root / 'hint_version.json'))
    control.record['status'] = 'compact_hint_review_pending'
    control.save()


def prepare_pair(control, number):
    protocol = control.config['hint_protocol']
    if not 1 <= number <= protocol['max_rounds']:
        raise ValueError('Use a configured paired round number.')
    if control.record['planned_pairs'][number - 1]['status'] != 'not_started':
        raise FileExistsError('Every pair is prepared once; keep interrupted and failed attempts.')
    if number > 1 and control.record['planned_pairs'][number - 2]['status'] != 'completed':
        raise ValueError('Complete the preceding pair before preparing a later round.')
    root = STUDY / f'rounds/H{number:02d}'
    version = rsi.read(root / 'hint_version.json')
    boundary = rsi.read(root / 'hint_boundary_review.json')
    if boundary.get('allowed_for_student') is not True or version['words'] > 500:
        raise ValueError('A bounded, reviewed compact Hint is required before either group starts.')
    task = control.config['tasks']['development'][0]
    jobs = []
    for group in (['fixed', 'adaptive'] if number % 2 else ['adaptive', 'fixed']):
        student = root / ('fixed-student' if group == 'fixed' else 'student')
        evaluation = root / ('fixed-evaluation' if group == 'fixed' else 'evaluation')
        label = ('F' if group == 'fixed' else 'H') + f'{number:02d}'
        config = {'run_id': label, 'output_directory': str(student),
            'reference_image': task['reference_image'], 'checkpoint': task['checkpoint'],
            'frozen_view': task['frozen_view'], 'initialization_instructions': task['initialization_instructions'],
            'capability_library': control.record['current_library'], 'budget': control.config['budgets']['student'],
            'model': control.config.get('student_model', 'gpt-6.1-terra'),
            'round_workflow': control.config['round_workflow']}
        if group == 'adaptive':
            config.update(hint_file=version['compact_hint'], hint_injection='system')
        input_file = root / (group + '-student-input.json')
        write(input_file, config)
        run_student.prepare(input_file)
        jobs.append({'job_id': label, 'group': group, 'round': number,
            'student_input': str(input_file), 'student_run': str(student),
            'evaluation_directory': str(evaluation), 'task_id': task['id'],
            'reference_image': task['reference_image'], 'status': 'prepared', 'errors': [],
            'hint_version': str(root / 'hint_version.json') if group == 'adaptive' else None,
            'fresh_student': True})
    record = {'round': number, 'status': 'prepared', 'phase': 'paired_students_and_independent_evaluation',
              'jobs': jobs, 'modules': {}, 'promotion_status': 'not_performed',
              'execution_order': [job['group'] for job in jobs],
              'scheduling': 'Same-round paired runs, sequential with alternating order and identical CPU allocation.'}
    control.record['rounds'].append(record)
    control.record['planned_pairs'][number - 1].update(status='prepared', **{
        job['group']: job['student_run'] for job in jobs})
    control.save()
    collect_pair(control, record)
    return record


def collect_pair(control, record):
    sides = {}
    for job in record['jobs']:
        student, evaluation = Path(job['student_run']), Path(job['evaluation_directory'])
        feedback = rsi.read(evaluation / 'feedback.json', None)
        sides[job['group']] = {'job': job, 'student_result': rsi.read(student / 'result.json', None),
            'evaluation_feedback': str(evaluation / 'feedback.json') if feedback else None,
            'feedback': feedback, 'metrics': metrics(feedback),
            'costs': {'student': rsi.read(student / 'costs.json', None),
                      'evaluation': rsi.read(evaluation / 'costs.json', None)}}
    differences = {}
    for name, fixed in sides['fixed']['metrics'].items():
        adaptive = sides['adaptive']['metrics'][name]
        differences[name] = {'fixed': fixed, 'adaptive': adaptive,
            'adaptive_minus_fixed': adaptive - fixed if fixed is not None and adaptive is not None else None}
    result = {'round': record['round'], 'student_model': control.config.get('student_model', 'gpt-6.1-terra'),
              'status': record['status'], 'sides': sides,
              'differences': differences, 'execution_order': record['execution_order'],
              'limits': 'All attempts retained. Missing metrics remain null. Checkpoint selection is the student judgment, not independent proof of best quality. Development only.'}
    write(STUDY / f"rounds/H{record['round']:02d}/pair.json", result)
    return result


def solve(number):
    control = controller()
    record = prepare_pair(control, number)
    record.update(status='started')
    planned = control.record['planned_pairs'][number - 1]
    planned['status'] = 'started'
    control.save()
    try:
        for job in record['jobs']:
            control.record.setdefault('execution_sessions', []).append(job['student_run'])
            control.save()
            control.finish_job(job)
            collect_pair(control, record)
            control.save()
        record.update(status='completed', phase='paired_evaluation_completed')
        planned['status'] = 'completed'
        control.record['status'] = 'pair_evaluated'
    except BaseException as error:
        record.update(status='stopped', error={'type': type(error).__name__, 'message': str(error)})
        planned['status'] = 'stopped'
        control.record['status'] = 'stopped'
        raise
    finally:
        collect_pair(control, record)
        control.observe()
        control.save()


def review(number):
    control = controller()
    root = STUDY / f'rounds/H{number:02d}'
    if control.record['planned_pairs'][number - 1]['status'] != 'completed':
        raise ValueError('Review follows both group attempts and evaluations.')
    record = next(row for row in control.record['rounds'] if row['round'] == number)
    job = next(row for row in record['jobs'] if row['group'] == 'adaptive')
    student, evaluation = Path(job['student_run']), Path(job['evaluation_directory'])
    version = rsi.read(root / 'hint_version.json')
    reference = control.config['tasks']['development'][0]['reference_image']
    copies = [(reference, 'reference.png'), (version['compact_hint'], 'hint_compact.md'),
              (control.record['full_hint'], 'hint_full.md'), (evaluation / 'feedback.json', 'feedback.json')]
    workflow = student / 'capture/round_workflow.json'
    if workflow.is_file():
        copies.append((workflow, 'round_workflow.json'))
    images = [{'path': '/research/reference.png', 'label': 'Reference RGB'}]
    if (student / 'workspace/final.png').exists():
        copies.append((student / 'workspace/final.png', 'current.png'))
        images.append({'path': '/research/current.png', 'label': 'Current Student reconstruction'})
    output = stage(control, root / 'review', 'review', {
        'round': number, 'reference_image': '/research/reference.png', 'current_render': '/research/current.png',
        'full_hint': '/research/hint_full.md', 'current_hint': '/research/hint_compact.md',
        'independent_feedback': '/research/feedback.json', 'student_run': [str(student)],
        'execution_and_evaluation_index': '/research/evidence_index.json',
        'shared_round_requirements': (SOURCE / 'configs/round_workflow.txt').read_text(),
        'within_round_execution': '/research/round_workflow.json' if workflow.is_file() else None,
        'output': '/app/result.json', 'purpose': 'Revise language guidance using actual task defects and adoption evidence.'},
        rsi.run_evidence(student, [evaluation] + [Path(path) for path in job.get('prior_evaluation_directories', [])]),
        gt=True, images=images, copies=copies)
    result = rsi.read(output / 'result.json')
    if not isinstance(result, dict) or 'corrective_hint' not in result:
        raise RuntimeError('No corrective review delivered; preserve all actual results.')
    control.record['reviews'].append(str(output / 'result.json'))
    control.record['status'] = 'review_available'
    control.save()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['prepare', 'compress', 'solve', 'review', 'collect'])
    parser.add_argument('--round', dest='number', type=int, default=1)
    parser.add_argument('--directory', type=Path, help='New experiment output directory.')
    parser.add_argument('--input', type=Path)
    args = parser.parse_args()
    if args.directory:
        HERE = args.directory.resolve()
        STUDY = HERE / 'study'
    def stopped(number, frame):
        raise SystemExit(128 + number)
    signal.signal(signal.SIGTERM, stopped)
    if args.stage == 'prepare':
        prepare(args.input)
    elif args.stage == 'collect':
        control = controller()
        record = next(row for row in control.record['rounds'] if row['round'] == args.number)
        collect_pair(control, record)
    else:
        {'compress': compress, 'solve': solve, 'review': review}[args.stage](args.number)
