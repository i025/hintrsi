"""Read-only inventory of external legacy outputs; this script never deletes them."""
import json
from pathlib import Path
import struct
import subprocess
import time

HERE = Path(__file__).resolve().parent
USER = Path('/srv/lab-disks/disk2/users/xymo')
ROOT = USER / 'scene-rsi/experiments'
HUMAN = USER / 'Documents/Codex/2026-11-30'
INDEXES = [HUMAN / 'human-aligned-evaluator/private/acceptance_inputs.json',
    HUMAN / 'scene-human-attention-alignment/private/cases.json',
    HUMAN / 'scene-human-attention-alignment/results/source_asset_inventory.json',
    HUMAN / 'scene-human-attention-alignment/private/state_correlation_groups.json']
protected = {}


def visit(value, index):
    if isinstance(value, dict):
        for child in value.values():
            visit(child, index)
    elif isinstance(value, list):
        for child in value:
            visit(child, index)
    elif isinstance(value, str) and value.startswith(str(ROOT)):
        protected.setdefault(value, set()).add(str(index))


for index in INDEXES:
    visit(json.loads(index.read_text()), index)

protected_roots = set()
for value in protected:
    parts = Path(value).relative_to(ROOT).parts
    if parts[0] == 'autonomous_research_20261128':
        protected_roots.add(ROOT.joinpath(*parts[:2]))
    elif parts[0] == 'autonomous_research_resume_20261129':
        protected_roots.add(ROOT.joinpath(*parts[:6]))
    elif parts[0] == 'experiment_03b_teacher_alignment':
        protected_roots.add(ROOT / parts[0])
    else:
        protected_roots.add(ROOT.joinpath(*parts[:3]))

OUTPUTS = {'analysis', 'preflight', 'runs', 'interrupted_memory_default',
    'technical_reviews', 'visual_reviews', 'teachers', 'learning', 'validation',
    'acquisition_reviews', 'acquisition', 'functional_validation', 'functional_validation_preparation',
    'blind_review', 'semantic_review', 'visual_review', 'results_view', 'round_results',
    'review_inputs', 'teacher_inputs', 'learning_inputs', 'acquisition_review_inputs', 'validation_inputs',
    'modular_resume_offline_preflight', 'a3_development_evaluation', 'a3_development_student',
    'modular_history_retry01', 'integrated', 'gt_investigation_01', 'modular_history',
    'a3_rsi', 'offline_recovery', 'modular_01'}
PRESERVE = {'library', 'libraries', 'versions', 'inputs', 'checkpoint', 'checkpoints',
    'references', 'frozen_inputs', 'initializations', 'frozen_views', 'data', '.git',
    'source_snapshot', 'source_snapshots', 'source_revisions', 'code_versions', 'configs', 'prompts'}


def source_dir(name):
    return name.startswith('source_at_') or name.endswith('_source_snapshot') or name.startswith('analysis_source_at_')


def size(path):
    return int(subprocess.check_output(['du', '-s', '-B1', str(path)], text=True).split()[0])


targets = []
for experiment in sorted(ROOT.iterdir()):
    if not experiment.is_dir() or experiment.name == 'experiment_03b_teacher_alignment':
        continue
    for child in sorted(experiment.iterdir()):
        if child.is_dir() and (child.name in OUTPUTS or child.name.startswith('stage_')
                or (experiment.name == 'capability_rsi' and child.name.endswith('_review'))):
            targets.append(child)

rows = []
for target in targets:
    retained = {path for path in protected_roots if path == target or target in path.parents}
    for path in target.rglob('*'):
        if path.is_dir() and not path.is_symlink() and (path.name in PRESERVE or source_dir(path.name)):
            retained.add(path)
    retained = sorted(retained, key=lambda p: len(p.parts))
    minimal = []
    for path in retained:
        if not any(parent == path or parent in path.parents for parent in minimal):
            minimal.append(path)
    rows.append({'path': str(target), 'allocated_bytes_independent_du': size(target),
        'delete_entire_directory': not minimal,
        'must_preserve_subtrees': list(map(str, minimal)),
        'archive_framework_source_before_deletion': True,
        'archive_note': 'Retain actual source/runtime scripts and configs; exclude Student workspace/build.py, capture/code, model traces and credentials from framework archives.',
        'protected_human_paths_within': [p for p in protected if Path(p) == target or target in Path(p).parents]})

vm_paths = [USER / 'hint-codex-experiments/vm/guest.qcow2']
vm_paths += [USER / f'hint-codex-experiments/vm-lane{i}/guest.qcow2' for i in range(1, 6)]
vm_paths += [USER / 'hint-baseline-run/vm-cpu-probe/guest.qcow2']
images = []
for path in vm_paths:
    with path.open('rb') as stream:
        magic, version, offset, length = struct.unpack('>4sIQI', stream.read(20))
        stream.seek(offset)
        backing = stream.read(length).decode()
    status = path.stat()
    images.append({'path': str(path), 'allocated_bytes': status.st_blocks * 512,
        'logical_bytes': status.st_size, 'hard_links': status.st_nlink,
        'backing_image_from_qcow2_header': backing, 'qcow_version': version,
        'delete_order': 2 if path.parent.name == 'vm-cpu-probe' else 1})

record = {'created_at': time.time(), 'status': 'read_only_candidates_not_deleted',
    'human_protection_index_sources': list(map(str, INDEXES)),
    'protected_external_paths': [{'path': path, 'exists': Path(path).exists(),
        'sources': sorted(sources)} for path, sources in sorted(protected.items())],
    'protected_run_or_human_subtrees': sorted(map(str, protected_roots)),
    'scene_candidates': rows, 'vm_images': images,
    'vm_total_allocated_bytes': sum(row['allocated_bytes'] for row in images),
    'vm_base_image_to_retain': str(USER / 'hint-baseline-run/vm/noble-server-cloudimg-amd64.img'),
    'other_output_candidates': [{'path': str(path), 'allocated_bytes_independent_du': size(path),
        'archive_framework_source_before_deletion': True} for path in [
            USER / 'hint-codex-experiments/runs', USER / 'hint-codex-experiments/logs',
            USER / 'hint-codex-experiments/preflight', USER / 'hint-baseline-run/runs']],
    'never_delete': [str(USER / p) for p in ['hint-baseline-run/env', 'hint-baseline-run/python',
        'hint-baseline-run/data', 'hint-baseline-run/bin', 'environments', 'miniforge3', '.local', '.codex']],
    'limits': 'Candidate sizes count hard-linked files independently and must not be added as exact recoverable storage. Recheck active processes before deletion. No external files were changed.'}
(HERE / 'external_candidates.json').write_text(json.dumps(record, indent=2, ensure_ascii=False) + '\n')
print(json.dumps({'scene_candidates': len(rows), 'protected_paths': len(protected),
    'protected_subtrees': len(protected_roots), 'vm_images': len(images),
    'vm_allocated_bytes': record['vm_total_allocated_bytes']}, indent=2))
