"""Propose entity/relation/issue matches, retaining explicit human-review status."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import random
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PYTHON='/srv/lab-disks/disk2/users/xymo/hint-baseline-run/env/bin/python'


def main():
    human=json.loads((ROOT/'private/human_development.json').read_text())
    required=[ROOT/'runs'/f'{condition}-{ident}'/'workspace/pair_review.json'
              for ident in human for condition in ['T0','T1','T2','T3']]
    assert all(path.exists() for path in required), 'All48 frozen reviews must exist before preparing matching inputs.'
    jobs=[]; mapping={}; rng=random.Random(291129)
    for index,(ident,annotation) in enumerate(human.items()):
        seed=ROOT/'analysis/matching_inputs'/ident
        assert not seed.exists(), 'Preserve previous match inputs.'
        shutil.copytree(ROOT/'data/blind_inputs'/ident,seed)
        order=['T0','T1','T2','T3'];rng.shuffle(order)
        reviews={f'M{i+1}':json.loads((ROOT/'runs'/f'{c}-{ident}'/'workspace/pair_review.json').read_text()) for i,c in enumerate(order)}
        mapping[ident]={f'M{i+1}':c for i,c in enumerate(order)}
        (seed/'comparison_input.json').write_text(json.dumps({'human_original':annotation,'masked_reviews':reviews},ensure_ascii=False,indent=2))
        jobs.append((ident,index%2))
    (ROOT/'private/matcher_condition_mapping.json').write_text(json.dumps(mapping,indent=2))
    config=ROOT/'configs/matcher_session.json'
    config.write_text(json.dumps({'role':'semantic_comparison','tools':['Read','Write'],
        'initial_images':[{'path':'/app/reference.png','label':'Reference image'},
                          {'path':'/app/A.png','label':'Reconstruction A'},
                          {'path':'/app/B.png','label':'Reconstruction B'}],
        'hint_enabled':False,'persistent_capability_enabled':False},indent=2))
    def lane(number):
        for ident,worker in jobs:
            if worker!=number:continue
            directory=ROOT/'analysis/matching_runs'/ident
            with (ROOT/'logs'/('matcher-'+ident+'.log')).open('w') as out:
                subprocess.run([PYTHON,'-u',str(ROOT/'runtime_source/harness/run_sdk_session.py'),
                    '--directory',str(directory),'--image',str(ROOT/'data/blind_inputs'/ident/'reference.png'),
                    '--checkpoint',str(ROOT/'analysis/matching_inputs'/ident),'--prompt',str(ROOT/'prompts/match_defects.txt'),
                    '--session-config',str(config),'--seconds','300','--calls','16',
                    '--cpus','80,81' if number==0 else '82,83','--port',str(20665+number)],stdout=out,stderr=subprocess.STDOUT)
            print('MATCH END',ident,flush=True)
    with ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(lane,[0,1]))


if __name__=='__main__':main()
