"""Scene entry point using the unchanged hintrsi SDK execution loop."""
import base64
from dataclasses import asdict
import json
import logging
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

import anyio

sys.path.insert(0, '/sdk')
import run_cc_sdk
from logging_utils import setup_logging


async def prompt_messages():
    content = [{'type': 'text', 'text': Path('/inputs/prompt.txt').read_text()}]
    for item in json.loads(Path('/inputs/images.json').read_text()):
        image = base64.b64encode(Path(item['path']).read_bytes()).decode()
        content += [{'type': 'text', 'text': item['label']},
                    {'type': 'image', 'source': {'type': 'base64', 'media_type': 'image/png', 'data': image}}]
    yield {'type': 'user', 'message': {'role': 'user', 'content': content}}


def session_identity(session, metadata):
    actual = metadata.get('ResultMessage', {}).get('session_id') or metadata.get('SystemMessage', {}).get('data', {}).get('session_id')
    metadata['sdk_session_id'] = actual
    metadata['resumed_from_session_id'] = session.get('resume_session_id')
    metadata['fork_session'] = session.get('fork_session', False)
    if session.get('resume_session_id'):
        if not actual:
            raise RuntimeError('Resumed teacher did not report its SDK session ID')
        if session.get('fork_session'):
            if actual == session['resume_session_id']:
                raise RuntimeError('Teacher fork retained the parent SDK session ID')
        elif actual != session['resume_session_id']:
            raise RuntimeError('Teacher resumed with a different SDK session ID')
    return actual


async def main():
    setup_logging('/capture/sdk_script.log')
    run_cc_sdk.SYSTEM_PROMPT_CONFIG_LOG_PATH = Path('/capture/system_prompt_config.json')
    session = json.loads(Path('/inputs/session.json').read_text())
    options = run_cc_sdk.create_agent_options('/app', resume_session_id=session.get('resume_session_id'),
                                             fork_session=session.get('fork_session', False))
    if 'auto_compact_window' in session:
        options.env['CLAUDE_CODE_AUTO_COMPACT_WINDOW'] = str(session['auto_compact_window'])
    options.tools = session.get('tools', ['Bash', 'Read', 'Write', 'Edit', 'Glob', 'Grep'])
    options.setting_sources = []
    options.skills = []
    options.mcp_servers = {}
    if session.get('inspection_tools'):
        sys.path.insert(0, '/evaluator')
        from sdk_tools import make_server
        # Frozen ToolSession persists trusted records at process exit, including
        # an SDK exception. The teacher retains its usual SDK file/command tools.
        options.mcp_servers = {'checks': make_server()}
        options.allowed_tools = options.tools + ['mcp__checks__*']
    options.strict_mcp_config = True
    options.max_turns = int(os.environ.get('SCENE_MAX_MODEL_CALLS', '120'))
    options.max_buffer_size = 64 * 1024 * 1024
    # The outer mount/PID/network namespace enforces access independently of prompts.
    options.sandbox = {'enabled': False}
    options.add_dirs = ['/capture'] + [mount['target'] for mount in session.get('readonly_mounts', [])]
    if session.get('workspace_alias'):
        options.add_dirs.append(session['workspace_alias'])
    workflow = None
    if session.get('round_workflow'):
        from claude_agent_sdk import HookMatcher
        from round_workflow import RoundWorkflow
        workflow = RoundWorkflow(maximum_reminders=session['round_workflow']['maximum_reminders'])
        options.hooks = dict(options.hooks or {})
        options.hooks.setdefault('PostToolUse', []).append(HookMatcher(matcher='Read', hooks=[workflow.on_read]))
        options.hooks.setdefault('Stop', []).append(HookMatcher(hooks=[workflow.on_stop]))
    metadata = {}
    trajectories = {'main_agent': '', 'sub_agent': []}
    start = time.monotonic()
    try:
        await run_cc_sdk.run_agent_execution(prompt_messages(), '/app', options,
                                            is_resume=bool(session.get('resume_session_id')),
                                            commit_file='/capture/base_commit.txt',
                                            trajectories=trajectories, metadata=metadata)
        session_identity(session, metadata)
        metadata['status'] = 'completed' if 'ResultMessage' in metadata and not metadata['ResultMessage'].get('is_error') else 'incomplete'
    except BaseException as error:
        metadata['status'] = 'incomplete'
        metadata['error'] = str(error) or type(error).__name__
        raise
    finally:
        metadata.setdefault('sdk_session_id', metadata.get('ResultMessage', {}).get('session_id') or metadata.get('SystemMessage', {}).get('data', {}).get('session_id'))
        metadata.setdefault('resumed_from_session_id', session.get('resume_session_id'))
        metadata.setdefault('fork_session', session.get('fork_session', False))
        if workflow:
            metadata['round_workflow_status'] = workflow.save()['status']
        metadata.update(wall_seconds=time.monotonic() - start,
                        hint_enabled=session.get('hint_enabled', False),
                        role=session.get('role', 'student'), condition=session.get('condition'),
                        persistent_capability_enabled=session.get('persistent_capability_enabled', False),
                        online_teacher_enabled=False)
        Path('/capture/trajs.json').write_text(json.dumps({'trajectories': trajectories, 'metadata': metadata}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    def interrupted(signum, frame):
        raise InterruptedError('SDK stage received signal ' + str(signum))
    entry_session = json.loads(Path('/inputs/session.json').read_text())
    if entry_session.get('teacher_stage_id') or entry_session.get('inspection_tools') or entry_session.get('resume_session_id'):
        signal.signal(signal.SIGTERM, interrupted)
    subprocess.run(['git', 'init', '-q', '/app'], check=True)
    subprocess.run(['git', '-C', '/app', 'config', 'user.name', 'Scene experiment'], check=True)
    subprocess.run(['git', '-C', '/app', 'config', 'user.email', 'scene@local.invalid'], check=True)
    subprocess.run(['git', '-C', '/app', 'add', '-A'], check=True)
    subprocess.run(['git', '-C', '/app', 'commit', '--allow-empty', '-qm', 'Initial experiment workspace'], check=True)
    tunnel = subprocess.Popen(['/opt/python/bin/python3.12', '/harness/socket_tunnel.py', '/model/proxy.sock'])
    time.sleep(.2)
    try:
        anyio.run(main)
    finally:
        tunnel.terminate()
        tunnel.wait()
