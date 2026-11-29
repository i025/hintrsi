"""Prepare the same scene task under Student, Research and Problem Solver goals."""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path('/srv/lab-disks/disk2/users/xymo/scene-rsi')
STUDY = ROOT/'experiments/task_goal_separation_20261129'
SOURCE = ROOT/'experiments/real_task_capability_20261129/runs/M2/R01/seed'
A3 = ROOT/'experiments/autonomous_research_resume_20261129/a3_rsi/versions/V000/library'
TRAJECTORY = ROOT/'experiments/experiment_01_natural_trajectories/runs/S03-R2/capture/trajs.json'
sys.path.insert(0,str(ROOT/'harness'))
import run_student
import run_research_agent as research
from run_capability_improvement import evidence_view

TASK = '''\nTask specification: Repair the kitchen scene's doorway and door-leaf geometry so the doorway forms a real three-dimensional opening, while keeping the visible appearance reasonably consistent with the reference and preserving the rest of the scene. A change that only makes the opening appear correct from the camera does not by itself establish a real opening. Preserve a usable editable scene, the source needed to reproduce it, and a final render. You can examine and revise the checkpoint using the available tools. The original student's trajectory is available at /evidence/001/trajs.json if useful. Use the existing `blender` command on PATH for Blender work.\n'''
ENVIRONMENT = '''The original reconstruction checkpoint is in /app as reference.png, final.png, build.py and scene.blend. You can modify the scene and code, run Blender, view renders, and inspect the scene. A complete A3 capability library is available in /app/library. The reference and the original render are supplied as real images. Do not access external scene data.\n\n'''
SOLVER = '''Your role is to solve the specified task on this scene. Judge your work by the actual task outcome and state any remaining uncertainty. You do not need to assess, update, or propose a capability library. Do not change /app/library. Write a brief /app/solution_status.json stating what you actually did, what was verified, what remains uncertain, and why you stopped.\n'''


def main():
    checkpoint=STUDY/'checkpoint'
    checkpoint.mkdir()
    for name in ('reference.png','final.png','build.py','scene.blend'):
        shutil.copy2(SOURCE/name,checkpoint/name)
    common={'seconds':1200,'calls':25}
    student={'run_id':'S0-R01','output_directory':str(STUDY/'runs/S0/R01'),
             'reference_image':str(checkpoint/'reference.png'),'checkpoint':str(checkpoint),
             'capability_library':str(A3),'budget':dict(common,cpus=[120,121,122,123],port=21700)}
    (STUDY/'student_input.json').write_text(json.dumps(student,indent=2))
    d=run_student.prepare(STUDY/'student_input.json')
    inv_path=d/'inputs/invocation.json';inv=json.loads(inv_path.read_text())
    selections,files=evidence_view(d,[str(TRAJECTORY)],'/evidence','evidence')
    inv['session']['readonly_mounts'].append({'source':str(d/'evidence'),'target':'/evidence'})
    inv['prompt']+=TASK
    inv_path.write_text(json.dumps(inv,indent=2));(d/'inputs/prompt.txt').write_text(inv['prompt'])
    (d/'inputs/evidence_index.json').write_text(json.dumps({'selections':selections,'files':files},indent=2))
    active=(ROOT/'configs/rsi_prompts/active_exploration.txt').read_text()
    old_prompt=(ROOT/'experiments/real_task_capability_20261129/runs/M2/R01/session/inputs/prompt.txt').read_text()
    # Previous M2's actual exploration/acquisition instructions, without its old
    # broad task wrapper; the specific task and scene are supplied identically.
    research_body=active + old_prompt.split(active,1)[1]
    for index,label in enumerate(('S1','S2'),1):
        config={'role':'acquisition','library':str(A3),'inputs':{'context':'One development kitchen checkpoint. No GT or later repair is available.',
            'evidence':[{'kind':'original natural-student trajectory','path':'/evidence/001/trajs.json'}]},
            'evidence':[str(TRAJECTORY)],'development_gt':[],'gt_authorized':False,'reasoning_effort':'low',
            'budget':dict(common,cpus=list(range(120+4*index,124+4*index)),port=21700+index),
            'source_scope':{'source':'original S03-R2 checkpoint','later_repairs':False,'gt':False}}
        directory=STUDY/'runs'/label/'R01'
        research.prepare(directory,config)
        for name in ('reference.png','final.png','build.py','scene.blend'):
            shutil.copy2(checkpoint/name,directory/'seed'/name)
        inv_path=directory/'inputs/invocation.json';inv=json.loads(inv_path.read_text())
        inv['session']['initial_images']=[{'path':'/app/reference.png','label':'Reference image'},
                                          {'path':'/app/final.png','label':'Current reconstruction'}]
        inv['prompt']=ENVIRONMENT+TASK+('\n'+research_body if label=='S1' else '\n'+SOLVER+
            'The execution budget is 1200 seconds and at most 25 model requests.\n')
        inv_path.write_text(json.dumps(inv,indent=2));(directory/'session/inputs/prompt.txt').write_text(inv['prompt'])
    print('Prepared independent S0/S1/S2 with the same initial scene and task.')


if __name__=='__main__':
    main()
