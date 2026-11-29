"""What each actual learner read, wrote and executed; no hidden reasoning inferred."""
import json
from reviews import ROOT,read,write

def main():
    records=[]
    for directory in sorted((ROOT/'learning/runs').glob('*')):
        if not (directory/'status.json').exists():continue
        trajectory=read(directory/'capture/trajs.json',{}).get('trajectories',{});actions=[]
        for value in trajectory.values():
            events=[json.loads(line) for line in value.splitlines() if line.strip()] if isinstance(value,str) else value
            for i,event in enumerate(events,1):
                for block in event.get('message',{}).get('content',[]):
                    if isinstance(block,dict) and block.get('name'):actions.append({'event_1based':i,'tool':block['name'],'input':block.get('input',{})})
        calls=[]
        for capture in sorted((directory/'capture').glob('blender_*')):
            calls.append({'execution_id':capture.name,'command':read(capture/'command.json'),'result':read(capture/'result.json')})
        workspace=directory/'workspace';config=read(ROOT/'configs/candidates'/(directory.name+'.json'),{})
        records.append({'condition':directory.name,'status':read(directory/'status.json'),'actual_tool_actions':actions,'actual_blender_executions':calls,
            'bash_actions':[x for x in actions if x['tool']=='Bash'],'image_reads':[x for x in actions if x['tool']=='Read' and x['input'].get('file_path','').lower().endswith(('.png','.jpg','.jpeg'))],
            'research':read(workspace/'research.json'),'evidence':read(workspace/'evidence.json'),'proposal':read(workspace/'candidate/candidate.json'),
            'operational_instruction_words':config.get('entrypoint_words'),'functional_tool_claims_pending_verification':config.get('executable_files',[]),
            'hidden_reasoning_available':False,'human_or_independent_improvement_established_by_learning_alone':False})
    write(ROOT/'analysis/learning_evidence.json',records)
    print('Recorded',len(records),'actual learners,',sum(len(x['actual_blender_executions']) for x in records),'Blender executions.')

if __name__=='__main__':main()
