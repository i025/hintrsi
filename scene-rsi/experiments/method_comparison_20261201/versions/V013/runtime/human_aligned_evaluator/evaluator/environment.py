"""Reuse installed Blender/Python and the established small read-only mount boundary."""
import json
import os
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PYTHON='/srv/lab-disks/disk2/users/xymo/hint-baseline-run/env/bin/python'
BWRAP='/srv/lab-disks/disk2/users/xymo/.local/share/codex/packages/standalone/releases/0.163.0-x86_64-unknown-linux-musl/codex-resources/bwrap'
BLENDER='/srv/lab-disks/disk2/users/xymo/environments/image-to-3d-harness/opt/blender-5.2.2-linux-x64'
CPYTHON='/srv/lab-disks/disk2/users/xymo/hint-baseline-run/python/cpython-3.12.16-linux-x86_64-gnu'

def baseline_tool(workspace,student,operation,arguments,context,cpus):
    workspace=Path(workspace);workspace.mkdir(parents=True,exist_ok=True)
    (workspace/'baseline_context.json').write_text(json.dumps(context))
    command=[BWRAP,'--unshare-all','--die-with-parent','--new-session','--clearenv']
    for p in ['/usr','/bin','/lib','/lib64','/etc']:command+=['--ro-bind',p,p]
    command+=['--proc','/proc','--dev','/dev','--tmpfs','/tmp','--tmpfs','/dev/shm',
        '--bind',str(workspace),'/app','--ro-bind',str(student),'/student','--ro-bind',str(ROOT/'evaluator'),'/evaluator',
        '--ro-bind',BLENDER,'/opt/blender','--ro-bind',CPYTHON,'/opt/python','--chdir','/app',
        '--setenv','PATH','/opt/python/bin:/usr/bin:/bin','--setenv','HOME','/tmp','--setenv','CUDA_VISIBLE_DEVICES','',
        '--setenv','OMP_NUM_THREADS','4','--setenv','OPENBLAS_NUM_THREADS','1','--setenv','LIBGL_ALWAYS_SOFTWARE','1',
        '--setenv','EGL_PLATFORM','surfaceless','--setenv','GALLIUM_DRIVER','llvmpipe',
        '--','/opt/python/bin/python3.12','/evaluator/tools.py',operation,'--context','/app/baseline_context.json','--arguments',json.dumps(arguments)]
    def limits():os.nice(15);os.sched_setaffinity(0,cpus)
    result=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,preexec_fn=limits,timeout=context.get('tool_timeout_seconds',150)+20)
    (workspace/'baseline_environment.json').write_text(json.dumps({'argv':command,'exit_code':result.returncode,'stderr':result.stderr.decode(errors='replace')},indent=2))
    if result.returncode:raise RuntimeError('Baseline environment failed: '+result.stderr.decode(errors='replace')[-1200:])
    return json.loads(result.stdout.decode().splitlines()[-1])
