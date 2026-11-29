"""Prepare post-freeze entity/relation/issue analysis, not automatic human truth."""
import argparse
import random
import shutil
from reviews import ROOT,read,write,find_review

def main():
    p=argparse.ArgumentParser();p.add_argument('--conditions',required=True);a=p.parse_args()
    assert (ROOT/'configs/final_teacher_freeze.json').exists(),'Do not expose independent labels before final freeze.'
    cases=read(ROOT/'configs/development_cases.json')+read(ROOT/'configs/independent_case_inputs.json')
    human=dict(read(ROOT/'private/development_annotations.json'),**read(ROOT/'private/sealed_independent_annotations.json'))
    rng=random.Random(291131);mapping={};jobs=[]
    for c in cases:
        ident=c['id'];seed=ROOT/'analysis/semantic_inputs'/ident;assert not seed.exists();shutil.copytree(ROOT/'data/blind_images'/ident,seed)
        order=a.conditions.split(',')
        if c['split']=='development':order=[x for x in order if x!='FINAL_V2']  # No separately planned final-alias development session.
        if c['split']=='development':order+=read(ROOT/'configs/posthoc_development_additional_teachers.json',[])
        order=list(dict.fromkeys(order));rng.shuffle(order);mapping[ident]={f'M{i+1}':v for i,v in enumerate(order)}
        reviews={}
        for masked,condition in mapping[ident].items():
            blind,_=find_review(condition,ident,split=c['split']);progress,_=find_review(condition,ident,'progress',c['split'])
            reviews[masked]={'blind':blind,'progress_separate_session':progress}
        write(seed/'comparison_input.json',{'human_original':human[ident+'-F'],'case_kind':c['kind'],'chronology':c.get('chronology'),
            'masked_reviews':reviews,'status':'All matching is a provisional model suggestion; human confirmation pending.'})
        config=ROOT/'configs/sessions'/('semantic-'+ident+'.json');images=[{'path':'/app/reference.png','label':'Reference'},{'path':'/app/A.png','label':'A'}]
        if c['kind']!='single':images.append({'path':'/app/B.png','label':'B'})
        write(config,{'role':'semantic_comparison','tools':['Read','Write'],'initial_images':images,'hint_enabled':False,'persistent_capability_enabled':False})
        jid='semantic-'+ident;jobs.append({'id':jid,'case':ident,'condition':'masked_posthoc','mode':'semantic','split':c['split'],'directory':str(ROOT/'analysis/semantic_runs'/jid),
            'image':str(seed/'reference.png'),'seed':str(seed),'prompt':str(ROOT/'prompts/semantic_comparison.txt'),'session_config':str(config),'seconds':600,'calls':16})
    write(ROOT/'private/semantic_condition_mapping.json',mapping);write(ROOT/'configs/jobs/semantic_comparisons.json',jobs)
    print('Prepared',len(jobs),'post-hoc matching tasks; not human truth and not promotion inputs.')

if __name__=='__main__':main()
