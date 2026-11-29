"""Prepare acquisition from the independently inspected S2 repair trajectory."""
import json
import sys
from pathlib import Path

ROOT=Path('/srv/lab-disks/disk2/users/xymo/scene-rsi')
STUDY=ROOT/'experiments/task_goal_separation_20261129'
sys.path.insert(0,str(ROOT/'harness'))
import run_research_agent as research


def main():
    source=STUDY/'runs/S2/R01/session'
    parent=STUDY/'runs/S2/R01/initial/library'
    paths=[STUDY/'checkpoint',source/'workspace',source/'capture',STUDY/'analysis/task_assessment.json',
           STUDY/'analysis/geometry/S2.json',STUDY/'visual_review/V04/workspace/visual_evaluation.json']
    config={'role':'acquisition','library':str(parent),'inputs':{
        'context':'An independently assessed bounded doorway repair in one development scene; reference matching, complete clearance and transfer are not established.',
        'evidence':[{'kind':'initial checkpoint','path':'/evidence/001/checkpoint'},
                    {'kind':'solver workspace and saved scene','path':'/evidence/002/workspace'},
                    {'kind':'actual SDK and Blender execution records','path':'/evidence/003/capture'},
                    {'kind':'independent posthoc task assessment','path':'/evidence/004/task_assessment.json'},
                    {'kind':'independent geometric observations','path':'/evidence/005/S2.json'},
                    {'kind':'independent automated RGB review','path':'/evidence/006/visual_evaluation.json'}]},
        'evidence':[str(p) for p in paths], 'development_gt':[], 'gt_authorized':False,
        'reasoning_effort':'low','budget':{'seconds':900,'calls':20,'cpus':[120,121,122,123],'port':21730},
        'source_scope':{'source':'S2 task-only actual trajectory and independent posthoc checks','raw_gt':False}}
    out=STUDY/'acquisition/R01';research.prepare(out,config)
    ip=out/'inputs/invocation.json';inv=json.loads(ip.read_text())
    inv['session']['initial_images']=[{'path':'/evidence/001/checkpoint/reference.png','label':'Reference image'},
        {'path':'/evidence/001/checkpoint/final.png','label':'Original reconstruction'},
        {'path':'/evidence/002/workspace/final.png','label':'S2 saved reconstruction'}]
    inv['prompt']=('Investigate the actual development repair and independent task checks indexed in /research/research.json. '
        'Distinguish use of existing library knowledge, genuinely new methods, scene-specific details, unverified hypotheses and the limits of the sampled evaluation. '
        'Autonomously decide whether any reusable capability update is justified; no new tool or change is required.\n\n')+inv['prompt']
    ip.write_text(json.dumps(inv,indent=2));(out/'session/inputs/prompt.txt').write_text(inv['prompt'])
    print('Prepared independent acquisition from the S2 repair evidence.')


if __name__=='__main__':main()
