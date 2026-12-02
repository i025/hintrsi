"""Remove authorized old run artifacts after retaining framework code snapshots."""
import json
from pathlib import Path
import shutil
import subprocess
import time

HERE = Path(__file__).resolve().parent
WORK = HERE.parent.parent
ARCHIVE = HERE.parent / 'legacy_code_archive'
TARGETS = {
    'scene-rsi-rgb-fixed-view-01': ['baseline-evaluation', 'paired-validation', 'acquisition',
        'guided-evaluation', 'teacher', 'initial-student', 'functional-validation',
        'guided-branch', 'initial-student-retry1'],
    'scene-rsi-rgb-fixed-view-02-human-gt': ['study/rounds', 'study/processes',
        'study-corrected/rounds', 'study-corrected/processes', 'preflight', 'audit'],
    'scene-rsi-rgb-fixed-view-03-feedback-revision': ['study/rounds', 'study/processes'],
    'scene-rsi-code-hint-01': ['study/baseline', 'study/rounds', 'study/processes',
        'study/initial_teacher', 'study/initial_teacher_gt', 'preflight'],
    'scene-rsi-code-hint-02': ['study/rounds', 'study/processes', 'preflight'],
    'scene-rsi-code-hint-03': ['preflight'],
    'scene-rsi-new-gt': ['study/rounds', 'study/processes', 'preflight',
        'validation_snapshot', 'report', 'human_feedback_followup'],
    'scene-rsi-pilot-private': ['studies', 'smoke', 'model-probe', 'report'],
    'r2_posthoc_retry_01': ['alignment', 'acquisition', 'ctcd', 'functional_validation',
        'paired_validation'],
    'research_configuration_preflight': ['role_acquisition', 'role_ctcd', 'role_gt',
        'role_states', 'role_alignment', 'prepared'],
    'posthoc_candidate': ['alignment_prepare', 'alignment_prepare_v2'],
    'library_index_candidate': ['acquisition_seed_preflight', 'acquisition_prepare'],
}
KEEP = [
    WORK / 'scene-rsi-rgb-fixed-view-01/initial-student-retry1/inputs/reference.png',
    WORK / 'scene-rsi-code-hint-01/study/initial_teacher_gt/session/workspace/hint_full.md',
]
CODE_DIRECTORIES = {'source_snapshot', 'source_revisions', 'code_versions',
                    'versions', 'configs', 'prompts'}
CODE_SUFFIXES = {'.py', '.sh', '.md', '.json', '.txt', '.toml', '.yaml', '.yml', '.diff'}


def write(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')


def usage(paths):
    output = subprocess.check_output(['du', '-s', '-B1', *map(str, paths)], text=True)
    return {line.split('\t', 1)[1]: int(line.split('\t', 1)[0])
            for line in output.splitlines()}


def remove(path):
    if path in KEEP:
        return
    if any(path in keep.parents for keep in KEEP):
        for child in path.iterdir():
            remove(child)
    elif path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink()


roots = [WORK / name for name in TARGETS]
targets = [WORK / name / relative for name, paths in TARGETS.items() for relative in paths]
targets = [path for path in targets if path.exists()]
before = usage(roots)
files = []
for target in targets:
    for path in target.rglob('*'):
        if not path.is_file() or path.is_symlink() or path.name == 'build.py':
            continue
        parents = path.relative_to(target).parts[:-1]
        code = any(part in CODE_DIRECTORIES or part.endswith('_source_snapshot') for part in parents)
        # Human review calls its whole execution directory runtime; only its code subtree is source.
        if 'runtime' in parents:
            after_runtime = parents[len(parents) - 1 - parents[::-1].index('runtime') + 1:]
            code = code or (bool(after_runtime) and after_runtime[0] in {'sdk', 'harness', 'analysis', 'configs', 'human_aligned_evaluator'})
            code = code or (not after_runtime and path.suffix == '.py')
        code = code or ('candidate' in parents and 'library' in parents)
        # A nested old experiment driver or explicit configuration is also a versioned source.
        code = code or (path.parent == target and path.suffix == '.py')
        if code and path.suffix in CODE_SUFFIXES:
            destination = ARCHIVE / path.relative_to(WORK)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, destination)
            files.append({'source': str(path), 'archive': str(destination), 'bytes': path.stat().st_size})

manifest = {'created_at': time.time(), 'authorization': 'User requested removal of experiments before code-hint-04; parent limited this pass to listed independent workspace runs.',
    'status': 'archived_before_deletion', 'delete_paths': list(map(str, targets)),
    'retained_files_inside_targets': list(map(str, KEEP)), 'code_archive': str(ARCHIVE),
    'archived_files': files, 'before_allocated_bytes': before,
    'excluded': ['scene-rsi-code-hint-04', 'scene-rsi-method-comparison-01',
        'human evaluation and annotation projects', 'scene-rsi-integration-pilot',
        'k2c-publish', 'all locations outside this workspace'],
    'limits': 'Hard-linked files can remain allocated in retained projects. No source credentials, Student build.py, scenes, renders, or trajectories are archived as framework code.'}
write(HERE / 'manifest.json', manifest)
for target in targets:
    remove(target)
manifest.update(status='completed', completed_at=time.time(), after_allocated_bytes=usage(roots),
                archived_file_count=len(files), archived_logical_bytes=sum(row['bytes'] for row in files))
manifest['scope_allocated_bytes_removed'] = sum(before.values()) - sum(manifest['after_allocated_bytes'].values())
write(HERE / 'manifest.json', manifest)
print(json.dumps({key: manifest[key] for key in ['status', 'archived_file_count',
    'archived_logical_bytes', 'scope_allocated_bytes_removed']}, indent=2))
