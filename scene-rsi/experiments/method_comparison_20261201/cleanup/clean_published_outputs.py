"""Clean historical published run outputs while retaining code and frozen inputs."""
import json
from pathlib import Path
import shutil
import subprocess
import time

HERE = Path(__file__).resolve().parent
WORK = HERE.parent.parent
ARCHIVE = HERE.parent / 'legacy_code_archive/published_copies'
OUTPUTS = {'analysis', 'preflight', 'runs', 'interrupted_memory_default',
    'technical_reviews', 'visual_reviews', 'teachers', 'learning', 'validation',
    'acquisition_reviews', 'acquisition', 'functional_validation', 'functional_validation_preparation',
    'blind_review', 'semantic_review', 'visual_review', 'results_view', 'round_results'}
CODE_NAMES = {'runtime', 'source_snapshot', 'source_revisions', 'code_versions', 'configs', 'prompts'}
FROZEN_NAMES = {'library', 'libraries', 'versions', 'inputs', 'checkpoint', 'checkpoints',
                'references', 'frozen_inputs', 'initializations', 'frozen_views'}
SOURCE_SUFFIXES = {'.py', '.sh', '.toml', '.cfg', '.ini', '.diff', '.patch'}


def write(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')


def source_directory(name):
    return (name in CODE_NAMES or name.startswith('source_at_')
            or name.endswith('_source_snapshot') or name.startswith('analysis_source_at_'))


roots = [WORK / 'k2c-publish/scene-rsi/experiments', WORK / 'publish/scene-rsi/experiments']
targets = []
for root in roots:
    for experiment in root.iterdir():
        if not experiment.is_dir() or experiment.name == 'experiment_03b_teacher_alignment':
            continue
        for child in experiment.iterdir():
            if child.is_dir() and (child.name in OUTPUTS or child.name.startswith('stage_')
                    or (experiment.name == 'capability_rsi' and child.name.endswith('_review'))):
                targets.append(child)

kept_directories = []
archived = []
for target in targets:
    for path in target.rglob('*'):
        if not path.is_dir() or path.is_symlink():
            continue
        if path.name in FROZEN_NAMES or source_directory(path.name):
            # An evaluator's session directory may also be called runtime.
            if path.name != 'runtime' or not (path / 'capture').exists():
                kept_directories.append(path)
    for path in target.rglob('*'):
        if not path.is_file() or path.is_symlink() or path.name in {'auth.json', 'build.py'}:
            continue
        relative = path.relative_to(target)
        if any(part in {'workspace', 'capture', 'artifacts', 'home', 'backend_home', 'proxy', 'bridge', 'tmp'}
               for part in relative.parts[:-1]):
            continue
        if path.suffix in SOURCE_SUFFIXES:
            destination = ARCHIVE / path.relative_to(WORK)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, destination)
            archived.append({'source': str(path), 'archive': str(destination), 'bytes': path.stat().st_size})

kept_directories = sorted(set(kept_directories))
kept_directories = [path for path in kept_directories
                    if not any(other in path.parents for other in kept_directories)]
kept_set = set(kept_directories)
kept_ancestors = {parent for path in kept_directories for parent in path.parents}


def remove_outputs(path):
    if path in kept_set:
        return
    if path in kept_ancestors:
        for child in path.iterdir():
            remove_outputs(child)
    elif path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink()


def sizes():
    raw = subprocess.check_output(['du', '-s', '-B1', *map(str, roots)], text=True)
    return {line.split('\t', 1)[1]: int(line.split('\t', 1)[0]) for line in raw.splitlines()}


record = {'created_at': time.time(), 'status': 'archived_before_deletion',
    'authorization': 'Parent approved historical experiment outputs in WORK/k2c-publish and WORK/publish only.',
    'targets': list(map(str, targets)), 'retained_subdirectories': list(map(str, kept_directories)),
    'archived_files': archived, 'before_allocated_bytes': sizes(),
    'excluded': ['Git history', 'project source and data', 'experiment_03b_teacher_alignment',
        'human_alignment', 'human_review', 'frozen libraries and input assets', 'all paths outside WORK']}
write(HERE / 'published_outputs_manifest.json', record)
for target in targets:
    remove_outputs(target)
record.update(status='completed', completed_at=time.time(), after_allocated_bytes=sizes())
record['scope_allocated_bytes_removed'] = sum(record['before_allocated_bytes'].values()) - sum(record['after_allocated_bytes'].values())
write(HERE / 'published_outputs_manifest.json', record)
print(json.dumps({'targets': len(targets), 'archived_files': len(archived),
    'retained_subdirectories': len(kept_directories),
    'scope_allocated_bytes_removed': record['scope_allocated_bytes_removed']}, indent=2))
