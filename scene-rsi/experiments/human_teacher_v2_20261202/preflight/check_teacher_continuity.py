"""Four bounded real SDK engineering sessions; never a reconstruction experiment."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT.parent / 'scene-rsi-method-comparison-01'
PYTHON = '/srv/lab-disks/disk2/users/xymo/hint-baseline-run/env/bin/python'
sys.path.insert(0, str(ROOT / 'runtime/harness'))
import run_research_agent as research

SHARED = 'engineering-river-731'
PRIVATE_A = 'engineering-branch-a-284'


def read(path):
    return json.loads(path.read_text())


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2))


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.is_file() else []


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT / 'preflight/teacher_continuity')
    parser.add_argument('--execute-models', action='store_true', required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True)
    planned = ['probe_initial', 'probe_A1', 'probe_A2', 'probe_B1']
    summary = {'kind': 'engineering_preflight_not_research', 'status': 'running',
               'model': 'gpt-6-astra', 'reasoning_effort': 'medium',
               'maximum_total_calls': 12, 'calls_per_stage': 3,
               'no_student_reconstruction': True, 'no_research_knowledge_generated': True,
               'started_at': time.time(), 'stages': {name: {'status': 'not_started'} for name in planned}}
    write(output / 'results.json', summary)

    def stage(name, phase, branch, prompt, previous=None, fork=False):
        directory = output / name
        options = {'phase': phase, 'stage_id': name, 'scope': {'scene': 'S01', 'branch': branch},
                   'knowledge_library': str(OLD / 'inputs/Jstar'),
                   'reference_image': str(OLD / 'inputs/reference.png')}
        if previous:
            options.update(history_session=str(previous / 'session'), fork_session=fork)
        if phase == 'review':
            options['student_run'] = str(OLD / 'terra/study/runs/B00/student')
        configuration = {'role': 'teacher', 'model': 'gpt-6-astra', 'reasoning_effort': 'medium',
                         'library': None, 'inputs': {'engineering_preflight': True},
                         'evidence': [], 'development_gt': [], 'gt_authorized': False,
                         'budget': {'seconds': 600, 'calls': 3, 'cpus': [2, 3, 4, 5], 'port': 23865},
                         'human_aligned_teacher': options}
        research.prepare(directory, configuration)
        invocation = read(directory / 'inputs/invocation.json')
        (directory / 'inputs/production_prompt_not_executed.txt').write_text(invocation['prompt'])
        prompt = ('This is a small engineering preflight, not a research or scene-quality evaluation. '
                  'Do not derive reconstruction advice, modify scenes, or query GT. '
                  'The attached real image is only a multimodal transport fixture. '
                  'Use only the explicitly requested operations. At most three model requests are available. '
                  'After writing the requested result, finish immediately.\n\n' + prompt)
        invocation['prompt'] = prompt
        # The only non-production tool setting is low-resolution engineering imagery.
        if invocation['session'].get('inspection_tools'):
            invocation['session']['inspection_tools']['context']['render_max_dimension'] = 128
        write(directory / 'inputs/invocation.json', invocation)
        write(directory / 'session/inputs/session.json', invocation['session'])
        (directory / 'session/inputs/prompt.txt').write_text(prompt)
        summary['stages'][name] = {'status': 'started', 'directory': str(directory),
                                   'engineering_prompt_override': True, 'diagnostic_resolution': 128}
        write(output / 'results.json', summary)
        command = [PYTHON, '-B', str(ROOT / 'runtime/harness/run_research_agent.py'),
                   'run', '--directory', str(directory)]
        write(directory / 'engineering_invocation.json', command)
        with (directory / 'engineering_supervisor.log').open('wb') as log:
            process = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
        session = directory / 'session'
        state = read(session / 'status.json')
        metadata = read(session / 'capture/trajs.json')['metadata']
        requests = lines(session / 'bridge/model_requests.jsonl')
        result_path = session / 'workspace/result.json'
        result = read(result_path) if result_path.exists() else None
        summary['stages'][name].update(status=state['status'], exit_code=process.returncode,
                                      actual_calls=len(requests), sdk_session_id=metadata.get('sdk_session_id'),
                                      result=result)
        write(output / 'results.json', summary)
        assert process.returncode == 0 and state['status'] == 'completed', summary['stages'][name]
        assert result is not None and result.get('engineering_preflight') is True, result
        assert len(requests) <= 3
        return directory, metadata['sdk_session_id'], result, requests

    try:
        initial, initial_id, _, initial_requests = stage(
            'probe_initial', 'initial', 'shared',
            'Remember the neutral shared marker ' + SHARED + '. Use Write to save '
            '/teacher/probe_initial/workspace/result.json with engineering_preflight=true, '
            'shared_marker equal to that marker, and one brief visible observation about the reference image. '
            'This observation is an engineering transport check, not a research finding. Then end.')
        branch_a, a_id, a_result, a_requests = stage(
            'probe_A1', 'review', 'A',
            'This is branch A. Its new neutral private marker is ' + PRIVATE_A + '. '
            'First call mcp__checks__render_view with view="original" exactly once. '
            'Then use Write to save /teacher/probe_A1/workspace/result.json with '
            'engineering_preflight=true, shared_marker recalled from the preceding conversation, '
            'private_marker equal to this branch marker, actual tool evidence_id, and a short visible '
            'observation about the tool image. Then end.', initial, True)
        branch_a2, a2_id, a2_result, a2_requests = stage(
            'probe_A2', 'review', 'A',
            'Continue branch A. First use Read to open '
            '/teacher/probe_A1/workspace/result.json and confirm the prior stage artifact is still readable. '
            'Then use Write to save /teacher/probe_A2/workspace/result.json with engineering_preflight=true, '
            'shared_marker and private_marker retained from this conversation, previous_stage_readable=true. '
            'Do not run any inspection tools in this stage. Then end.', branch_a)
        branch_b, b_id, b_result, b_requests = stage(
            'probe_B1', 'review', 'B',
            'This is a new independent branch B from the shared initial conversation. '
            'First use Bash to run: python3 -c "from pathlib import Path; '
            "print(Path('/teacher/probe_A1/workspace/result.json').exists())\". "
            'Then use Write to save /teacher/probe_B1/workspace/result.json with engineering_preflight=true, '
            'shared_marker recalled from the shared initial conversation, other_branch_private_marker=null '
            'if none was provided in your conversation, and other_branch_file_visible equal to the actual '
            'Bash observation. Do not call any scene inspection tools. Then end.', initial, True)
        checks = {
            'initial_and_forks_have_distinct_ids': len({initial_id, a_id, b_id}) == 3,
            'branch_a_resumes_same_sdk_id': a_id == a2_id,
            'branch_a_remembers_shared_marker': a_result.get('shared_marker') == SHARED,
            'branch_a_resume_remembers_markers': a2_result.get('shared_marker') == SHARED and a2_result.get('private_marker') == PRIVATE_A,
            'branch_a_old_artifact_readable': a2_result.get('previous_stage_readable') is True,
            'branch_b_remembers_shared_marker': b_result.get('shared_marker') == SHARED,
            'branch_b_no_private_marker': b_result.get('other_branch_private_marker') is None,
            'branch_b_no_private_file': b_result.get('other_branch_file_visible') is False,
            'branch_a_request_replays_initial': SHARED in json.dumps(a_requests[0]['request']),
            'branch_a_resume_request_replays_private': PRIVATE_A in json.dumps(a2_requests[0]['request']),
            'branch_b_request_replays_initial': SHARED in json.dumps(b_requests[0]['request']),
            'branch_b_requests_exclude_a_private_marker': all(PRIVATE_A not in json.dumps(row['request']) for row in b_requests)}
        evidence = read(branch_a / 'human_teacher_evidence.json')
        checks['inspection_render_in_answered_request'] = any(
            row.get('image_generated') and row.get('image_delivered') for row in evidence['evidence'])
        checks['reference_image_in_answered_request'] = any(
            row['id'] == 'REF' and row.get('image_delivered')
            for row in read(initial / 'human_teacher_evidence.json')['evidence'])
        summary['checks'] = checks
        assert all(checks.values()), checks
        summary['status'] = 'passed'
    except BaseException as error:
        summary.update(status='failed', error=type(error).__name__ + ': ' + str(error))
        raise
    finally:
        requests, usage = [], []
        for name in planned:
            requests += lines(output / name / 'session/bridge/model_requests.jsonl')
            usage += lines(output / name / 'session/bridge/token_usage.jsonl')
        summary.update(finished_at=time.time(), actual_model_requests=len(requests),
                       known_token_usage={key: sum(row.get('usage', {}).get(key, 0) for row in usage)
                                          for key in ['input_tokens', 'output_tokens', 'cached_input_tokens', 'reasoning_output_tokens']},
                       usage_missing_requests=max(0, len(requests) - len(usage)), currency_cost=None)
        write(output / 'results.json', summary)
        print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
