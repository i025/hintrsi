"""Small job list over the existing SDK supervisor; no replacement Agent loop."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import time

ROOT=Path(__file__).resolve().parents[1]
PYTHON='/srv/lab-disks/disk2/users/xymo/hint-baseline-run/env/bin/python'


def main():
    parser=argparse.ArgumentParser();parser.add_argument('manifest');parser.add_argument('--workers',type=int,default=4);parser.add_argument('--port-base',type=int,default=21665);parser.add_argument('--cpu-base',type=int,default=80);parser.add_argument('--cpus-per-worker',type=int,default=2);args=parser.parse_args()
    jobs=json.loads(Path(args.manifest).read_text())
    def lane(number):
        for i,job in enumerate(jobs):
            if i%args.workers!=number:continue
            directory=Path(job['directory'])
            if directory.exists():
                print('PRESERVE',directory.name,flush=True);continue
            argv=[PYTHON,'-u',str(ROOT/'runtime_source/harness/run_sdk_session.py'),
                '--directory',str(directory),'--image',job['image'],'--prompt',job['prompt'],
                '--checkpoint',job['seed'],'--session-config',job['session_config'],
                '--seconds',str(job.get('seconds',300)),'--calls',str(job.get('calls',16)),
                '--cpus',','.join(str(args.cpu_base+number*args.cpus_per_worker+j) for j in range(args.cpus_per_worker)),
                '--port',str(args.port_base+number)]
            log=ROOT/'logs'/(job['id']+'.log');log.parent.mkdir(exist_ok=True)
            print(time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'START',job['id'],flush=True)
            with log.open('w') as output:result=subprocess.run(argv,stdout=output,stderr=subprocess.STDOUT)
            print(time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'END',job['id'],result.returncode,flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:list(pool.map(lane,range(args.workers)))


if __name__=='__main__':main()
