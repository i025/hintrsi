"""Link Agent comparisons and hypotheses to allowed, recorded attempts."""


def contrast_input(states, alignment, catalog=None):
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
    return {'comparison_groups': groups, 'unresolved': unresolved,
            'unmatched': alignment.get('unmatched', []), 'state_limits': states.get('limitations'),
            'alignment_limits': alignment.get('limitations')}


def link_ctcd_evidence(output, comparisons):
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
        allowed = set()
        for group in selected:
            for member in group['members']:
                if member['transition']['id'] in refs:
                    allowed.update(member['transition'].get('evidence_ids', []))
        extra = [value for value in hypothesis.get('evidence_ids', []) if value not in allowed]
        if len({(row['trajectory_id'], row['execution_id']) for row in attempts
                if row['execution_id'] in hypothesis.get('evidence_ids', [])}) < 2:
            issues.append('Fewer than two corresponding execution IDs cited')
        if extra:
            issues.append('Facts not cited by the referenced attempts: ' + ', '.join(extra))
        origins = hypothesis.get('knowledge_origins') or {}
        origin_view = {name: origins.get(name, 'unknown') if isinstance(origins, dict) else 'unknown'
                       for name in ['contrastive_execution', 'teacher_prior', 'model_prior', 'gt']}
        linked['hypotheses'].append({**hypothesis, 'origin_record': {
            'agent_declared': origin_view, 'verification': 'Origin attributions are unverified Agent claims; unknown is not absence.'},
            'contrast_evidence_linkage': {
            'status': 'eligible_for_semantic_assessment' if not issues else 'unresolved_hypothesis',
            'uncertainties': issues, 'matched_attempts': [{'trajectory_id': row['trajectory_id'],
                'execution_id': row['execution_id'], 'transition_id': row['transition_id']} for row in attempts],
            'meaning': 'Reference resolution only; differences, comparability and knowledge origin require independent judgment.'}})
    return linked
