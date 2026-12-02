"""Finish the saved deletion manifest with the same preserved paths."""
import json
from pathlib import Path
import shutil
import subprocess
import time

HERE = Path(__file__).resolve().parent
manifest = HERE / 'published_outputs_manifest.json'
record = json.loads(manifest.read_text())
kept = {Path(path) for path in record['retained_subdirectories']}
ancestors = {parent for path in kept for parent in path.parents}


def remove_outputs(path):
    if path in kept or not path.exists():
        return
    if path in ancestors:
        for child in path.iterdir():
            remove_outputs(child)
    elif path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink()


record['cleanup_engineering_note'] = 'Interrupted only owned cleanup worker 4151157 with SIGINT to replace repeated ancestor scans with an equivalent precomputed path set. No experiment process was signaled; targets and preserved paths unchanged.'
record['resumed_at'] = time.time()
manifest.write_text(json.dumps(record, indent=2, ensure_ascii=False) + '\n')
for value in record['targets']:
    remove_outputs(Path(value))
roots = list(record['before_allocated_bytes'])
raw = subprocess.check_output(['du', '-s', '-B1', *roots], text=True)
after = {line.split('\t', 1)[1]: int(line.split('\t', 1)[0]) for line in raw.splitlines()}
record.update(status='completed', completed_at=time.time(), after_allocated_bytes=after,
    scope_allocated_bytes_removed=sum(record['before_allocated_bytes'].values()) - sum(after.values()))
manifest.write_text(json.dumps(record, indent=2, ensure_ascii=False) + '\n')
print(json.dumps({'status': record['status'], 'scope_allocated_bytes_removed': record['scope_allocated_bytes_removed']}, indent=2))
