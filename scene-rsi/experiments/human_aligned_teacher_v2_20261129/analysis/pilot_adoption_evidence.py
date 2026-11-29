"""Distinguish reading guidance, writing code, executing it and saving a scene."""
import difflib
import json
from pathlib import Path
from reviews import ROOT,read,write,pilot_initials

def events(directory):
    traj=read(directory/'capture/trajs.json',{}).get('trajectories',{})
    result=[]
    for value in traj.values():
        result.extend([json.loads(line) for line in value.splitlines() if line.strip()] if isinstance(value,str) else value)
    return result

def main():
    records=[]
    for initial in pilot_initials():
        before=Path(initial['source']).read_text()
        for condition in ['S0','S1','S2','S3']:
            run=ROOT/'pilot/students'/f'pilot-student-{initial["id"]}-{condition}';actions=[];read_hint=[]
            for i,event in enumerate(events(run),1):
                for block in event.get('message',{}).get('content',[]):
                    if not isinstance(block,dict) or not block.get('name'):continue
                    tool=block['name'];args=block.get('input',{});actions.append({'event_1based':i,'tool_use_id':block.get('id'),'tool':tool,'input':args})
                    if tool=='Read' and args.get('file_path','').endswith('/teacher_hint.md'):read_hint.append(i)
            captures=[]
            for capture in sorted((run/'capture').glob('blender_*')):
                result=read(capture/'result.json',{})
                captures.append({'execution_id':capture.name,'command':read(capture/'command.json'),'result':result,
                    'code_paths':[str(p) for p in (capture/'code').rglob('*.py')],
                    'scene_paths':[str(p) for p in (capture/'artifacts').rglob('*.blend')],
                    'render_paths':[str(p) for p in (capture/'artifacts').rglob('*.png') if p.name not in ['reference.png','initial.png']]})
            current=run/'workspace/build.py';diff=''
            if current.exists():diff=''.join(difflib.unified_diff(before.splitlines(True),current.read_text().splitlines(True),fromfile='common_initial/build.py',tofile='actual_final/build.py'))
            evidence_dir=ROOT/'analysis/pilot_adoption'/run.name;evidence_dir.mkdir(parents=True,exist_ok=True);(evidence_dir/'build.py.diff').write_text(diff)
            write(evidence_dir/'actual_actions.json',actions)
            hint=run/'workspace/teacher_hint.md';request=run/'bridge/model_requests.jsonl';injected=None
            if condition!='S0' and hint.exists() and request.exists():
                with request.open() as file:first=next(file,'')
                if first:
                    messages=json.loads(first)['request']['messages']
                    text='\n'.join(b.get('text','') for m in messages for b in m.get('content',[]) if isinstance(b,dict))
                    injected=hint.read_text() in text
            image_reads={x['tool_use_id']:x['input']['file_path'] for x in actions if x['tool']=='Read' and x['input'].get('file_path','').lower().endswith(('.png','.jpg','.jpeg'))}
            responses=run/'bridge/model_responses.jsonl';successful_ids=set()
            if responses.exists():successful_ids={json.loads(line)['request_id'] for line in responses.read_text().splitlines() if line.strip()}
            forwarded=[]
            for metadata in (run/'bridge').glob('*/image_attachments.json'):
                for attachment in read(metadata,[]):
                    for association in attachment.get('associations',[]):
                        call_id=association.get('tool_call_id')
                        if call_id in image_reads:forwarded.append({'request_id':metadata.parent.name,'tool_use_id':call_id,'source_read_path':image_reads[call_id],
                            'media_type':attachment.get('media_type'),'bytes':attachment.get('bytes'),'association':association,'request_returned_response':metadata.parent.name in successful_ids})
            records.append({'scene':initial['id'],'condition':condition,'scope':initial.get('scope','primary'),'guidance_read_events':read_hint,'guidance_available':condition!='S0',
                'actual_teacher_text_verbatim_in_initial_request':injected,
                'teacher_guidance_words':len(hint.read_text().split()) if hint.exists() else 0,
                'source_build_changed':bool(diff),'successful_blender_executions':sum(x['result'].get('exit_code')==0 for x in captures),
                'actual_workspace_python_files':[str(p.relative_to(run/'workspace')) for p in sorted((run/'workspace').rglob('*.py'))],
                'python_write_or_edit_events':[x for x in actions if x['tool'] in ['Write','Edit'] and x['input'].get('file_path','').endswith('.py')],
                'actual_image_read_events':[x for x in actions if x['tool_use_id'] in image_reads],
                'actual_forwarded_tool_images':forwarded,
                'generated_render_forwarded_to_successful_model_request':any(x['request_returned_response'] and x['source_read_path'] not in ['/app/reference.png','/app/initial.png'] for x in forwarded),
                'captured_executions':captures,'final_scene_present':(run/'workspace/scene.blend').exists(),'final_render_present':(run/'workspace/final.png').exists(),
                'final_blend_changed_from_initial':(run/'workspace/scene.blend').read_bytes()!=Path(initial['scene']).read_bytes() if (run/'workspace/scene.blend').exists() else None,
                'student_captured_new_scene':any(x['result'].get('exit_code')==0 and x['scene_paths'] for x in captures),
                'student_captured_new_render':any(x['result'].get('exit_code')==0 and x['render_paths'] for x in captures),
                'delivery':read(run/'workspace/delivery.json'),'perceptual_improvement_human_confirmed':False,
                'interpretation':'Guidance read is exposure, not adoption. Code/scene changes and actual execution are evidence of action, not proof that the Teacher caused a quality improvement. See concrete private guidance/action/state comparison and pending blind review.'})
    write(ROOT/'analysis/pilot_adoption_evidence.json',records);print('Recorded actual exposure/actions/executions for',len(records),'Student attempts; no human quality label fabricated.')

if __name__=='__main__':main()
