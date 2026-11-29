"""Fixed image-only mechanism probes and first-batch regression reviews."""
import argparse
from reviews import ROOT,OLD,read,write,addition

MECHANISM='''Independently inspect reference image and candidate renders A and B. With only these images, assess what changed between A and B. Human feedback, source code, actual intervention type, source identities and expected answers are unavailable. Do not presume either candidate is better or that pixel differences prove geometry changed. State uncertainty where visual evidence cannot disambiguate causes.
Write /app/mechanism_review.json as valid JSON: {"scene_changed":true|false|"unknown", "camera_changed":true|false|"unknown", "scene_evidence":[{"object":"...","relation":"...","visible_change":"...","uncertainty":"..."}], "camera_evidence":"...", "preference":"A|B|similar|uncertain", "reason":"...", "confidence":"low|medium|high", "uncertainties":[]}. scene_changed concerns actual depicted objects, geometry, materials and their relationships, while camera_changed concerns viewpoint. No hidden-state access is available. This is a technical image-only probe, not a human preference label. Use Read and Write only.'''

def main():
    p=argparse.ArgumentParser();p.add_argument('--conditions',required=True);p.add_argument('--name',required=True);p.add_argument('--regression',action='store_true');p.add_argument('--mechanisms',action='store_true');a=p.parse_args();jobs=[]
    cases=[]
    if a.regression:
        cases += [{'id':ident,'split':'regression','mode':'blind','seed':OLD/'data/blind_inputs'/ident,'base':(OLD/'prompts/pairwise_base.txt').read_text()} for ident in read(ROOT/'data/originals/batch01.json')['annotations']]
    if a.mechanisms:
        cases += [{'id':c['id'],'split':'mechanism','mode':'mechanism','seed':ROOT/'mechanisms/blind_inputs'/c['id'],'base':MECHANISM} for c in read(ROOT/'configs/mechanism_inputs.json')]
    for i,case in enumerate(cases):
        for condition in (a.conditions.split(',') if i%2==0 else a.conditions.split(',')[::-1]):
            ident=case['id'];mode=case['mode'];jid=f'{case["split"]}-{ident}-{mode}-{condition}'
            prompt=ROOT/'prompts/checks'/(jid+'.txt');prompt.parent.mkdir(exist_ok=True)
            extra=addition(condition);prompt.write_text(case['base']+('\nFrozen evaluator instructions:\n'+extra if extra else ''))
            config=ROOT/'configs/sessions'/(f'checks-{condition}.json')
            write(config,{'role':'perceptual_critic','condition':condition,'tools':['Read','Write'],'initial_images':[{'path':'/app/reference.png','label':'Reference image'},{'path':'/app/A.png','label':'Candidate A'},{'path':'/app/B.png','label':'Candidate B'}],'hint_enabled':False,'persistent_capability_enabled':False})
            jobs.append({'id':jid,'condition':condition,'case':ident,'mode':mode,'split':case['split'],'directory':str(ROOT/'runs'/a.name/jid), 'seed':str(case['seed']),'image':str(case['seed']/'reference.png'),'prompt':str(prompt),'session_config':str(config),'seconds':300,'calls':16})
    write(ROOT/'configs/jobs'/(a.name+'.json'),jobs);print('Prepared',len(jobs),'image-only checks.')

if __name__=='__main__':main()
