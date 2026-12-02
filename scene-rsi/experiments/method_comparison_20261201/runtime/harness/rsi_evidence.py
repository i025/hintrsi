"""Mechanical evidence indexing, semantic-reference expansion and prespecified selection."""
import json
from pathlib import Path

from trajectory_execution import execution_evidence
from contrast_evidence import contrast_input


def read(path, default=None):
    path = Path(path)
    return json.loads(path.read_text()) if path.is_file() else default


def initial_checkpoint(run):
    run = Path(run)
    recorded = [run / 'checkpoint']
    for name in ['inputs/invocation.json', 'status.json']:
        value = read(run / name, {}).get('checkpoint')
        if value:
            path = Path(value)
            recorded.append(path if path.is_absolute() else run / path)
    return next((str(path.resolve()) for path in recorded if (path / 'scene.blend').is_file()), None)


def trajectory_catalog(runs, evaluations=None):
    records = []
    for number, value in enumerate(runs, 1):
        run = Path(value)
        checkpoint = initial_checkpoint(run)
        evaluation_paths = (evaluations or {}).get(str(run), [])
        facts = execution_evidence(run, f'R{number}', checkpoint, evaluation_paths)
        for item in facts['independent_evaluations']:
            source = Path(item['path'])
            if source.is_dir() or source.suffix != '.json':
                item['evaluation_directory'] = str(source)
                item['path'] = str(source / 'feedback.json')
            item['origin'] = 'independent_evaluation_feedback_not_student_behavior'
        reference = run / 'inputs/reference.png'
        if not reference.exists():
            reference = run / 'workspace/reference.png'
        evidence = []
        for key, kind in [('executions', 'execution'), ('scene_states', 'saved_scene'),
                          ('render_artifacts', 'render'), ('sdk_tools', 'sdk_tool'),
                          ('student_observations', 'student_observation'), ('model_image_attachments', 'model_image'),
                          ('independent_evaluations', 'independent_evaluation')]:
            for item in facts[key]:
                evidence.append({'id': item['id'], 'kind': kind,
                    'path': item.get('path') or item.get('command') or (item.get('locator') or {}).get('path')})
                for child_key, child_kind in [('source_versions', 'source_version'), ('results', 'sdk_result'),
                                              ('structured_records', 'posthoc_state')]:
                    evidence += [{'id': child['id'], 'kind': child_kind,
                                  'path': child.get('path') or child.get('locator', {}).get('path')}
                                 for child in item.get(child_key, [])]
        for item in evidence:
            item['available'] = bool(item['path'] and Path(item['path']).exists())
        records.append({'id': f'R{number}', 'run': str(run), 'evidence_records': evidence, 'reference_image': str(reference) if reference.exists() else None, **facts,
            'sdk_trajectory': str(run / 'capture/trajs.json') if (run / 'capture/trajs.json').is_file() else None,
            'sdk_trajectory_status': 'available' if (run / 'capture/trajs.json').is_file() else 'not_saved',
            'retained_scene': str(run / 'workspace/scene.blend') if (run / 'workspace/scene.blend').exists() else None,
            'existing_state_records': [str(run / name) for name in ['analysis/technical/capture/final_state.json',
                'analysis/technical/capture/checkpoint_states.json'] if (run / name).is_file()] +
                [str(path) for path in sorted((run / 'analysis/technical/capture/states').rglob('*.json'))],
            'state_record_origin': 'Posthoc extraction from actually saved student scenes, not proof of student observation',
            'initial_checkpoint': checkpoint, 'evaluations': evaluation_paths,
            'checkpoint_kind': 'retained_student_state',
            'checkpoint': str(run / 'workspace') if (run / 'workspace/scene.blend').exists() else None,
            'limits': 'Saved artifacts are observations available posthoc, not proof the student inspected them.'})
    return records


def field(value, path):
    for key in path.split('.'):
        if not isinstance(value, dict) or key not in value:
            return None
        value = value[key]
    return value


def frozen_view_compliance(pair):
    """Classify recorded saved-scene checks without treating them as image verification."""
    task = pair.get('task') or {}
    if not (task.get('frozen_view_snapshot') or task.get('frozen_view')):
        return {'status': 'not_required'}
    sides = {name: (((pair.get(name) or {}).get('student_result') or {}).get('camera_render_check') or {}).get('status', 'unknown')
             for name in ['parent', 'candidate']}
    status = 'changed' if 'changed' in sides.values() else 'matched' if all(value == 'matched' for value in sides.values()) else 'unknown'
    return {'status': status, 'sides': sides}


def select_candidate(comparison, functional, protocol):
    """No weighted score; every externally fixed gate retains missing values."""
    checks = []
    pairs = (comparison or {}).get('pairs', [])
    if not pairs:
        return {'decision': 'insufficient', 'reason': 'No paired outcomes', 'checks': []}
    # A functional evaluator is independent of the acquiring agent. Its judgments
    # and recorded executions remain evidence, not a proof of universal capability.
    functional_ok = (functional or {}).get('verified_checks_passed')
    checks.append({'kind': 'functional_validation', 'value': functional_ok})
    for pair in pairs:
        view = frozen_view_compliance(pair)
        if view['status'] != 'not_required':
            checks.append({'kind': 'frozen_view', 'pair': pair['pair_id'], 'status': view['status'],
                           'value': True if view['status'] == 'matched' else None})
        for requirement in protocol['requirements']:
            value = field(pair['candidate'].get('evaluation_feedback'), requirement['path'])
            checks.append({'pair': pair['pair_id'], 'path': requirement['path'],
                           'value': None if value is None else value == requirement['equals']})
    improved = 0
    for pair in pairs:
        gains = []
        for rule in protocol['metrics']:
            difference = pair['metric_differences'].get(rule['name'], {}).get('candidate_minus_parent')
            gain = difference * (1 if rule['direction'] == 'higher' else -1) if isinstance(difference, (int, float)) else None
            checks.append({'pair': pair['pair_id'], 'metric': rule['name'], 'gain': gain,
                'value': None if gain is None else gain >= -rule['max_regression']})
            gains.append(gain is not None and gain >= rule['min_improvement'])
        improved += bool(gains) and all(gains) and frozen_view_compliance(pair)['status'] in ['matched', 'not_required']
    values = [item['value'] for item in checks]
    decision = 'reject' if False in values else 'insufficient' if None in values else 'accept' if improved >= protocol['min_improving_pairs'] else 'keep_parent'
    return {'decision': decision, 'checks': checks, 'improving_pairs_on_all_metrics': improved,
            'protocol': protocol, 'reason': 'Conjunction of frozen functional, delivery, technical and metric gates; no composite score.'}


def library_form(library):
    """The original freeze form limits, recorded separately from acquired capability."""
    library = Path(library)
    paths = [path for path in library.rglob('*') if path.is_file()]
    words = sum(len(path.read_text().split()) for path in paths if path.suffix in ('.md', '.json'))
    lines = sum(sum(bool(line.strip()) for line in path.read_text().splitlines()) for path in paths if path.suffix == '.py')
    size = sum(path.stat().st_size for path in paths)
    syntax_errors = []
    for path in paths:
        if path.suffix == '.py':
            try:
                compile(path.read_text(), str(path), 'exec')
            except SyntaxError as error:
                syntax_errors.append({'file': str(path), 'error': str(error)})
    eligible = ((library / 'SKILL.md').is_file() and (library / 'capabilities.json').is_file()
                and words <= 6000 and lines <= 1200 and size <= 120 * 1024
                and all(path.suffix in ('.md', '.py', '.json') for path in paths) and not syntax_errors)
    return {'eligible': eligible, 'words': words, 'nonblank_python_lines': lines, 'bytes': size,
            'syntax_errors': syntax_errors, 'files': [str(path.relative_to(library)) for path in paths],
            'criteria_source': 'run_capability_acquisition.freeze form limits, unchanged. Passing is not functional validation or acquisition.'}


def manifest_entries(manifest):
    """Read the entry-point layouts present in the existing capability libraries."""
    items = [item for key in ['capabilities', 'units', 'modules'] for item in manifest.get(key, [])]
    return [(item.get('module', manifest.get('module')), entry)
            for item in items for entry in item.get('entry_points', [])]


def capability_ledger(library, acquisition, functional, comparison):
    syntax = []
    for path in Path(library).rglob('*.py') if library else []:
        try:
            compile(path.read_text(), str(path), 'exec')
            status = 'parseable'
        except SyntaxError:
            status = 'syntax_error'
        syntax.append({'file': str(path), 'status': status})
    adoption = []
    for pair in (comparison or {}).get('pairs', []):
        for version in ['parent', 'candidate']:
            feedback = pair[version].get('evaluation_feedback') or {}
            run = Path(pair[version]['attempt']['student_run'])
            captured = execution_evidence(run, 'A', None, []) if run.exists() else {}
            sdk_tool_ids = {tool['id']: tool['tool_use_id'] for tool in captured.get('sdk_tools', [])}
            recorded_reads = None
            capability_tools = None
            runtime_calls = []
            events = run / 'capture/trajs.json'
            if events.exists():
                rows = json.loads(events.read_text())
                blocks = [block for line in rows['trajectories']['main_agent'].splitlines()
                          for block in json.loads(line).get('message', {}).get('content', [])]
                capability_tools = [{'tool_use_id': block.get('id'), 'tool': block.get('name'), 'input': block.get('input')}
                    for block in blocks if block.get('name') and '/capabilities' in str(block.get('input', {}))]
                recorded_reads = [row for row in capability_tools if row['tool'] == 'Read']
                calls = {block['id']: block for block in blocks if block.get('id') and block.get('name') == 'Bash'}
                for block in blocks:
                    identifier = block.get('tool_use_id')
                    call = calls.get(identifier, {})
                    command = call.get('input', {}).get('command', '')
                    content = block.get('content', '')
                    if '/inspection/trace_capability_calls.py' not in command or block.get('is_error') or not isinstance(content, str):
                        continue
                    matching = []
                    for execution in captured.get('executions', []):
                        argv = execution['argv']
                        probe = '/inspection/trace_capability_calls.py'
                        if (sdk_tool_ids.get(execution['sdk_tool_id']) != identifier or execution['sdk_link_status'] != 'unique_recorded_stdout_match'
                                or execution['status'] != 'command_succeeded' or execution['python_error_recorded'] is not False
                                or probe not in argv or argv[argv.index(probe) - 1] not in ('--python', '-P')):
                            continue
                        scripts = [argv[index + 1] for index, value in enumerate(argv[:-1])
                                   if value in ('--python', '-P') and index > argv.index(probe)]
                        if not any(version['role'] == 'command_script' and version['path'] ==
                                   str(Path(execution['command']).parent / 'code' / script.removeprefix('/app/'))
                                   for script in scripts if script.startswith('/app/') for version in execution['source_versions']):
                            continue
                        matching.append(execution)
                    for line in content.splitlines():
                        if line.startswith('CAPABILITY_CALL '):
                            try:
                                event = json.loads(line[len('CAPABILITY_CALL '):])
                            except json.JSONDecodeError:
                                continue
                            captures = [item['command'] for item in matching
                                        if line in Path(item['stdout']).read_text(errors='replace').splitlines()]
                            if captures:
                                runtime_calls.append({'tool_use_id': identifier, 'blender_captures': captures, **event})
            facts_path = field(feedback, 'technical.evidence.result.code_facts')
            facts = read(facts_path, {}) if facts_path else {}
            manifest = read(run / 'library/capabilities.json', {})
            entries = manifest_entries(manifest)
            runtime_calls = [event for event in runtime_calls
                if any(event.get('file') in ['/app/library/' + str(module), '/capabilities/' + str(module)]
                       and event.get('function') == entry for module, entry in entries)]
            for event in runtime_calls:
                matches = [item.get('id') for item in manifest.get('capabilities', [])
                           if event.get('file') in ['/app/library/' + str(item.get('module')), '/capabilities/' + str(item.get('module'))]
                           and event.get('function') in item.get('entry_points', [])]
                event['capability_id'] = next((value for value in matches if value), None)
            static = []
            for source in facts.get('source_records', []):
                imports = source.get('imports', [])
                calls = source.get('static_call_sites', {})
                for module, entry in entries:
                    names = [name for name in calls if name == entry or name.endswith('.' + entry)]
                    matching_imports = [value for value in imports if module and Path(module).stem in value]
                    if names or matching_imports:
                        static.append({'source': source.get('path'), 'phase': source.get('phase'),
                            'module': module, 'entry_point': entry, 'matching_imports': matching_imports,
                            'matching_call_sites': {name: calls[name] for name in names}})
            adoption.append({'pair_id': pair['pair_id'], 'version': version, 'skill_in_prompt': field(feedback, 'inputs.skill_in_prepared_prompt'),
                'recorded_reads': recorded_reads, 'capability_tool_requests': capability_tools,
                'static_calls_evidence': facts_path, 'static_entry_mentions': static,
                'actual_executions': captured.get('executions'), 'saved_scene_states': captured.get('scene_states'),
                'student_observations': captured.get('student_observations'),
                'runtime_calls': runtime_calls or None, 'reimplementation': None, 'observable_capability_effect': None,
                'independent_task_outcome': pair.get('metric_differences'),
                'causal_transfer_benefit': None,
                'interpretation': 'Static names and observed scenes require review for semantic relation; missing runtime evidence does not establish non-use.'})
    return {'hypotheses': (acquisition or {}).get('capabilities', []), 'written_library': str(library) if library else None,
        'syntax': syntax, 'adoption_evidence': adoption, 'form_eligibility': library_form(library) if library else None, 'functional_checks': functional, 'independent_task_evidence': comparison,
        'adoption_levels': ['skill_in_prompt', 'recorded_read', 'static_call', 'runtime_call',
                            'reimplementation', 'observable_effect', 'transfer_benefit'],
        'runtime_call_limit': ('The natural Student environment does not mount the optional independent-validation probe. '
            'Only an explicitly installed probe in a recorded command can record Python entries; '
            'uninstrumented or unrecorded calls remain unknown. A functional-validation trace is not a student observation. '
            'Entry is not effect or transfer.'),
        'limits': 'Parsing, callable checks, functional tests, student adoption and transfer are distinct. Agent assertions do not promote a library.'}
