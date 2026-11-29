"""Development-only Student evidence without target-image tool returns."""
import json
from pathlib import Path
import re
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT.parent/'scene-human-alignment'
BLENDER='/srv/lab-disks/disk2/users/xymo/environments/image-to-3d-harness/opt/blender-5.2.2-linux-x64/blender'


def main():
    mapping=json.loads((ROOT/'private/batch02_source_mapping.json').read_text())
    development=[row for row in mapping if row['split']=='development']
    states=sorted({p for row in development for side in ['a','b'] if row.get(side) for p in row[side]['scene_states']})
    references=sorted({row['reference_source'] for row in development})
    config={'states':states,'development_references':references,'output':str(ROOT/'private/student_asset_inspection.json')}
    (ROOT/'private/student_asset_inspection_config.json').write_text(json.dumps(config,indent=2))
    if not Path(config['output']).exists():
        with (ROOT/'logs/student_asset_inspection.log').open('w') as log:
            subprocess.run(['taskset','-c','94,95','nice','-n','15',BLENDER,'-b','-t','2','--python',str(ROOT/'analysis/inspect_student_assets.py'),'--',str(ROOT/'private/student_asset_inspection_config.json')],stdout=log,stderr=subprocess.STDOUT,check=True)
    inspected={row['state']:row for row in json.loads(Path(config['output']).read_text())}
    target=ROOT/'data/development_trajectory';target.mkdir(exist_ok=True)
    manifest=[]
    for case in development:
        ident=case['id'];case_dir=target/ident;case_dir.mkdir(exist_ok=True)
        record={'id':ident,'kind':case['kind'],'relationship':case['relationship'],'states':{},
                'target_information_limit':'No target image pixels provided. Student code/text and human reasons can describe the reference indirectly.'}
        for side in ['a','b']:
            state=case.get(side)
            if not state:continue
            folder=case_dir/side;folder.mkdir(exist_ok=True)
            shutil.copyfile(state['image_source'],folder/'render.png')
            code_paths=[]
            for i,p in enumerate(state['code']):
                text=Path(p).read_text()
                # Omit embedded data URLs/base64 images, not ordinary Student code.
                if 'data:image/' in text or re.search(r'[A-Za-z0-9+/]{2048,}={0,2}',text):continue
                dest=folder/'code'/f'{i:02d}-{Path(p).name}';dest.parent.mkdir(exist_ok=True);dest.write_text(text);code_paths.append(str(dest.relative_to(target)))
            scene_paths=[];excluded=[]
            for i,p in enumerate(state['scene_states']):
                audit=inspected[p]
                if not audit['opened'] or audit['reference_image_suspected']:
                    excluded.append({'path':p,'reason':'unavailable or target-image content suspected; not mounted to trajectory-only learner'});continue
                dest=folder/f'state-{i:02d}.blend';shutil.copyfile(p,dest);scene_paths.append(str(dest.relative_to(target)))
            raw=json.loads(Path(state['trajectory']).read_text()).get('trajectories',{}).get('main_agent','')
            events=[json.loads(line) for line in raw.splitlines()] if isinstance(raw,str) else raw
            actions=[]
            for index,event in enumerate(events,1):
                if event.get('type')!='assistant':continue
                content=[]
                for block in event.get('message',{}).get('content',[]):
                    if not isinstance(block,dict):continue
                    if block.get('name') in ['Bash','Write','Edit','Read','Glob','Grep']:
                        encoded=json.dumps(block,ensure_ascii=False)
                        if 'data:image/' not in encoded and not re.search(r'[A-Za-z0-9+/]{2048,}={0,2}',encoded):content.append(block)
                    elif block.get('text'):content.append({'text':block['text']})
                if content:actions.append({'event_1based':index,'visible_assistant_content':content})
            (folder/'actions.json').write_text(json.dumps(actions,ensure_ascii=False,indent=2))
            returns=[]
            call_names={block.get('id'):block.get('name') for event in events for block in event.get('message',{}).get('content',[]) if isinstance(block,dict) and block.get('name')}
            for index,event in enumerate(events,1):
                if event.get('type')!='user':continue
                for block in event.get('message',{}).get('content',[]):
                    if not isinstance(block,dict) or call_names.get(block.get('tool_use_id')) not in ['Bash','Write','Edit']:continue
                    encoded=json.dumps(block,ensure_ascii=False)
                    if 'data:image/' not in encoded and not re.search(r'[A-Za-z0-9+/]{2048,}={0,2}',encoded):returns.append({'event_1based':index,'tool_result':block})
            (folder/'tool_returns.json').write_text(json.dumps(returns,ensure_ascii=False,indent=2))
            capture=Path(state['trajectory']).parent/state['execution_id'] if state['execution_id'] else None
            if capture:
                for name in ['command.json','result.json','stdout.log','stderr.log']:
                    source=capture/name
                    if source.exists():shutil.copyfile(source,folder/name)
            record['states'][side]={'render':str((folder/'render.png').relative_to(target)),'code':code_paths,'blend':scene_paths,'excluded':excluded,
                'actions':str((folder/'actions.json').relative_to(target)),'execution_id':state['execution_id'],
                'tool_returns':str((folder/'tool_returns.json').relative_to(target)),
                'tool_results_scope':'Actual Bash/Write/Edit returns and captured Blender stdout/stderr preserved. Image returns and raw initial prompts omitted; original complete logs remain in local provenance.'}
        manifest.append(record)
    (target/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    print('Prepared trajectory evidence for',len(manifest),'development cases;',len(states),'existing states inspected.')


if __name__=='__main__':main()
