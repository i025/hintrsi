"""Small checkpoint-revision versus fresh language-Hint study on the existing SDK."""
import argparse
import copy
import datetime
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
from global_budget import GlobalBudget
from run_capability_acquisition import copy_tree, write
from run_candidate_validation import metrics

MODELS = {'terra': 'gpt-6.1-terra', 'astra': 'gpt-6-astra', 'sol': 'gpt-6.1-sol'}
IMPLEMENTATION_VERSION = 'V018'


def deadline():
    limit = datetime.datetime.fromisoformat(rsi.read(HERE / 'deadline.json')['deadline_utc'].replace('Z', '+00:00'))
    if datetime.datetime.now(datetime.timezone.utc) >= limit:
        raise SystemExit('The prespecified wall-clock deadline has been reached.')


def prepare():
    """Freeze inputs before any outcome; one separate development seed per model."""
    template = rsi.read(HERE.parent / 'scene-rsi-code-hint-04/terra/prepared-input.json')
    GlobalBudget(HERE / 'shared-budget.json', calls=1500, tokens=24000000,
                 reserved_calls=0, reserved_tokens=0)
    for index, (arm, model) in enumerate(MODELS.items()):
        directory = HERE / arm
        directory.mkdir()
        config = copy.deepcopy(template)
        config.update(output_directory=str(directory / 'study'), initial_library=str(HERE / 'inputs/K0'),
            student_model=model, shared_budget=str(HERE / 'shared-budget.json'), implementation_version='V011',
            study_scope='Same-scene development comparison of complete guidance methods; not an isolated mechanism effect or held-out generalization.',
            research_focus='Investigate actual editable reconstruction defects and supported useful experience under the fixed RGB-initialized official camera. User preference is not represented by the RGB model score. Assistant visual reviews are identified separately from human annotations. No capability generation, selection or promotion is performed.')
        config['development_gt'] = [str(HERE / 'inputs/development_gt' / name) for name in
            ['scene.blend', 'GT.json', 'objects_in_view.json', 'metadata.json', 'instance_segmentation.png']]
        config['human_review']['library'] = str(HERE / 'inputs/Jstar')
        cpus = list(range(2 + index * 4, 6 + index * 4))
        port = 40000 + index * 100
        config['budgets']['student'].update(cpus=cpus, port=port + 1)
        config['budgets']['evaluation']['budget'].update(cpus=cpus, visual_port=port + 2)
        config['human_review']['budget'].update(cpu_affinity=cpus, port=port + 3)
        for offset, budget in enumerate(config['budgets']['roles'].values(), 10):
            budget.update(cpus=cpus, port=port + offset)
        config['budgets']['roles']['teacher'].update(seconds=900, calls=10)
        config['budgets']['total'].update(wall_seconds=19800, model_calls=500,
            reported_tokens=8000000, child_cpu_seconds=200000)
        task = config['tasks']['development'][0]
        for key in ['reference_source', 'checkpoint_source', 'frozen_view_source']:
            task.pop(key, None)
        task.update(reference_image=str(HERE / 'inputs/reference.png'),
            checkpoint=str(HERE / 'inputs/initialization'), frozen_view=str(HERE / 'inputs/formal-view.json'))
        config['tasks']['selection'] = [copy.deepcopy(task)]
        config['limits']['rounds'] = 2
        config['hint_protocol'].update(max_rounds=2, first_round=1)
        write(directory / 'input.json', config)
        rsi.prepare(directory / 'input.json')
        study = directory / 'study'
        copy_tree(SOURCE / 'human_aligned_evaluator', study / 'source_snapshot/human_aligned_evaluator')
        copy_tree(HERE / 'prompts', study / 'source_snapshot/method_prompts')
        shutil.copy2(__file__, study / 'source_snapshot/run_comparison.py')
        record = rsi.read(study / 'study.json')
        record.update(method_version='V011', jobs={}, research_stages={},
            planned_jobs=[{'id': name, 'status': 'not_started'} for name in
                ['B00', 'F01', 'N01', 'H01', 'F02', 'N02', 'H02']],
            comparisons=[{'round': n, 'groups': ['F', 'N', 'H'], 'status': 'not_started'} for n in [1, 2]])
        write(study / 'study.json', record)


def controller(arm):
    deadline()
    os.environ['SCENE_RSI_GLOBAL_BUDGET'] = str(HERE / 'shared-budget.json')
    os.environ['SCENE_RSI_BUDGET_CONDITION'] = arm + '_method_comparison'
    os.environ['SCENE_RSI_BUDGET_PURPOSE'] = 'development'
    return ComparisonController(HERE / arm / 'study')


class ComparisonController(rsi.Controller):
    def monitor(self, force_global=False):
        deadline()
        return super().monitor(force_global=force_global)


def stage(control, name, prompt_name, inputs, evidence, gt=False, copies=(), images=()):
    root = control.directory / 'research' / name
    role = 'summary' if prompt_name == 'compression' else 'gaps' if prompt_name == 'gaps' else 'teacher'
    budget = control.config['budgets']['roles'][role]
    prompt_file = control.directory / 'source_snapshot/method_prompts' / (prompt_name + '.txt')
    if inputs.get('round', 0) >= 3 and prompt_name in ('compression', 'direct_teacher'):
        prompt_file = HERE / 'versions/V019/prompts' / (prompt_name + '.txt')
    config = {'role': role, 'model': 'gpt-6-astra', 'reasoning_effort': 'medium',
        'prompt_source': str(prompt_file),
        'implementation_version': IMPLEMENTATION_VERSION,
        'library': None if role == 'summary' else control.record['current_library'],
        'budget': budget, 'inputs': inputs, 'evidence': list(dict.fromkeys(map(str, evidence))),
        'development_gt': control.config['development_gt'] if gt else [], 'gt_authorized': gt,
        'source_scope': {'purpose': prompt_name, 'GT_granted': gt,
            'other_method_outputs_visible': False, 'fixed_group_feedback_visible': False}}
    research.prepare(root, config)
    for source, destination in copies:
        target = root / 'inputs' / destination
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    session = rsi.read(root / 'session/inputs/session.json')
    session['initial_images'] = list(images)
    write(root / 'session/inputs/session.json', session)
    write(root / 'session/inputs/images.json', images)
    prompt = prompt_file.read_text() + ('\nThe execution budget is ' + str(budget['seconds']) +
        ' seconds and at most ' + str(budget['calls']) + ' model requests. Do not run hash/checksum verification.\n')
    (root / 'session/inputs/prompt.txt').write_text(prompt)
    invocation = rsi.read(root / 'inputs/invocation.json')
    invocation.update(prompt=prompt, session=session, prompt_source=str(prompt_file))
    write(root / 'inputs/invocation.json', invocation)
    control.record['research_stages'][name] = {'status': 'started', 'directory': str(root), 'kind': prompt_name,
        'prompt_source': str(prompt_file)}
    control.record.setdefault('execution_sessions', []).append(str(root / 'session'))
    control.save()
    try:
        control.launch(name, [sys.executable, '-B', str(SOURCE / 'harness/run_research_agent.py'),
            'run', '--directory', str(root)], budget['calls'], budget['seconds'])
        control.record['research_stages'][name]['status'] = 'finished'
    except BaseException as error:
        control.record['research_stages'][name].update(status='failed_or_stopped', error=str(error))
        raise
    finally:
        control.observe()
        control.save()
    return root / 'session/workspace'


def source_bundle(control, label):
    job = control.record['jobs'][label]
    student, evaluation = Path(job['student_run']), Path(job['evaluation_directory'])
    feedback = evaluation / 'feedback.json'
    assistant = evaluation / 'assistant_visual_review.json'
    if not assistant.is_file():
        raise FileNotFoundError('Record the actual assistant visual review, including missing delivery, before teacher use.')
    copies = [(HERE / 'inputs/user_priorities.json', 'user_priorities.json'),
        (HERE / 'inputs/hint_full.md', 'hint_full.md'),
        (student / 'inputs/reference.png', 'reference.png'), (feedback, 'feedback.json'),
        (assistant, 'assistant_visual_review.json')]
    images = [{'path': '/research/reference.png', 'label': 'Reference RGB'}]
    if (student / 'workspace/final.png').is_file():
        copies.append((student / 'workspace/final.png', 'current.png'))
        images.append({'path': '/research/current.png', 'label': 'Actual current reconstruction'})
    if (student / 'capture/round_workflow.json').is_file():
        copies.append((student / 'capture/round_workflow.json', 'round_workflow.json'))
    inputs = {'source_run_id': label, 'student_run': str(student),
        'reference_image': '/research/reference.png', 'current_render': '/research/current.png',
        'independent_feedback': '/research/feedback.json', 'assistant_visual_review': '/research/assistant_visual_review.json',
        'user_priorities': '/research/user_priorities.json', 'full_hint': '/research/hint_full.md',
        'execution_and_evaluation_index': '/research/evidence_index.json',
        'within_round_execution': '/research/round_workflow.json',
        'shared_round_requirements': (SOURCE / 'configs/round_workflow.txt').read_text(),
        'trajectory_catalog': rsi.trajectory_catalog([str(student)], {str(student): [str(evaluation)]})}
    evaluations = [evaluation] + [Path(value) for value in job.get('prior_evaluation_directories', [])]
    return inputs, rsi.run_evidence(student, evaluations), copies, images


def history(control, kind, number):
    """Explicitly carry only this method's reviews and their source-to-guest indexes."""
    names = ['review-B00'] + ([f'review-H{i:02d}' for i in range(1, number)] if kind == 'H'
                             else [f'teacher-N{i:02d}' for i in range(1, number)])
    rows, evidence, copies = [], [], []
    for name in names:
        root = control.directory / 'research' / name
        result = root / 'session/workspace/result.json'
        if not result.is_file():
            raise FileNotFoundError('The preceding real research result is required: ' + str(result))
        config = rsi.read(root / 'input.json')
        evidence.extend(config['evidence'])
        copies += [(result, f'history/{name}.json'), (root / 'inputs/evidence_index.json', f'history/{name}-index.json')]
        aliases = []
        # /research names are local to a session, just like /evidence numbers.
        # Keep earlier image/feedback aliases distinct from this round's copies.
        for source in sorted((root / 'inputs').iterdir()):
            if not source.is_file() or source.name in ['invocation.json', 'evidence_index.json']:
                continue
            destination = f'history/{name}-inputs/{source.name}'
            copies.append((source, destination))
            aliases.append({'original_guest': '/research/' + source.name,
                'current_guest': '/research/' + destination, 'source': str(source)})
        rows.append({'record': f'/research/history/{name}.json',
            'original_index': f'/research/history/{name}-index.json',
            'research_input_aliases': aliases,
            'mapping_rule': 'Resolve an old guest path to its source using this original index, then map that source through the current /research/evidence_index.json. GT is never granted to compression.'})
    return rows, evidence, copies


def review(control, label):
    inputs, evidence, copies, images = source_bundle(control, label)
    number = int(label[1:])
    inputs.update(round=number, current_hint=None, output='/app/result.json')
    if label != 'B00':
        compact = control.directory / f'research/compress-H{number:02d}/session/workspace'
        copies += [(compact / 'hint_compact.md', 'hint_compact.md'), (compact / 'result.json', 'compression.json')]
        inputs.update(current_hint='/research/hint_compact.md', compression_record='/research/compression.json')
        rows, previous, saved = history(control, 'H', number)
        inputs['previous_reviews'] = rows
        evidence += previous
        copies += saved
    else:
        inputs['purpose'] = 'Shared separate development seed; there was no student Hint. Review actual work, not hypothetical guidance adoption.'
    return stage(control, 'review-' + label, 'review', inputs, evidence, True, copies, images)


def compress(control, number):
    rows, evidence, copies = history(control, 'H', number)
    copies += [(HERE / 'inputs/hint_full.md', 'hint_full.md'),
               (HERE / 'inputs/user_priorities.json', 'user_priorities.json')]
    inputs = {'round': number, 'full_hint': '/research/hint_full.md',
        'all_previous_reviews': [row['record'] for row in rows], 'review_evidence_mapping': rows,
        'user_priorities': '/research/user_priorities.json', 'maximum_words': 500,
        'student_visible_locations': {'capability_library': '/capabilities', 'capability_entry': '/capabilities/SKILL.md',
            'reference_image': '/app/reference.png', 'camera_only_scene': '/app/initial.blend',
            'deliverables': ['/app/build.py', '/app/scene.blend', '/app/final.png']},
        'output': '/app/hint_compact.md'}
    return stage(control, f'compress-H{number:02d}', 'compression', inputs, evidence, False, copies)


def direct(control, number, teacher=False, stage_name=None):
    previous = 'B00' if number == 1 else f'N{number - 1:02d}'
    inputs, evidence, copies, images = source_bundle(control, previous)
    rows, past, saved = history(control, 'N', number)
    inputs.update(round=number, history=rows, method='checkpoint_revision',
        student_budget=control.config['budgets']['student'], output='/app/result.json')
    evidence += past
    copies += saved
    if teacher:
        gap_stage = control.record['research_stages'].get(f'gaps-N{number:02d}', {})
        gaps = Path(gap_stage.get('continued_output') or control.directory / f'research/gaps-N{number:02d}/session/workspace/result.json')
        if not gaps.is_file():
            attempted = Path(gap_stage.get('continued_attempt') or control.directory / f'research/gaps-N{number:02d}')
            gaps = attempted / 'research.json'
            inputs['gap_output_status'] = 'missing_after_recorded_attempts'
            inputs['gap_record_kind'] = 'execution_record_without_research_findings'
            inputs['gap_note'] = 'The Gap attempt did not deliver findings. Its actual execution record is provided; investigate the authorized original feedback yourself or report insufficient evidence. Do not invent a Gap conclusion.'
        copies.append((gaps, 'gaps.json'))
        inputs['gaps'] = '/research/gaps.json'
    return stage(control, stage_name or ('teacher-' if teacher else 'gaps-') + f'N{number:02d}',
        'direct_teacher' if teacher else 'gaps', inputs, evidence, True, copies, images)


def student(control, label):
    number, group = int(label[1:]), label[0]
    task = control.config['tasks']['development'][0]
    root = control.directory / 'runs' / label
    config = {'run_id': label, 'output_directory': str(root / 'student'),
        'implementation_version': IMPLEMENTATION_VERSION,
        'reference_image': task['reference_image'], 'checkpoint': task['checkpoint'],
        'frozen_view': task['frozen_view'], 'initialization_instructions': task['initialization_instructions'],
        'capability_library': control.record['current_library'], 'budget': control.config['budgets']['student'],
        'model': control.config['student_model'], 'round_workflow': control.config['round_workflow']}
    if group in ['N', 'H']:
        name = ('teacher-N' if group == 'N' else 'compress-H') + f'{number:02d}'
        source = control.directory / 'research' / name
        boundary = rsi.read(source / 'hint_boundary_review.json', {})
        if boundary.get('allowed_for_student') is not True:
            raise ValueError('The actual Hint needs an information-boundary review before dispatch.')
        hint = source / 'session/workspace' / ('hint.md' if group == 'N' else 'hint_compact.md')
        if group == 'H' and len(hint.read_text().split()) > 500:
            raise ValueError('The compact Hint exceeds the frozen 500-word bound.')
        config.update(hint_file=str(hint), hint_injection='user' if group == 'N' else 'system')
    if group == 'N':
        previous = control.record['jobs']['B00' if number == 1 else f'N{number - 1:02d}']
        config.update(checkpoint=str(Path(previous['student_run']) / 'workspace'),
            initialization_instructions='This workspace contains your model branch\'s preceding actual reconstruction. Continue from its retained code, scene and render using your own workflow. You may revise objects, quantities inferred from RGB, geometry, layout, parts, pose, materials, textures and lighting. Preserve the official camera and formal render/color settings. Diagnostic views may inspect local structure without replacing the official view. No target GT is available. Do not run hash/checksum verification.')
    input_file = root / 'student-input.json'
    write(input_file, config)
    run_student.prepare(input_file)
    job = {'job_id': label, 'group': group, 'round': number, 'student_run': str(root / 'student'),
        'evaluation_directory': str(root / 'evaluation'), 'task_id': 'S01', 'reference_image': task['reference_image'],
        'status': 'prepared', 'errors': [], 'source_configuration': str(input_file),
        'seed_role': 'separate_shared_development_seed' if group == 'B' else None,
        'state_carried_over': group == 'N', 'fixed_feedback_not_used_for_learning': group == 'F'}
    control.record['jobs'][label] = job
    control.record.setdefault('execution_sessions', []).append(job['student_run'])
    planned = next(row for row in control.record['planned_jobs'] if row['id'] == label)
    planned['status'] = 'started'
    control.save()
    try:
        control.finish_job(job)
        planned['status'] = job['status']
    except BaseException as error:
        planned.update(status='stopped', error=str(error))
        raise
    finally:
        collect(control)
        control.observe()
        control.save()


def collect(control):
    jobs = {}
    for name, job in control.record['jobs'].items():
        student_path, evaluation = Path(job['student_run']), Path(job['evaluation_directory'])
        feedback = rsi.read(evaluation / 'feedback.json')
        jobs[name] = {'job': job, 'student': rsi.read(student_path / 'result.json'),
            'feedback': str(evaluation / 'feedback.json') if feedback else None,
            'metrics': metrics(feedback), 'assistant_visual_review': str(evaluation / 'assistant_visual_review.json'),
            'student_costs': rsi.read(student_path / 'costs.json'), 'evaluation_costs': rsi.read(evaluation / 'costs.json')}
    write(control.directory / 'comparison.json', {'student_model': control.config['student_model'],
        'jobs': jobs, 'planned_jobs': control.record['planned_jobs'],
        'scope': 'Same-scene, whole-method comparison. RGB metrics are not user preference. No candidate promotion.',
        'baseline_cost': 'B00 is separately charged initialization and learning evidence, not the feedback-free fixed group.'})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['prepare', 'student', 'review', 'compress', 'gaps', 'teacher', 'collect'])
    parser.add_argument('--arm', choices=list(MODELS))
    parser.add_argument('--label', default='B00')
    parser.add_argument('--round', type=int, default=1)
    args = parser.parse_args()
    def stopped(number, frame):
        raise SystemExit(128 + number)
    signal.signal(signal.SIGTERM, stopped)
    if args.stage == 'prepare':
        prepare()
    else:
        control = controller(args.arm)
        {'student': lambda: student(control, args.label), 'review': lambda: review(control, args.label),
         'compress': lambda: compress(control, args.round), 'gaps': lambda: direct(control, args.round),
         'teacher': lambda: direct(control, args.round, True), 'collect': lambda: collect(control)}[args.stage]()
