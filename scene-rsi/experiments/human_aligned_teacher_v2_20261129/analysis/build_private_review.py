"""Private per-case original feedback and actual Teacher disagreement review."""
import shutil
from reviews import ROOT,read,write,selected,semantic_review_path

def main():
    out=ROOT/'private_case_review';out.mkdir(exist_ok=True);data=[]
    mapping=read(ROOT/'private/semantic_condition_mapping.json',{})
    validation={x['id']:x for x in read(ROOT/'analysis/semantic_quote_validation.json',[])}
    for folder in sorted((ROOT/'analysis/semantic_inputs').glob('*')):
        if not folder.is_dir():continue
        ident=folder.name;case=read(folder/'comparison_input.json');images={};target=out/'assets'/ident;target.mkdir(parents=True,exist_ok=True)
        for p in folder.glob('*.png'):shutil.copyfile(p,target/p.name);images[p.stem]=f'assets/{ident}/{p.name}'
        job=next((x for x in read(ROOT/'configs/jobs/semantic_comparisons.json',[]) if x['case']==ident),None)
        result=read(semantic_review_path(selected(job))) if job else None
        data.append({'id':ident,'human':case['human_original'],'reviews':case['masked_reviews'],'mapping':mapping.get(ident,{}),'images':images,
                     'proposal':result,'validation':validation.get(ident),'human_match_confirmation':None})
    write(out/'cases.json',data)
    import json
    template=(ROOT/'analysis/private_review_template.html').read_text();(out/'index.html').write_text(template.replace('__DATA__',json.dumps(data,ensure_ascii=False).replace('</','<\\/')))
    print('Private case review',len(data),'cases; no public source mapping or human answers exported.')

if __name__=='__main__':main()
