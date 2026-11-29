"""Verify both actual Teacher knowledge injection and Student guidance exposure."""
import json
from pathlib import Path
from reviews import ROOT,read,write,addition,selected

def main():
    jobs={}
    for name in ['pilot_guidance','pilot_supplement_guidance']:
        for job in read(ROOT/'configs/jobs'/(name+'.json'),[]):jobs[job['directory']]=job
    rows=[]
    for job in jobs.values():
        directory=selected(job);path=directory/'bridge/model_requests.jsonl'
        if not path.exists():continue
        with path.open() as file:record=json.loads(next(file))
        blocks=[b for m in record['request']['messages'] for b in m.get('content',[]) if isinstance(b,dict)]
        text='\n'.join(b.get('text','') for b in blocks);extra=addition(job['teacher_version'])
        rows.append({'attempt':job['id'],'condition':job['condition'],'frozen_teacher':job['teacher_version'],
            'teacher_knowledge_verbatim_in_actual_request':extra in text if extra else None,'actual_model':record.get('actual_model'),
            'actual_effort':record.get('reasoning_effort'),'initial_media_blocks':sum(b.get('type')=='image_url' for b in blocks),
            'guidance_artifacts_complete':(directory/'workspace/teacher_hint.md').exists() and (directory/'workspace/guidance_review.json').exists(),
            'mode':'Augmented current-source diagnosis, separate from image-only preference benchmark.'})
    write(ROOT/'analysis/teacher_guidance_injection_audit.json',rows)
    print('Actual Teacher guidance sessions',len(rows),'knowledge injection failures',sum(x['teacher_knowledge_verbatim_in_actual_request'] is False for x in rows))

if __name__=='__main__':main()
