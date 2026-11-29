"""Schedule independent blind critic sessions through the frozen existing SDK."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
PYTHON = '/srv/lab-disks/disk2/users/xymo/hint-baseline-run/env/bin/python'


def run(job):
    condition, ident, lane, port_base, cpu_base = job
    directory = ROOT / 'runs' / (condition + '-' + ident)
    if directory.exists():
        print('Preserving existing attempt', directory.name, flush=True)
        return
    session = {'role': 'perceptual_critic', 'condition': condition,
               'tools': ['Read', 'Write'], 'hint_enabled': False,
               'persistent_capability_enabled': False,
               'initial_images': [{'path': '/app/reference.png', 'label': 'Reference image'},
                                  {'path': '/app/A.png', 'label': 'Reconstruction A'},
                                  {'path': '/app/B.png', 'label': 'Reconstruction B'}]}
    session_file = ROOT / 'configs' / ('session-' + condition + '.json')
    # Equal condition files are prepared before launching; workers only read them.
    assert json.loads(session_file.read_text()) == session
    argv = [PYTHON, '-u', str(ROOT / 'runtime_source/harness/run_sdk_session.py'),
            '--directory', str(directory), '--image', str(ROOT / 'data/blind_inputs' / ident / 'reference.png'),
            '--prompt', str(ROOT / 'prompts' / (condition + '.txt')),
            '--checkpoint', str(ROOT / 'data/blind_inputs' / ident),
            '--session-config', str(session_file), '--seconds', '300', '--calls', '16',
            '--cpus', ','.join(str(cpu_base+lane*2+i) for i in range(2)), '--port', str(port_base + lane)]
    print(time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'START', condition, ident, flush=True)
    with (ROOT / 'logs' / (condition + '-' + ident + '.log')).open('w') as out:
        result = subprocess.run(argv, stdout=out, stderr=subprocess.STDOUT)
    print(time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'END', condition, ident, result.returncode, flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--conditions', default='T0,T1')
    parser.add_argument('--limit', type=int)
    parser.add_argument('--port-base', type=int, default=20665)
    parser.add_argument('--cpu-base', type=int, default=80)
    args = parser.parse_args()
    conditions = args.conditions.split(',')
    cases = json.loads((ROOT / 'configs/batch01_cases.json').read_text())
    if args.limit:
        cases = cases[:args.limit]
    for condition in conditions:
        session = {'role': 'perceptual_critic', 'condition': condition, 'tools': ['Read','Write'],
                   'hint_enabled': False, 'persistent_capability_enabled': False,
                   'initial_images': [{'path':'/app/reference.png','label':'Reference image'},
                                      {'path':'/app/A.png','label':'Reconstruction A'},
                                      {'path':'/app/B.png','label':'Reconstruction B'}]}
        (ROOT / 'configs' / ('session-' + condition + '.json')).write_text(json.dumps(session, indent=2))
    # Two fixed lanes; alternate condition order between cases to reduce ordering effects.
    jobs = [(condition, case['id']) for i,case in enumerate(cases)
            for condition in (conditions if i % 2 == 0 else conditions[::-1])]
    lanes = [[(c, ident, lane, args.port_base, args.cpu_base) for i,(c,ident) in enumerate(jobs) if i % 2 == lane] for lane in range(2)]
    def run_lane(values):
        for job in values:
            run(job)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(run_lane, lanes))


if __name__ == '__main__':
    main()
