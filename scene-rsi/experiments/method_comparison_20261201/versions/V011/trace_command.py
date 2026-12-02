"""Record signal sender metadata and forward stops to one existing experiment command."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import time


def run(directory, command):
    directory = Path(directory)
    directory.mkdir(parents=True)
    signals = {signal.SIGTERM, signal.SIGINT}
    old_mask = signal.pthread_sigmask(signal.SIG_BLOCK, signals)

    def record(event, **values):
        with (directory / 'events.jsonl').open('a') as stream:
            stream.write(json.dumps({'timestamp': time.time(), 'event': event, **values}) + '\n')

    with (directory / 'command.log').open('wb') as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
            start_new_session=True, preexec_fn=lambda: signal.pthread_sigmask(signal.SIG_SETMASK, old_mask))
    record('started', wrapper_pid=os.getpid(), child_pid=process.pid, command=command)
    try:
        while process.poll() is None:
            info = signal.sigtimedwait(signals, .5)
            if info is None:
                continue
            sender = Path('/proc') / str(info.si_pid)
            try:
                name = (sender / 'comm').read_text().strip()
            except OSError:
                name = None
            record('signal_received', signal=info.si_signo, sender_pid=info.si_pid,
                   sender_uid=info.si_uid, signal_code=info.si_code, sender_name=name,
                   forwarded_to=process.pid)
            if process.poll() is None:
                process.send_signal(info.si_signo)
        return process.returncode
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait()
        record('finished', exit_code=process.returncode)
        signal.pthread_sigmask(signal.SIG_SETMASK, old_mask)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', required=True)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    code = run(args.directory, command)
    raise SystemExit(code if code >= 0 else 128 - code)
