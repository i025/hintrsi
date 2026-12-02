"""Filesystem and network isolation for the shared SDK; contains no scene strategy."""
from pathlib import Path
import json
import os
import shutil

ROOT = Path(__file__).resolve().parents[1]
BWRAP = Path('/srv/lab-disks/disk2/users/xymo/.local/share/codex/packages/standalone/releases/0.163.0-x86_64-unknown-linux-musl/codex-resources/bwrap')
BLENDER = Path('/srv/lab-disks/disk2/users/xymo/environments/image-to-3d-harness/opt/blender-5.2.2-linux-x64')
PYTHON = Path('/srv/lab-disks/disk2/users/xymo/hint-baseline-run/python/cpython-3.12.16-linux-x86_64-gnu')
ENVIRONMENT = Path('/srv/lab-disks/disk2/users/xymo/hint-baseline-run/env')


def prepare(directory, image, prompt, checkpoint=None, session=None):
    directory = Path(directory).resolve()
    session = session or {}
    for name in ('workspace', 'home', 'capture', 'tmp', 'inputs'):
        (directory / name).mkdir(parents=True, exist_ok=True)
    if session.get('resume_session_id'):
        previous = Path(session['teacher_history_source']) / 'home/.claude'
        transcript = previous / 'projects/-app' / (session['resume_session_id'] + '.jsonl')
        if not transcript.is_file():
            raise FileNotFoundError('Requested teacher SDK history is unavailable: ' + str(transcript))
        destination = directory / 'home/.claude'
        if not destination.exists():
            shutil.copytree(previous, destination)
    elif session.get('fork_session') or session.get('teacher_history_source'):
        raise ValueError('Teacher history and fork require an explicit resume_session_id')
    if checkpoint:
        shutil.copytree(checkpoint, directory / 'workspace', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('.git', '__pycache__', '*.pyc'))
    if image is not None:
        shutil.copyfile(image, directory / 'workspace/reference.png')
    (directory / 'inputs/prompt.txt').write_text(prompt)
    (directory / 'inputs/session.json').write_text(json.dumps(session, indent=2))
    if session.get('inspection_tools'):
        context = dict(session['inspection_tools']['context'])
        context.setdefault('workspace', '/app')
        context.setdefault('blender', '/opt/blender/blender')
        (directory / 'inputs/evaluator_context.json').write_text(json.dumps(context, indent=2))
    if 'initial_images' in (session or {}):
        images = session['initial_images']
    else:
        images = [{'path': '/app/reference.png', 'label': 'Reference image'}]
        if checkpoint:
            images.append({'path': '/app/final.png', 'label': 'Current reconstruction image'})
        images += (session or {}).get('additional_images', [])
    (directory / 'inputs/images.json').write_text(json.dumps(images, indent=2))
    return directory


def command(directory, proxy_socket, model_calls=120):
    directory = Path(directory).resolve()
    args = [str(BWRAP), '--unshare-all', '--die-with-parent', '--new-session', '--clearenv',
            '--ro-bind', '/usr', '/usr', '--ro-bind', '/bin', '/bin', '--ro-bind', '/lib', '/lib',
            '--ro-bind', '/lib64', '/lib64', '--ro-bind', '/etc', '/etc', '--proc', '/proc',
            '--dev', '/dev', '--tmpfs', '/dev/shm',
            '--bind', str(directory / 'workspace'), '/app',
            '--bind', str(directory / 'home'), '/home/student',
            '--bind', str(directory / 'capture'), '/capture',
            '--bind', str(directory / 'tmp'), '/tmp',
            '--ro-bind', str(directory / 'inputs'), '/inputs',
            '--ro-bind', str(ROOT / 'sdk'), '/sdk', '--dir', '/harness',
            '--ro-bind', str(ROOT / 'harness/sdk_student.py'), '/harness/sdk_student.py',
            '--ro-bind', str(ROOT / 'harness/socket_tunnel.py'), '/harness/socket_tunnel.py',
            '--ro-bind', str(BLENDER), '/opt/blender', '--ro-bind', str(PYTHON), '/opt/python',
            '--ro-bind', str(ENVIRONMENT), '/opt/venv',
            '--dir', '/runtime/bin', '--ro-bind', str(ROOT / 'harness/blender.py'), '/runtime/bin/blender',
            '--dir', '/model', '--ro-bind', str(proxy_socket), '/model/proxy.sock', '--chdir', '/app']
    session = json.loads((directory / 'inputs/session.json').read_text())
    if session.get('workspace_alias'):
        args += ['--bind', str(directory / 'workspace'), session['workspace_alias']]
    if session.get('inspection_tools'):
        source = session['inspection_tools'].get('source', ROOT / 'human_aligned_evaluator/evaluator')
        args += ['--ro-bind', str(Path(source).resolve()), '/evaluator']
    if session.get('round_workflow'):
        args += ['--ro-bind', str(ROOT / 'harness/round_workflow.py'), '/harness/round_workflow.py',
                 '--ro-bind', str(ROOT / 'harness/round_workflow.py'), '/runtime/bin/round_workflow.py']
    for mount in session.get('readonly_mounts', []):
        args += ['--ro-bind', str(Path(mount['source']).resolve()), mount['target']]
    env = {'HOME': '/home/student', 'USER': 'student', 'PATH': '/runtime/bin:/opt/python/bin:/usr/bin:/bin',
           'PYTHONPATH': '/sdk:/sdk/litellm_proxy:/opt/venv/lib/python3.12/site-packages',
           'PYTHONDONTWRITEBYTECODE': '1', 'LANG': 'C.UTF-8', 'TERM': 'dumb',
           'ANTHROPIC_BASE_URL': 'http://127.0.0.1:18767', 'ANTHROPIC_API_KEY': 'local-scene',
           'ANTHROPIC_MODEL': 'default_model', 'ANTHROPIC_DEFAULT_HAIKU_MODEL': 'default_model',
           'ANTHROPIC_DEFAULT_SONNET_MODEL': 'default_model', 'ANTHROPIC_DEFAULT_OPUS_MODEL': 'default_model',
           'CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC': '1', 'CLAUDE_CONFIG_DIR': '/home/student/.claude',
           'CLAUDE_CODE_DISABLE_AUTO_MEMORY': '1',
           'BUN_JSC_useJIT': '0', 'ENABLE_TOOL_SEARCH': 'false',
           'SCENE_WORKSPACE': '/app', 'SCENE_MAX_MODEL_CALLS': str(model_calls),
           'OMP_NUM_THREADS': '8', 'OPENBLAS_NUM_THREADS': '1', 'CUDA_VISIBLE_DEVICES': '',
           'LIBGL_ALWAYS_SOFTWARE': '1', 'EGL_PLATFORM': 'surfaceless', 'GALLIUM_DRIVER': 'llvmpipe'}
    if session.get('system_prompt_append_file'):
        env['APPEND_SYSTEM_PROMPT_FILE'] = session['system_prompt_append_file']
    if session.get('round_workflow'):
        env['SCENE_ROUND_WORKFLOW'] = '1'
    if session.get('task_kind', '').startswith('research_') and session.get('reasoning_effort') in ('medium', 'high'):
        for key in ['API_TIMEOUT_MS', 'CLAUDE_STREAM_FIRST_BYTE_TIMEOUT_MS', 'CLAUDE_STREAM_IDLE_TIMEOUT_MS']:
            env[key] = '630000'
    for key, value in env.items():
        args += ['--setenv', key, value]
    return args + ['--', '/opt/python/bin/python3.12', '/harness/sdk_student.py']
