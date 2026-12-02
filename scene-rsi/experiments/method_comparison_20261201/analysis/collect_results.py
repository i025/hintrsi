"""Collect actual method-comparison records without changing attempts or judgments."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'runtime/harness'), str(ROOT / 'runtime/analysis')]
from global_budget import GlobalBudget, rows
from run_candidate_validation import metrics

READ_ERRORS = []


def read(path, default=None):
    path = Path(path)
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError as error:
        READ_ERRORS.append({'path': str(path), 'error': str(error), 'meaning': 'record_unreadable_at_collection'})
        return default


def existing(path):
    return str(path) if path.is_file() else None


def round_activity(student, workflow):
    if workflow is None:
        return None
    checkpoints = workflow.get('checkpoints', [])
    observations = workflow.get('observations', [])
    revisions = []
    for before, after in zip(checkpoints, checkpoints[1:]):
        first = student / before['workspace'].lstrip('/') / 'build.py'
        second = student / after['workspace'].lstrip('/') / 'build.py'
        command = read(student / after['command'].lstrip('/'), {})
        started = command.get('started_at')
        reads = [row for row in observations if row.get('checkpoint_id') == before['id']]
        observed = any(row.get('at') is not None and started is not None and row['at'] < started
                       for row in reads)
        changed = first.read_bytes() != second.read_bytes() if first.is_file() and second.is_file() else None
        revisions.append({'before': before['id'], 'after': after['id'],
            'source_changed': changed, 'prior_render_read_before_execution': observed if started is not None else None,
            'observed_source_revision': changed and observed if changed is not None and started is not None else None})
    known = sum(row['observed_source_revision'] is True for row in revisions)
    unknown = sum(row['observed_source_revision'] is None for row in revisions)
    selected = (workflow.get('selection') or {}).get('checkpoint_id')
    return {'successful_render_checkpoints': len(checkpoints), 'checkpoint_read_events': len(observations),
        'raw_revision_link_count': len(workflow.get('revision_links', [])),
        'sequential_observed_source_revisions': known if not unknown else None,
        'known_sequential_observed_source_revisions': known, 'unknown_adjacent_pairs': unknown,
        'adjacent_execution_pairs': revisions, 'selected_checkpoint_id': selected,
        'selected_latest_checkpoint': selected == checkpoints[-1]['id'] if selected and checkpoints else None,
        'meaning': 'Adjacent successful saved render executions with changed build.py and an earlier Read of the preceding render. Pairwise workflow links are not modification counts. Initial construction, pre-first-render edits, failed attempts, and other source files are not counted here; no semantic or quality claim.'}


def session(path):
    path = Path(path)
    state = read(path / 'status.json', {})
    requests_path, usage_path = path / 'bridge/model_requests.jsonl', path / 'bridge/token_usage.jsonl'
    requests, usage = rows(requests_path), rows(usage_path)
    reported = {row['request_id'] for row in usage}
    tokens = sum(row['usage'].get('input_tokens', 0) + row['usage'].get('output_tokens', 0) for row in usage)
    return {'directory': str(path), 'status': state.get('status'), 'sdk_status': state.get('sdk_status'),
        'requested_model': state.get('requested_model', state.get('model')),
        'backend_reported_model': state.get('backend_reported_model'), 'effort': state.get('reasoning_effort'),
        'request_models': sorted({row['cli_requested_model'] for row in requests if row.get('cli_requested_model')}),
        'calls': len(requests) if requests_path.is_file() else None,
        'reported_tokens': tokens if usage_path.is_file() else None,
        'requests_without_usage': [row['request_id'] for row in requests if row['request_id'] not in reported]
                                  if requests_path.is_file() else None,
        'student_seconds': state.get('student_seconds'), 'total_seconds': state.get('total_seconds'),
        'started_at': state.get('started_at'), 'finished_at': state.get('finished_at'),
        'stop_reason': state.get('stop_reason'), 'exit_code': state.get('exit_code'),
        'child_user_cpu_seconds': state.get('child_user_cpu_seconds'),
        'child_system_cpu_seconds': state.get('child_system_cpu_seconds'),
        'peak_sampled_rss_sum_mib': state.get('peak_sampled_rss_sum_mib'),
        'owned_processes_stopped': state.get('owned_processes_stopped'),
        'request_log': existing(requests_path), 'usage_log': existing(usage_path),
        'status_record': existing(path / 'status.json'), 'execution_error': read(path / 'execution_error.json'),
        'saved_costs': read(path / 'costs.json')}


def evaluation(path, current):
    path = Path(path)
    feedback = read(path / 'feedback.json', {})
    continuation = read(path / 'continuation.json', {})
    visual = Path(continuation.get('visual_reused_from', path / 'visual'))
    human = feedback.get('human_review') or {}
    human_result = human.get('result') or {}
    return {'directory': str(path), 'current_for_job': str(path) == str(current),
        'record': read(path / 'evaluation.json'), 'feedback': existing(path / 'feedback.json'),
        'metrics': metrics(feedback), 'technical': feedback.get('technical'),
        'visual': feedback.get('visual'), 'human_review_status': human.get('status'),
        'human_defects': human_result.get('main_defects'),
        'human_review_record': existing(path / 'human_review/review/integration_result.json'),
        'human_evidence_index': human.get('evidence_index'),
        'assistant_visual_review': existing(path / 'assistant_visual_review.json'),
        'assistant_visual_judgment': read(path / 'assistant_visual_review.json'),
        'student_evidence': feedback.get('student_evidence'), 'evaluator_evidence': feedback.get('evaluator_evidence'),
        'costs': read(path / 'costs.json'), 'feedback_costs': feedback.get('costs'),
        'continuation': continuation or None,
        'rgb_session': session(visual / 'session'),
        'human_session': session(path / 'human_review/review/runtime')}


def collect(root=ROOT):
    READ_ERRORS.clear()
    root = Path(root).resolve()
    runs, research, arms, session_paths = [], [], [], set()
    for arm in ['terra', 'astra', 'sol']:
        study = root / arm / 'study'
        state, config = read(study / 'study.json', {}), read(study / 'configuration.json', {})
        comparison = read(study / 'comparison.json', {})
        actual_jobs = {name: value.get('job', {}) for name, value in comparison.get('jobs', {}).items()}
        actual_jobs.update(state.get('jobs', {}))
        plans = {row['id']: row for row in state.get('planned_jobs', [])}
        names = list(dict.fromkeys(list(plans) + list(actual_jobs) +
                     [path.name for path in sorted((study / 'runs').glob('*')) if path.is_dir()]))
        arms.append({'arm': arm, 'student_model': config.get('student_model'),
            'study_record': existing(study / 'study.json'), 'configuration': existing(study / 'configuration.json'),
            'comparison_record': existing(study / 'comparison.json'), 'planned_jobs': state.get('planned_jobs'),
            'comparisons': state.get('comparisons'), 'controller_costs': read(study / 'costs.json')})
        session_paths.update(state.get('execution_sessions', []))
        for label in names:
            job = actual_jobs.get(label, {})
            student = Path(job.get('student_run', study / 'runs' / label / 'student'))
            current = Path(job.get('evaluation_directory', study / 'runs' / label / 'evaluation'))
            source = read(student / 'input.json', {})
            run_record, result = read(student / 'run.json', {}), read(student / 'result.json', {})
            workflow = read(student / 'capture/round_workflow.json')
            paths = list(dict.fromkeys([str(current)] + job.get('prior_evaluation_directories', []) +
                         [str(path) for path in sorted(current.parent.glob('evaluation*')) if path.is_dir()]))
            evaluations = [evaluation(path, current) for path in paths if Path(path).is_dir()]
            for value in evaluations:
                session_paths.update([value['rgb_session']['directory'], value['human_session']['directory']])
            session_paths.add(str(student))
            student_attempts = []
            for path in dict.fromkeys([str(student)] + job.get('prior_student_runs', [])):
                attempt = Path(path)
                prior_result = read(attempt / 'result.json', {})
                session_paths.add(path)
                student_attempts.append({'directory': path, 'current_for_job': path == str(student),
                    'execution': session(attempt), 'sdk_status': prior_result.get('sdk_status'),
                    'delivery': prior_result.get('delivery'), 'input_configuration': existing(attempt / 'input.json'),
                    'trajectory': existing(attempt / 'capture/trajs.json'),
                    'continuation': read(attempt / 'continuation.json')})
            active = next((value for value in evaluations if value['current_for_job']), {})
            group = job.get('group', label[:1])
            runs.append({'arm': arm, 'run_id': label, 'group': group, 'round': job.get('round', int(label[1:])),
                'planned': plans.get(label), 'job': job or None, 'student_directory': str(student),
                'execution': session(student), 'sdk_status': result.get('sdk_status'),
                'student_attempts': student_attempts,
                'delivery': result.get('delivery'), 'camera_render_check': result.get('camera_render_check'),
                'workflow': workflow, 'round_activity': round_activity(student, workflow),
                'files': {name: existing(student / 'workspace' / name)
                    for name in ['build.py', 'scene.blend', 'final.png']},
                'reference_image': existing(student / 'inputs/reference.png'),
                'trajectory': existing(student / 'capture/trajs.json'),
                'lineage': {'group_role': {'B': 'separate_shared_development_seed', 'F': 'feedback_free_fixed_group',
                    'N': 'checkpoint_revision', 'H': 'fresh_language_hint_reconstruction'}.get(group),
                    'actual_checkpoint_source': source.get('checkpoint', run_record.get('checkpoint_source')),
                    'runtime_checkpoint': str(student / 'checkpoint') if (student / 'checkpoint').is_dir() else None,
                    'library_source': run_record.get('library_source'), 'runtime_library': run_record.get('runtime_library'),
                    'hint_source': run_record.get('hint_source'), 'hint_injection': run_record.get('hint_injection'),
                    'state_carried_over': job.get('state_carried_over'),
                    'input_configuration': existing(student / 'input.json'),
                    'study_method_version': state.get('method_version'),
                    'run_implementation_version': source.get('implementation_version')},
                'current_evaluation': str(current) if current.is_dir() else None,
                'metrics': active.get('metrics', metrics(None)), 'human_defects': active.get('human_defects'),
                'assistant_visual_review': active.get('assistant_visual_review'),
                'evaluations': evaluations, 'errors': job.get('errors'),
                'actual_quality_success': None})
        stages = state.get('research_stages', {})
        stage_names = list(dict.fromkeys(list(stages) + [path.name for path in sorted((study / 'research').glob('*')) if path.is_dir()]))
        for name in stage_names:
            record = stages.get(name, {})
            path = Path(record.get('directory', study / 'research' / name))
            inputs, manifest = read(path / 'input.json', {}), read(path / 'inputs/research.json', {})
            session_paths.add(str(path / 'session'))
            research.append({'arm': arm, 'name': name, 'stage_record': record or None, 'directory': str(path),
                'research_record': existing(path / 'research.json'), 'output': existing(path / 'session/workspace/result.json'),
                'research_status': read(path / 'research.json'), 'execution': session(path / 'session'),
                'input_manifest': existing(path / 'inputs/research.json'), 'invocation': existing(path / 'inputs/invocation.json'),
                'evidence_index': existing(path / 'inputs/evidence_index.json'), 'source_scope': inputs.get('source_scope'),
                'source_run_id': manifest.get('source_run_id'), 'history': manifest.get('history', manifest.get('previous_reviews')),
                'all_previous_reviews': manifest.get('all_previous_reviews'), 'gt_authorized': inputs.get('gt_authorized'),
                'hint_boundary_review': read(path / 'hint_boundary_review.json'),
                'hint_files': [str(file) for file in [path / 'session/workspace/hint.md',
                    path / 'session/workspace/hint_compact.md'] if file.is_file()]})
    ledgers = []
    for path in [root / 'shared-budget.json', root / 'preflight/sol-budget.json',
                 root / 'preflight/continuation-20261202-availability/budget.json']:
        value = read(path)
        if value is not None:
            ledgers.append({'path': str(path), 'observed': GlobalBudget._observe(value)})
            session_paths.update(value.get('sessions', {}))
    sessions = [session(path) for path in sorted(session_paths)
                if (Path(path) / 'status.json').is_file() or (Path(path) / 'bridge/model_requests.jsonl').is_file()]
    output = {'collected_at_utc': datetime.now(timezone.utc).isoformat(), 'scope': 'same_scene_whole_method_development',
        'deadline': read(root / 'deadline.json'), 'arms': arms, 'runs': runs, 'research_stages': research,
        'usage': {'ledgers': ledgers, 'sessions': sessions,
            'known_logged_requests': sum(row['calls'] or 0 for row in sessions),
            'reported_tokens': sum(row['reported_tokens'] or 0 for row in sessions),
            'requests_without_usage': sum(len(row['requests_without_usage'] or []) for row in sessions),
            'sessions_without_request_log': sum(row['calls'] is None for row in sessions),
            'sessions_without_usage_log': sum(row['reported_tokens'] is None for row in sessions),
            'actual_billing_usd': None}, 'read_errors': list(READ_ERRORS),
        'limits': ['SDK completion, delivery presence, technical reproduction and visual quality are separate records.',
            'RGB values and human-aligned evaluator feedback are provisional model judgments, not human preferences.',
            'Assistant visual reviews are assistant judgments, not new human annotations.',
            'No ranking, winner, quality-success assignment, promotion, or semantic conclusion is computed.',
            'Absent/unreadable records and not-yet-executed metrics remain null; planned attempts remain visible.',
            'All prior evaluation attempts and their costs remain listed. Reused technical results are not new executions.',
            'Unique session paths prevent duplicate ledger counting. Reported tokens are input plus output, excluding unknown usage.',
            'Cached input and reasoning output are subsets. Live records are a collection-time snapshot, not a completed-batch claim.',
            'Provider compute, controller chat cost and actual subscription charges are unknown.']}
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'results.json')
    args = parser.parse_args()
    output = collect()
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'runs_recorded': len(output['runs']), 'research_stages': len(output['research_stages']),
        'known_logged_requests': output['usage']['known_logged_requests'],
        'reported_tokens': output['usage']['reported_tokens'], 'read_errors': output['read_errors']}, indent=2))
