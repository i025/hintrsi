"""Isolated research roles on the existing SDK, evidence views and candidate machinery."""
import argparse
import ast
import json
import re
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
         'acquisition', 'integrated', 'component_update', 'text_representation', 'functional_validation',
         'semantic_functional_review', 'selection']


def teacher_history(directory, configuration, session, prompt):
    """Keep every teacher stage's evidence paths stable when its SDK conversation resumes."""
    settings = configuration['human_aligned_teacher']
    stage_id = settings['stage_id']
    prefix = '/teacher/' + stage_id
    session['workspace_alias'] = prefix + '/workspace'
    replacements = {path: prefix + path for path in ['/research', '/evidence', '/development_gt']}

    def stable(value):
        if isinstance(value, dict):
            return {key: stable(item) for key, item in value.items()}
        if isinstance(value, list):
            return [stable(item) for item in value]
        if isinstance(value, str):
            value = re.sub(r'(?<![\w/-])/(research|evidence|development_gt)(?=/|\b)',
                           lambda match: prefix + match.group(0), value)
        return value

    for name in ['research.json', 'evidence_index.json']:
        path = directory / 'inputs' / name
        write(path, stable(json.loads(path.read_text())))
    for mount in session['readonly_mounts']:
        if mount['target'] in replacements:
            mount['target'] = replacements[mount['target']]
    prompt = stable(prompt)
    previous = settings.get('history_session')
    if previous:
        previous = Path(previous).resolve()
        old = json.loads((previous.parent / 'input.json').read_text())
        old_settings = old['human_aligned_teacher']
        if old_settings['scope']['scene'] != settings['scope']['scene']:
            raise ValueError('A different scene requires a new teacher conversation.')
        previous_inputs = json.loads((previous.parent / 'teacher.json').read_text())
        reference = next(image for image in previous_inputs['initial_images'] if image['id'] == 'REF')
        frozen_reference = previous.parent / 'seed' / reference['files'][0]
        if frozen_reference.read_bytes() != Path(settings['reference_image']).read_bytes():
            raise ValueError('A changed reference image requires a new teacher conversation.')
        for key in ['development_gt', 'gt_authorized', 'model', 'reasoning_effort']:
            if old.get(key) != configuration.get(key):
                raise ValueError('Teacher continuation changes its authorization/model: ' + key)
        if Path(old_settings['knowledge_library']).resolve() != Path(settings['knowledge_library']).resolve():
            raise ValueError('A changed evaluation library requires a new teacher conversation.')
        for name in previous_inputs['knowledge_entries']:
            if (previous.parent / 'knowledge' / name).read_bytes() != (directory / 'knowledge' / name).read_bytes():
                raise ValueError('Changed frozen evaluation knowledge requires a new teacher conversation: ' + name)
        fork = bool(settings.get('fork_session'))
        if fork != (old_settings['phase'] == 'initial'):
            raise ValueError('Fork only the shared initial teacher; resume subsequent branch reviews.')
        if not fork and old_settings['scope']['branch'] != settings['scope']['branch']:
            raise ValueError('Teacher histories cannot cross student branches.')
        state = json.loads((previous / 'status.json').read_text())
        if state['status'] != 'completed':
            raise ValueError('The preceding teacher did not complete; preserve its failure before continuing.')
        metadata = json.loads((previous / 'capture/trajs.json').read_text())['metadata']
        identifier = metadata['ResultMessage']['session_id']
        session.update(teacher_history_source=str(previous), resume_session_id=identifier, fork_session=fork)
        old_session = json.loads((previous / 'inputs/session.json').read_text())
        mounted = {mount['target'] for mount in session['readonly_mounts']}
        history_mounts = [mount for mount in old_session['readonly_mounts']
                          if mount['target'].startswith(('/teacher/', '/student/', '/knowledge/'))]
        history_mounts.append({'source': str(previous / 'workspace'), 'target': old_session['workspace_alias']})
        for mount in history_mounts:
            if mount['target'] == session['workspace_alias']:
                raise ValueError('Teacher stage identifiers must be distinct.')
            if mount['target'] not in mounted:
                session['readonly_mounts'].append(mount)
                mounted.add(mount['target'])
    elif settings['phase'] != 'initial':
        raise ValueError('A review requires its actual initial or preceding teacher session.')
    return prompt


def prepare(directory, configuration):
    directory = Path(directory).resolve()
    role = configuration['role']
    if role not in ROLES:
        raise ValueError('Unknown research role: ' + role)
    effort = configuration.get('reasoning_effort', 'low')
    model = configuration.get('model', 'gpt-6.1-terra')
    if effort not in ('low', 'medium', 'high'):
        raise ValueError('Unsupported reasoning effort: ' + str(effort))
    if configuration.get('development_gt') and not configuration.get('gt_authorized'):
        raise ValueError('GT requires an explicit role grant.')
    if role == 'integrated' and configuration.get('development_gt'):
        raise ValueError('Integrated learning receives GT findings only from the separately authorized GT role.')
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
    for name in ['inspect_scene.py', 'inspect_gt_03.py', 'acquisition_scene_metrics.py', 'trace_capability_calls.py']:
        target = directory / 'inspection' / name
        target.parent.mkdir(exist_ok=True)
        shutil.copy2(ROOT / 'analysis' / name, target)
    if role == 'integrated':
        for name in ['integrated_check.py', 'trajectory_execution.py', 'contrast_evidence.py']:
            shutil.copy2(ROOT / 'harness' / name, directory / 'inspection' / name)
    mounts += [{'source': str(directory / 'inspection'), 'target': target} for target in ['/inspection', '/analysis']]
    session = {'role': 'teacher', 'task_kind': 'research_' + role, 'tools': TOOLS,
               'model': model, 'reasoning_effort': effort,
               'readonly_mounts': mounts, 'initial_images': [], 'hint_enabled': False,
               'persistent_capability_enabled': False, 'online_teacher_enabled': False}
    prompt += '\nThe execution budget is ' + str(budget['seconds']) + ' seconds and at most ' + str(budget['calls']) + ' model requests.\n'
    prompt += 'Knowledge-source permissions are in /research/evidence_index.json. Mechanism switches do not prohibit independent inspection, comparison, criticism or knowledge extraction from any allowed evidence.\n'
    prompt += 'Map recorded host evidence paths through /research/evidence_index.json. These path strings grant no additional access.\n'
    prompt += 'Do not add or run hash/checksum verification, including hash-based file-identity checks.\n'
    if configuration.get('human_aligned_teacher'):
        from human_aligned_teacher import prepare_teacher
        prompt = prepare_teacher(directory, configuration, session, prompt)
        prompt = teacher_history(directory, configuration, session, prompt)
    prepare_isolated(directory / 'session', None, prompt, seed, session)
    write(inputs / 'invocation.json', {'directory': str(directory / 'session'), 'image': None,
        'prompt': prompt, 'checkpoint': str(seed), 'session': session, 'seconds': budget['seconds'],
        'calls': budget['calls'], 'cpus': budget['cpus'], 'port': budget['port']})
    write(directory / 'research.json', {'role': role, 'status': 'prepared', 'configuration': configuration,
                                       'model': model, 'requested_model': model,
                                       'backend_reported_model': None, 'reasoning_effort': effort})
    return directory


def run(directory):
    directory = Path(directory).resolve()
    record = json.loads((directory / 'research.json').read_text())
    if record['status'] != 'prepared':
        raise FileExistsError('Research attempts are not rerun.')
    record['status'] = 'started'
    write(directory / 'research.json', record)
    try:
        state = execute(**json.loads((directory / 'inputs/invocation.json').read_text()))
        if record['configuration'].get('human_aligned_teacher') and state['status'] != 'completed':
            raise RuntimeError('Teacher SDK stage did not complete; no fresh-session fallback is allowed.')
    except BaseException as error:
        write(directory / 'execution_error.json', {'type': type(error).__name__, 'message': str(error)})
        raise
    finally:
        if record['role'] in ('acquisition', 'integrated', 'component_update'):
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
        if record['configuration'].get('human_aligned_teacher'):
            from human_aligned_teacher import collect_teacher
            record['human_aligned_teacher_evidence'] = collect_teacher(directory)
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
    calls, results, call_order = {}, {}, {}
    if path.exists():
        trajectory = json.loads(path.read_text())
        for line in trajectory['trajectories']['main_agent'].splitlines():
            message = json.loads(line)
            for block in message.get('message', {}).get('content', []):
                if block.get('type') == 'tool_use' or ('id' in block and 'name' in block):
                    calls[block['id']] = block
                    call_order[block['id']] = len(call_order)
                elif block.get('type') == 'tool_result' or 'tool_use_id' in block:
                    results[block['tool_use_id']] = block
    records = (output.get('checks', []) + output.get('regression_checks', []) if role == 'functional_validation'
               else output.get('queries', []))
    for row in records:
        ids = row.get('tool_use_ids', [])
        observed = [identifier for identifier in ids if identifier in calls
                    and calls[identifier].get('name') == 'Bash' and identifier in results
                    and (role == 'functional_validation' or
                         (not results[identifier].get('is_error', False)
                          and calls[identifier].get('input', {}).get('command') == row.get('command')
                          and row.get('command')))]
        row['observed_execution_ids'] = observed
        row['execution_linked'] = bool(observed)
        if role == 'functional_validation':
            row['actual_tool_calls'] = [{'tool_use_id': identifier,
                'command': calls[identifier].get('input', {}).get('command'),
                'result': results[identifier].get('content'),
                'is_error': results[identifier].get('is_error', False)} for identifier in observed]
    captured = execution_evidence(session, 'V', None, [])
    tool_ids = {row['id']: row['tool_use_id'] for row in captured['sdk_tools']}
    executions = captured['executions']
    for execution in executions:
        execution['sdk_tool_use_id'] = tool_ids.get(execution['sdk_tool_id'])
    if role == 'functional_validation':
        functional = [row for row in records if row.get('kind') == 'functional']
        def python_entry(row):
            entry = row.get('target_entry')
            return entry if isinstance(entry, dict) else {}
        before, after = session.parent / 'seed/library', session / 'workspace/library'
        def contents(folder):
            return {str(path.relative_to(folder)): path.read_bytes() for path in folder.rglob('*')
                    if path.is_file() and not (path.parent.name == '__pycache__' and path.suffix == '.pyc')}
        unchanged = contents(before) == contents(after)
        output['candidate_unchanged_during_checks'] = unchanged
        input_file = session.parent / 'inputs/research.json'
        inputs = json.loads(input_file.read_text()) if input_file.exists() else {}
        representation_ok = inputs.get('representation') != 'text' or (output.get('representation_match') or {}).get('matched') is True
        parent = Path(inputs['parent_library']) if inputs.get('parent_library') else None
        parent_files = contents(parent) if parent and parent.is_dir() else {}
        parent_available = parent is None or parent.is_dir()
        changed = sorted(name for name in set(parent_files) | set(contents(before))
                         if parent_files.get(name) != contents(before).get(name)) if parent_available else []
        output['parent_comparison_status'] = 'available' if parent_available else 'unavailable'
        output['changed_files'] = changed
        for row in functional:
            observed = [identifier for identifier in row['observed_execution_ids']
                        if not results[identifier].get('is_error', False) and results[identifier].get('content')
                        and not any(execution['sdk_tool_use_id'] == identifier and execution['python_error_recorded'] is True
                                    for execution in executions)]
            row['observed_result_ids'] = observed
            row['capability_execution_status'] = 'unknown'
            source = row.get('test_source') or ''
            # A shell command mentioning a path does not mean the script ran.
            # Use the Blender recorder's argv, source snapshot and linked output.
            script_captures = []
            for execution in executions:
                if (execution['sdk_tool_use_id'] not in observed
                        or execution['sdk_link_status'] != 'unique_recorded_stdout_match'
                        or execution['status'] != 'command_succeeded'
                        or execution['python_error_recorded'] is not False
                        or not source.startswith('/app/') or source not in execution['argv']
                        or execution['argv'].index(source) == 0
                        or execution['argv'][execution['argv'].index(source) - 1] not in ('--python', '-P')):
                    continue
                snapshot = Path(execution['command']).parent / 'code' / source.removeprefix('/app/')
                if any(version['role'] == 'command_script' and Path(version['path']) == snapshot and snapshot.is_file()
                       for version in execution['source_versions']):
                    script_captures.append(execution)
            row['test_source_snapshots'] = [str(Path(execution['command']).parent / 'code' / source.removeprefix('/app/'))
                                            for execution in script_captures]
            row['test_source_recorded'] = bool(script_captures)
            stated_output = row.get('observed_output')
            # A short marker links the evaluator's stated check to the captured
            # output. Its interpretation and assertion still require review.
            marker = row.get('result_marker')
            row['output_recorded'] = bool(isinstance(stated_output, str) and stated_output.strip()
                and isinstance(marker, str) and marker.strip() and any(
                    marker in str(results[execution['sdk_tool_use_id']].get('content', ''))
                    and marker in Path(execution['stdout']).read_text(errors='replace')
                    for execution in script_captures))
            row['output_interpretation_status'] = 'evaluator_judgment_not_automatically_verified'
            row['changed_files_linked'] = [name for name in row.get('changed_files', []) if name in changed]
            entry = python_entry(row)
            events = []
            for identifier in observed:
                command = calls[identifier].get('input', {}).get('command', '')
                if '/inspection/trace_capability_calls.py' not in command:
                    continue
                captures = [execution for execution in executions
                    if execution['sdk_tool_use_id'] == identifier
                    and execution['sdk_link_status'] == 'unique_recorded_stdout_match'
                    and execution['status'] == 'command_succeeded'
                    and execution['python_error_recorded'] is False
                    and '/inspection/trace_capability_calls.py' in execution['argv']
                    and source in execution['argv']
                    and execution['argv'][execution['argv'].index('/inspection/trace_capability_calls.py') - 1] in ('--python', '-P')
                    and execution['argv'][execution['argv'].index(source) - 1] in ('--python', '-P')
                    and execution['argv'].index('/inspection/trace_capability_calls.py') < execution['argv'].index(source)
                    and any(version['role'] == 'command_script' and version['path'] == str(Path(execution['command']).parent / 'code' / source.removeprefix('/app/'))
                            for version in execution['source_versions'])]
                if not captures:
                    continue
                content = results[identifier].get('content', '')
                if not isinstance(content, str):
                    continue
                for line in content.splitlines():
                    if not line.startswith('CAPABILITY_CALL '):
                        continue
                    try:
                        event = json.loads(line[len('CAPABILITY_CALL '):])
                    except json.JSONDecodeError:
                        continue
                    if (event.get('file') in ['/app/library/' + str(entry.get('module')), '/capabilities/' + str(entry.get('module'))]
                            and event.get('function') == entry.get('function')
                            and any(line in Path(capture['stdout']).read_text(errors='replace').splitlines() for capture in captures)):
                        events.append({'tool_use_id': identifier, 'blender_captures': [capture['command'] for capture in captures], **event})
            row['runtime_entry_events'] = events
            if events:
                row['capability_execution_status'] = 'recorded_entry'
        # A replacement must be an actually revised, later execution of the same
        # check. Its diagnosis is still the evaluator's judgment, not proof that
        # an observed candidate failure was caused by the test script.
        by_check_id = {}
        for row in functional:
            if row.get('id'):
                by_check_id.setdefault(row['id'], []).append(row)

        def recorded_script(row, failed):
            source = row.get('test_source')
            found = []
            for execution in executions:
                if (execution['sdk_tool_use_id'] not in row.get('observed_execution_ids', [])
                        or source not in execution['argv']):
                    continue
                link = execution['sdk_link_status']
                if link == 'unique_declared_script_or_version_match' and failed:
                    returned = results[execution['sdk_tool_use_id']].get('content')
                    logs = '\n'.join(Path(execution[name]).read_text(errors='replace') for name in ('stdout', 'stderr'))
                    shared = [line for line in logs.splitlines() if len(line.strip()) > 16
                              and isinstance(returned, str) and line.strip() in returned]
                    if (not isinstance(returned, str) or source not in returned
                            or 'Traceback (most recent call last)' not in returned
                            or 'Traceback (most recent call last)' not in logs or len(shared) < 2):
                        continue
                elif link != 'unique_recorded_stdout_match':
                    continue
                if failed and execution['status'] != 'command_failed' and execution['python_error_recorded'] is not True:
                    continue
                if not failed and (execution['status'] != 'command_succeeded' or execution['python_error_recorded'] is not False):
                    continue
                expected = Path(execution['command']).parent / 'code' / source.removeprefix('/app/') if isinstance(source, str) and source.startswith('/app/') else None
                for version in execution['source_versions']:
                    if version['role'] == 'command_script' and expected and Path(version['path']) == expected and expected.is_file():
                        found.append((execution['sdk_tool_use_id'], expected.read_bytes(), str(expected)))
            return found

        def replacement_link(row):
            row['supersession_status'] = 'not_requested' if not row.get('superseded_by') else 'unresolved'
            if row.get('status') != 'failed' or row.get('failure_origin') != 'test_script' or not row.get('superseded_by'):
                return False
            alternatives = by_check_id.get(row['superseded_by'], [])
            diagnosis = row.get('failure_diagnosis') or {}
            diagnostic_ids = diagnosis.get('evidence_tool_use_ids') or []
            if (len(alternatives) != 1 or not isinstance(diagnosis.get('explanation'), str)
                    or not diagnosis['explanation'].strip() or not isinstance(diagnosis.get('test_revision'), str)
                    or not diagnosis['test_revision'].strip() or not diagnostic_ids
                    or any(identifier not in calls or calls[identifier].get('name') != 'Bash'
                           or identifier not in results or not results[identifier].get('content')
                           for identifier in diagnostic_ids)):
                return False
            replacement = alternatives[0]
            if (replacement.get('status') != 'passed' or not replacement.get('observed_result_ids')
                    or not row.get('capability_id') or row.get('capability_id') != replacement.get('capability_id')
                    or row.get('scope') != replacement.get('scope')
                    or row.get('representation') != replacement.get('representation')
                    or not (set(row.get('changed_files', [])) & set(replacement.get('changed_files', []))
                            or (row.get('scope') == 'regression' and row.get('target_entry')
                                and row.get('target_entry') == replacement.get('target_entry')))):
                return False
            previous, revised = recorded_script(row, True), recorded_script(replacement, False)
            pairs = [(old, new) for old in previous for new in revised
                     if old[1] != new[1] and call_order.get(old[0], -1) < call_order.get(new[0], -1)
                     and all(call_order[identifier] >= call_order[old[0]] for identifier in diagnostic_ids)]
            if not pairs:
                return False
            row['supersession_status'] = 'linked_script_revision_diagnosis_requires_semantic_review'
            row['supersession_evidence'] = {'replacement_check_id': replacement['id'],
                'failed_tool_use_id': pairs[0][0][0], 'failed_test_snapshot': pairs[0][0][2],
                'replacement_tool_use_id': pairs[0][1][0], 'replacement_test_snapshot': pairs[0][1][2],
                'diagnostic_tool_calls': [{'tool_use_id': identifier,
                    'command': calls[identifier].get('input', {}).get('command'),
                    'result': results[identifier].get('content')} for identifier in diagnostic_ids]}
            return True

        superseded = {id(row) for row in functional if replacement_link(row)}
        # A regression check on inherited behavior does not validate new content.
        targets = [row for row in functional if row.get('scope') == 'new_or_modified' and id(row) not in superseded]
        declared_changes = output.get('changed_capability_ids') or []
        covered = {row.get('capability_id') for row in targets}
        changed_python = {name for name in changed if name.endswith('.py') and (before / name).is_file()}
        covered_python = {name for row in targets if row.get('representation') == 'executable'
                          and row.get('runtime_entry_events') for name in row['changed_files_linked']
                          if name == python_entry(row).get('module')}
        removed_files = {name for name in changed if not (before / name).is_file()}
        removals = [row for row in functional if row.get('scope') == 'removal']
        covered_removals = {name for row in removals if row.get('status') == 'passed' and row.get('capability_id')
                            and row.get('observed_result_ids') and row.get('test_source_recorded')
                            and row.get('inputs') is not None and row.get('assertion') and row.get('output_recorded')
                            for name in row['changed_files_linked'] if name in removed_files}
        output['removal_status'] = {'removed_files': sorted(removed_files),
            'checked_removed_files': sorted(covered_removals),
            'meaning': 'A linked independent behavior check and actual deletion are recorded; their semantic adequacy remains a judgment.'}
        regressions = output.get('regression_checks', [])
        def entry_source(folder, entry):
            module, function = entry.get('module'), entry.get('function')
            if not isinstance(module, str) or not isinstance(function, str) or module not in contents(folder):
                return None
            try:
                source = (folder / module).read_text()
                tree = ast.parse(source)
            except (SyntaxError, UnicodeDecodeError):
                return None
            return next((ast.get_source_segment(source, node) for node in tree.body
                         if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == function), None)

        def regression_linked(row):
            # IDs are labels, not evidence that an inherited behavior exists.
            behavior = row.get('retained_behavior')
            entry = python_entry(row)
            row['parent_behavior_linkage'] = 'unknown'
            if parent_available and parent is not None and isinstance(behavior, str) and behavior.strip():
                if row.get('representation') == 'executable':
                    old, current = entry_source(parent, entry), entry_source(before, entry)
                    if old is not None and current is not None:
                        row['parent_behavior_linkage'] = 'same_entry_unchanged' if old == current else 'same_entry_modified'
                elif row.get('representation') in ('text', 'workflow'):
                    evidence = row.get('parent_behavior_evidence') or {}
                    filename = evidence.get('file')
                    old_text, current_text = evidence.get('parent_excerpt'), evidence.get('candidate_excerpt')
                    if (isinstance(filename, str) and filename in parent_files and filename in contents(before)
                            and filename.endswith('.md') and isinstance(old_text, str) and old_text.strip()
                            and isinstance(current_text, str) and current_text.strip()
                            and old_text.encode() in parent_files[filename] and current_text.encode() in contents(before)[filename]):
                        row['parent_behavior_linkage'] = 'parent_and_candidate_text_located'
            change_calls = {identifier for target in targets for identifier in target.get('observed_result_ids', [])}
            regression_calls = set(row.get('observed_result_ids', []))
            distinct_calls = bool(regression_calls) and regression_calls.isdisjoint(change_calls)
            distinct_claim = not any(row.get('test_source') == target.get('test_source')
                                     and row.get('inputs') == target.get('inputs')
                                     and row.get('assertion') == target.get('assertion')
                                     and row.get('target_entry') == target.get('target_entry') for target in targets)
            row['distinct_from_change_check'] = distinct_calls and distinct_claim
            row['separate_execution_from_change_checks'] = distinct_calls
            return (row.get('status') == 'passed' and row.get('observed_result_ids')
                    and row.get('test_source_recorded') and row.get('inputs') is not None
                    and row.get('assertion') and row.get('output_recorded') and row['distinct_from_change_check']
                    and row['parent_behavior_linkage'] != 'unknown'
                    and (row.get('representation') in ('text', 'workflow') or bool(row.get('runtime_entry_events'))))
        active_regressions = [row for row in regressions if id(row) not in superseded]
        regression_ok = parent is None or (parent_available and bool(active_regressions) and all(regression_linked(row) for row in active_regressions))
        output['regression_coverage_limit'] = ('Linked parent and candidate entries or text establish a traceable preservation claim, '
            'not that the assertion tests the claimed behavior or that all inherited behavior is covered.')
        output['regression_status'] = ('not_applicable_no_parent' if parent is None else
            'linked_passed' if regression_ok else 'unknown_or_failed')
        covered.update(row.get('capability_id') for row in removals
                       if set(row.get('changed_files_linked', [])) & covered_removals)
        supported = bool(declared_changes) and set(declared_changes) <= covered and changed_python <= covered_python and removed_files <= covered_removals and regression_ok and representation_ok and output.get('public_content_eligible') is True and unchanged and all(
            row.get('status') == 'passed' and row.get('capability_id') and row['observed_result_ids']
            and row['changed_files_linked'] and row['test_source_recorded'] and row.get('inputs') is not None
            and row.get('assertion') and row['output_recorded']
            and ((row.get('representation') in ('text', 'workflow') and any(name.endswith('.md') for name in row['changed_files_linked'])) or
                 (row.get('representation') == 'executable' and bool(row['runtime_entry_events'])
                  and python_entry(row).get('module') in row['changed_files_linked'])) for row in targets)
        unresolved_failures = any(row.get('status') == 'failed' and id(row) not in superseded for row in records)
        failed_executions = [row for row in functional if row.get('status') == 'failed'
                             and id(row) not in superseded and recorded_script(row, True)]
        output['recorded_checks_passed'] = (False if output.get('checks_passed') is False and failed_executions else
            True if output.get('checks_passed') is True and supported and not unresolved_failures else None)
        output['recorded_checks_meaning'] = ('The evaluator reported an outcome and linked execution evidence was found. '
            'A recorded failure does not establish whether the candidate, test or environment caused it. '
            'Neither outcome independently establishes that the assertions or interpretation are correct.')
        output['supersession_review_required'] = bool(superseded)
        # Evidence association cannot establish the semantic correctness of a
        # model-designed test or its interpretation, on either pass or failure.
        output['verified_checks_passed'] = None
        output['verified_checks_meaning'] = ('Pass and failure both remain unknown until independent semantic review of the linked tests and evidence. '
            'Assertions, test-failure diagnoses and text workflow correspondence are evaluator judgments; student adoption and independent transfer are separate.')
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
    output['execution_verification_limit'] = ('A linked command and output do not establish target invocation. An optional trace can record a Python entry '
        'in this independent test, but neither proves the assertion, semantic judgment, natural student adoption or transfer. '
        'A test source in the workspace is not by itself proof of its contents at execution time.')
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
