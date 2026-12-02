"""Link Agent comparisons and hypotheses to allowed, recorded attempts."""
from pathlib import Path


def teacher_evidence(teachers):
    """Index individual teacher claims in the actual structured research input."""
    records = []
    for index, teacher in enumerate(teachers or []):
        output = teacher.get('output') or {}
        prefix = '/research/research.json#/teacher/' + str(index) + '/output'
        for field, kind in [('hypotheses', 'teacher_hypothesis'), ('branches', 'teacher_hint')]:
            for row_index, row in enumerate(output.get(field) or []):
                records.append({'id': 'teacher-' + str(index + 1) + '-' + field + '-' + str(row_index + 1),
                    'kind': kind, 'source_record': teacher.get('record'),
                    'pointer': prefix + '/' + field + '/' + str(row_index), 'content': row,
                    'meaning': 'Teacher proposal or guidance; not a student execution or observed outcome.'})
        origins = output.get('knowledge_origins') or {}
        if isinstance(origins, list):
            for row_index, value in enumerate(origins):
                kind = value.get('type', 'unspecified') if isinstance(value, dict) else 'unspecified'
                records.append({'id': 'teacher-' + str(index + 1) + '-origin-' + str(row_index + 1),
                    'kind': 'teacher_reported_' + str(kind), 'source_record': teacher.get('record'),
                    'pointer': prefix + '/knowledge_origins/' + str(row_index), 'content': value,
                    'meaning': 'Teacher-reported provenance; the underlying observation requires independent verification.'})
        elif isinstance(origins, dict):
            for kind, values in origins.items():
                for row_index, value in enumerate(values if isinstance(values, list) else []):
                    records.append({'id': 'teacher-' + str(index + 1) + '-origin-' + kind + '-' + str(row_index + 1),
                        'kind': 'teacher_reported_' + kind, 'source_record': teacher.get('record'),
                        'pointer': prefix + '/knowledge_origins/' + kind + '/' + str(row_index), 'content': value,
                        'meaning': 'Teacher-reported provenance; the underlying observation requires independent verification.'})
    return records


def contrast_input(states, alignment, catalog=None, posthoc_sources=None):
    states = states or {}
    alignment = alignment or {}
    state_rows = states.get('states', [])
    transition_rows = states.get('transitions', [])
    state_ids = [row.get('id') for row in state_rows]
    transition_ids = [row.get('id') for row in transition_rows]
    state_by_id = {row['id']: row for row in state_rows if row.get('id') and state_ids.count(row['id']) == 1}
    transitions = {row['id']: row for row in transition_rows if row.get('id') and transition_ids.count(row['id']) == 1}
    trajectories = {row['id']: row for row in (catalog or [])}
    groups, unresolved = [], []
    group_ids = [row.get('id') for row in alignment.get('groups', [])]
    for group in alignment.get('groups', []):
        members, attempts, issues = [], [], []
        identifiers = group.get('transition_ids', [])
        if not group.get('id') or group_ids.count(group.get('id')) != 1:
            issues.append('Missing or duplicate group ID')
        if len(set(identifiers)) != len(identifiers):
            issues.append('Duplicate transition reference')
        for identifier in identifiers:
            transition = transitions.get(identifier)
            if transition is None:
                unresolved.append({'group': group.get('id'), 'transition_id': identifier, 'reason': 'Unknown or duplicate transition ID'})
                issues.append('Unknown or duplicate transition: ' + str(identifier))
                continue
            trajectory = trajectories.get(transition.get('trajectory_id'), {})
            available = {fact['id']: fact for fact in trajectory.get('evidence_records', []) if fact.get('available')}
            refs = transition.get('evidence_ids', [])
            invalid = [value for value in refs if value not in available]
            executions = [row for row in trajectory.get('executions', [])
                          if row['id'] in refs and row['id'] in available and row.get('invocation_kind') != 'version_query']
            linked = transition.get('evidence_linkage') or {}
            invalid += linked.get('unresolved_ids', [])
            for endpoint in ['before', 'after']:
                state = state_by_id.get(transition.get(endpoint))
                if transition.get(endpoint) is not None and state is None:
                    invalid.append(str(transition.get(endpoint)))
                if state and (state.get('trajectory_id') != transition.get('trajectory_id') or
                              any(value not in available for value in state.get('evidence_ids', []))):
                    invalid.append(str(transition.get(endpoint)))
            if len(executions) != 1:
                issues.append('Transition must identify one recorded attempt: ' + str(identifier))
            if not trajectory or invalid or not executions:
                issues.append('Unresolved trajectory, facts, or execution for ' + str(identifier))
            for execution in executions:
                attempts.append({'trajectory_id': transition.get('trajectory_id'), 'execution_id': execution['id'],
                    'transition_id': identifier, 'execution': execution,
                    'scene_states': [row for row in trajectory.get('scene_states', []) if row.get('execution_id') == execution['id']],
                    'renders': [row for row in trajectory.get('render_artifacts', []) if row.get('execution_id') == execution['id']],
                    'observations': [row for row in trajectory.get('student_observations', [])
                                     if row['id'] in execution.get('student_image_observation_ids', [])],
                    'reference_image': trajectory.get('reference_image'),
                    'initial_checkpoint': trajectory.get('initial_checkpoint'),
                    'evidence_linkage': transition.get('evidence_linkage'),
                    'observation_limit': 'Image byte match alone does not prove unique origin or timing.'})
            members.append({'transition': transition, 'before': state_by_id.get(transition.get('before')),
                            'after': state_by_id.get(transition.get('after'))})
        distinct = {(row['trajectory_id'], row['execution_id']) for row in attempts}
        if len({row['transition']['id'] for row in members}) < 2:
            issues.append('Fewer than two distinct transition declarations')
        if len(distinct) < 2:
            issues.append('Fewer than two distinct recorded attempts')
        included = {row['trajectory_id'] for row in attempts}
        facts = {fact['id']: fact for key, row in trajectories.items() if key in included for fact in row.get('evidence_records', [])}
        group_refs = group.get('evidence_ids', [])
        member_refs = {value for member in members for value in member['transition'].get('evidence_ids', [])}
        for member in members:
            for endpoint in ['before', 'after']:
                member_refs.update((member.get(endpoint) or {}).get('evidence_ids', []))
        missing = [value for value in group_refs if value not in facts or not facts[value].get('available') or value not in member_refs]
        if missing:
            issues.append('Unknown or unavailable group evidence IDs: ' + ', '.join(missing))
        partial = [{'transition_id': member['transition']['id'],
                    'uncertainties': (member['transition'].get('evidence_linkage') or {}).get('uncertainties', [])}
                   for member in members if (member['transition'].get('evidence_linkage') or {}).get('status') != 'references_resolved_semantics_unverified']
        involved = {row['trajectory_id'] for row in attempts}
        scope = 'cross_trajectory' if len(involved) > 1 else 'within_trajectory' if involved else 'unknown'
        groups.append({'alignment': group, 'members': members, 'attempts': attempts,
            'evidence_linkage': {'status': 'eligible_for_semantic_assessment' if catalog is not None and not issues else 'uncertain',
                'comparison_scope': scope, 'distinct_attempts': len(distinct), 'uncertainties': issues, 'partial_experiences': partial,
                'meaning': 'Recorded distinct attempts only; no claim of comparable conditions, different methods, observed outcome or causation.'}})
    evidence_catalog = []
    for trajectory in (catalog or []):
        locators = {}
        for key in ['sdk_tools', 'student_observations']:
            for row in trajectory.get(key, []):
                locators[row['id']] = row.get('locator')
                for result in row.get('results', []):
                    locators[result['id']] = result.get('locator')
        evidence_catalog.extend({**fact, 'trajectory_id': trajectory['id'],
                                 'locator': locators.get(fact['id'])}
                                for fact in trajectory.get('evidence_records', []))
    return {'comparison_groups': groups, 'evidence_catalog': evidence_catalog,
            'posthoc_sources': posthoc_sources or {},
            'trajectory_roots': {row['id']: row.get('run') for row in (catalog or [])}, 'unresolved': unresolved,
            'unmatched': alignment.get('unmatched', []), 'state_limits': states.get('limitations'),
            'alignment_limits': alignment.get('limitations')}


def link_ctcd_evidence(output, comparisons, evidence_index=None):
    """Keep hypotheses and mark unsupported or inconsistent contrast references."""
    if not isinstance(output, dict):
        return output
    groups = comparisons.get('comparison_groups', [])
    ids = [group['alignment'].get('id') for group in groups]
    by_id = {group['alignment']['id']: group for group in groups if group['alignment'].get('id') and ids.count(group['alignment']['id']) == 1}
    linked = dict(output)
    linked['hypotheses'] = []
    for hypothesis in output.get('hypotheses', []):
        issues = []
        selected = []
        for identifier in hypothesis.get('alignment_group_ids', []):
            group = by_id.get(identifier)
            if not group:
                issues.append('Unknown or duplicate alignment group: ' + str(identifier))
            else:
                selected.append(group)
                if group['evidence_linkage']['status'] != 'eligible_for_semantic_assessment':
                    issues.append('Group has unresolved contrast evidence: ' + str(identifier))
        if not selected:
            issues.append('No actual comparison group referenced')
        members = {member['transition']['id'] for group in selected for member in group['members']}
        refs = hypothesis.get('transition_ids', [])
        if not refs or any(value not in members for value in refs):
            issues.append('Missing or out-of-group transition references')
        attempts = [attempt for group in selected for attempt in group['attempts'] if attempt['transition_id'] in refs]
        if len({(attempt['trajectory_id'], attempt['execution_id']) for attempt in attempts}) < 2:
            issues.append('Fewer than two referenced recorded attempts')
        for group in selected:
            count = {(row['trajectory_id'], row['execution_id']) for row in group['attempts'] if row['transition_id'] in refs}
            if len(count) < 2:
                issues.append('Referenced transitions do not identify two attempts in group: ' + str(group['alignment'].get('id')))
        catalog = {row['id']: row for row in comparisons.get('evidence_catalog', [])}
        visible = None if evidence_index is None else {row['source'] for row in evidence_index.get('files', [])
                                                       if row.get('available')}
        selected_trajectories = {row['trajectory_id'] for row in attempts}
        direct = {}
        for attempt in attempts:
            execution = attempt['execution']
            direct[execution['id']] = ('Recorded Python-command execution with a recorded failure.'
                                       if execution.get('python_execution_status') == 'failed_recorded'
                                       else 'Recorded execution; successful Python outcome is not established by this citation.')
            # A prior state is a historical reference unless a load was recorded.
            # Only the specifically associated state ID is direct, not every fact
            # that a semantic annotation happened to list alongside it.
            member = next(item for group in selected for item in group['members']
                          if item['transition']['id'] == attempt['transition_id'])
            before_refs = (member.get('before') or {}).get('evidence_ids', [])
            loaded = {row.get('state_id') for row in execution.get('loaded_inputs', [])}
            for identifier in before_refs:
                if identifier in loaded:
                    direct[identifier] = 'Recorded loaded-state association; input bytes at load remain unverified.'
                elif identifier in execution.get('previous_saved_state_ids', []):
                    direct[identifier] = 'Previous saved state is a historical reference, not evidence of loading.'
            for row in execution.get('source_versions', []):
                direct[row['id']] = 'Source captured at execution; a captured file is not necessarily executed.'
            for identifier in execution.get('render_ids', []):
                direct[identifier] = 'Render captured during the execution; scene correspondence may be unknown.'
            for identifier in execution.get('student_image_observation_ids', []):
                direct[identifier] = 'Student image linked by byte match; unique origin and timing are not established.'
            if execution.get('sdk_tool_id'):
                direct[execution['sdk_tool_id']] = 'SDK tool linked by the recorded matching method; calls may cover multiple executions.'
            for identifier in execution.get('sdk_result_ids', []):
                direct[identifier] = 'Result of linked SDK tool; it may cover multiple executions.'
            for scene in attempt.get('scene_states', []):
                direct[scene['id']] = 'Scene artifact captured during the execution; backups are not new transitions.'
                for row in scene.get('structured_records', []):
                    direct[row['id']] = 'Independent posthoc extraction of the captured scene.'
        citations = []
        explanations = hypothesis.get('evidence_explanations') or {}
        for identifier in hypothesis.get('evidence_ids', []):
            fact = catalog.get(identifier)
            if not fact or not fact.get('available') or fact.get('trajectory_id') not in selected_trajectories:
                category, reason = 'invalid', 'Unknown, unavailable or outside the referenced trajectories.'
            elif visible is not None and fact.get('path') not in visible:
                category, reason = 'invalid', 'The fact file is not present in the actual authorized evidence view.'
            elif identifier in direct:
                category, reason = 'direct', direct[identifier]
            else:
                category, reason = 'auxiliary', explanations.get(identifier, '')
                if not reason:
                    issues.append('Auxiliary evidence needs a relationship explanation: ' + str(identifier))
            if category == 'invalid':
                issues.append('Invalid evidence ID: ' + str(identifier))
            citations.append({'id': identifier, 'category': category, 'reason': reason,
                              'trajectory_id': fact.get('trajectory_id') if fact else None,
                              'path': fact.get('path') if fact else None,
                              'locator': fact.get('locator') if fact else None})
        if len({(row['trajectory_id'], row['execution_id']) for row in attempts
                if row['execution_id'] in hypothesis.get('evidence_ids', [])}) < 2:
            issues.append('Fewer than two corresponding execution IDs cited')
        # Additional explicitly mounted files may be identified by guest or host path.
        # They remain auxiliary and need an explanation; selection is not support.
        auxiliary_files = []
        for entry in hypothesis.get('auxiliary_evidence', []):
            selected_file = next((row for row in (evidence_index or {}).get('files', [])
                                  if row.get('available') and entry.get('path') in [row['path'], row['source']]), None)
            reason = entry.get('reason', '')
            if selected_file:
                source = Path(selected_file['source'])
                posthoc_sources = comparisons.get('posthoc_sources', {})
                owners = posthoc_sources.get(str(source))
                if owners is not None and (len(owners) != 1 or owners[0] not in selected_trajectories):
                    issues.append('Posthoc source has an unknown, conflicting or unselected trajectory: ' + str(entry.get('path')))
                    selected_file = None
                if selected_file and any(root and key not in selected_trajectories and
                       (source == Path(root) or Path(root) in source.parents)
                       for key, root in comparisons.get('trajectory_roots', {}).items()):
                    selected_file = None
            if not selected_file or not reason:
                issues.append('Auxiliary file must be authorized and have a relationship explanation: ' + str(entry.get('path')))
            auxiliary_files.append({'path': entry.get('path'), 'category': 'auxiliary' if selected_file else 'invalid',
                                    'reason': reason, 'source': selected_file['source'] if selected_file else None,
                                    'scope': selected_file.get('scope') if selected_file else None,
                                    'snapshot_time': selected_file.get('snapshot_time') if selected_file else None,
                                    'workspace_matches_at_collection': selected_file.get('workspace_matches_at_collection') if selected_file else None})
        origins = hypothesis.get('knowledge_origins') or {}
        teacher_by_id = {row['id']: row for row in comparisons.get('teacher_evidence', [])}
        teacher_citations = []
        for identifier in hypothesis.get('teacher_evidence_ids', []):
            record = teacher_by_id.get(identifier)
            if record is None:
                issues.append('Unknown or unauthorized teacher evidence ID: ' + str(identifier))
            teacher_citations.append({'id': identifier, 'category': 'teacher_context' if record else 'invalid',
                                      'record': record, 'meaning': 'Teacher context is not an actual contrast execution.'})
        origin_view = {name: origins.get(name, 'unknown') if isinstance(origins, dict) else 'unknown'
                       for name in ['contrastive_execution', 'teacher_prior', 'model_prior', 'gt']}
        linked['hypotheses'].append({**hypothesis, 'origin_record': {
            'agent_declared': origin_view, 'verification': 'Origin attributions are unverified Agent claims; unknown is not absence.'},
            'contrast_evidence_linkage': {
            'status': 'eligible_for_semantic_assessment' if not issues else 'unresolved_hypothesis',
            'uncertainties': issues, 'citations': citations, 'teacher_citations': teacher_citations, 'auxiliary_files': auxiliary_files, 'matched_attempts': [{'trajectory_id': row['trajectory_id'],
                'execution_id': row['execution_id'], 'transition_id': row['transition_id'],
                'python_execution_status': row['execution'].get('python_execution_status', 'unknown')} for row in attempts],
            'meaning': 'Reference resolution only; differences, comparability and knowledge origin require independent judgment.'}})
    return linked
