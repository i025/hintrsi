"""Organize saved execution facts; semantic interpretation remains an Agent task."""
import base64
import json
from pathlib import Path
import posixpath
import re


def read(path, default=None):
    return json.loads(path.read_text()) if path.is_file() else default


def sdk_events(run, prefix):
    path = run / 'capture/trajs.json'
    tools, observations = [], []
    recorded = read(path, {})
    lines = recorded.get('trajectories', {}).get('main_agent', '').splitlines()
    by_call = {}
    for index, line in enumerate(lines):
        message = json.loads(line)
        content = message.get('message', {}).get('content', [])
        for block_index, block in enumerate(content if isinstance(content, list) else []):
            # SDK snapshots use both typed blocks and blocks without a type field.
            locator = {'path': str(path), 'event_index': index, 'content_index': block_index}
            if 'name' in block and 'id' in block:
                tool = {'id': f'{prefix}-T{index}-{block_index}', 'tool_use_id': block['id'],
                        'name': block['name'], 'input': block.get('input', {}),
                        'locator': locator, 'results': []}
                tools.append(tool)
                by_call[block['id']] = tool
            if 'tool_use_id' in block:
                tool = by_call.get(block['tool_use_id'])
                tool_result = message.get('message', {}).get('tool_use_result')
                result = {'id': f'{prefix}-U{index}-{block_index}', 'locator': locator,
                          'is_error': block.get('is_error'),
                          'origin': 'tool_result_returned_to_student_sdk_context',
                          'interrupted': tool_result.get('interrupted') if isinstance(tool_result, dict) else None}
                if tool:
                    tool['results'].append(result)
                returned = block.get('content', [])
                for image_index, image in enumerate(returned if isinstance(returned, list) else []):
                    if isinstance(image, dict) and image.get('type') == 'image':
                        source = image.get('source', {})
                        observations.append({'id': f'{result["id"]}-I{image_index}',
                            'tool_id': tool['id'] if tool else None, 'tool_use_id': block['tool_use_id'],
                            'result_id': result['id'], 'locator': {**locator, 'image_index': image_index},
                            'runtime_path': tool['input'].get('file_path') if tool else None,
                            'media_type': source.get('media_type'), 'is_error': result['is_error'],
                            'origin': 'image_returned_in_student_sdk_context',
                            '_bytes': base64.b64decode(source['data']) if source.get('type') == 'base64' else None})
    return tools, observations, [json.loads(line) for line in lines]


def state_extractions(run, evaluations):
    """Translate only recorded evaluator mounts, never regenerated /app states."""
    records = []
    captures = [(run / 'analysis/technical/capture', '/original/')]
    captures += [(Path(path) / 'original_inspection/capture', '/app/') for path in evaluations]
    captures += [(Path(path) / 'technical/original_inspection/capture', '/app/') for path in evaluations]
    for capture, original_prefix in captures:
        manifest = capture / 'state_open_results.json'
        for index, row in enumerate(read(manifest, [])):
            source = row.get('input', '')
            target = row.get('output', '')
            original = None
            if source.startswith('/checkpoints/'):
                original = run / 'capture' / source[len('/checkpoints/'):]
            elif source.startswith(original_prefix):
                original = run / 'workspace' / source[len(original_prefix):]
            output = capture / target[len('/capture/'):] if target.startswith('/capture/') else None
            if original and output:
                records.append({'scene_path': str(original), 'path': str(output) if output.is_file() else None,
                    'opened': row.get('opened'), 'error': row.get('error'),
                    'manifest': str(manifest), 'manifest_index': index,
                    'origin': 'independent_posthoc_extraction_not_student_observation'})
    # The generic evaluation inspects a copy of the delivered workspace and
    # writes its facts directly, rather than producing state_open_results.json.
    for path in evaluations:
        evaluation = Path(path)
        manifest = evaluation / 'technical.json'
        scene = read(manifest, {}).get('scene', {})
        result = scene.get('result') or {}
        execution = result.get('execution') or {}
        facts = result.get('scene_facts') or {}
        original = run / 'workspace/scene.blend'
        inspected = evaluation / 'technical/original_copy/scene.blend'
        capture = evaluation / 'technical/original_inspection/capture'
        if (scene.get('status') != 'completed' or execution.get('exit_code') != 0 or
                execution.get('timeout') or facts.get('file') != '/app/scene.blend' or
                not original.is_file() or not inspected.is_file() or
                original.read_bytes() != inspected.read_bytes()):
            continue
        for key in ['state_file', 'detailed_state_file']:
            target = facts.get(key, '')
            output = capture / target[len('/capture/'):] if target.startswith('/capture/') else None
            if output and output.is_file():
                records.append({'scene_path': str(original), 'path': str(output), 'opened': True,
                    'error': None, 'manifest': str(manifest), 'manifest_field': f'scene.result.scene_facts.{key}',
                    'inspected_copy': str(inspected),
                    'origin': 'independent_posthoc_extraction_not_student_observation'})
    return records


def execution_evidence(run, prefix, checkpoint, evaluations):
    tools, observations, messages = sdk_events(run, prefix)
    extractions = state_extractions(run, evaluations)
    states, renders, executions = [], [], []
    initial = Path(checkpoint) / 'scene.blend' if checkpoint else None
    if initial and initial.is_file():
        states.append({'id': prefix + '-INITIAL', 'path': str(initial), 'role': 'initial_checkpoint',
                       'execution_id': None, 'runtime_path': '/app/scene.blend'})
    if checkpoint and (Path(checkpoint) / 'final.png').is_file():
        renders.append({'id': prefix + '-INITIAL-IMG', 'path': str(Path(checkpoint) / 'final.png'),
            'execution_id': None, 'runtime_path': '/app/final.png', 'scene_correspondence': 'initial_checkpoint_artifact'})
    latest = {'/app/scene.blend': prefix + '-INITIAL'} if states else {}
    previous = [prefix + '-INITIAL'] if states else []
    for index, capture in enumerate(sorted((run / 'capture').glob('blender_*')), 1):
        identifier = f'{prefix}-X{index}'
        command = read(capture / 'command.json', {})
        argv = command.get('argv', [])
        result = read(capture / 'result.json')
        sources = sorted((capture / 'code').rglob('*.py'))
        versions = []
        for number, path in enumerate(sources, 1):
            relative = str(path.relative_to(capture / 'code'))
            runtime_path = '/app/' + relative
            requested = [posixpath.normpath(posixpath.join(command.get('cwd', '/app'), argv[offset + 1]))
                         for offset, arg in enumerate(argv) if arg in ['--python', '-P'] and offset + 1 < len(argv)]
            selected = runtime_path in requested or (relative.startswith('external/') and
                any(Path(value).name == path.name and not value.startswith('/app/') for value in requested))
            versions.append({'id': f'{identifier}-C{number}', 'path': str(path),
                'diff': str(path.with_suffix(path.suffix + '.diff')) if path.with_suffix(path.suffix + '.diff').is_file() else None,
                'role': 'command_script' if selected else 'captured_source_not_proof_executed',
                'file_operations_in_source': [{'line': number, 'text': line.strip()}
                    for number, line in enumerate(path.read_text().splitlines(), 1)
                    if any(token in line for token in ['open_mainfile(', 'read_factory_settings(',
                        'save_as_mainfile(', 'object.delete(', 'render.render('])],
                'limit': 'Source text records written code, not proof that every statement executed.'})
        expression = capture / 'python_expr.txt'
        if expression.is_file():
            versions.append({'id': identifier + '-EXPR', 'path': str(expression), 'role': 'command_expression'})
        logs = {name: (capture / name).read_text(errors='replace') if (capture / name).is_file() else ''
                for name in ['stdout.log', 'stderr.log']}
        # A unique complete recorded stdout inside an SDK result links repetitions
        # without guessing from timestamps or assigning tools by list position.
        candidates = []
        stdout = logs['stdout.log'].strip()
        for tool in tools:
            if tool['name'] != 'Bash' or 'blender' not in tool['input'].get('command', ''):
                continue
            for returned in tool['results']:
                message = messages[returned['locator']['event_index']]['message']
                tool_result = message.get('tool_use_result')
                output = tool_result.get('stdout', '') if isinstance(tool_result, dict) else ''
                if stdout and stdout in output:
                    candidates.append(tool['id'])
        candidates = list(dict.fromkeys(candidates))
        link_status = 'unique_recorded_stdout_match' if len(candidates) == 1 else 'unknown_or_ambiguous'
        if not candidates:
            # Redirected Blender output need not reach the SDK result. Preserve
            # a unique explicit script argument match and its different basis.
            scripts = [argv[offset + 1] for offset, arg in enumerate(argv)
                       if arg in ['--python', '-P'] and offset + 1 < len(argv)]
            for tool in tools:
                text = tool['input'].get('command', '')
                if tool['name'] != 'Bash' or 'blender' not in text:
                    continue
                script_match = any(re.search(r'(?:--python|-P)\s+[\"\']?' + re.escape(script) + r'[\"\']?(?=$|[\s;&|<>])', text)
                                   for script in scripts)
                version_match = '--version' in argv and re.search(r'blender\s+--version(?=$|[\s;&|<>])', text)
                if script_match or version_match:
                    candidates.append(tool['id'])
            link_status = 'unique_declared_script_or_version_match' if len(candidates) == 1 else 'unknown_or_ambiguous'
        linked = candidates[0] if len(candidates) == 1 else None
        loads = []
        log_lines = []
        for name, text in logs.items():
            for line_number, line in enumerate(text.splitlines(), 1):
                location = {'path': str(capture / name), 'line': line_number, 'text': line}
                if any(token in line for token in ['Read blend:', 'Saved:', 'Saved as ', 'Traceback', 'Error:']):
                    log_lines.append(location)
                match = re.search(r'Read blend: ["\'](.*?)["\']', line)
                if match:
                    path = match.group(1)
                    loads.append({'runtime_path': path, 'evidence': location, 'state_id': latest.get(path),
                        'version_binding': 'latest_captured_at_path; input_bytes_at_load_not_recorded'})
        produced, saved, images = [], [], []
        for number, path in enumerate(sorted((capture / 'artifacts').rglob('*')), 1):
            if not path.is_file():
                continue
            relative = str(path.relative_to(capture / 'artifacts'))
            runtime_path = '/app/' + relative
            if re.search(r'\.blend\d*$', path.name):
                backup = path.suffix != '.blend'
                state = {'id': f'{identifier}-S{number}', 'path': str(path), 'execution_id': identifier,
                    'runtime_path': runtime_path, 'role': 'backup' if backup else
                        'delivery_path_snapshot' if relative == 'scene.blend' else 'other_scene_role_unknown',
                    'capture_recorded_change': relative in result['saved_artifacts'] if result and 'saved_artifacts' in result else None}
                states.append(state)
                saved.append(state['id'])
                if not backup:
                    produced.append(state['id'])
            elif path.suffix.lower() in ['.png', '.jpg', '.jpeg', '.exr']:
                image = {'id': f'{identifier}-IMG{number}', 'path': str(path), 'execution_id': identifier,
                         'runtime_path': runtime_path, 'scene_correspondence': 'co_captured_only'}
                renders.append(image)
                images.append(image['id'])
        loaded_ids = list(dict.fromkeys(row['state_id'] for row in loads if row['state_id']))
        has_logs = any((capture / name).is_file() for name in logs)
        traceback = any('Traceback (most recent call last)' in text for text in logs.values()) if has_logs else None
        syntax_error = any(re.search(r'^\s*(SyntaxError|IndentationError|TabError):', text, re.MULTILINE)
                           for text in logs.values()) if has_logs else None
        # These markers expose recorded errors; their absence does not prove success.
        python_error = (traceback or syntax_error) if has_logs else None
        python_command = any(arg in argv for arg in ['--python', '-P', '--python-expr'])
        python_status = ('failed_recorded' if python_error or (result and result.get('exit_code') not in [None, 0])
                         else 'unknown') if python_command else 'not_applicable'
        execution = {'id': identifier, 'order': index, 'command': str(capture / 'command.json'),
            'argv': argv, 'cwd': command.get('cwd'), 'started_at': command.get('started_at'),
            'execution_result': result, 'status': 'unknown' if result is None or result.get('exit_code') is None else
                'command_succeeded' if result.get('exit_code') == 0 else 'command_failed',
            'invocation_kind': 'version_query' if '--version' in argv else
                'python_script' if any(arg in argv for arg in ['--python', '-P']) else
                'python_expression' if '--python-expr' in argv else 'other_command',
            'sources': [str(path) for path in sources], 'source_versions': versions,
            'saved_states': [row['path'] for row in states if row['execution_id'] == identifier],
            'renders': [row['path'] for row in renders if row['execution_id'] == identifier],
            'saved_state_ids': saved, 'produced_scene_ids': produced, 'render_ids': images,
            'previous_saved_state_ids': list(previous), 'loaded_inputs': loads,
            'state_before': loaded_ids[0] if len(loaded_ids) == 1 else None,
            'before_state_reason': 'Recorded load with qualified latest-path association; see loaded_inputs.' if loaded_ids else
                'No saved input state is established by the recorded load logs. Previous saves are not inputs.',
            'sdk_tool_id': linked, 'sdk_tool_candidates': candidates,
            'sdk_link_status': link_status,
            'python_traceback_recorded': traceback,
            'python_error_recorded': python_error, 'python_execution_status': python_status,
            'log_evidence': log_lines, 'stdout': str(capture / 'stdout.log'), 'stderr': str(capture / 'stderr.log'),
            'transition_status': 'semantic_change_unknown; command success or a saved file alone is not a semantic transition'}
        executions.append(execution)
        if produced:
            previous = produced
            for state in states:
                if state['id'] in produced:
                    latest[state['runtime_path']] = state['id']
    # Shell copies or other writes outside a captured Blender execution may replace
    # a path. Do not silently bind a subsequent load to an older capture.
    tools_by_id = {tool['id']: tool for tool in tools}
    covered = {execution['sdk_tool_id'] for execution in executions if execution['sdk_tool_id']}
    scene_by_id = {state['id']: state for state in states}
    executions_by_id = {execution['id']: execution for execution in executions}
    for execution in executions:
        current_tool = tools_by_id.get(execution['sdk_tool_id'])
        for loaded in execution['loaded_inputs']:
            identifier = loaded['state_id']
            source = scene_by_id.get(identifier)
            source_execution = executions_by_id.get(source['execution_id']) if source else None
            source_tool = tools_by_id.get(source_execution['sdk_tool_id']) if source_execution else None
            after = max((row['locator']['event_index'] for row in source_tool['results']), default=-1) if source_tool else -1
            before = current_tool['locator']['event_index'] if current_tool else None
            risks = [tool['id'] for tool in tools if before is not None and after < tool['locator']['event_index'] < before
                and tool['id'] not in covered and (
                    tool['name'] in ['Write', 'Edit'] and '.blend' in tool['input'].get('file_path', '') or
                    tool['name'] == 'Bash' and '.blend' in tool['input'].get('command', ''))]
            command_text = current_tool['input'].get('command', '') if current_tool else ''
            if '.blend' in command_text and re.search(r'\bcp\s|\bmv\s|shutil\.copy|write_bytes\(', command_text):
                risks.append(current_tool['id'])
            loaded['intervening_file_operation_tool_ids'] = list(dict.fromkeys(risks))
            if risks or current_tool is None or (source_execution is not None and source_tool is None):
                loaded['candidate_state_ids'] = [identifier] if identifier else []
                loaded['state_id'] = None
                loaded['version_binding'] = 'unknown; SDK ordering or intervening file operations do not establish the input version'
        loaded_ids = list(dict.fromkeys(row['state_id'] for row in execution['loaded_inputs'] if row['state_id']))
        execution['state_before'] = loaded_ids[0] if len(loaded_ids) == 1 and len(execution['loaded_inputs']) == 1 else None
        if execution['state_before'] is None:
            execution['before_state_reason'] = 'No unique input snapshot is established; see recorded load paths, candidates and version limits.'
    retained = run / 'workspace/scene.blend'
    if retained.is_file():
        states.append({'id': prefix + '-FINAL', 'path': str(retained), 'role': 'retained_delivery',
                       'execution_id': None, 'runtime_path': '/app/scene.blend'})
    for state in states:
        state['structured_records'] = [dict(row, id=f'{state["id"]}-Q{index}') for index, row in enumerate(extractions, 1)
            if row['scene_path'] == state['path']]
        # Copy equivalence reuses only saved files in this permitted trajectory.
        # It neither invents temporal succession nor proves a student loaded them.
        state['identical_saved_artifact_ids'] = [other['id'] for other in states
            if other['id'] != state['id'] and Path(other['path']).read_bytes() == Path(state['path']).read_bytes()]
    by_state = {state['id']: state for state in states}
    for state in states:
        state['equivalent_state_record_ids'] = [row['id'] for identifier in state['identical_saved_artifact_ids']
            for row in by_state[identifier]['structured_records'] if row['opened'] and row['path']]
    attachments = []
    for path in sorted((run / 'bridge').glob('*/image_attachments.json')):
        for row in read(path, []):
            attachments.append({'id': f'{prefix}-V{len(attachments)+1}', 'manifest': str(path),
                'request_id': path.parent.name, 'attachment_index': row['attachment_index'],
                'media_type': row['media_type'],
                'path': str(path.parent / Path(row['path']).name) if (path.parent / Path(row['path']).name).is_file() else None,
                'associations': row.get('associations', []),
                'origin': 'student_model_request_image_attachment'})
    for observation in observations:
        image_bytes = observation.pop('_bytes')
        observation['matching_render_ids'] = [row['id'] for row in renders
            if image_bytes is not None and Path(row['path']).read_bytes() == image_bytes]
        observation['model_attachment_ids'] = [row['id'] for row in attachments
            if any(item.get('tool_call_id') == observation['tool_use_id'] for item in row['associations'])]
        observation['limit'] = 'Image returned/requested, not proof of attention, diagnosis or hidden reasoning.'
    for execution in executions:
        tool = tools_by_id.get(execution['sdk_tool_id'])
        execution['sdk_result_ids'] = [row['id'] for row in tool['results']] if tool else []
        execution['student_image_observation_ids'] = [row['id'] for row in observations
            if set(row['matching_render_ids']).intersection(execution['render_ids'])]
    return {'executions': executions, 'scene_states': states, 'render_artifacts': renders,
            'sdk_tools': tools, 'student_observations': observations, 'model_image_attachments': attachments,
            'independent_evaluations': [{'id': f'{prefix}-E{index}', 'path': str(path),
                'origin': 'externally_associated_independent_evaluation_not_student_behavior'}
                for index, path in enumerate(evaluations, 1)]}


def link_semantic_evidence(output, catalog):
    """Qualify each Agent claim against the same recorded attempt, without semantics."""
    if not isinstance(output, dict):
        return output
    trajectories = {row['id']: row for row in catalog}
    states = output.get('states', [])
    state_ids = [item.get('id') for item in states]
    state_by_id = {item['id']: item for item in states if item.get('id') and state_ids.count(item['id']) == 1}
    linked = dict(output)
    for key in ['states', 'transitions']:
        linked[key] = []
        ids = [item.get('id') for item in output.get(key, [])]
        for item in output.get(key, []):
            row = trajectories.get(item.get('trajectory_id'), {})
            available = {fact['id']: fact for fact in row.get('evidence_records', [])}
            references = item.get('evidence_ids', [])
            unknown = [value for value in references if value not in available or not available[value]['available']]
            kinds = {available[value]['kind'] for value in references if value in available and available[value]['available']}
            issues = []
            if not item.get('id') or ids.count(item.get('id')) != 1:
                issues.append('Duplicate semantic ID')
            required = {'saved_scene', 'render', 'student_observation'} if key == 'states' else {'execution'}
            if not kinds.intersection(required):
                issues.append('Missing recorded state or execution reference')
            checks = []
            if key == 'transitions':
                executions = [value for value in row.get('executions', []) if value['id'] in references]
                endpoints = {}
                for endpoint in ['before', 'after']:
                    state = state_by_id.get(item.get(endpoint))
                    if state is None or state.get('trajectory_id') != item.get('trajectory_id'):
                        endpoints[endpoint] = set()
                        issues.append(endpoint + ': missing, duplicate or wrong-trajectory semantic state')
                        continue
                    state_refs = state.get('evidence_ids', [])
                    if any(value not in available or not available[value]['available'] for value in state_refs):
                        issues.append(endpoint + ': unavailable fact reference')
                    endpoints[endpoint] = set(state_refs)
                    for scene in row.get('scene_states', []):
                        if scene['id'] in state_refs:
                            endpoints[endpoint].update(scene['identical_saved_artifact_ids'])
                for execution in executions:
                    before = endpoints['before']
                    after = endpoints['after']
                    loaded = any(value['state_id'] in before for value in execution['loaded_inputs'])
                    historical = bool(before.intersection(execution['previous_saved_state_ids']))
                    output_scene = bool(after.intersection(execution['produced_scene_ids']))
                    output_image = bool(after.intersection(execution['render_ids'] + execution['student_image_observation_ids']))
                    checks.append({'execution_id': execution['id'], 'loaded_before': loaded,
                        'historical_reference_before': historical, 'saved_scene_after': output_scene,
                        'render_or_observation_after': output_image,
                        'invocation_kind': execution['invocation_kind'],
                        'python_traceback_recorded': execution['python_traceback_recorded'],
                        'python_error_recorded': execution.get('python_error_recorded'),
                        'python_execution_status': execution.get('python_execution_status', 'unknown')})
                if not any((check['loaded_before'] or check['historical_reference_before']) and
                           (check['saved_scene_after'] or check['render_or_observation_after']) for check in checks):
                    issues.append('No single recorded attempt associates both endpoints; partial experience remains available')
            status = 'references_resolved_semantics_unverified' if not unknown and not issues else 'uncertain'
            linked[key].append({**item, 'evidence_linkage': {'status': status, 'unresolved_ids': unknown,
                'uncertainties': issues, 'attempt_checks': checks,
                'reason': 'Historical reference is not an input; fact links do not prove semantic comparability, method differences or success.'}})
    return linked
