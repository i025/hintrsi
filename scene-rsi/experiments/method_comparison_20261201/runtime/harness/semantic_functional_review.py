"""Independent, bounded semantic review of a recorded functional validation."""
import argparse
import copy
import json
from pathlib import Path

from run_capability_acquisition import write
import run_research_agent as research
from trajectory_execution import execution_evidence


def prepare(directory, validation, budget, reasoning_effort='low', model='gpt-6.1-terra'):
    validation = Path(validation).resolve()
    record = json.loads((validation / 'research.json').read_text())
    if record['role'] != 'functional_validation' or record['status'] != 'collected':
        raise ValueError('A collected independent functional-validation session is required.')
    inputs = record['configuration']['inputs']
    validation_index = json.loads((validation / 'inputs/evidence_index.json').read_text())
    parent_selection = next(row for row in validation_index['selections']['evidence']
                            if row['source'] == inputs['parent_library'])
    parent = validation / parent_selection['path'].lstrip('/')
    candidate = validation / 'seed/library'
    captured = execution_evidence(validation / 'session', 'V', None, [])
    tool_ids = {row['id']: row['tool_use_id'] for row in captured['sdk_tools']}
    execution_links = [{'tool_use_id': tool_ids.get(execution['sdk_tool_id']), 'source_snapshot': version['path']}
        for execution in captured['executions']
        if execution['sdk_link_status'] == 'unique_recorded_stdout_match'
        and execution['status'] == 'command_succeeded' and execution['python_error_recorded'] is False
        for version in execution['source_versions'] if version['role'] == 'command_script']
    # The validated snapshot is the input. Never substitute a later candidate.
    sources = [parent, candidate, validation / 'research.json', validation / 'session/capture']
    if (validation / 'session/workspace/result.json').is_file():
        sources.append(validation / 'session/workspace/result.json')
    research.prepare(directory, {
        'role': 'semantic_functional_review', 'library': str(candidate),
        'inputs': {'validation': record['output'], 'parent_library_source': str(parent), 'execution_links': execution_links,
                   'validated_candidate_source': str(candidate),
                   'note': 'Use the evidence index to locate each original file. Inspect captured execution-time source, not just workspace source.'},
        'evidence': [str(path) for path in sources], 'development_gt': [], 'gt_authorized': False,
        'model': model, 'reasoning_effort': reasoning_effort, 'budget': budget,
        'source_scope': {'purpose': 'independent functional semantic review',
                         'validation_session': str(validation), 'student_transfer': 'not evaluated'}})
    return Path(directory)


def _check_review(review, rows, sources, execution_links):
    """Require reviewer citations to resolve to the same captured test and tool call."""
    if (not review.get('rationale') or not review.get('supported_scope') or
            not review.get('limitations') or not review.get('check_ids') or not review.get('tool_use_ids')):
        return False
    citations = set(review.get('evidence_paths') or [])
    if (not citations or not citations <= set(sources.values())
            or not any(path.endswith('/trajs.json') for path in citations)):
        return False
    for identifier in review['check_ids']:
        matches = [row for row in rows if row.get('id') == identifier]
        if len(matches) != 1:
            return False
        row = matches[0]
        if (row.get('status') != 'passed' or not row.get('execution_linked') or
                not row.get('test_source_recorded') or not row.get('output_recorded') or
                not set(review['tool_use_ids']) & set(row.get('observed_result_ids') or [])):
            return False
        found = False
        for snapshot in row.get('test_source_snapshots') or []:
            path = Path(snapshot)
            code = next((part for part in path.parents if part.name == 'code'), None)
            if code is None:
                continue
            capture = code.parent
            required = [sources.get(str(path))] + [sources.get(str(capture / name))
                       for name in ('command.json', 'stdout.log', 'stderr.log', 'result.json')]
            if not all(required) or not set(required) <= citations:
                continue
            marker = row.get('result_marker')
            stdout = (capture / 'stdout.log').read_text(errors='replace')
            actual = [call for call in row.get('actual_tool_calls', [])
                      if call.get('tool_use_id') in review['tool_use_ids']
                      and call.get('tool_use_id') in row.get('observed_result_ids', [])
                      and {'tool_use_id': call.get('tool_use_id'), 'source_snapshot': str(path)} in execution_links
                      and not call.get('is_error') and row.get('test_source') in (call.get('command') or '')
                      and isinstance(call.get('result'), str) and marker and marker in call['result'] and marker in stdout]
            if actual:
                found = True
        if not found:
            return False
    return True


def _failure_review(failure, review, sources):
    """A revised script does not erase a failure without independent review."""
    link = failure.get('supersession_evidence') or {}
    if (review.get('failed_check_id') != failure.get('id') or
            review.get('replacement_check_id') != link.get('replacement_check_id') or
            review.get('assessment') != 'supported' or review.get('conclusion') != 'test_script_error' or
            not review.get('rationale') or not review.get('limitations')):
        return False
    calls = {link.get('failed_tool_use_id'), link.get('replacement_tool_use_id')}
    calls.update(call['tool_use_id'] for call in link.get('diagnostic_tool_calls', []))
    if None in calls or not calls <= set(review.get('tool_use_ids') or []):
        return False
    citations = set(review.get('evidence_paths') or [])
    if not citations <= set(sources.values()) or not any(path.endswith('/trajs.json') for path in citations):
        return False
    for name in ('failed_test_snapshot', 'replacement_test_snapshot'):
        snapshot = Path(link.get(name) or '')
        code = next((part for part in snapshot.parents if part.name == 'code'), None)
        if code is None:
            return False
        capture = code.parent
        required = [sources.get(str(snapshot))] + [sources.get(str(capture / name))
                    for name in ('command.json', 'stdout.log', 'stderr.log', 'result.json')]
        if not all(required) or not set(required) <= citations:
            return False
    return True


def apply_review(validation, semantic, evidence_index, execution_links):
    """Associate an independent semantic judgment with mechanically linked tests.

    A true result is an explicitly scoped model judgment, not human review,
    proof on every input, selection, promotion or evidence of student transfer.
    """
    result = copy.deepcopy(validation)
    sources = {row['source']: row['path'] for row in evidence_index.get('files', []) if row.get('available')}
    claims = semantic.get('changed_claims') or []
    regressions = semantic.get('regression_reviews') or []
    checks = validation.get('checks') or []
    retained = validation.get('regression_checks') or []
    changed = set(validation.get('changed_files') or [])
    selections = evidence_index.get('selections', {}).get('evidence', [])
    parent_prefix = selections[0]['path'] + '/' if len(selections) > 0 else None
    candidate_prefix = selections[1]['path'] + '/' if len(selections) > 1 else None
    public = semantic.get('public_content') or {}
    representation = semantic.get('representation') or {}
    failures = [row for row in checks + retained
                if row.get('supersession_status') == 'linked_script_revision_diagnosis_requires_semantic_review']
    failure_reviews = semantic.get('failure_reviews') or []
    failures_ok = all(len([review for review in failure_reviews if _failure_review(row, review, sources)]) == 1
                      for row in failures)
    if validation.get('supersession_review_required') and not failures:
        failures_ok = False
    cited_public = set(public.get('evidence_paths') or [])
    public_ok = (public.get('assessment') == 'supported' and public.get('rationale')
                 and cited_public and cited_public <= set(sources.values())
                 and candidate_prefix and any(path.startswith(candidate_prefix) for path in cited_public))
    if validation.get('representation_match') is not None:
        representation_ok = (representation.get('assessment') == 'supported' and representation.get('rationale')
                             and set(representation.get('evidence_paths') or []) <= set(sources.values())
                             and bool(representation.get('evidence_paths')))
    else:
        representation_ok = True
    supported_claims = all(row.get('assessment') == 'supported' and row.get('claim') and row.get('capability_id')
        and _check_review(row, checks, sources, execution_links)
        and (candidate_prefix and candidate_prefix + str(row.get('changed_file')) in row.get('evidence_paths', [])
             or candidate_prefix and candidate_prefix + str(row.get('changed_file')) not in sources.values()
             and parent_prefix and parent_prefix + str(row.get('changed_file')) in row.get('evidence_paths', []))
        and all(row.get('changed_file') in item.get('changed_files_linked', [])
                and row.get('capability_id') == item.get('capability_id')
                for item in checks if item.get('id') in row['check_ids']) for row in claims)
    supported_regressions = all(row.get('assessment') == 'supported' and row.get('retained_behavior')
        and _check_review(row, retained, sources, execution_links)
        and parent_prefix and any(path.startswith(parent_prefix) for path in row.get('evidence_paths', []))
        and candidate_prefix and any(path.startswith(candidate_prefix) for path in row.get('evidence_paths', []))
        and all(item.get('parent_behavior_linkage') not in (None, 'unknown')
                and item.get('separate_execution_from_change_checks') is True
                for item in retained if item.get('id') in row['check_ids']) for row in regressions)
    ready = (validation.get('recorded_checks_passed') is True and validation.get('candidate_unchanged_during_checks') is True
             and validation.get('public_content_eligible') is True and semantic.get('overall_assessment') == 'supported'
             and bool(changed) and bool(claims) and {row.get('changed_file') for row in claims} == changed
             and set(validation.get('changed_capability_ids') or []) == {row.get('capability_id') for row in claims}
             and supported_claims and bool(regressions) and supported_regressions and public_ok and representation_ok and failures_ok)
    result['verified_checks_passed'] = True if ready else None
    result['semantic_review'] = copy.deepcopy(semantic)
    result['semantic_review_linkage'] = {'supported_claims': supported_claims, 'supported_regressions': supported_regressions,
        'changed_files_covered': bool(changed) and {row.get('changed_file') for row in claims} == changed,
        'public_content_reviewed': bool(public_ok), 'representation_reviewed': bool(representation_ok),
        'superseded_failures_reviewed': failures_ok,
        'mechanical_validation_recorded': validation.get('recorded_checks_passed') is True}
    result['verified_checks_meaning'] = ('Independent model review of linked tests and actual library contents, restricted to the stated supported scopes; '
        'not exhaustive correctness, human preference, student adoption, transfer or promotion. Missing or disputed evidence stays unknown.')
    return result


def run(directory):
    directory = Path(directory).resolve()
    research.run(directory)
    record = json.loads((directory / 'research.json').read_text())
    inputs = json.loads((directory / 'inputs/research.json').read_text())
    index = json.loads((directory / 'inputs/evidence_index.json').read_text())
    state = record.get('session_state') or {}
    completed = (record.get('status') == 'collected' and state.get('status') == 'completed'
                 and state.get('sdk_status') == 'completed' and state.get('exit_code') == 0
                 and not record.get('execution_error'))
    reviewed = apply_review(inputs['validation'], record.get('output') or {}, index, inputs['execution_links'])
    if not completed:
        reviewed['verified_checks_passed'] = None
    reviewed['semantic_review_completed'] = completed
    reviewed['semantic_review_session'] = str(directory / 'research.json')
    write(directory / 'reviewed_functional.json', reviewed)
    return reviewed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['prepare', 'run'])
    parser.add_argument('--directory', type=Path, required=True)
    parser.add_argument('--input', type=Path)
    args = parser.parse_args()
    if args.stage == 'prepare':
        config = json.loads(args.input.read_text())
        prepare(args.directory, config['validation'], config['budget'], config.get('reasoning_effort', 'low'),
                config.get('model', 'gpt-6.1-terra'))
    else:
        run(args.directory)


if __name__ == '__main__':
    main()
