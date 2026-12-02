"""Collect an interrupted outer review after its existing SDK session completed.

This does not execute a model, Blender, or a new evaluation. The original model
feedback remains in runtime/workspace; validation reuses the frozen evaluator.
"""
import argparse
import copy
import json
import os
from pathlib import Path
import shutil
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'runtime/human_aligned_evaluator'))
from evaluator.runner import coverage_issues, lines, model_identifiers
from evaluator.schema import delivery_evidence, empty, validate
from evaluator.tools import load, write

VERSION = 'V016'
OUTPUTS = ['feedback.json', 'evidence_index.json', 'run_summary.json', 'report.md',
           'integration_result.json', 'tool_trace.jsonl', 'evidence', 'collection_recovery.json']


def process_check(session, state, proc_root=Path('/proc')):
    """Only inspect processes; never signal another process during collection."""
    matches = []
    for path in proc_root.glob('[0-9]*'):
        if int(path.name) == os.getpid():
            continue
        try:
            arguments = (path / 'cmdline').read_bytes().split(b'\0')
        except OSError:
            continue  # A process may finish during the read.
        if any(argument.decode(errors='replace').startswith(str(session)) for argument in arguments):
            matches.append(int(path.name))
    saved_pid_exists = (proc_root / str(state['student_pid'])).exists()
    result = {'checked_at': time.time(), 'saved_student_pid': state['student_pid'],
              'saved_student_pid_exists': saved_pid_exists, 'matching_session_processes': matches}
    if matches or saved_pid_exists:
        raise RuntimeError('The recorded session has not been confirmed stopped: ' + json.dumps(result))
    return result


def prepare_collection(configuration, proc_root=Path('/proc')):
    config = load(configuration)
    out = Path(config['output_directory']).resolve()
    session, workspace = out / 'runtime', out / 'runtime/workspace'
    state = load(session / 'status.json')
    if state['status'] != 'completed' or state['exit_code'] != 0 or not state['owned_processes_stopped']:
        raise RuntimeError('Only an already completed and stopped SDK session can be collected.')
    trusted = session / 'capture/trusted_tool_trace.jsonl'
    if not trusted.is_file():
        raise FileNotFoundError(trusted)
    processes = process_check(session, state, proc_root)
    cfg = load(ROOT / 'runtime/human_aligned_evaluator/configs/default.json')
    cfg.update(config['budget'], blind_capability_version=True, integration={'enabled': True})
    manifest = load(out / 'inputs/J/manifest.json')
    model_id, model_version, _ = model_identifiers(cfg, out.name, manifest)
    session_config = load(out / 'session_config.json')
    evidence = []
    for image, ident, kind in zip(session_config['initial_images'], ['REF', 'BASE'],
                                 ['reference_image', 'current_student_baseline']):
        item = {'id': ident, 'kind': kind, 'files': [str(Path(image['path']).relative_to('/app'))],
                'diagnostic_image': False}
        if ident == 'BASE':
            item['provided_optional_render'] = True
        evidence.append(item)
    records, objects = lines(trusted), set()
    for record in records:
        evidence.append({'id': record['id'], 'kind': record['operation'], 'files': record['files'],
                         'diagnostic_image': record['diagnostic_image'], 'status': record['status'], 'result': record['result']})
        if record['operation'] == 'inspect_scene' and record['status'] == 'ok':
            objects.update('O' + str(i).zfill(4) for i in range(1, record['result']['total_objects'] + 1))
            objects.update('I' + str(i).zfill(4) for i in range(1, record['result']['total_instances'] + 1))
    requests = lines(session / 'bridge/model_requests.jsonl')
    responses = lines(session / 'bridge/model_responses.jsonl')
    usage = lines(session / 'bridge/token_usage.jsonl')
    delivery_evidence(requests, responses, evidence, workspace)
    feedback = load(workspace / 'feedback.json')
    problems = validate(feedback, evidence, workspace, objects)
    if feedback.get('capability_version') != model_version:
        problems.append('Evaluator reported a different capability version')
    if feedback.get('evaluation_id') != model_id:
        problems.append('Evaluator reported a different evaluation ID')
    feedback['capability_version'], feedback['evaluation_id'] = manifest['capability_version'], out.name
    if problems:
        feedback = empty(out.name, manifest['capability_version'], 'failed', '; '.join(problems))
    issues = coverage_issues(records, evidence, True)
    if feedback['status'] != 'failed' and issues:
        feedback['status'] = 'partial'
        feedback['uncertainties'].extend(issues)
    student, library = Path(config['student_run']), Path(config['library'])
    snapshot = out / 'inputs/J'
    input_check = {
        'student_original_equals_readonly_snapshot': (student / 'workspace/scene.blend').read_bytes() == (out / 'inputs/student/student.blend').read_bytes(),
        'capability_original_equals_snapshot': all((library / p.relative_to(snapshot)).read_bytes() == p.read_bytes()
                                                 for p in snapshot.rglob('*') if p.is_file())}
    if not all(input_check.values()):
        feedback['status'] = 'failed'
        feedback['uncertainties'].append('An original input changed relative to its read-only snapshot')
    context = load(session / 'inputs/evaluator_context.json')
    started = context['deadline'] - cfg['seconds']
    recovery = {'kind': 'offline_collection_after_outer_interruption', 'implementation_version': VERSION,
        'configuration': str(Path(configuration).resolve()), 'collected_at': time.time(),
        'original_feedback': str(workspace / 'feedback.json'), 'raw_feedback_modified': False,
        'new_model_calls': 0, 'new_blender_executions': 0, 'reevaluation': False,
        'process_check': processes, 'trusted_tool_trace': str(trusted),
        'runtime_finished_at': state['finished_at'],
        'timing_note': 'Execution elapsed time ends at recorded SDK completion; offline collection and interruption wait are separate.',
        'core_runtime_modified': False, 'validation_functions': ['delivery_evidence', 'validate', 'coverage_issues']}
    summary = {'evaluation_id': out.name, 'evaluator_version': '0.1.0', 'model': cfg['model'],
        'reasoning_effort': cfg['reasoning_effort'], 'agent_loop': 'Claude Agent SDK',
        'model_backend': 'Original Codex CLI Bridge', 'started_at': started, 'budget': cfg, 'pipeline_enabled': True,
        'input_scope': ['reference image', 'current Student blend', 'optional current Student render', 'frozen generic J'],
        'forbidden_inputs_mounted': False, 'student_source_provided': False, 'input_scene_saved': False,
        'human_alignment_validation': 'provisional', 'status': feedback['status'],
        'capability_version': manifest['capability_version'], 'capability_status': manifest['status'],
        'finished_at': state['finished_at'], 'elapsed_seconds': state['finished_at'] - started,
        'model_requests': len(requests), 'model_responses': len(responses),
        'known_token_usage': {key: sum(x.get('usage', {}).get(key, 0) for x in usage)
                              for key in ['input_tokens', 'output_tokens', 'cached_input_tokens', 'reasoning_output_tokens']},
        'usage_missing_requests': max(0, len(requests) - len(usage)), 'usage_is_lower_bound': len(usage) < len(requests),
        'currency_cost': None, 'trusted_tool_records': True, 'tool_calls': len(records),
        'diagnostic_views': sum(r['diagnostic_image'] for r in records),
        'baseline_views': sum(r.get('baseline', False) for r in records),
        'input_preservation': input_check, 'validation_errors': problems, 'supervisor_state': state,
        'known_limitations': [
            'J remains provisional/development-derived; engineering acceptance is not human-alignment validation.',
            'Single-image hidden target geometry and absolute target dimensions unknown. Bounding measurements are approximate where stated.',
            'External resources not explicitly supplied or packed remain unavailable; no historical directory is mounted.'],
        'collection_recovery': recovery}
    integration = {'status': feedback['status'], 'result': feedback,
        'delivery': {'reference': (student / 'inputs/reference.png').is_file(),
                     'scene': (student / 'workspace/scene.blend').is_file(), 'final_render': (student / 'workspace/final.png').is_file()},
        'evidence_index': str(out / 'evidence_index.json'), 'run_summary': str(out / 'run_summary.json'),
        'review_family': config['review_family'], 'actual_library': str(library.resolve()),
        'score_mapping': None, 'preference_mapping': None,
        'note': 'Independent single-image evaluator observations, not human labels or a validated preference score.',
        'collection_recovery': recovery}
    return out, feedback, evidence, summary, integration


def collect(configuration, study_file, label):
    out, feedback, evidence, summary, integration = prepare_collection(configuration)
    for name in OUTPUTS:
        if (out / name).exists():
            raise FileExistsError('Existing collected output is preserved: ' + str(out / name))
    evaluation_feedback = out.parents[1] / 'feedback.json'
    evaluation = load(evaluation_feedback)
    if 'human_review' in evaluation:
        raise ValueError('An attached human review already exists; it is not replaced.')
    study_file = Path(study_file).resolve()
    study = load(study_file)
    job = study['jobs'][label]
    if Path(job['evaluation_directory']).resolve() != out.parents[1]:
        raise ValueError('The requested study job does not own this evaluation.')
    planned = next(row for row in study['planned_jobs'] if row['id'] == label)
    before = {'job': copy.deepcopy(job), 'planned': copy.deepcopy(planned)}
    backup = ROOT / 'versions' / VERSION / 'recoveries' / (study_file.parent.parent.name + '-' + label)
    backup.mkdir(parents=True, exist_ok=False)
    shutil.copy2(evaluation_feedback, backup / 'evaluation-feedback.before.json')
    shutil.copy2(study_file, backup / 'study.before.json')
    recovery = summary['collection_recovery']
    recovery['previous_job_state'] = before
    recovery['backup_directory'] = str(backup)
    workspace = out / 'runtime/workspace'
    shutil.copytree(workspace / 'evidence', out / 'evidence')
    shutil.copy2(workspace / 'tool_trace.jsonl', out / 'tool_trace.jsonl')
    write(out / 'feedback.json', feedback)
    write(out / 'evidence_index.json', evidence)
    write(out / 'run_summary.json', summary)
    write(out / 'integration_result.json', integration)
    report = '# Evaluation ' + out.name + '\n\nExecution: ' + feedback['status'] + '; J: ' + summary['capability_version'] + ' (provisional). No overall aesthetic score.\n\n'
    for key in ['main_defects', 'additional_observations', 'technical_findings']:
        report += '## ' + key + '\n\n'
        for defect in feedback[key]:
            report += f"- {defect['id']}: {defect['problem']}\n  Scope: {defect['visibility_scope']}; severity: {defect['severity']}; suggested priority: {defect['priority']}; confidence: {defect['confidence']}. Evidence: {', '.join(defect['evidence_ids'])}. {defect['uncertainty']}\n"
    report += '\n## Uncertainties\n\n' + '\n'.join('- ' + item for item in feedback['uncertainties'])
    report += '\n\nOffline collection after outer interruption; no re-evaluation or new model calls. Original feedback preserved in runtime/workspace/feedback.json.\n'
    (out / 'report.md').write_text(report)
    write(out / 'collection_recovery.json', recovery)
    evaluation['human_review'] = integration
    write(evaluation_feedback, evaluation)
    job.setdefault('interruptions', []).append(before)
    job['collection_recovery'] = str(out / 'collection_recovery.json')
    job['status'] = 'finished_with_errors' if job['errors'] else 'finished'
    planned.setdefault('interruptions', []).append(before['planned'])
    planned['status'] = job['status']
    write(study_file, study)
    return {'status': feedback['status'], 'directory': str(out), 'collection_recovery': recovery}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True)
    parser.add_argument('--study', required=True)
    parser.add_argument('--label', required=True)
    args = parser.parse_args()
    print(json.dumps(collect(args.input, args.study, args.label), ensure_ascii=False, indent=2))
