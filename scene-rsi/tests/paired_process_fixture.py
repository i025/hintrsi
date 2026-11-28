"""Run the real CLIs in offline child processes; model services are tiny local workers."""
import json
import os
from pathlib import Path
import resource
import runpy
import subprocess
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'harness'), str(ROOT / 'analysis')]
control_path = Path(sys.argv[1])
control = json.loads(control_path.read_text())
script, arguments = Path(sys.argv[2]), sys.argv[3:]
stage = 'student' if script.name == 'run_student.py' else arguments[0]
real_popen = subprocess.Popen


def event(kind, **values):
    row = {'kind': kind, 'pid': os.getpid(), 'ppid': os.getppid(), 'stage': stage,
           'offline_engineering_fixture': True, **values}
    with Path(control['events']).open('a') as stream:
        stream.write(json.dumps(row) + '\n')


WORKER = '''import json, os, sys, time
from pathlib import Path
size, pause, ready, stage = sys.argv[1:]
memory = bytearray(int(size) * 1024**2)
if pause == 'yes':
    Path(ready).write_text(json.dumps({'pid': os.getpid(), 'ppid': os.getppid(), 'stage': stage}))
    time.sleep(60)
started = time.process_time()
while time.process_time() - started < .04:
    pass
sys.exit(1)
'''


def worker_command(size):
    return [sys.executable, '-c', WORKER, str(size),
            'yes' if control.get('pause_stage') == stage else 'no', control['ready'], stage]


if script.name == 'run_candidate_validation.py':
    def launch(argv, **kwargs):
        if len(argv) > 2 and Path(argv[2]).name in ['run_student.py', 'evaluate_student.py']:
            event('dispatch', command=argv)
            return real_popen([sys.executable, '-B', str(Path(__file__).resolve()), str(control_path), *argv[2:]], **kwargs)
        return real_popen(argv, **kwargs)

    with patch.object(subprocess, 'Popen', side_effect=launch):
        sys.argv = [str(script), *arguments]
        runpy.run_path(str(script), run_name='__main__')
else:
    import run_sdk_session as supervisor
    import evaluate_capability_acquisition as checks
    original_execute, compare_images = supervisor.execute, checks.compare_images
    initial = resource.getrusage(resource.RUSAGE_CHILDREN)
    event('cli_start', child_user_cpu_seconds=initial.ru_utime,
          child_system_cpu_seconds=initial.ru_stime, largest_child_rss_kib=initial.ru_maxrss)

    def execute(**invocation):
        directory = Path(invocation['directory'])
        home = directory / 'fixture_home'
        (home / '.codex').mkdir(parents=True)
        (home / '.codex/auth.json').write_text('{"offline_engineering_fixture": true}')
        size = control.get('memory_mib', {}).get(stage, 4)

        def service(argv, **kwargs):
            return real_popen(worker_command(size), **kwargs)

        # Exercise the original supervisor cleanup and RUSAGE_CHILDREN writer.
        # No bridge, proxy, SDK agent, authentication or network request is started.
        with patch.object(Path, 'home', return_value=home), \
             patch.object(supervisor.subprocess, 'Popen', side_effect=service), \
             patch.object(supervisor.socket, 'socket') as socket:
            socket.return_value.__enter__.return_value.connect_ex.return_value = 111
            try:
                original_execute(**invocation)
            except RuntimeError as error:
                assert str(error).startswith('Model service exited during startup'), error
        state = json.loads((directory / 'status.json').read_text())
        state['offline_engineering_fixture'] = True
        (directory / 'status.json').write_text(json.dumps(state, indent=2))
        if stage == 'student':
            names = ['build.py', 'scene.blend', 'final.png']
            if directory.name == control.get('fail_job'):
                names = ['build.py']
            for name in names:
                (directory / 'workspace' / name).write_bytes((Path(control['artifacts']) / name).read_bytes())
            if directory.name == control.get('fail_job'):
                raise RuntimeError('Offline single-student failure fixture')

    def images(original, regenerated, reference):
        folder = reference.parent / 'technical'
        checks.invoke(worker_command(control.get('memory_mib', {}).get('technical', 4)),
                      folder, 'offline_resource_worker', '32,33', 30)
        return compare_images(original, regenerated, reference)

    with patch.object(supervisor, 'execute', side_effect=execute), \
         patch.object(checks, 'compare_images', side_effect=images):
        try:
            sys.argv = [str(script), *arguments]
            runpy.run_path(str(script), run_name='__main__')
        finally:
            final = resource.getrusage(resource.RUSAGE_CHILDREN)
            event('cli_finished', child_user_cpu_seconds=final.ru_utime,
                  child_system_cpu_seconds=final.ru_stime, largest_child_rss_kib=final.ru_maxrss)
