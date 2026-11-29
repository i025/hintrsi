"""Check actual initial model requests, not only saved prompt files."""
import json
from reviews import ROOT,read,write,addition

def main():
    rows=[]
    for file in sorted((ROOT/'runs').rglob('bridge/model_requests.jsonl')):
        with file.open() as stream:
            first=next(stream,'')
        if not first:continue
        record=json.loads(first);directory=file.parent.parent;status=read(directory/'status.json',{});condition=status.get('condition')
        blocks=[block for msg in record['request'].get('messages',[]) for block in msg.get('content',[]) if isinstance(block,dict)]
        texts='\n'.join(block.get('text','') for block in blocks);images=[b for b in blocks if b.get('type')=='image_url']
        learned_condition=condition in ['T0','T1','T2','T3'] or (ROOT/'configs/candidates'/(str(condition)+'.json')).exists()
        extra=addition(condition) if learned_condition else ''
        rows.append({'attempt':directory.name,'condition':condition,'actual_model':record.get('actual_model'),'actual_effort':record.get('reasoning_effort'),
            'image_blocks':len(images),'media_types':[b.get('image_url',{}).get('url','').split(';',1)[0].replace('data:','') for b in images],
            'frozen_instruction_verbatim_in_initial_request':extra in texts if extra else None,
            'knowledge_comparison_condition':learned_condition,
            'native_skill_enabled':False,'actual_upper_agent_loop':'Claude Agent SDK'})
    write(ROOT/'analysis/knowledge_and_image_injection_audit.json',rows)
    print('Audited',len(rows),'actual initial requests; missing injections',sum(x['frozen_instruction_verbatim_in_initial_request'] is False for x in rows))

if __name__=='__main__':main()
