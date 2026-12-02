"""Capability-centric RSI orchestration on the fixed Student, Evaluation and SDK entries."""
import argparse
import copy
import json
import os
import resource
from pathlib import Path
import shutil
import signal
import sys
import time

from isolation import ROOT
from run_capability_acquisition import copy_tree, write
import run_student as student
import run_candidate_validation as validation
import run_research_agent as research
import semantic_functional_review as semantic_review
from rsi_evidence import read, trajectory_catalog, contrast_input, select_candidate, capability_ledger, library_form, initial_checkpoint
from trajectory_execution import execution_evidence, link_semantic_evidence
from contrast_evidence import link_ctcd_evidence, teacher_evidence
from run_sdk_session import process_resources
from global_budget import GlobalBudget, BudgetExceeded

sys.path.insert(0, str(ROOT / 'analysis'))
import evaluate_student as evaluation

EXPERIENCES = ['natural_single', 'natural_multiple', 'transfer', 'exploration',
               'same_hint', 'different_hints', 'internal_comparison', 'checkpoint', 'none']
EXTRACTIONS = ['single_summary', 'multi_summary', 'aligned_summary', 'ctcd', 'none']


class BudgetStop(BaseException):
    pass


def inside(path, parent):
    return path == parent or parent in path.parents


def prepare(input_file):
    input_file = Path(input_file).resolve()
    config = read(input_file)
    if config.get('model', 'gpt-6.1-terra') != 'gpt-6.1-terra' or config.get('reasoning_effort', 'low') != 'low':
        raise ValueError('This fixed backend is gpt-6.1-terra / low; no silent model substitution.')
    resolve = lambda value: str((input_file.parent / value).resolve())
    config['output_directory'] = resolve(config['output_directory'])
    library = config.get('initial_library')
    if library:
        config['initial_library'] = resolve(library)
        if not (Path(config['initial_library']) / 'SKILL.md').is_file():
            raise FileNotFoundError('The specified library needs its existing SKILL.md entry point.')
        if inside(Path(config['output_directory']), Path(config['initial_library'])):
            raise ValueError('Use an output outside the source library.')
    elif config.get('without_library') is not True:
        raise ValueError('Specify initial_library or explicitly set without_library=true.')
    if config['mode'] not in ['base', 'component', 'capability']:
        raise ValueError('Unknown research mode.')
    mechanisms = config['mechanisms']
    if mechanisms['experience'] not in EXPERIENCES or mechanisms['extraction'] not in EXTRACTIONS:
        raise ValueError('Unknown experience or extraction mechanism.')
    if mechanisms['extraction'] in ['ctcd', 'aligned_summary'] and not mechanisms['alignment']:
        raise ValueError('Aligned extraction requires semantic alignment.')
    if mechanisms['knowledge_source'] not in ['trajectory', 'gt', 'joint']:
        raise ValueError('Unknown knowledge source.')
    if mechanisms['knowledge_source'] in ['gt', 'joint'] and not mechanisms['gt']:
        raise ValueError('GT knowledge requires the explicit GT mechanism.')
    organization = config.setdefault('research_organization', 'modular')
    if organization not in ['modular', 'integrated']:
        raise ValueError('Research organization must be modular or integrated.')
    if organization == 'integrated':
        if (config['mode'] != 'capability' or mechanisms['knowledge_source'] == 'gt'
                or not mechanisms['alignment'] or mechanisms['extraction'] != 'ctcd'):
            raise ValueError('Integrated learning needs capability mode, trajectory evidence, alignment and CTCD.')
        if 'integrated' not in config['budgets']['roles']:
            raise ValueError('Integrated learning needs its own explicit role budget.')
        if 'integrated' in config.get('gt_roles', []):
            raise ValueError('Integrated learning cannot mount raw development GT.')
    if mechanisms['representation'] not in ['text', 'executable']:
        raise ValueError('Use text or executable representation.')
    control = config.get('exploration_control')
    if control is not None:
        if mechanisms['experience'] not in ['transfer', 'exploration', 'same_hint', 'different_hints', 'internal_comparison', 'checkpoint'] or mechanisms['knowledge_source'] == 'gt':
            raise ValueError('Exploration control requires an enabled teacher and trajectory source.')
        if control.get('initial_state') not in ['fresh', 'shared_checkpoint']:
            raise ValueError('Exploration initial_state must be fresh or shared_checkpoint.')
        if control.get('hint_type') not in ['transfer', 'explore']:
            raise ValueError('Exploration hint_type must be transfer or explore.')
        if control.get('hint_diversity') not in ['same', 'different', 'internal']:
            raise ValueError('Exploration hint_diversity must be same, different or internal.')
        count = control.get('branch_count')
        if type(count) is not int or count < 1 or count > config['limits']['branches_per_round']:
            raise ValueError('Exploration branch_count must be within branches_per_round.')
        if control['hint_diversity'] == 'internal' and count != 1:
            raise ValueError('Internal comparison uses one branch.')
    role_efforts = config.setdefault('role_efforts', {})
    if any(role not in research.ROLES for role in role_efforts):
        raise ValueError('Role efforts may only configure existing research roles.')
    if any(value not in ['low', 'medium', 'high'] for value in role_efforts.values()):
        raise ValueError('Research role effort must be low, medium or high.')
    if config['mode'] != 'base':
        protocol = config['selection_protocol']
        if protocol.get('mode') == 'pairwise_model':
            count = 1 if config.get('single_scene_development_validation') else 2
            if len(config['tasks']['selection']) != count or not config['budgets']['roles'].get('selection'):
                raise ValueError('Pairwise selection requires the configured task count and an explicit independent selector budget.')
            if len(protocol.get('requirements', [])) < 2:
                raise ValueError('Freeze delivery and technical requirements for pairwise selection.')
        elif len(protocol['metrics']) < 2 or len(protocol['requirements']) < 2:
            raise ValueError('Freeze multiple quality gates plus delivery/technical requirements; no single auxiliary-metric promotion.')
        if protocol.get('candidate_order') != 'first_acceptable':
            raise ValueError('This controller supports the fixed first-acceptable protocol.')
    for key in ['rounds', 'candidates_per_round', 'total_candidates', 'branches_per_round', 'teacher_rounds', 'natural_repeats', 'selection_repeats']:
        if config['limits'][key] < 1:
            raise ValueError('Use positive bounded iteration and branch limits.')
    images = {}
    for split in ['development', 'selection', 'final']:
        for task in config['tasks'][split]:
            task['reference_image'] = resolve(task['reference_image'])
            if task.get('gt'):
                task['gt'] = resolve(task['gt'])
            if task.get('checkpoint'):
                task['checkpoint'] = resolve(task['checkpoint'])
            if task.get('frozen_view'):
                task['frozen_view'] = resolve(task['frozen_view'])
            task.pop('reference_source', None)
            path = task['reference_image']
            same_development = (config.get('single_scene_development_validation') and
                                images.get(path) == 'development' and split == 'selection')
            if path in images and images[path] != split and not same_development:
                raise ValueError('Task splits must use disjoint reference paths.')
            images[path] = split
    if config.get('single_scene_development_validation'):
        development, selection = config['tasks']['development'], config['tasks']['selection']
        if (config['selection_protocol'].get('mode') != 'pairwise_model' or len(development) != 1
                or len(selection) != 1 or development[0]['reference_image'] != selection[0]['reference_image']):
            raise ValueError('Single-scene development validation requires the same one development and selection reference and pairwise_model.')
    limit = config.setdefault('trajectory_limit', None)
    if limit is not None and (not isinstance(limit, int) or limit < 1):
        raise ValueError('trajectory_limit is null or a positive number of learning trajectories.')
    if limit is not None and config['use_history']:
        raise ValueError('Bounded trajectory sources require use_history=false. Select prior records explicitly through evidence with source provenance.')
    entries = []
    for value in config.get('evidence', []):
        item = {'path': value} if isinstance(value, str) else dict(value)
        item['path'] = resolve(item['path'])
        for key in ['trajectory_sources', 'gt_sources']:
            item[key] = [resolve(path) for path in item[key]] if item.get(key) is not None else None
        if limit is not None and any(item[key] is None for key in ['trajectory_sources', 'gt_sources']):
            raise ValueError('Bounded evidence needs explicit trajectory_sources and gt_sources, including empty lists for shared nontrajectory evidence.')
        entries.append(item)
    config['evidence'] = entries
    for key in ['historical_runs', 'development_gt']:
        config[key] = [resolve(value) for value in config.get(key, [])]
    if config.get('human_review'):
        config['human_review']['library'] = resolve(config['human_review']['library'])
        if config['human_review'].get('family') not in ('J0', 'Jstar'):
            raise ValueError('Select the frozen J0 or Jstar evaluation family.')
    config['historical_evaluations'] = {resolve(run): [resolve(path) for path in paths]
        for run, paths in config.get('historical_evaluations', {}).items()}
    if any(not config['tasks'][key] for key in ['development', 'selection']):
        raise ValueError('Development and independent selection tasks are required.')
    if (config.get('development_per_round') and not config.get('single_scene_development_validation')
            and len(config['tasks']['development']) < config['limits']['rounds']):
        raise ValueError('One registered development task is required for each round.')
    heldout = [Path(task[key]) for task in config['tasks']['final'] for key in ['reference_image', 'gt'] if task.get(key)]
    if config.get('development_per_round') and not config.get('single_scene_development_validation'):
        heldout += [Path(task[key]) for task in config['tasks']['selection'] for key in ['reference_image', 'gt'] if task.get(key)]
    gt = [Path(value) for value in config['development_gt']]
    gt += [Path(value) for item in config['evidence'] for value in (item['gt_sources'] or [])]
    # Explicit directories cannot silently include protected files, even via symlinks.
    protected_sources = [item['path'] for item in config['evidence']] + config['historical_runs']
    protected_sources += [path for paths in config['historical_evaluations'].values() for path in paths]
    for value in protected_sources:
        source = Path(value)
        if any(inside(path, source) or inside(source, path) for path in heldout + gt):
            raise ValueError('Evidence overlaps held-out data or the separately granted GT scope: ' + value)
    if any(inside(path, source) or inside(source, path) for source in gt for path in heldout):
        raise ValueError('Development GT includes held-out data.')
    directory = Path(config['output_directory'])
    directory.mkdir(parents=True)
    shutil.copy2(input_file, directory / 'source_configuration.json')
    for name in ['sdk', 'harness', 'analysis', 'configs']:
        copy_tree(ROOT / name, directory / 'source_snapshot' / name)
    version = directory / 'versions/V000/library'
    if library:
        copy_tree(config['initial_library'], version)
    # Only development and selection references are frozen here. Final inputs stay host-only.
    for split in ['development', 'selection']:
        for index, task in enumerate(config['tasks'][split], 1):
            destination = directory / 'references' / split / (str(index) + '.png')
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(task['reference_image'], destination)
            task['reference_source'] = task['reference_image']
            task['reference_image'] = str(destination)
            if task.get('checkpoint'):
                initialization = directory / 'initializations' / split / str(index)
                copy_tree(task['checkpoint'], initialization)
                task['checkpoint_source'] = task['checkpoint']
                task['checkpoint'] = str(initialization)
            if task.get('frozen_view'):
                frozen_view = directory / 'frozen_views' / split / (str(index) + '.json')
                frozen_view.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(task['frozen_view'], frozen_view)
                task['frozen_view_source'] = task['frozen_view']
                task['frozen_view'] = str(frozen_view)
    write(directory / 'configuration.json', config)
    write(directory / 'selection_protocol.json', config['selection_protocol'])
    write(directory / 'study.json', {'status': 'prepared', 'current_library': str(version) if library else None,
        'versions': [{'id': 'V000', 'library': str(version) if library else None,
                      'source': config.get('initial_library'), 'without_library': not bool(library)}],
        'rounds': [], 'candidate_attempts': 0, 'history': [], 'model': 'gpt-6.1-terra', 'reasoning_effort': 'low',
        'editable_scope': 'capability_library_only', 'final_test_status': 'not_opened',
        'resource_note': 'Historical resource records are unchanged. New SDK sessions use independent CLI processes.',
        **({'validation_scope': 'same_scene_development_only; not independent generalization or final test'}
           if config.get('single_scene_development_validation') else {})})
    return directory


def states_posthoc_evidence(output, catalog, role_directory):
    """Forward only referenced, recorded States inspections of authorized student scenes."""
    if not isinstance(output, dict):
        return output, [], {}
    role = Path(role_directory)
    config = read(role / 'input.json', {})
    if config.get('gt_authorized') or config.get('development_gt'):
        return output, [], {}
    index = read(role / 'inputs/evidence_index.json', {})
    authorized = {row['path']: row['source'] for row in index.get('files', [])
                  if row.get('available') and row.get('scope') == 'evidence'}
    scenes = {(t['id'], scene['id']): scene['path'] for t in catalog
              for scene in t.get('scene_states', []) if scene.get('path')}
    captures = {}
    recorded = execution_evidence(role / 'session', 'POSTHOC', None, [])
    for execution in recorded['executions']:
        argv = execution['argv']
        options = {flag: [argv[i + 1] for i, value in enumerate(argv[:-1]) if value == flag]
                   for flag in ['--python', '-P', '--input', '--output']}
        scripts = options['--python'] + options['-P']
        if (execution['status'] != 'command_succeeded' or execution['python_error_recorded'] is not False
                or '/inspection/inspect_scene.py' not in scripts
                or len(options['--input']) != 1 or len(options['--output']) != 1):
            continue
        input_path, output_path = options['--input'][0], options['--output'][0]
        if (input_path in authorized and any(load['runtime_path'] == input_path
                                              for load in execution['loaded_inputs'])):
            captures.setdefault(output_path, []).append((authorized[input_path], execution['command'], input_path))
    linked = copy.deepcopy(output)
    paths, source_trajectories = [], {}
    for state in linked.get('states', []):
        info = state.get('posthoc_extraction') or {}
        if not isinstance(info, dict):
            # A free-text explanation is not a recorded inspection path.
            # Preserve it without forwarding or inferring an artifact.
            continue
        guest = info.get('path')
        if not isinstance(guest, str) or not guest.startswith('/app/posthoc/'):
            continue
        info.update(path=None, state_agent_path=guest, forwarding='not_forwarded',
                    limitation='The earlier session path is not available in this session; provenance was not established.')
        state['posthoc_extraction'] = info
        relative = Path(guest[len('/app/'):])
        if '..' in relative.parts:
            continue
        artifact = role / 'session/workspace' / relative
        if (not artifact.is_file() or artifact.is_symlink()
                or not artifact.resolve().is_relative_to((role / 'session/workspace/posthoc').resolve())):
            continue
        options = [(source, command, input_path) for source, command, input_path in captures.get(guest, [])
                   if any(scenes.get((state.get('trajectory_id'), identifier)) == source
                          for identifier in state.get('evidence_ids', []))]
        if len(options) != 1:
            continue
        source, command, input_path = options[0]
        try:
            extraction = json.loads(artifact.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(extraction, dict) or extraction.get('file') != input_path:
            continue
        captured = [str(path) for path in [Path(command), Path(command).parent / 'result.json',
                    Path(command).parent / 'stdout.log', Path(command).parent / 'stderr.log'] if path.is_file()]
        info.update(path=str(artifact), state_agent_path=guest, source_scene=source,
                    forwarding='forwarded', extraction_evidence=captured,
                    origin='States-agent posthoc extraction; not student observation',
                    limitation='The generated file was in the States writable workspace; its contents at query time were not separately captured.')
        state['posthoc_extraction'] = info
        paths.extend([str(artifact)] + captured)
        for source_path in [str(artifact)] + captured:
            source_trajectories.setdefault(source_path, set()).add(state.get('trajectory_id'))
    return linked, list(dict.fromkeys(paths)), {path: sorted(ids) for path, ids in source_trajectories.items()}


def library_evidence_index(role_directory, evidence_index, output):
    """Index explicitly cited initial-library files as auxiliary context."""
    role = Path(role_directory)
    library = role / 'seed/library'
    workspace = role / 'session/workspace/library'
    if not library.is_dir() or library.is_symlink():
        return []
    citations = {entry.get('path') for hypothesis in (output or {}).get('hypotheses', [])
                 for entry in hypothesis.get('auxiliary_evidence', []) if entry.get('path')}
    sources = []
    for citation in sorted(citations):
        if not citation.startswith('/app/library/'):
            continue
        relative = Path(citation[len('/app/library/'):])
        if '..' in relative.parts:
            continue
        source, final = library / relative, workspace / relative
        if (not source.is_file() or source.is_symlink() or not source.resolve().is_relative_to(library.resolve())
                or not final.is_file() or final.is_symlink() or not final.resolve().is_relative_to(workspace.resolve())
                or source.read_bytes() != final.read_bytes()):
            continue
        evidence_index.setdefault('files', []).append({
            'path': citation, 'source': str(source), 'scope': 'current_library_initial_snapshot',
            'snapshot_time': 'prepared_before_ctcd_session', 'workspace_matches_at_collection': True,
            'available': True})
        sources.append(str(source))
    return sources


def run_evidence(run, evaluations=()):
    """Student originals, saved initial state and explicitly associated independent evaluation."""
    run = Path(run)
    names = ['workspace', 'capture', 'bridge', 'status.json', 'run.json', 'result.json', 'costs.json',
             'sdk_command.json', 'inputs/reference.png', 'inputs/prompt.txt', 'inputs/images.json',
             'analysis/evidence_index.json', 'analysis/sdk_events.json',
             'analysis/technical/capture/final_state.json', 'analysis/technical/capture/checkpoint_states.json',
             'analysis/technical/capture/states', 'analysis/technical/capture/state_open_results.json']
    paths = [str(run / name) for name in names if (run / name).exists()]
    checkpoint = initial_checkpoint(run)
    if checkpoint:
        paths.append(checkpoint)
    for value in evaluations:
        evaluation = Path(value)
        review = evaluation / 'human_review' / 'review'
        if evaluation.is_dir() and (evaluation / 'human_review').exists():
            # The review session contains the frozen evaluator's J knowledge and
            # prompts. Other research roles receive only its observations and
            # their evidence, not that private evaluation workflow.
            paths += [str(path) for path in evaluation.iterdir() if path.name != 'human_review']
            paths += [str(review / name) for name in ['feedback.json', 'evidence_index.json',
                'run_summary.json', 'report.md', 'tool_trace.jsonl', 'evidence'] if (review / name).exists()]
        else:
            paths.append(str(evaluation))
    return list(dict.fromkeys(paths))


def complete_rows(path):
    # A live JSONL writer may not have terminated its final line yet.
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines(keepends=True) if line.endswith('\n')]


def module_outcome(role, path=None, enabled=True, requested=True):
    """Report output and session completion separately from research validity."""
    if not enabled:
        return {'status': 'not_enabled', 'record': None}
    if not requested:
        return {'status': 'not_requested', 'record': None}
    record = read(path, {}) if path else {}
    output = record.get('output')
    if not isinstance(output, dict):
        return {'status': 'failed', 'record': str(path) if path else None,
                'output_status': record.get('output_status', 'missing_or_invalid'),
                'execution_error': record.get('execution_error')}
    declared = output.get('status') or output.get('decision')
    session = record.get('session_state') or {}
    supervisor, sdk, exit_code = session.get('status'), session.get('sdk_status'), session.get('exit_code')
    interrupted = (record.get('execution_error') or
                   (record.get('status') is not None and record['status'] not in ['collected', 'unknown']) or
                   (supervisor is not None and supervisor not in ['completed', 'unknown']) or
                   (sdk is not None and sdk not in ['completed', 'unknown']) or
                   (exit_code is not None and exit_code != 0))
    confirmed = (record.get('status') == 'collected' and supervisor == 'completed'
                 and sdk == 'completed' and exit_code == 0 and not record.get('execution_error'))
    if interrupted or declared in ['partial', 'partial_result', 'incomplete', 'failed', 'error']:
        status = 'partial'
    elif not confirmed:
        status = 'unknown'
    elif declared in ['insufficient_evidence', 'insufficient', 'unknown']:
        status = 'insufficient_evidence'
    elif role in {'states': 'states', 'alignment': 'groups', 'ctcd': 'hypotheses',
                  'summary': 'hypotheses', 'gt': 'findings'} and not output.get(
                      {'states': 'states', 'alignment': 'groups', 'ctcd': 'hypotheses',
                       'summary': 'hypotheses', 'gt': 'findings'}[role]):
        status = 'no_findings'
    else:
        status = 'completed'
    return {'status': status, 'record': str(path), 'output_status': record.get('output_status'),
            'declared_status': declared, 'session_status': supervisor, 'sdk_status': sdk,
            'exit_code': exit_code, 'execution_error': record.get('execution_error'),
            'meaning': 'Available output is retained; session completion is not proof of research validity.'}


def history_evidence(history, allow_gt, include_trajectories=True):
    result = []
    for row in history:
        result.append(row['index'])
        record = read(row['index'], {})
        scope = record.get('learning_sources') or {}
        if (not include_trajectories and (not scope or scope.get('trajectory_sources'))) or (not allow_gt and scope.get('gt_sources')):
            result.pop()
            continue
        for job in record.get('jobs', []) if include_trajectories else []:
            result += run_evidence(job['student_run'], [job['evaluation_directory']])
            feedback = Path(job['evaluation_directory']) / 'feedback.json'
            if feedback.exists():
                result.append(str(feedback))
        for name, path in record.get('modules', {}).items():
            if (allow_gt or name != 'gt') and Path(path).exists():
                result.append(path)
        for candidate in record.get('candidates', []):
            for key in (['produced_library', 'functional_record', 'comparison', 'record', 'integrated_checks'] if include_trajectories else ['produced_library']):
                path = candidate.get(key)
                if path and Path(path).exists():
                    result.append(path)
            if include_trajectories:
                result += [path for path in (candidate.get('integrated_artifacts') or {}).values()
                           if path and Path(path).is_file()]
    return result


def development_history_jobs(history, allow_gt):
    """Return prior natural/branch attempts without selection records or comparisons."""
    jobs = []
    for row in history:
        index = Path(row['index'])
        record = read(index, {})
        scope = record.get('learning_sources') or {}
        if not scope or (not allow_gt and scope.get('gt_sources')):
            continue
        roots = [(index.parent / name).resolve() for name in ('development', 'branches')]
        for job in record.get('jobs', []):
            if not job.get('student_run') or not job.get('evaluation_directory'):
                continue
            run, evaluation = Path(job['student_run']).resolve(), Path(job['evaluation_directory']).resolve()
            if any(run.is_relative_to(root) and evaluation.is_relative_to(root) for root in roots):
                jobs.append({'student_run': str(run), 'evaluation_directory': str(evaluation),
                             'round': record.get('round')})
    return jobs


def development_tasks(config, number):
    tasks = list(enumerate(config['tasks']['development'], 1))
    if config.get('single_scene_development_validation'):
        return tasks
    return [tasks[number - 1]] if config.get('development_per_round') else tasks


def history_validation_jobs(history, allow_gt):
    """Recover the actual selection attempts from permitted prior experience."""
    jobs = []
    for row in history:
        record = read(row['index'], {})
        scope = record.get('learning_sources') or {}
        if not scope or (not allow_gt and scope.get('gt_sources')):
            continue
        for candidate in record.get('candidates', []):
            comparison = read(candidate.get('comparison') or '', {}) or {}
            for pair in comparison.get('pairs', []):
                for side in ['parent', 'candidate']:
                    attempt = (pair.get(side) or {}).get('attempt') or {}
                    if attempt.get('student_run') and attempt.get('evaluation_directory'):
                        jobs.append(attempt)
    return jobs


class Controller:
    def __init__(self, directory):
        self.directory = Path(directory).resolve()
        self.config = read(self.directory / 'configuration.json')
        self.record = read(self.directory / 'study.json')
        self.started = time.monotonic()
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        self.cpu_start = usage.ru_utime + usage.ru_stime
        self.prior_costs = read(self.directory / 'costs.json', {})
        self.allocated_calls = self.prior_costs.get('allocated_call_slots', 0)

    def save(self):
        write(self.directory / 'study.json', self.record)

    def observe(self):
        calls, tokens, missing = 0, 0, 0
        # Every bridge directory is an independent, original supervisor session.
        for session in self.record.get('execution_sessions', []):
            path = Path(session) / 'bridge/model_requests.jsonl'
            if not path.exists():
                continue
            requests = complete_rows(path)
            calls += len(requests)
            usage_path = path.parent / 'token_usage.jsonl'
            rows = complete_rows(usage_path)
            reported = {row['request_id'] for row in rows}
            missing += sum(row['request_id'] not in reported for row in requests)
            tokens += sum(row['usage'].get('input_tokens', 0) + row['usage'].get('output_tokens', 0) for row in rows)
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        cpu = self.prior_costs.get('observed_child_cpu_seconds', 0) + usage.ru_utime + usage.ru_stime - self.cpu_start + process_resources()['live_cpu_seconds']
        result = {'wall_seconds': self.prior_costs.get('wall_seconds', 0) + time.monotonic() - self.started, 'model_calls': calls,
                  'reported_tokens': tokens, 'requests_without_usage': missing,
                  'allocated_call_slots': self.allocated_calls, 'observed_child_cpu_seconds': cpu,
                  'limits': 'Provider work and unreported tokens are unknown. Live CPU sampling and returned usage can lag; token stops apply to observed usage, not an exact provider charge cap.'}
        write(self.directory / 'costs.json', result)
        return result

    def monitor(self, force_global=False):
        shared = os.environ.get('SCENE_RSI_GLOBAL_BUDGET')
        now = time.monotonic()
        if shared and (force_global or now - getattr(self, '_shared_budget_checked_at', 0) >= 1):
            try:
                GlobalBudget(shared).check()
            except BudgetExceeded as error:
                raise BudgetStop('Shared budget reached: ' + str(error)) from error
            self._shared_budget_checked_at = now
        observed = self.observe()
        total = self.config['budgets']['total']
        for key, observed_key in [('wall_seconds', 'wall_seconds'), ('model_calls', 'model_calls'),
                                  ('reported_tokens', 'reported_tokens'), ('child_cpu_seconds', 'observed_child_cpu_seconds')]:
            if observed[observed_key] >= total[key]:
                raise BudgetStop('Total budget reached: ' + key)

    def launch(self, label, argv, calls=0, seconds=0):
        self.monitor()
        shared = os.environ.get('SCENE_RSI_GLOBAL_BUDGET')
        if shared and calls:
            try:
                GlobalBudget(shared).check_reservation(calls)
            except BudgetExceeded as error:
                raise BudgetStop('Shared budget cannot admit ' + label + ': ' + str(error)) from error
        if self.allocated_calls + calls > self.config['budgets']['total']['model_calls']:
            raise BudgetStop('Insufficient unallocated model-call slots for ' + label)
        self.allocated_calls += calls
        self.observe()
        self.record['dispatch_count'] = self.record.get('dispatch_count', 0) + 1
        self.save()
        job = {'job_id': str(self.record['dispatch_count']).zfill(6) + '-' + label,
               'student_run': '', 'evaluation_directory': ''}
        try:
            validation.dispatch(self.directory, job, label, argv=argv, monitor=self.monitor)
        except Exception:
            # A concurrent supervisor can lose the race for the remaining slots.
            # Its shared denial must stop this study, not become a task failure.
            self._shared_budget_checked_at = 0
            self.monitor()
            raise
        self.monitor()

    def role(self, root, role, library, inputs, evidence):
        path = root / role
        if self.config.get('research_focus') and role in ['gaps', 'teacher', 'ctcd', 'acquisition']:
            inputs = dict(inputs, research_focus=self.config['research_focus'])
        config = {'role': role, 'library': library, 'inputs': inputs,
                  'budget': self.config['budgets']['roles'].get(role, self.config['budgets']['roles'].get('acquisition') if role == 'text_representation' else None),
                  'model': self.config.get('role_models', {}).get(role, 'gpt-6.1-terra'),
                  'reasoning_effort': self.config.get('role_efforts', {}).get(role, 'low'),
                  'evidence': list(dict.fromkeys(evidence)), 'development_gt': [], 'gt_authorized': False,
                  'source_scope': copy.deepcopy(self.record['rounds'][-1].get('learning_sources', {})) if self.record['rounds'] else {}}
        allowed = (self.config['mechanisms']['gt'] and role in self.config.get('gt_roles', [])
                   and self.config['mechanisms']['knowledge_source'] in ['gt', 'joint'])
        if allowed:
            config.update(development_gt=self.config['development_gt'], gt_authorized=True)
        else:
            gt_records = {row['modules']['gt'] for row in self.record['rounds'] if row.get('modules', {}).get('gt')}
            config['evidence'] = [path for path in config['evidence'] if path not in gt_records]
        config['source_scope']['visible_evidence'] = config['evidence']
        config['source_scope']['history_records'] = [value for value in config['source_scope'].get('history_records', []) if value in config['evidence']]
        protected = [Path(task[key]) for task in self.config['tasks']['final'] for key in ['reference_image', 'gt'] if task.get(key)]
        protected += [Path(value) for value in self.config['development_gt']]
        for value in config['evidence']:
            if any(inside(secret, Path(value).resolve()) or inside(Path(value).resolve(), secret) for secret in protected):
                raise ValueError('A discovered evidence path overlaps protected GT or final data: ' + value)
        research.prepare(path, config)
        self.record.setdefault('execution_sessions', []).append(str(path / 'session'))
        self.save()
        try:
            self.launch(str(path.relative_to(self.directory)).replace('/', '-'),
                        [sys.executable, '-B', str(ROOT / 'harness/run_research_agent.py'), 'run', '--directory', str(path)],
                        config['budget']['calls'], config['budget']['seconds'])
        except Exception as error:
            write(path / 'dispatch_error.json', {'type': type(error).__name__, 'message': str(error)})
        record = read(path / 'research.json', {})
        return record.get('output'), path

    def review_functional(self, root, validation_path):
        """Run the independent semantic review on the recorded functional session."""
        path = root / 'semantic_functional_review'
        roles = self.config['budgets']['roles']
        budget = roles.get('semantic_functional_review', roles.get('functional_validation'))
        efforts = self.config.get('role_efforts', {})
        effort = efforts.get('semantic_functional_review', efforts.get('functional_validation', 'low'))
        models = self.config.get('role_models', {})
        model = models.get('semantic_functional_review', models.get('functional_validation', 'gpt-6.1-terra'))
        try:
            semantic_review.prepare(path, validation_path, budget, effort, model)
            self.record.setdefault('execution_sessions', []).append(str(path / 'session'))
            self.save()
            self.launch(str(path.relative_to(self.directory)).replace('/', '-'),
                        [sys.executable, '-B', str(ROOT / 'harness/semantic_functional_review.py'),
                         'run', '--directory', str(path)], budget['calls'], budget['seconds'])
        except Exception as error:
            write(path / 'dispatch_error.json', {'type': type(error).__name__, 'message': str(error)})
        return read(path / 'reviewed_functional.json'), path

    def execute_student(self, path, task, library, hint=None, checkpoint=None):
        config = {'run_id': path.name, 'output_directory': str(path), 'reference_image': task['reference_image'],
                  'capability_library': library, 'budget': self.config['budgets']['student']}
        checkpoint = checkpoint or task.get('checkpoint')
        if hint:
            hint_file = path.parent / (path.name + '-hint.txt')
            hint_file.parent.mkdir(parents=True, exist_ok=True)
            hint_file.write_text(hint)
            config['hint_file'] = str(hint_file)
        if checkpoint:
            config['checkpoint'] = checkpoint
        if task.get('frozen_view'):
            config['frozen_view'] = task['frozen_view']
        if task.get('initialization_instructions'):
            config['initialization_instructions'] = task['initialization_instructions']
        source = path.parent / (path.name + '-input.json')
        write(source, config)
        student.prepare(source)
        self.record.setdefault('execution_sessions', []).append(str(path))
        return {'job_id': path.name, 'student_run': str(path), 'evaluation_directory': str(path.parent / (path.name + '-evaluation')),
                'task_id': task['id'], 'reference_image': task['reference_image'], 'status': 'prepared', 'errors': [],
                'hint': hint, 'checkpoint': checkpoint}

    def finish_job(self, job):
        job['status'] = 'started'
        try:
            budget = self.config['budgets']['student']
            self.launch(job['job_id'] + '-student', [sys.executable, '-B', str(ROOT / 'harness/run_student.py'),
                'run', '--directory', job['student_run']], budget['calls'], budget['seconds'])
        except Exception as error:
            job['errors'].append({'stage': 'student', 'type': type(error).__name__, 'message': str(error)})
        self.evaluate_job(job)
        job['status'] = 'finished_with_errors' if job['errors'] else 'finished'

    def evaluate_job(self, job):
        source = Path(job['evaluation_directory'] + '-input.json')
        write(source, {'student_run': job['student_run'], 'output_directory': job['evaluation_directory'],
                       **self.config['budgets']['evaluation']})
        try:
            output = evaluation.prepare(source)
            try:
                budget = self.config['budgets']['evaluation']['budget']
                self.launch(job['job_id'] + '-technical', [sys.executable, '-B', str(ROOT / 'analysis/evaluate_student.py'),
                    'technical', '--directory', str(output)])
                if read(output / 'evaluation.json')['visual']['status'] == 'prepared':
                    self.record.setdefault('execution_sessions', []).append(str(output / 'visual/session'))
                    self.save()
                    self.launch(job['job_id'] + '-visual', [sys.executable, '-B', str(ROOT / 'analysis/evaluate_student.py'),
                        'visual', '--directory', str(output)], budget['visual_calls'], budget['visual_seconds'])
            finally:
                evaluation.collect(output)
            if self.config.get('human_review'):
                self.human_review(job, output)
        except Exception as error:
            job['errors'].append({'stage': 'evaluation', 'type': type(error).__name__, 'message': str(error)})

    def human_review(self, job, evaluation_directory):
        """Attach a separately recorded review without converting it to an RGB score."""
        settings = self.config['human_review']
        output = Path(evaluation_directory) / 'human_review' / 'review'
        source = output.parent / 'input.json'
        source.parent.mkdir(parents=True, exist_ok=True)
        write(source, {'student_run': job['student_run'], 'output_directory': str(output),
                       'library': settings['library'], 'review_family': settings['family'],
                       'budget': settings['budget']})
        self.record.setdefault('execution_sessions', []).append(str(output / 'runtime'))
        self.save()
        try:
            self.launch(job['job_id'] + '-human-review',
                        [sys.executable, '-B', str(ROOT / 'analysis/human_review.py'), '--input', str(source)],
                        settings['budget']['model_calls'], settings['budget']['seconds'])
        except Exception as error:
            job['errors'].append({'stage': 'human_review', 'type': type(error).__name__, 'message': str(error)})
        review = read(output / 'integration_result.json', {'status': 'unavailable', 'result': None})
        feedback_path = Path(evaluation_directory) / 'feedback.json'
        feedback = read(feedback_path, {})
        feedback['human_review'] = review
        write(feedback_path, feedback)

    def pairs(self, root, parent, candidate):
        config = {'output_directory': str(root), 'parent_library': parent, 'parent_without_library': parent is None,
                  'candidate_library': candidate, 'tasks': self.config['tasks']['selection'],
                  'repetitions': self.config['limits']['selection_repeats'],
                  'student_budget': self.config['budgets']['student'], 'evaluation': self.config['budgets']['evaluation'],
                  'context': {'data_role': ('same_scene_development' if self.config.get('single_scene_development_validation')
                                            else 'selection_development'), 'not_final_test': True}}
        source = root.parent / (root.name + '-input.json')
        write(source, config)
        validation.prepare(source)
        record = read(root / 'validation.json')
        record['status'] = 'started'
        self.record.setdefault('execution_sessions', []).extend(job['student_run'] for job in record['jobs'] if job['status'] == 'prepared')
        self.save()
        try:
            for job in record['jobs']:
                if job['status'] == 'prepared':
                    try:
                        self.finish_job(job)
                    finally:
                        write(root / 'validation.json', record)
        except BaseException as error:
            record['execution_error'] = {'type': type(error).__name__, 'message': str(error)}
            for job in record['jobs']:
                if job['status'] == 'started':
                    job['status'] = 'interrupted'
            raise
        finally:
            write(root / 'validation.json', record)
            return_value = validation.collect(root)
        return return_value

    def learning_sources(self, runs, jobs):
        source = self.config['mechanisms']['knowledge_source']
        allow_gt = source in ['gt', 'joint'] and self.config['mechanisms']['gt']
        if self.config['use_history'] and source != 'gt':
            prior_jobs = (development_history_jobs(self.record['history'], allow_gt)
                          if self.config.get('development_per_round') else history_validation_jobs(self.record['history'], allow_gt))
        else:
            prior_jobs = []
        runs = list(runs) + [job['student_run'] for job in prior_jobs]
        jobs = list(jobs) + prior_jobs
        selected = list(dict.fromkeys(runs))
        limit = self.config.get('trajectory_limit')
        if limit is not None:
            selected = selected[:limit]
        if source == 'gt':
            selected = []
        evaluations = dict(self.config['historical_evaluations'])
        for job in jobs:
            evaluations[job['student_run']] = [job['evaluation_directory']]
        paths, outcomes = [], []
        for run in selected:
            paths += run_evidence(run, evaluations.get(run, []))
            for value in evaluations.get(run, []):
                path = Path(value)
                feedback = path / 'feedback.json' if path.is_dir() else path
                if feedback.is_file():
                    outcomes.append(read(feedback))
        # GT-only still receives task outcomes, not the implementation trajectories.
        if source == 'gt':
            for job in jobs:
                run, output = Path(job['student_run']), Path(job['evaluation_directory'])
                paths += [str(path) for path in [run / 'inputs/reference.png', run / 'workspace/final.png',
                          output / 'feedback.json'] if path.is_file()]
                if (output / 'feedback.json').is_file():
                    outcomes.append(read(output / 'feedback.json'))
        external, withheld = [], []
        for item in self.config['evidence']:
            origins, gt = item['trajectory_sources'], item['gt_sources']
            if (origins and not set(origins).issubset(selected)) or (gt and not allow_gt) or (source == 'gt' and (origins is None or gt is None or origins)):
                withheld.append(item['path'])
                continue
            external.append(item)
            paths.append(item['path'])
        history = (history_evidence(self.record['history'], allow_gt, include_trajectories=source != 'gt')
                   if self.config['use_history'] and not self.config.get('development_per_round') else [])
        paths += history
        scope = {'trajectory_sources': selected, 'trajectory_limit': limit,
                 'external_evidence': external, 'history_records': history,
                 'gt_sources': list(dict.fromkeys((self.config['development_gt'] if allow_gt else []) +
                     [path for item in external for path in (item['gt_sources'] or [])])),
                 'initial_library': self.record['current_library'],
                 'unscoped_external_evidence': [item['path'] for item in external if item['trajectory_sources'] is None or item['gt_sources'] is None],
                 'scope_note': 'Source permissions are independent of extraction mechanisms. Current-library knowledge is an external/inherited input, not erased by a source limit.'}
        return {'catalog': trajectory_catalog(selected, evaluations), 'evaluations': outcomes,
                'evidence': list(dict.fromkeys(paths)), 'scope': scope, 'withheld_external': withheld}


    def context(self):
        if self.config.get('development_per_round'):
            version = self.record['versions'][-1]
            jobs = development_history_jobs(self.record['history'], allow_gt=False) if self.config['use_history'] else []
            return {'round': len(self.record['rounds']), 'current_version': {'id': version['id'], 'library': version['library']},
                    'historical_experience': jobs,
                    'data_policy': 'Only this condition’s earlier development/branch runs and their evaluation are available; selection and final data are withheld.'}
        return {'round': len(self.record['rounds']), 'current_version': self.record['versions'][-1],
                'historical_experience': self.record['history'] if self.config['use_history'] else [],
                'data_policy': 'Development and selection outcomes used for learning are historical development experience; final held-out inputs are unavailable.'}

    def round(self, number, resume_states=False):
        config, library = self.config, self.record['current_library']
        root = self.directory / 'rounds' / ('R' + str(number).zfill(3))
        if resume_states:
            record = self.record['rounds'][-1]
            if record.get('round') != number or record.get('status') != 'failed' or record.get('candidates'):
                raise ValueError('Only the failed pre-candidate round may resume from its existing States output.')
            if any((root / 'research' / name).exists() for name in ['alignment', 'ctcd', 'summary']):
                raise ValueError('A downstream research attempt already exists; do not resample it.')
            gap_record = read(record.get('modules', {}).get('gaps') or '', {})
            state_record = read(record.get('modules', {}).get('states') or '', {})
            if any(row.get('status') != 'collected' or not isinstance(row.get('output'), dict) for row in [gap_record, state_record]):
                raise ValueError('Saved Gap and States outputs must exist and be collected.')
            prior_error = record.pop('error', None)
            record.update(status='started', recovery={'from':'saved_states', 'prior_error':prior_error})
            failed_index = root / 'experience_index.json'
            self.record['history'] = [item for item in self.record['history'] if Path(item['index']) != failed_index]
        else:
            root.mkdir(parents=True)
            record = {'round': number, 'status': 'started', 'input_library': library, 'jobs': [], 'teacher_plans': [],
                      'candidates': [], 'selected_library': library, 'modules': {}}
            self.record['rounds'].append(record)
        self.save()
        trajectories = list(config['historical_runs'])
        repetitions = 1 if config['mechanisms']['experience'] in ['natural_single', 'none'] else config['limits']['natural_repeats']
        try:
            if not resume_states:
                for index, task in development_tasks(config, number):
                    for repeat in range(1, repetitions + 1):
                        job = self.execute_student(root / 'development' / f'D{index}-R{repeat}', task, library)
                        record['jobs'].append(job)
                # Prepare every branch before executing any: no sibling results enter a fresh input.
                for job in record['jobs']:
                    try:
                        self.finish_job(job)
                    finally:
                        self.save()
            trajectories += [job['student_run'] for job in record['jobs']]
            if config['mode'] == 'base':
                record['selection'] = {'decision': 'keep_parent', 'reason': 'Fixed Base condition; no learning modules.'}
                return
            context = self.context()
            bundle = self.learning_sources(trajectories, record['jobs'])
            catalog, evidence = bundle['catalog'], bundle['evidence']
            record['learning_sources'] = bundle['scope']
            write(root / 'source_selection.json', bundle)
            # Only explicit library/evidence/current results; no full study directory or held-out config.
            module_inputs = {'context': context, 'evaluations': bundle['evaluations'],
                             'trajectories': catalog, 'budget_observation': self.observe()}
            gaps = teacher = states = alignment = extracted = gt = None
            role_root = root / 'research'
            if config['mode'] == 'capability':
                gap_inputs = module_inputs
                gap_evidence = evidence
                if resume_states:
                    gaps = gap_record['output']
                    teacher = record.get('teacher_plans', [])
                else:
                    gaps, path = self.role(role_root, 'gaps', library, gap_inputs, gap_evidence)
                    record['modules']['gaps'] = str(path / 'research.json')
                    experience = config['mechanisms']['experience']
                    if config['mechanisms']['knowledge_source'] != 'gt' and experience in ['transfer', 'exploration', 'same_hint', 'different_hints', 'internal_comparison', 'checkpoint']:
                        teacher, extra_jobs = self.explore(root, library, gaps, catalog, module_inputs, evidence, record)
                        trajectories += [job['student_run'] for job in extra_jobs]
                        bundle = self.learning_sources(trajectories, record['jobs'])
                        catalog, evidence = bundle['catalog'], bundle['evidence']
                        record['learning_sources'] = bundle['scope']
                        module_inputs['evaluations'] = bundle['evaluations']
                        write(root / 'source_selection.json', bundle)
                source = config['mechanisms']['knowledge_source']
                extraction = config['mechanisms']['extraction']
                if source != 'gt' and config['research_organization'] == 'modular':
                    if config['mechanisms']['alignment']:
                        if resume_states:
                            states, path = state_record['output'], Path(record['modules']['states']).parent
                        else:
                            states, path = self.role(role_root, 'states', library, {'trajectories': catalog, 'gaps': gaps}, evidence)
                            record['modules']['states'] = str(path / 'research.json')
                        states = link_semantic_evidence(states, catalog)
                        states, posthoc, posthoc_sources = states_posthoc_evidence(states, catalog, path)
                        evidence = list(dict.fromkeys(evidence + posthoc))
                        write(path / 'evidence_linkage.json', states)
                        alignment, path = self.role(role_root, 'alignment', library, {'states': states, 'trajectories': catalog}, evidence)
                        record['modules']['alignment'] = str(path / 'research.json')
                    if extraction == 'ctcd':
                        expanded = contrast_input(states, alignment, catalog, posthoc_sources)
                        expanded['teacher_evidence'] = teacher_evidence(teacher)
                        write(root / 'expanded_comparisons.json', expanded)
                        extracted, path = self.role(role_root, 'ctcd', library,
                            {'gaps': gaps, 'comparisons': expanded, 'teacher': teacher}, evidence)
                        record['modules']['ctcd'] = str(path / 'research.json')
                        role_index = read(path / 'inputs/evidence_index.json', {})
                        ctcd_library_evidence = library_evidence_index(path, role_index, extracted)
                        shared_gt = config['mechanisms']['gt'] and 'acquisition' in config.get('gt_roles', [])
                        role_index['files'] = [row for row in role_index.get('files', [])
                                               if row.get('scope') != 'development_gt' or shared_gt]
                        extracted = link_ctcd_evidence(extracted, expanded, role_index)
                        write(path / 'evidence_linkage.json', extracted)
                    elif extraction != 'none':
                        extracted, path = self.role(role_root, 'summary', library, {'mode': extraction, 'trajectories': catalog,
                            'states': states if extraction == 'aligned_summary' else None,
                            'alignment': alignment if extraction == 'aligned_summary' else None}, evidence)
                        record['modules']['summary'] = str(path / 'research.json')
            else:
                source = config['mechanisms']['knowledge_source']
            if source in ['gt', 'joint'] and config['mechanisms']['gt']:
                if 'gt' not in config.get('gt_roles', []) or not config['development_gt']:
                    gt = {'status': 'unavailable', 'findings': [], 'reason': 'No authorized GT-query input.'}
                else:
                    request_gt = (gaps or {}).get('request_gt', True)
                    if request_gt:
                        gt, path = self.role(role_root, 'gt', library, {'gaps': gaps, 'hypotheses': extracted}, evidence)
                        record['modules']['gt'] = str(path / 'research.json')
                    else:
                        gt = {'status': 'not_requested', 'findings': []}
            extraction = config['mechanisms']['extraction']
            module_enabled = {
                'gaps': config['mode'] == 'capability',
                'states': config['mode'] == 'capability' and source != 'gt' and config['mechanisms']['alignment'],
                'alignment': config['mode'] == 'capability' and source != 'gt' and config['mechanisms']['alignment'],
                'ctcd': config['mode'] == 'capability' and source != 'gt' and extraction == 'ctcd',
                'summary': config['mode'] == 'capability' and source != 'gt' and extraction in ['single_summary', 'multi_summary', 'aligned_summary'],
                'gt': source in ['gt', 'joint'] and config['mechanisms']['gt']}
            if config['research_organization'] == 'integrated':
                for name in ['states', 'alignment', 'ctcd', 'summary']:
                    module_enabled[name] = False
            module_states = {name: module_outcome(name, record['modules'].get(name), enabled,
                not (name == 'gt' and isinstance(gt, dict) and gt.get('status') == 'not_requested'))
                for name, enabled in module_enabled.items()}
            if config['research_organization'] == 'integrated':
                for name in ['states', 'alignment', 'ctcd']:
                    module_states[name] = {'status': 'delegated_to_integrated', 'record': None,
                        'meaning': 'Not a completed modular stage; inspect the integrated Agent artifacts and checks.'}
            if isinstance(gt, dict) and gt.get('status') == 'unavailable':
                module_states['gt'] = {'status': 'unavailable', 'record': None, 'reason': gt.get('reason')}
            record['module_outcomes'] = module_states
            acquisition_input = {'context': context, 'gaps': gaps, 'teacher': teacher,
                'teacher_evidence': teacher_evidence(teacher),
                'module_outcomes': module_states,
                'knowledge': extracted if source != 'gt' else None, 'gt': gt,
                'knowledge_source': source, 'evaluations': module_inputs['evaluations'],
                'retention_requirements': config['selection_protocol']['requirements'], 'total_costs': self.observe()}
            # GT-only acquisition gets feedback, not trajectory methods. Component control
            # receives the same externally authorized information without discovery intermediates.
            acquisition_evidence = list(evidence)
            if config['mode'] == 'capability' and source != 'gt' and extraction == 'ctcd' and config['research_organization'] == 'modular':
                comparison_file = root / 'expanded_comparisons.json'
                acquisition_input['comparison_evidence'] = str(comparison_file)
                acquisition_evidence.append(str(comparison_file))
                acquisition_evidence.extend(ctcd_library_evidence)
            if config['mode'] == 'component':
                acquisition_input.update(trajectories=catalog if source != 'gt' else [], direct_component_update=True)
            elif config['research_organization'] == 'integrated':
                acquisition_input.update(trajectories=catalog, research_organization='integrated',
                    integrated_stages='Agent-produced artifacts and checks must be inspected; separate modular stages were not executed.')
            chosen = None
            for candidate_number in range(1, config['limits']['candidates_per_round'] + 1):
                if self.record['candidate_attempts'] >= config['limits']['total_candidates']:
                    record['candidate_limit_reached'] = True
                    break
                self.record['candidate_attempts'] += 1
                attempt = root / 'candidates' / ('C' + str(candidate_number).zfill(2))
                candidate = {'index': candidate_number, 'status': 'started', 'source_library': library}
                record['candidates'].append(candidate)
                self.save()
                role = ('component_update' if config['mode'] == 'component' else
                        'integrated' if config['research_organization'] == 'integrated' else 'acquisition')
                output, path = self.role(attempt, role, library, acquisition_input, acquisition_evidence)
                candidate.update(acquisition=output, record=str(path / 'research.json'))
                if role == 'integrated':
                    workspace = path / 'session/workspace'
                    candidate['integrated_artifacts'] = {name: str(workspace / 'research' / (name + '.json'))
                        if (workspace / 'research' / (name + '.json')).is_file() else None
                        for name in ['states', 'alignment', 'ctcd']}
                    candidate['integrated_checks'] = str(workspace / 'integrated_checks') if (workspace / 'integrated_checks').is_dir() else None
                produced = path / 'candidate/library'
                candidate['produced_library'] = str(produced) if produced.is_dir() else None
                if not output or output.get('decision') != 'modify' or not (produced / 'SKILL.md').is_file():
                    candidate.update(status='no_valid_update', selection={'decision': 'insufficient', 'reason': 'No declared and written candidate update.'})
                    continue
                actual = produced
                if config['mechanisms']['representation'] == 'text':
                    representation, representation_path = self.role(attempt, 'text_representation', None,
                        {'frozen_library': str(produced), 'acquisition': output}, [str(produced)])
                    candidate['representation_record'] = str(representation_path / 'research.json')
                    text = representation_path / 'session/workspace/text_library'
                    if (not representation or representation.get('status') != 'prepared'
                            or not (text / 'SKILL.md').is_file() or not (text / 'capabilities.json').is_file()
                            or any(p.is_file() and p.suffix not in ['.md', '.json'] for p in text.rglob('*'))):
                        candidate.update(status='representation_unavailable', selection={'decision': 'insufficient', 'reason': 'Agent did not provide an independent text-only entry; matching still requires validation.'})
                        continue
                    actual = path / 'candidate/text_library'
                    copy_tree(text, actual)
                if library:
                    parent_files = {str(file.relative_to(library)): file.read_bytes() for file in Path(library).rglob('*') if file.is_file()}
                    candidate_files = {str(file.relative_to(actual)): file.read_bytes() for file in Path(actual).rglob('*') if file.is_file()}
                    if parent_files == candidate_files:
                        candidate.update(status='no_content_change', runtime_library=str(actual),
                            selection={'decision': 'keep_parent', 'reason': 'Candidate files are byte-identical to the parent; no new capability content was acquired.'})
                        continue
                admitted = False
                candidate['validation_attempts'] = []
                for revision_number in range(2 if config.get('allow_candidate_revision') else 1):
                    validation_root = attempt if revision_number == 0 else attempt / 'revision'
                    form = library_form(actual)
                    write(validation_root / 'form_check.json', form)
                    check = {'revision': revision_number, 'library': str(actual), 'form_check': form}
                    candidate['validation_attempts'].append(check)
                    candidate.update(form_check=form, runtime_library=str(actual))
                    if not form['eligible']:
                        candidate.update(status='form_ineligible', selection={'decision': 'reject', 'reason': 'The existing library form/parseability limits were not met; no functional or transfer claim.'})
                        break
                    functional, function_path = self.role(validation_root, 'functional_validation', str(actual),
                        {'acquisition': output, 'parent_library': library, 'retention_requirements': config['selection_protocol']['requirements'],
                         'candidate_library': str(actual), 'representation': config['mechanisms']['representation'],
                         'paired_full_library': str(produced)}, [str(produced)] + ([library] if library else []))
                    candidate.update(functional_validation=functional, functional_record=str(function_path / 'research.json'))
                    check['functional_record'] = str(function_path / 'research.json')
                    if not config.get('require_semantic_validation', False):
                        admitted = True
                        break
                    reviewed, review_path = self.review_functional(validation_root, function_path)
                    candidate.update(semantic_record=str(review_path / 'research.json'),
                                     reviewed_functional_record=str(review_path / 'reviewed_functional.json'),
                                     reviewed_functional=reviewed)
                    check['semantic_record'] = str(review_path / 'research.json')
                    check['reviewed_functional_record'] = str(review_path / 'reviewed_functional.json')
                    if reviewed and reviewed.get('verified_checks_passed') is True:
                        functional = reviewed
                        admitted = True
                        break
                    semantic = (reviewed or {}).get('semantic_review') or {}
                    scoped_concern = ((reviewed or {}).get('semantic_review_completed') is True and any(
                        row.get('assessment') in ('partially_supported', 'unsupported') and row.get('rationale')
                        and row.get('evidence_paths') and row.get('check_ids') for row in semantic.get('changed_claims', [])))
                    recorded_failure = (functional or {}).get('recorded_checks_passed') is False
                    if (revision_number or not config.get('allow_candidate_revision')
                            or config['mechanisms']['representation'] != 'executable'
                            or not (recorded_failure or scoped_concern)):
                        candidate.update(status='functional_not_admitted', selection={'decision': 'insufficient',
                            'reason': 'Independent functional and semantic validation did not establish the required scoped pass.'})
                        break
                    revision_inputs = {'purpose': 'One pre-selection candidate revision after a specific independent functional failure or scoped-claim concern.',
                        'instruction': 'Inspect the recorded validation and semantic review. You may address the actual failed behavior or narrow claims to supported scope, or choose no_change. Do not use selection task outcomes.',
                        'initial_acquisition': output, 'functional_validation': functional,
                        'semantic_review': reviewed, 'parent_library': library}
                    revision_evidence = [str(function_path / 'research.json'), str(function_path / 'session/capture')]
                    revision_evidence += [str(path) for path in [review_path / 'research.json', review_path / 'reviewed_functional.json'] if path.is_file()]
                    if library:
                        revision_evidence.append(library)
                    revision_output, revision_path = self.role(attempt / 'revision', 'acquisition', str(actual), revision_inputs, revision_evidence)
                    revised = revision_path / 'candidate/library'
                    candidate['revision'] = {'record': str(revision_path / 'research.json'), 'output': revision_output,
                                             'source_library': str(actual), 'candidate_library': str(revised) if revised.is_dir() else None,
                                             'reason': 'recorded_functional_failure' if recorded_failure else 'specific_semantic_scope_concern'}
                    if not revision_output or revision_output.get('decision') != 'modify' or not (revised / 'SKILL.md').is_file():
                        candidate.update(status='revision_no_valid_update', selection={'decision': 'insufficient', 'reason': 'The single revision did not produce a declared candidate modification.'})
                        break
                    before = {str(path.relative_to(actual)): path.read_bytes() for path in Path(actual).rglob('*') if path.is_file()}
                    after = {str(path.relative_to(revised)): path.read_bytes() for path in revised.rglob('*') if path.is_file()}
                    if before == after:
                        candidate.update(status='revision_no_content_change', selection={'decision': 'insufficient', 'reason': 'The revision did not change the unadmitted candidate.'})
                        break
                    actual = produced = revised
                    output = revision_output
                if not admitted:
                    continue
                comparison = self.pairs(attempt / 'paired_validation', library, str(actual))
                if config['selection_protocol'].get('mode') == 'pairwise_model':
                    import pilot_selection
                    judgments = []
                    budget = config['budgets']['roles']['selection']
                    model = config.get('role_models', {}).get('selection', 'gpt-6.1-terra')
                    effort = config.get('role_efforts', {}).get('selection', 'low')
                    for pair_index, pair in enumerate(comparison.get('pairs', [])):
                        directory = attempt / 'selection' / pair['pair_id']
                        prepared = pilot_selection.prepare_pair(directory, pair, pair_index, budget, model, effort)
                        if prepared:
                            self.record.setdefault('execution_sessions', []).append(str(directory / 'session'))
                            self.save()
                            try:
                                self.launch(str(directory.relative_to(self.directory)).replace('/', '-'),
                                    [sys.executable, '-B', str(ROOT / 'harness/run_research_agent.py'),
                                     'run', '--directory', str(directory)], budget['calls'], budget['seconds'])
                            except Exception as error:
                                write(directory / 'dispatch_error.json', {'type': type(error).__name__, 'message': str(error)})
                        result = read(directory / 'research.json', {}) if prepared else {}
                        session = result.get('session_state') or {}
                        completed = (result.get('status') == 'collected' and not result.get('execution_error')
                                     and session.get('status') == 'completed' and session.get('sdk_status') == 'completed'
                                     and session.get('exit_code') == 0 and pilot_selection.images_attached(directory))
                        judgments.append(pilot_selection.pair_judgment(pair, prepared, result.get('output'), completed))
                    single_scene = config.get('single_scene_development_validation', False)
                    selection = pilot_selection.select(comparison, functional, judgments, 1 if single_scene else 2)
                    if single_scene:
                        selection['validation_scope'] = 'same_scene_development_only; not independent generalization or final test'
                    write(attempt / 'selection_judgments.json', {'judgments': judgments, 'selection': selection})
                else:
                    selection = select_candidate(comparison, functional, config['selection_protocol'])
                candidate.update(status='validated', comparison=str(attempt / 'paired_validation/comparison.json'), selection=selection)
                write(attempt / 'capability_ledger.json', capability_ledger(actual, output, functional, comparison))
                if chosen is None and selection['decision'] == 'accept':
                    chosen = str(actual)
            if chosen:
                version_id = 'V' + str(number).zfill(3)
                destination = self.directory / 'versions' / version_id / 'library'
                copy_tree(chosen, destination)
                self.record['versions'].append({'id': version_id, 'library': str(destination), 'source': chosen,
                                               'selected_after_round': number})
                self.record['current_library'] = str(destination)
                record['selected_library'] = str(destination)
                record['selection'] = {'decision': 'accept', 'source': chosen, 'protocol': str(self.directory / 'selection_protocol.json')}
            else:
                record['selection'] = {'decision': 'keep_parent', 'reason': 'No acceptable candidate under the frozen protocol; individual failure/unknown decisions are retained.'}
        except BaseException as error:
            for job in record['jobs']:
                if job['status'] == 'started':
                    job['status'] = 'interrupted'
            for candidate in record['candidates']:
                if candidate['status'] == 'started':
                    candidate['status'] = 'interrupted'
            record.update(status='interrupted' if isinstance(error, (BudgetStop, SystemExit, KeyboardInterrupt)) else 'failed',
                          error={'type': type(error).__name__, 'message': str(error)})
            raise
        finally:
            if record['status'] == 'started':
                record['status'] = 'completed'
            write(root / 'round.json', record)
            # An index of actual paths/statuses, not unlimited history pasted into a prompt.
            index = root / 'experience_index.json'
            write(index, {'round': number, 'status': record['status'], 'input_library': library,
                'jobs': record['jobs'], 'modules': record['modules'], 'module_outcomes': record.get('module_outcomes', {}), 'candidates': record['candidates'],
                'selection': record.get('selection'), 'selected_library': record['selected_library'],
                'data_role': 'historical_development_experience', 'learning_sources': record.get('learning_sources')})
            self.record['history'].append({'round': number, 'index': str(index)})
            self.save()

    def explore(self, root, library, gaps, catalog, context, evidence, round_record):
        experience = self.config['mechanisms']['experience']
        control = self.config.get('exploration_control')
        branch_limit = control['branch_count'] if control else self.config['limits']['branches_per_round']
        if control:
            round_record['exploration_control'] = dict(control, student_budget=self.config['budgets']['student'],
                                                       total_budget=self.config['budgets']['total'])
        completed, teacher_results, previous = [], [], []
        task_by_id = {task['id']: task for _, task in development_tasks(self.config, round_record['round'])}
        checkpoints = {row['id']: row['checkpoint'] for row in catalog if row['checkpoint']}
        checkpoint_tasks = {}
        for row in catalog:
            reference = Path(row['run']) / 'inputs/reference.png'
            if not reference.exists():
                reference = Path(row['run']) / 'workspace/reference.png'
            checkpoint_tasks[row['id']] = [task['id'] for task in task_by_id.values() if reference.exists() and reference.read_bytes() == Path(task['reference_image']).read_bytes()]
        branches_used = 0
        controlled_checkpoint = controlled_task = None
        for turn in range(1, self.config['limits']['teacher_rounds'] + 1):
            teacher, path = self.role(root / 'teachers' / ('T' + str(turn)), 'teacher', library,
                {'experience_mode': experience, 'gaps': gaps, 'trajectories': catalog, 'context': context,
                 'task_ids': list(task_by_id), 'checkpoints': checkpoints, 'checkpoint_task_ids': checkpoint_tasks, 'previous_exploration': previous,
                 'exploration_control': round_record.get('exploration_control'),
                 'remaining_branches': branch_limit - branches_used}, evidence)
            teacher_results.append({'record': str(path / 'research.json'), 'output': teacher})
            round_record['teacher_plans'].append(teacher_results[-1])
            if not teacher or teacher.get('decision') == 'none':
                break
            required_decision = control['hint_type'] if control else ('transfer' if experience == 'transfer' else 'explore' if experience in ['exploration', 'different_hints'] else None)
            if required_decision and teacher.get('decision') != required_decision:
                round_record.setdefault('rejected_teacher_plans', []).append({'record': str(path / 'research.json'), 'reason': 'Decision does not match the external intervention condition.'})
                break
            proposals = teacher.get('branches', [])
            if (control and control['hint_diversity'] == 'same' or not control and experience == 'same_hint') and proposals:
                proposals = [copy.deepcopy(proposals[0]) for _ in range(branch_limit - branches_used)]
            if (control and control['hint_diversity'] == 'internal') or (not control and experience in ['transfer', 'internal_comparison']):
                proposals = proposals[:1]
            # Controlled branches share exactly one real checkpoint, never an invented one.
            checkpoint_id = next((row.get('checkpoint_id') for row in proposals if row.get('checkpoint_id') in checkpoints), None)
            jobs = []
            used_hints, used_hypotheses = set(), set()
            for proposal in proposals:
                plan = {'proposal': proposal, 'status': 'planned'}
                round_record.setdefault('branch_plans', []).append(plan)
                task = task_by_id.get(proposal.get('task_id'))
                ids = tuple(sorted(proposal.get('hypothesis_ids', [])))
                require_distinct = control['hint_diversity'] == 'different' if control else experience in ['different_hints', 'exploration']
                require_hypotheses = not control or control['hint_type'] == 'explore'
                if require_distinct and (proposal.get('hint') in used_hints or (require_hypotheses and (not ids or ids in used_hypotheses))):
                    plan.update(status='not_executed', reason='No distinct declared hypothesis/hint; semantic distinctness still requires trajectory review.')
                    continue
                if control:
                    proposed_checkpoint = proposal.get('checkpoint_id')
                    mismatch = controlled_task is not None and task and task['id'] != controlled_task
                    if control['initial_state'] == 'shared_checkpoint':
                        mismatch = mismatch or not task or proposed_checkpoint not in checkpoints or task['id'] not in checkpoint_tasks.get(proposed_checkpoint, [])
                        mismatch = mismatch or (controlled_checkpoint is not None and proposed_checkpoint != controlled_checkpoint)
                    if mismatch:
                        plan.update(status='not_executed', reason='Controlled branches require the same task and, when requested, the same matching saved checkpoint.')
                        continue
                elif experience == 'different_hints':
                    proposed_checkpoint = proposal.get('checkpoint_id')
                    if (not task or proposed_checkpoint not in checkpoints or task['id'] not in checkpoint_tasks[proposed_checkpoint]
                            or (controlled_checkpoint is not None and (proposed_checkpoint != controlled_checkpoint or task['id'] != controlled_task))):
                        plan.update(status='not_executed', reason='Controlled different-hint branches require the same task and matching saved checkpoint.')
                        continue
                if branches_used >= branch_limit or not task or not proposal.get('hint') or (not control and experience == 'checkpoint' and (not checkpoint_id or task['id'] not in checkpoint_tasks[checkpoint_id])):
                    plan.update(status='not_executed', reason='Branch limit, invalid task/hint or no real checkpoint.')
                    continue
                used_hints.add(proposal.get('hint'))
                used_hypotheses.add(ids)
                branches_used += 1
                if control and controlled_task is None:
                    controlled_task = task['id']
                    controlled_checkpoint = proposed_checkpoint if control['initial_state'] == 'shared_checkpoint' else None
                elif not control and experience == 'different_hints' and controlled_checkpoint is None:
                    controlled_checkpoint, controlled_task = proposed_checkpoint, task['id']
                checkpoint = (checkpoints[controlled_checkpoint] if control and control['initial_state'] == 'shared_checkpoint' else
                              None if control else checkpoints[controlled_checkpoint] if experience == 'different_hints' else
                              checkpoints[checkpoint_id] if experience == 'checkpoint' else None)
                job = self.execute_student(root / 'branches' / ('B' + str(branches_used)), task, library, proposal['hint'], checkpoint)
                job.update(hypothesis_ids=proposal.get('hypothesis_ids', []), teacher_record=str(path / 'research.json'))
                jobs.append(job)
                round_record['jobs'].append(job)
                plan.update(status='prepared', student_run=job['student_run'])
            self.save()
            for job in jobs:
                try:
                    self.finish_job(job)
                finally:
                    self.save()
                completed.append(job)
                runs = [row['run'] for row in catalog] + [row['student_run'] for row in completed]
                bundle = self.learning_sources(runs, round_record['jobs'])
                evidence = bundle['evidence']
                round_record['learning_sources'] = bundle['scope']
                previous = [{'job': value, 'feedback': read(Path(value['evaluation_directory']) / 'feedback.json')}
                            for value in completed if value['student_run'] in bundle['scope']['trajectory_sources']]
            if not teacher.get('request_followup') or branches_used >= branch_limit:
                break
        return teacher_results, completed

    def run(self):
        if self.record['status'] != 'prepared':
            raise FileExistsError('Use a new prepared study; existing attempts are not replayed.')
        self.record['status'] = 'started'
        self.save()
        handlers = {value: signal.getsignal(value) for value in [signal.SIGTERM, signal.SIGINT]}
        def stop(signum, frame):
            if 'stop_signal' not in self.record:
                self.record['stop_signal'] = signum
                raise SystemExit(128 + signum)
        for signum in handlers:
            signal.signal(signum, stop)
        try:
            unchanged = 0
            for number in range(1, self.config['limits']['rounds'] + 1):
                self.monitor()
                self.round(number)
                unchanged = 0 if self.record['rounds'][-1].get('selection', {}).get('decision') == 'accept' else unchanged + 1
                stop_after = self.config.get('stop_after_unchanged_rounds')
                if stop_after and unchanged >= stop_after:
                    self.record['stop_rule'] = 'stop_after_unchanged_rounds'
                    break
            self.record['status'] = 'completed'
            self.record['frozen_library'] = self.record['current_library']
            write(self.directory / 'frozen_version.json', {'library': self.record['frozen_library'],
                'last_version': self.record['versions'][-1], 'selection_protocol': self.config['selection_protocol'],
                'final_test_opened': False})
        except BaseException as error:
            self.record.update(status='stopped' if isinstance(error, (BudgetStop, SystemExit, KeyboardInterrupt)) else 'failed',
                               error={'type': type(error).__name__, 'message': str(error)})
            raise
        finally:
            self.observe()
            self.save()
            for signum, handler in handlers.items():
                signal.signal(signum, handler)

    def final_test(self):
        if self.record['status'] != 'completed' or not (self.directory / 'frozen_version.json').exists():
            raise ValueError('Freeze the selected version before opening final held-out tasks.')
        output = self.directory / 'final_test'
        output.mkdir()
        self.record['final_test_status'] = 'started'
        jobs = []
        handlers = {value: signal.getsignal(value) for value in [signal.SIGTERM, signal.SIGINT]}
        def stop(signum, frame):
            if 'stop_signal' not in self.record:
                self.record['stop_signal'] = signum
                raise SystemExit(128 + signum)
        for signum in handlers:
            signal.signal(signum, stop)
        try:
            for index, task in enumerate(self.config['tasks']['final'], 1):
                for repeat in range(1, self.config['limits'].get('final_repeats', 1) + 1):
                    name = 'F' + str(index)
                    if self.config['limits'].get('final_repeats', 1) > 1:
                        name += '-R' + str(repeat)
                    job = self.execute_student(output / name, task, self.record['frozen_library'])
                    job['repeat'] = repeat
                    jobs.append(job)
                    self.finish_job(job)
        finally:
            write(output / 'results.json', {'jobs': jobs, 'data_role': 'final_heldout',
                'feedback_to_learning': False, 'frozen_library': self.record['frozen_library']})
            self.record['final_test_status'] = 'ended'
            self.observe()
            self.save()
            for signum, handler in handlers.items():
                signal.signal(signum, handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['prepare', 'run', 'final-test'])
    parser.add_argument('--input', type=Path)
    parser.add_argument('--directory', type=Path)
    args = parser.parse_args()
    if args.stage == 'prepare':
        print(prepare(args.input))
    elif args.stage == 'run':
        Controller(args.directory).run()
    else:
        Controller(args.directory).final_test()


if __name__ == '__main__':
    main()
