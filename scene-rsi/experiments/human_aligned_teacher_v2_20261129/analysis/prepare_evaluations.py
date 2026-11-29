"""Uniform image-only inference; progress is a separate fresh, order-aware review."""
import argparse
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT.parent/'scene-human-alignment'

SINGLE='''You are an independent visual evaluator of an image-to-3D reconstruction. Compare the actual reference image and reconstruction A using only visible evidence. Identify concrete visible defects, their objects, regions, relationships, severity, priority and uncertainty. Human feedback, source code, GT, scene identities and prior evaluations are unavailable. Do not invent hidden causes. This is single-image diagnosis, not an A/B preference task.
Write valid JSON to /app/pair_review.json with preference:null, strength:null, confidence:low|medium|high, reason, observations:[{side:A,object,region:[normalized left,top,right,bottom] or null,relation,issue,category,severity:low|medium|high|uncertain,priority,confidence,evidence,uncertainty}], strengths:[], next_priority, uncertainties:[]. There is no required defect count. Use Read and Write only.'''

PROGRESS='''You independently evaluate two actual Student states using the reference image and the stated relationship between A and B. Use only the supplied visible evidence. Do not assume later is better; describe what changed and how well the evidence supports it. No human answers, source code, GT or historical machine judgments are available.
RELATIONSHIP: __RELATION__
Write valid JSON to /app/progress_review.json with: substantive_scene_progress:improved|similar|regressed|mixed|uncertain|not_temporal; presentation_change:improved|similar|regressed|mixed|uncertain; fixed:[{object,relation,issue,side_evidence,confidence}], remaining:[], worsened:[], introduced:[], next_priority, reason, uncertainties:[]. Separate visible observations and uncertain technical interpretations. These category names define output fields, not expected answers. Use Read and Write only.'''


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value,ensure_ascii=False,indent=2))


def main():
    p=argparse.ArgumentParser();p.add_argument('--conditions',default='T0,T1,T2,T3');p.add_argument('--split',default='development');p.add_argument('--list-name',default='development_baselines');p.add_argument('--include-progress',action='store_true');args=p.parse_args()
    conditions=args.conditions.split(',')
    cases=json.loads((ROOT/'configs'/('development_cases.json' if args.split=='development' else 'independent_case_inputs.json')).read_text())
    jobs=[]
    for i,case in enumerate(cases):
        ident=case['id'];modes=['blind']+(['progress'] if args.include_progress and case.get('actual_temporal_transition') else [])
        for mode in modes:
            for condition in (conditions if i%2==0 else conditions[::-1]):
                if mode=='blind':base=SINGLE if case['kind']=='single' else (OLD/'prompts/pairwise_base.txt').read_text()
                else:
                    relationship=case['chronology'];first=relationship['first'];second='B' if first=='A' else 'A'
                    base=PROGRESS.replace('__RELATION__',f'{first} is the earlier saved state; {second} is the later saved state. The program may have regenerated the scene.')
                addition=''
                if condition=='T1':addition=(OLD/'prompts/T1.txt').read_text().split('Existing provisional human principle (predates the current annotation batch):\n',1)[1]
                elif condition in ['T2','T3']:addition=(OLD/'knowledge'/(condition+'_V1.md')).read_text()
                elif condition!='T0':
                    candidate=json.loads((ROOT/'configs/candidates'/f'{condition}.json').read_text())
                    addition=Path(candidate['instruction_path']).read_text()
                prompt=ROOT/'prompts/evaluation'/f'{mode}-{ident}-{condition}.txt';prompt.parent.mkdir(exist_ok=True)
                prompt.write_text(base+('\nFrozen evaluator instructions:\n'+addition if addition else ''))
                images=[{'path':'/app/reference.png','label':'Reference image'},{'path':'/app/A.png','label':'Reconstruction A'}]
                if case['kind']!='single':images.append({'path':'/app/B.png','label':'Reconstruction B'})
                config=ROOT/'configs/sessions'/f'{mode}-{case["kind"]}-{condition}.json'
                write(config,{'role':'perceptual_critic','condition':condition,'tools':['Read','Write'],'initial_images':images,'hint_enabled':False,'persistent_capability_enabled':False})
                job_id=f'{args.split}-{ident}-{mode}-{condition}'
                jobs.append({'id':job_id,'condition':condition,'case':ident,'mode':mode,'split':args.split,
                    'directory':str(ROOT/'runs'/args.list_name/job_id),'image':str(ROOT/'data/blind_images'/ident/'reference.png'),
                    'seed':str(ROOT/'data/blind_images'/ident),'prompt':str(prompt),'session_config':str(config),'seconds':300,'calls':16})
    write(ROOT/'configs/jobs'/f'{args.list_name}.json',jobs)
    print('Prepared',len(jobs),'uniform image-only reviews; no human annotations in seeds.')


if __name__=='__main__':main()
