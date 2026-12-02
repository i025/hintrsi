"""Real isolated inspection checks over an existing Student; no model calls."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT.parent / 'scene-rsi-method-comparison-01'
sys.path.insert(0, str(ROOT / 'runtime/human_aligned_evaluator'))
from evaluator.environment import baseline_tool


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT / 'preflight/blender_tools')
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True)
    source = OLD / 'terra/study/runs/B00/student/workspace'
    inputs = output / 'inputs'
    inputs.mkdir()
    before = {}
    for name in ['scene.blend', 'reference.png', 'final.png']:
        before[name] = (source / name).read_bytes()
        shutil.copy2(source / name, inputs / name)
    workspace = output / 'workspace'
    context = {'workspace': '/app', 'student_blend': '/student/scene.blend',
               'blender': '/opt/blender/blender', 'max_extra_views': 2,
               'render_max_dimension': 128, 'tool_timeout_seconds': 150}
    cpus = [2, 3, 4, 5]
    records = []
    started = time.time()

    def run(operation, arguments):
        record = baseline_tool(workspace, inputs, operation, arguments, context, cpus)
        records.append(record)
        shutil.copy2(workspace / 'baseline_environment.json',
                     output / (str(len(records)).zfill(2) + '_' + operation + '_environment.json'))
        write(output / 'records.json', records)
        return record

    scene = run('inspect_scene', {'limit': 120})
    assert scene['status'] == 'ok', scene['result']
    objects = [item for item in scene['result']['objects'] if item['type'] == 'MESH']
    first, second = objects[:2]
    run('inspect_object', {'object_id': first['id']})
    run('inspect_material', {'object_id': first['id']})
    run('measure_relation', {'object_a': first['id'], 'object_b': second['id']})
    run('render_view', {'view': 'original'})
    run('render_closeup', {'object_ids': [first['id']], 'isolate': True})
    assert all(record['status'] == 'ok' for record in records), [(r['operation'], r['status']) for r in records]
    for record in records:
        if record['image_path']:
            actual = workspace / Path(record['image_path']).relative_to('/app')
            assert actual.is_file() and actual.read_bytes().startswith(b'\x89PNG\r\n\x1a\n')
    exhausted = run('render_view', {'view': 'top'})
    assert exhausted['status'] == 'budget_exhausted'

    # Exercise the exact tool mount boundary without changing source inputs.
    command = json.loads((workspace / 'baseline_environment.json').read_text())['argv']
    command = command[:command.index('--') + 1] + [
        '/opt/python/bin/python3.12', '-c',
        "from pathlib import Path; import json\n"
        "readonly=False\n"
        "try: Path('/student/write-probe.txt').write_text('unexpected')\n"
        "except OSError: readonly=True\n"
        "print(json.dumps({'student_readable':Path('/student/scene.blend').is_file(),"
        "'student_readonly':readonly,'host_history_visible':Path(" + repr(str(OLD)) + ").exists()}))\n"]

    def limits():
        os.nice(15)
        os.sched_setaffinity(0, cpus)

    check = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           preexec_fn=limits, timeout=30)
    (output / 'isolation_stdout.log').write_bytes(check.stdout)
    (output / 'isolation_stderr.log').write_bytes(check.stderr)
    write(output / 'isolation_invocation.json', command)
    assert check.returncode == 0, check.stderr.decode(errors='replace')
    isolation = json.loads(check.stdout)
    assert isolation == {'student_readable': True, 'student_readonly': True, 'host_history_visible': False}
    original_unchanged = all((source / name).read_bytes() == value for name, value in before.items())
    snapshot_unchanged = all((inputs / name).read_bytes() == value for name, value in before.items())
    assert original_unchanged and snapshot_unchanged
    result = {'status': 'passed', 'kind': 'engineering_preflight_not_research',
              'source': str(source), 'model_calls': 0, 'real_blender_calls': 6,
              'rendered_images': 2, 'render_max_dimension': 128, 'cpu_affinity': cpus,
              'seconds': time.time() - started, 'isolation': isolation,
              'original_unchanged': original_unchanged, 'snapshot_unchanged': snapshot_unchanged,
              'view_budget_enforced': True, 'records': str(output / 'records.json')}
    write(output / 'results.json', result)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
