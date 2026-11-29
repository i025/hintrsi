import argparse
import json
from pathlib import Path
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PYTHON='/srv/lab-disks/disk2/users/xymo/hint-baseline-run/env/bin/python'


def main():
    parser=argparse.ArgumentParser();parser.add_argument('condition',choices=['T2','T3']);args=parser.parse_args()
    condition=args.condition
    evidence=ROOT/'learning/development_input/development_feedback.json'
    data=json.loads(evidence.read_text())
    assert len(data['records'])==12, 'Require complete frozen development evidence before any model call.'
    assert all(set(row['blind_teacher_predictions'])=={'T0','T1'} for row in data['records'])
    seed=ROOT/'learning'/('seed-'+condition)
    assert not seed.exists(), 'Preserve prior learning attempts.'
    shutil.copytree(ROOT/'learning/development_input',seed)
    if condition=='T3':
        previous=ROOT/'learning/T2/workspace'
        (seed/'frozen_T2').mkdir()
        for name in ['teacher_knowledge.md','knowledge_evidence.json','disagreement_analysis.json']:
            shutil.copyfile(previous/name,seed/'frozen_T2'/name)
    config=ROOT/'configs'/('learner-'+condition+'.json')
    config.write_text(json.dumps({'role':'alignment_research','condition':condition,
        'tools':['Read','Write'],'initial_images':[], 'hint_enabled':False,
        'persistent_capability_enabled':False},indent=2))
    subprocess.run([PYTHON,'-u',str(ROOT/'runtime_source/harness/run_sdk_session.py'),
        '--directory',str(ROOT/'learning'/condition),
        '--image',str(ROOT/'data/blind_inputs/P002/reference.png'),
        '--checkpoint',str(seed),'--prompt',str(ROOT/'prompts'/('learn_'+condition+'.txt')),
        '--session-config',str(config),'--seconds','900','--calls','40',
        '--cpus','84,85','--port','20667'],check=True)


if __name__=='__main__':main()
