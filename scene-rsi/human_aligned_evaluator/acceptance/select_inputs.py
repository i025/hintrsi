"""Freeze available real Student inputs before any new model output exists."""
import json
from pathlib import Path
import sys
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evaluator.environment import ROOT
from evaluator.tools import write,load

def main():
    output=ROOT/'private/acceptance_inputs.json';assert not output.exists()
    v=Path('/srv/lab-disks/disk2/users/xymo/Documents/Codex/2026-11-29/scene-human-alignment-v2')
    states=load(v/'configs/all_pilot_initial_states.json');rows=[]
    for ident,pilot in [('E001',states[0]),('E002',states[1])]:
        row={'id':ident,'source_scene':pilot['source_scene'],'reference':pilot['reference'],'student_blend':pilot['scene'],
             'optional_render':None if ident=='E001' else pilot['render'],'source_execution':pilot['execution_id'],
             'reason':'Existing complete editable historical Student state; includes current scene geometry/materials and reference; selected for engineering inspection coverage, not known quality or new model result.',
             'entry':'CLI' if ident=='E001' else 'Python'}
        rows.append(row)
    source=Path('/srv/lab-disks/disk2/users/xymo/scene-rsi/experiments')/states[2]['original_run']
    rows.append({'id':'E003','source_scene':states[2]['source_scene'],'reference':states[2]['reference'],
        'student_blend':str(source/'workspace/scene.blend'),'optional_render':str(source/'workspace/final.png'),
        'student_run':str(source),'reason':'Available final state of another existing real Student trajectory; selected before evaluation. Tests actual pipeline-job path resolution through offline adapter.',
        'entry':'offline_adapter'})
    for row in rows:
        for key in ['reference','student_blend','optional_render']:
            if row.get(key):assert Path(row[key]).is_file(),(row['id'],key,row[key])
    assert len({row['source_scene'] for row in rows})>=2
    write(output,{'frozen_at_beijing':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),'states':rows,'repeat':'E001','selection_uses_model_outputs':False,
        'purpose':'Engineering acceptance on historical development assets, not a fresh independent quality test','answers_or_gt_in_evaluator_inputs':False})
    print('Preselected3 real states across2 source scenes and E001 repeat before model execution.')

if __name__=='__main__':main()
