"""Read actual student evidence; keep semantic annotations separate from mechanical facts."""
import argparse
import ast
import collections
from datetime import datetime, timezone
import difflib
import json
from pathlib import Path
import pathlib
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'analysis'))
from collect_results import read, existing, round_activity, session

NOTES = {}
NOTE_FIELDS = ['revision_summary', 'hint_trace', 'construction_visibility', 'why_hint_may_not_materialize']

def audit(arm,jid,student_directory=None):
 p=Path(student_directory) if student_directory else ROOT/arm/'study/runs'/jid/'student';state=read(p/'status.json',{});run=read(p/'run.json',{});result=read(p/'result.json',{});wf=read(p/'capture/round_workflow.json')
 entry={'arm':arm,'run_id':jid,'status':state.get('status','not_started'),'audit_status':'pending','run_directory':str(p),'teacher_feedback_eligible':jid[0]!='F','model':state.get('model',run.get('model')),'effort':state.get('reasoning_effort'), 'within_round':round_activity(p,wf), 'original_inputs':{'configuration':existing(p/'input.json'),'images':read(p/'inputs/images.json'),'initial_prompt':existing(p/'inputs/prompt.txt'),'hint':run.get('hint'),'hint_source':run.get('hint_source'),'hint_injection':run.get('hint_injection'),'checkpoint_source':run.get('checkpoint_source'),'capability_source':run.get('library_source')},'cost':session(p),'delivery':result.get('delivery'),'camera_render_check':result.get('camera_render_check'),'evidence':{'trajectory':existing(p/'capture/trajs.json'),'workflow':existing(p/'capture/round_workflow.json'),'source':existing(p/'workspace/build.py'),'scene':existing(p/'workspace/scene.blend'),'render':existing(p/'workspace/final.png')}}
 traj=read(p/'capture/trajs.json',{}).get('trajectories',{}).get('main_agent')
 if not traj: return entry
 tools=[];texts=[]
 for i,line in enumerate(traj.splitlines(),1):
  o=json.loads(line)
  if o.get('type')!='assistant':continue
  for c in o.get('message',{}).get('content',[]):
   if c.get('name'):
    inp=dict(c.get('input',{}));body=inp.pop('content',None)
    if body is not None:inp['content_characters']=len(body)
    tools.append({'trajectory_line':i,'id':c.get('id'),'name':c['name'],'input':inp})
   elif c.get('text'):texts.append({'trajectory_line':i,'text':c['text'],'status':'actual_visible_student_statement_not_verified_quality'})
 versions=[];diffs=[]
 for cp in (wf or {}).get('checkpoints',[]):
  folder=p/cp['workspace'].lstrip('/');source=folder/'build.py';body=source.read_text() if source.is_file() else None
  versions.append({'id':cp['id'],'source':existing(source),'scene':existing(folder/'scene.blend'),'render':existing(folder/'final.png'),'command':existing(p/cp['command'].lstrip('/')),'source_opens_initial_scene':"open_mainfile(filepath='/app/initial.blend')" in body if body else None,'actual_image_read_events':[x for x in wf.get('observations',[]) if x.get('checkpoint_id')==cp['id']]})
 for a,b in zip(versions,versions[1:]):
  if a['source'] and b['source']:
   diffs.append({'before':a['id'],'after':b['id'],'diff':''.join(difflib.unified_diff(pathlib.Path(a['source']).read_text().splitlines(True),pathlib.Path(b['source']).read_text().splitlines(True),fromfile=a['source'],tofile=b['source']))})
 image_forwarding={}
 for image_record in sorted(p.glob('bridge/*/image_attachments.json')):
  for attachment in read(image_record,[]):
   for association in attachment.get('associations',[]):
    tool_id=association.get('tool_call_id')
    if tool_id and tool_id not in image_forwarding:
     image_forwarding[tool_id]={'tool_use_id':tool_id,'model_request_id':image_record.parent.name,'attachment_record':str(image_record),'image_path':attachment['path'],'media_type':attachment.get('media_type'),'bytes':attachment.get('bytes'),'image_exists':pathlib.Path(attachment['path']).is_file(),'association':association}
 entry['actual_tool_result_image_forwarding']=list(image_forwarding.values())
 selected=(wf or {}).get('selection',{}).get('checkpoint_id')
 if selected:
  selected_dir=p/'capture'/selected/'checkpoint'
  entry['delivered_matches_selected']={name: (p/'workspace'/name).read_bytes()==(selected_dir/name).read_bytes() if (p/'workspace'/name).is_file() and (selected_dir/name).is_file() else None for name in ['build.py','scene.blend','final.png']}
  entry['finalization']={'selection_record':existing(p/'capture/round_finalization/selection.json'),'before_restore':str(p/'capture/round_finalization/before_restore') if (p/'capture/round_finalization/before_restore').is_dir() else None,'actor':'Student selects; existing harness finalization restores matching deliverables. This is not evaluator modification.'}
 commands=[]
 for d in p.glob('capture/blender_*'):
  cmd=read(d/'command.json',{});res=read(d/'result.json');commands.append({'id':d.name,'command':cmd,'result':res,'source':existing(d/'code/build.py'),'stdout':existing(d/'stdout.log'),'stderr':existing(d/'stderr.log'),'successful_render_checkpoint':d.name in {v['id'] for v in versions}})
 commands.sort(key=lambda x:x['command'].get('started_at',0))
 code=(p/'workspace/build.py').read_text() if (p/'workspace/build.py').is_file() else ''
 ktools=[t for t in tools if '/capabilities/' in json.dumps(t['input'])]
 entry.update({'audit_status':('complete' if (arm,jid) in NOTES else 'evidence_collected') if state.get('status')=='completed' else 'partial','tool_counts':dict(collections.Counter(t['name'] for t in tools)),'tool_events':tools,'student_statements':texts,'render_versions':versions,'actual_sequential_source_diffs':diffs,'blender_executions':commands,'selection':(wf or {}).get('selection'),'selection_meaning':'Student best-version judgment, not independent quality validation.','explicit_image_read_count':sum(t['name']=='Read' and pathlib.Path(t['input'].get('file_path','')).suffix.lower() in {'.png','.jpg','.jpeg','.webp'} for t in tools),'k0_use':{'body_in_initial_context': '## Capability' in (p/'inputs/prompt.txt').read_text() if (p/'inputs/prompt.txt').is_file() else None,'explicit_capability_tool_events':ktools,'helper_import_or_invocation_observed':any(x in code for x in ['import spatial','from spatial','import support','from support','import appearance','from appearance','/capabilities']),'prose_influence':'unknown'},'source_functions':[{'name':n.name,'line':n.lineno} for n in ast.walk(ast.parse(code)) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))] if code else [],**NOTES.get((arm,jid),{'revision_summary':[],'hint_trace':[],'semantic_audit_status':'pending_actual_source_review'})})
 return entry

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--round', type=int, required=True)
    parser.add_argument('--annotations', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.annotations:
        for row in read(args.annotations, {}).get('runs', []):
            if row.get('audit_status') == 'complete':
                NOTES[(row['arm'], row['run_id'])] = {key: row[key] for key in NOTE_FIELDS if key in row}
    output = args.output or ROOT / f'analysis/round{args.round}_trajectory_audit.json'
    records = [audit(arm, f'{group}{args.round:02d}') for arm in ['terra', 'astra', 'sol'] for group in ['N', 'H', 'F']]
    document = {
        'kind': 'read_only_actual_student_trajectory_audit', 'round': args.round,
        'updated_at_utc': datetime.now(timezone.utc).isoformat(),
        'scope': 'Actual student SDK, captured Blender executions, source versions, image attachments and checkpoint selection. Any manual image observations are explicitly attributed in annotations; no models, Blender execution, experiment modification or feedback injection.',
        'runs': records,
        'semantic_annotation_template': {
            'revision_summary': [],
            'hint_trace': [{'proposition': None, 'observed': None, 'status': 'pending_source_review', 'tool_ids': [], 'limits': None}],
            'construction_visibility': [{'fact': None, 'visibility': 'unknown', 'note': 'Source construction and pixel visibility are distinct.'}],
            'why_hint_may_not_materialize': [],
            'instruction': 'Analyst annotations require actual source, tool or observation evidence. Do not infer quality, causality, contacts or hidden reasoning. Fixed-group analysis must not enter teacher feedback.'
        },
        'limits': [
            'Mechanical evidence collection is not semantic review; evidence_collected requires a later analyst review.',
            'Hint-to-code correspondence does not prove influence, improvement or human preference.',
            'Sequential revision counts use adjacent saved build.py versions and actual prior image Read timing, not the number of pairwise workflow links.',
            'Not-yet-executed records remain pending. Rejected changes are not final retained capabilities.',
            'No evaluator operations are counted as student activity. Existing harness restoration follows student selection.',
            'Fixed-group outcomes are analysis-only and must not become teacher feedback.',
            'Original study, student, research and evaluation records are read only.']}
    output.write_text(json.dumps(document, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'output': str(output), 'runs': len(records), 'completed_student_sessions': sum(row['status'] == 'completed' for row in records),
                      'semantically_audited_runs': sum(row['audit_status'] == 'complete' for row in records)}, indent=2))
