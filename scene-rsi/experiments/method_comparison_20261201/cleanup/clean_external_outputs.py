"""Remove the explicitly approved legacy outputs, retaining their source and inputs."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
USER = Path('/srv/lab-disks/disk2/users/xymo')
ARCHIVE = HERE.parent / 'legacy_code_archive/external_outputs'
MANIFEST = HERE / 'external_cleanup_manifest.json'
approved = json.loads((HERE / 'external_candidates.json').read_text())
targets = [Path(row['path']) for row in approved['scene_candidates'] + approved['other_output_candidates']]
roots = [USER / 'scene-rsi/experiments'] + [Path(row['path']) for row in approved['other_output_candidates']]
source_suffixes = {'.py', '.sh', '.toml', '.cfg', '.ini', '.diff', '.patch', '.js', '.ts', '.mjs', '.cjs'}
source_names = {'sdk', 'harness', 'source', 'source_snapshot', 'source_snapshots', 'source_revisions',
                'code_versions', 'configs', 'config', 'prompts', 'tests'}
excluded_source_parts = {'workspace', 'capture', 'artifacts', 'home', 'backend_home', 'proxy', 'bridge',
                         'tmp', '__pycache__', 'node_modules', '.git'}
config_names = {'configuration.json', 'source_configuration.json', 'runtime.json', 'requirements.txt',
                'Dockerfile', 'Makefile', 'pyproject.toml', 'setup.py', 'setup.cfg'}


def write(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')


def size(path):
    if not path.exists():
        return 0
    return int(subprocess.check_output(['du', '-s', '-B1', str(path)], text=True).split()[0])


def sizes():
    existing = [path for path in roots if path.exists()]
    result = {str(path): 0 for path in roots}
    output = subprocess.check_output(['du', '-s', '-B1', *map(str, existing)], text=True)
    for line in output.splitlines():
        count, path = line.split('\t', 1)
        result[path] = int(count)
    result['seven_vm_images'] = sum(Path(row['path']).stat().st_blocks * 512
        for row in approved['vm_images'] if Path(row['path']).exists())
    return result


def source_directory(name):
    return (name in source_names or name.startswith('source_at_') or name.startswith('source_parallel_')
        or name.endswith('_source_snapshot') or name.startswith('analysis_source_at_'))


def source_file(path, target):
    relative = path.relative_to(target)
    if path.is_symlink() or not path.is_file() or path.name in {'auth.json', 'build.py'}:
        return False
    if any(part in excluded_source_parts for part in relative.parts[:-1]):
        return False
    in_source = any(source_directory(part) for part in relative.parts[:-1])
    return (path.suffix in source_suffixes or path.name in config_names
        or (path.suffix in {'.txt', '.md', '.json', '.yaml', '.yml'} and in_source)
        or (path.name.endswith('_prompt.txt') or path.name.endswith('_config.json')))


def prepare():
    keep = {Path(path) for row in approved['scene_candidates'] for path in row['must_preserve_subtrees']}
    keep.update(map(Path, approved['protected_run_or_human_subtrees']))
    keep.update(Path(row['path']) for row in approved['protected_external_paths'])
    sources = []
    for target in targets:
        for path in target.rglob('*'):
            relative = path.relative_to(target)
            if (path.is_dir() and not path.is_symlink() and source_directory(path.name)
                and not any(part in excluded_source_parts for part in relative.parts[:-1])):
                keep.add(path)
            if source_file(path, target):
                keep.add(path)
                sources.append({'source': str(path), 'archive': str(ARCHIVE / path.relative_to(USER)),
                                'bytes': path.stat().st_size})
    record = {'created_at': time.time(), 'status': 'prepared_not_deleted',
        'authorization': 'Parent approved these exact 68 Scene output roots, 4 prior code-experiment output roots, and 7 stopped VM images; preserve source, inputs, libraries and all human dependencies.',
        'candidate_manifest': str(HERE / 'external_candidates.json'),
        'targets': list(map(str, targets)), 'kept_paths': sorted(map(str, keep)),
        'archived_files': sources, 'vm_delete_order': sorted(approved['vm_images'], key=lambda row: row['delete_order']),
        'before_allocated_bytes': sizes(), 'before_disk_free_bytes': shutil.disk_usage(USER).free,
        'completed_targets': [], 'deleted_vm_images': [],
        'space_note': 'du counts shared hard links once across the listed roots; unrelated preserved links can reduce actual released disk space. Free space can also change during the ongoing new experiment.'}
    write(MANIFEST, record)
    return record


def check_open_files():
    watched = list(targets) + [Path(row['path']) for row in approved['vm_images']]
    qemu = []
    opened = []
    unreadable = []
    for proc in Path('/proc').iterdir():
        if not proc.name.isdigit():
            continue
        try:
            if proc.stat().st_uid != os.getuid():
                continue
            command = (proc / 'cmdline').read_bytes().split(b'\0')
            executable = os.fsdecode(command[0]) if command else ''
            if Path(executable).name.startswith('qemu-system'):
                qemu.append({'pid': int(proc.name), 'executable': executable})
            for fd in (proc / 'fd').iterdir():
                try:
                    value = Path(os.readlink(fd))
                except FileNotFoundError:
                    continue
                if any(value == root or root in value.parents for root in watched):
                    opened.append({'pid': int(proc.name), 'path': str(value)})
        except FileNotFoundError:
            continue
        except PermissionError:
            unreadable.append(int(proc.name))
    return {'qemu_processes': qemu, 'open_candidate_files': opened, 'unreadable_pids': unreadable,
            'checked_at': time.time()}


def execute(record):
    process_check = check_open_files()
    record['process_check'] = process_check
    write(MANIFEST, record)
    if process_check['qemu_processes'] or process_check['open_candidate_files']:
        raise RuntimeError('An approved cleanup target is still in use; no cleanup performed.')
    for row in record['archived_files']:
        destination = Path(row['archive'])
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(row['source'], destination)
    record['status'] = 'archived_before_deletion'
    record['archive_allocated_bytes'] = size(ARCHIVE)
    write(MANIFEST, record)
    kept = set(map(Path, record['kept_paths']))
    ancestors = {parent for path in kept for parent in path.parents}

    def remove_output(path):
        if path in kept or (not path.exists() and not path.is_symlink()):
            return
        if path in ancestors:
            for child in path.iterdir():
                remove_output(child)
        elif path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
        else:
            path.unlink()

    for target in targets:
        remove_output(target)
        record['completed_targets'].append(str(target))
        write(MANIFEST, record)
    # qcow2 overlays must be removed before the probe image they use as backing.
    for row in record['vm_delete_order']:
        Path(row['path']).unlink()
        record['deleted_vm_images'].append(row['path'])
        write(MANIFEST, record)
    record.update(status='completed', completed_at=time.time(), after_allocated_bytes=sizes(),
                  after_disk_free_bytes=shutil.disk_usage(USER).free)
    record['scope_allocated_bytes_removed'] = sum(record['before_allocated_bytes'].values()) - sum(record['after_allocated_bytes'].values())
    record['disk_free_bytes_change'] = record['after_disk_free_bytes'] - record['before_disk_free_bytes']
    write(MANIFEST, record)
    verification = {'verified_at': time.time(),
        'human_dependency_count': len(approved['protected_external_paths']),
        'missing_human_dependencies': [row['path'] for row in approved['protected_external_paths'] if not Path(row['path']).exists()],
        'missing_human_subtrees': [path for path in approved['protected_run_or_human_subtrees'] if not Path(path).exists()],
        'missing_preserved_paths': [path for path in record['kept_paths'] if not Path(path).exists()],
        'missing_never_delete_paths': [path for path in approved['never_delete'] if not Path(path).exists()],
        'source_archive_size_mismatches': [row['source'] for row in record['archived_files']
            if Path(row['source']).stat().st_size != row['bytes'] or Path(row['archive']).stat().st_size != row['bytes']],
        'vm_images_remaining': [row['path'] for row in approved['vm_images'] if Path(row['path']).exists()],
        'base_image_retained': Path(approved['vm_base_image_to_retain']).exists(),
        'archive_allocated_bytes': record['archive_allocated_bytes'],
        'scope_allocated_bytes_removed': record['scope_allocated_bytes_removed'],
        'disk_free_bytes_change': record['disk_free_bytes_change']}
    write(HERE / 'external_cleanup_verification.json', verification)
    print(json.dumps(verification, indent=2), flush=True)


if __name__ == '__main__':
    if sys.argv[1:] == ['--execute']:
        execute(json.loads(MANIFEST.read_text()))
    else:
        record = prepare()
        print(json.dumps({'targets': len(record['targets']), 'kept_paths': len(record['kept_paths']),
            'archived_files': len(record['archived_files']), 'source_bytes': sum(row['bytes'] for row in record['archived_files']),
            'before_allocated_bytes': record['before_allocated_bytes']}, indent=2), flush=True)
