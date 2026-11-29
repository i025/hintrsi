"""Isolated research roles on the existing SDK, evidence views and candidate machinery."""
import argparse
import json
from pathlib import Path
import shutil
import signal
import sys

from isolation import ROOT, prepare as prepare_isolated
from run_capability_acquisition import TOOLS, write
from run_capability_improvement import RUNTIME_FILES, evidence_view
import run_capability_improvement as improvement
from run_sdk_session import execute

sys.path.insert(0, str(ROOT / 'analysis'))
from usage_summary import summarize
from trajectory_execution import execution_evidence

ROLES = ['gaps', 'teacher', 'states', 'alignment', 'ctcd', 'summary', 'gt',
         'acquisition', 'component_update', 'functional_validation']


def prepare(directory, configuration):
    directory = Path(directory).resolve()
    role = configuration['role']
    if role not in ROLES:
        raise ValueError('Unknown research role: ' + role)
    if configuration.get('development_gt') and not configuration.get('gt_authorized'):
        raise ValueError('GT requires an explicit role grant.')
    directory.mkdir(parents=True)
    write(directory / 'input.json', configuration)
    prompt = (ROOT / 'configs/rsi_prompts' / (role + '.txt')).read_text()
    budget = configuration['budget']
    seed = directory / 'seed'
    seed.mkdir()
    if configuration.get('library'):
        shutil.copytree(configuration['library'], seed / 'library')
    inputs = directory / 'inputs'
    inputs.mkdir()
    write(inputs / 'research.json', configuration['inputs'])
    mounts = [{'source': str(inputs), 'target': '/research'}]
    selections, files = {}, []
    for key, target in [('evidence', '/evidence'), ('development_gt', '/development_gt')]:
        selections[key], rows = evidence_view(directory, configuration.get(key, []), target, key)
        files += rows
        if selections[key]:
            mounts.append({'source': str(directory / target.lstrip('/')), 'target': target})
    write(inputs / 'evidence_index.json', {'selections': selections, 'files': files, 'source_scope': configuration.get('source_scope', {})})
    for name in RUNTIME_FILES:
        destination = directory / 'runtime' / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, destination)
    mounts += [{'source': str(directory / 'runtime/sdk'), 'target': '/sdk'},
               {'source': str(directory / 'runtime'), 'target': '/runtime_source'}]
    # Only generic inspection code; never copy historical annotation/report programs.
    for name in ['inspect_scene.py', 'inspect_gt_03.py', 'acquisition_scene_metrics.py']:
        target = directory / 'inspection' / name
        target.parent.mkdir(exist_ok=True)
        shutil.copy2(ROOT / 'analysis' / name, target)
    mounts += [{'source': str(directory / 'inspection'), 'target': target} for target in ['/inspection', '/analysis']]
    session = {'role': 'teacher', 'task_kind': 'research_' + role, 'tools': TOOLS,
               'readonly_mounts': mounts, 'initial_images': [], 'hint_enabled': False,
               'persistent_capability_enabled': False, 'online_teacher_enabled': False}
    prompt += '\nThe execution budget is ' + str(budget['seconds']) + ' seconds and at most ' + str(budget['calls']) + ' model requests.\n'
    prompt += 'Knowledge-source permissions are in /research/evidence_index.json. Mechanism switches do not prohibit independent inspection, comparison, criticism or knowledge extraction from any allowed evidence.\n'
    prompt += 'Map recorded host evidence paths through /research/evidence_index.json. These path strings grant no additional access.\n'
    prepare_isolated(directory / 'session', None, prompt, seed, session)
    write(inputs / 'invocation.json', {'directory': str(directory / 'session'), 'image': None,
        'prompt': prompt, 'checkpoint': str(seed), 'session': session, 'seconds': budget['seconds'],
        'calls': budget['calls'], 'cpus': budget['cpus'], 'port': budget['port']})
    write(directory / 'research.json', {'role': role, 'status': 'prepared', 'configuration': configuration,
                                       'model': 'gpt-6.1-terra', 'reasoning_effort': 'low'})
    return directory


def run(directory):
    directory = Path(directory).resolve()
    record = json.loads((directory / 'research.json').read_text())
    if record['status'] != 'prepared':
        raise FileExistsError('Research attempts are not rerun.')
    record['status'] = 'started'
    write(directory / 'research.json', record)
    try:
        execute(**json.loads((directory / 'inputs/invocation.json').read_text()))
    except BaseException as error:
        write(directory / 'execution_error.json', {'type': type(error).__name__, 'message': str(error)})
        raise
    finally:
        if record['role'] in ('acquisition', 'component_update'):
            # Preserve the existing candidate diff, costs, decision and non-promotion record.
            initial = directory / 'initial/library'
            initial.mkdir(parents=True)
            if (directory / 'seed/library').exists():
                shutil.copytree(directory / 'seed/library', initial, dirs_exist_ok=True)
            write(directory / 'candidate.json', {'status': 'started', 'source_library': record['configuration'].get('library')})
            improvement.collect(directory, allow_external=True)
        path = directory / 'session/workspace/result.json'
        output, error = None, None
        if path.exists():
            try:
                output = json.loads(path.read_text())
            except json.JSONDecodeError as exception:
                error = str(exception)
        if record['role'] in ('functional_validation', 'gt') and isinstance(output, dict):
            output = verify_execution(directory / 'session', output, record['role'])
        costs = summarize(directory / 'session', 'research_' + record['role'], root=directory)
        costs['request_log_available'] = (directory / 'session/bridge/model_requests.jsonl').exists()
        costs['usage_log_available'] = (directory / 'session/bridge/token_usage.jsonl').exists()
        costs['missing_logs_mean_unknown'] = True
        write(directory / 'costs.json', costs)
        session_state = directory / 'session/status.json'
        record.update(session_state=json.loads(session_state.read_text()) if session_state.exists() else None,
                      execution_error=json.loads((directory / 'execution_error.json').read_text()) if (directory / 'execution_error.json').exists() else None,
                      status='collected', output=output, output_error=error,
                      output_status='available' if isinstance(output, dict) else 'missing_or_invalid')
        write(directory / 'research.json', record)


def verify_execution(session, output, role):
    """Link evaluator claims to actual tool events; judgment correctness stays unverified."""
    path = session / 'capture/trajs.json'
    calls, results = {}, {}
    if path.exists():
        trajectory = json.loads(path.read_text())
        for line in trajectory['trajectories']['main_agent'].splitlines():
            message = json.loads(line)
            for block in message.get('message', {}).get('content', []):
                if block.get('type') == 'tool_use' or ('id' in block and 'name' in block):
                    calls[block['id']] = block
                elif block.get('type') == 'tool_result' or 'tool_use_id' in block:
                    results[block['tool_use_id']] = block
    records = output.get('checks' if role == 'functional_validation' else 'queries', [])
    for row in records:
        ids = row.get('tool_use_ids', [])
        observed = [identifier for identifier in ids if identifier in calls
                    and calls[identifier].get('name') == 'Bash' and identifier in results
                    and not results[identifier].get('is_error', False)
                    and calls[identifier].get('input', {}).get('command') == row.get('command')
                    and row.get('command')]
        row['observed_execution_ids'] = observed
        row['execution_linked'] = bool(observed)
    captured = execution_evidence(session, 'V', None, [])
    tool_ids = {row['id']: row['tool_use_id'] for row in captured['sdk_tools']}
    executions = captured['executions']
    for execution in executions:
        execution['sdk_tool_use_id'] = tool_ids.get(execution['sdk_tool_id'])
    if role == 'functional_validation':
        functional = [row for row in records if row.get('kind') == 'functional']
        before, after = session.parent / 'seed/library', session / 'workspace/library'
        def contents(folder):
            return {str(path.relative_to(folder)): path.read_bytes() for path in folder.rglob('*')
                    if path.is_file() and not (path.parent.name == '__pycache__' and path.suffix == '.pyc')}
        unchanged = contents(before) == contents(after)
        output['candidate_unchanged_during_checks'] = unchanged
        input_file = session.parent / 'inputs/research.json'
        inputs = json.loads(input_file.read_text()) if input_file.exists() else {}
        representation_ok = inputs.get('representation') != 'text' or (output.get('representation_match') or {}).get('matched') is True
        for row in functional:
            excerpt = row.get('result_excerpt')
            observed = [identifier for identifier in row['observed_execution_ids']
                        if isinstance(excerpt, str) and excerpt and excerpt in str(results[identifier].get('content', ''))]
            row['observed_result_ids'] = observed
            row['capability_execution_status'] = 'unknown'
        supported = bool(functional) and representation_ok and output.get('public_content_eligible') is True and unchanged and all(
            row.get('status') == 'passed' and row.get('capability_id') and row['observed_result_ids'] for row in functional)
        if any(row.get('status') == 'failed' for row in records + output.get('regression_checks', [])):
            output['checks_passed'] = False
        output['verified_checks_passed'] = (False if output.get('checks_passed') is False else
            True if output.get('checks_passed') is True and supported else None)
        output['verified_checks_meaning'] = ('The independent evaluator reported passed checks linked to actual commands and returned output. '
            'This does not establish that a specific capability was invoked or that its effect is correct.')
    else:
        captures = [{'directory': str(Path(row['command']).parent), 'result': row['execution_result'],
                     'sdk_tool_use_id': row['sdk_tool_use_id'], 'loaded_inputs': row['loaded_inputs']}
                    for row in executions]
        output['actual_blender_executions'] = captures
        index_path = session.parent / 'inputs/evidence_index.json'
        index = json.loads(index_path.read_text()) if index_path.exists() else {}
        gt_files = [row for row in index.get('files', []) if row.get('scope') == 'development_gt' and row.get('available')]
        for row in records:
            source = row.get('source_blend')
            visible = [file['path'] for file in gt_files if source in [file.get('path'), file.get('source')]]
            linked = [execution for execution in executions
                      if execution['sdk_tool_use_id'] in row['observed_execution_ids']
                      and execution['status'] == 'command_succeeded'
                      and execution['python_error_recorded'] is False
                      and execution['invocation_kind'] in ['python_script', 'python_expression']
                      and any(load['runtime_path'] in visible for load in execution['loaded_inputs'])]
            row['linked_gt_captures'] = [execution['command'] for execution in linked]
        output['implementation_evidence_linked'] = any(row['linked_gt_captures'] for row in records)
        confirmed = {row['id']: row for row in records if row.get('id') and row['linked_gt_captures']}
        verified, unverified = [], []
        for finding in output.get('findings', []):
            citations = finding.get('actual_blender_query_evidence') or []
            citations = [citations] if isinstance(citations, str) else citations
            found = any(isinstance(value, str) and value in confirmed
                        and finding.get('source_blend') == confirmed[value].get('source_blend') for value in citations)
            (verified if found else unverified).append(finding)
        output['findings'], output['unverified_claims'] = verified, unverified
        if not output['implementation_evidence_linked']:
            output['implementation_claim_status'] = 'unverified_no_linked_successful_blender_query'
        else:
            output['implementation_claim_status'] = 'recorded_execution_available_semantic_claims_require_review'
    output['execution_verification_limit'] = ('The evaluator judgment is linked to its recorded command and output, but neither the capability actually invoked '
        'nor the correctness of assertions or semantic judgments is independently established by this linkage.')
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['prepare', 'run'])
    parser.add_argument('--directory', type=Path, required=True)
    parser.add_argument('--input', type=Path)
    args = parser.parse_args()
    def stop(signum, frame):
        raise SystemExit(128 + signum)
    signal.signal(signal.SIGTERM, stop)
    if args.stage == 'prepare':
        prepare(args.directory, json.loads(args.input.read_text()))
    else:
        run(args.directory)


if __name__ == '__main__':
    main()
