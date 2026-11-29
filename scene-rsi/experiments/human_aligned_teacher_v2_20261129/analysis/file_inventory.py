"""Simple path/size index, without hashes or credential/home inventories."""
import csv
from reviews import ROOT

def main():
    paths=[]
    for folder in ['runtime_source','analysis','configs','teachers','data','learning','functional','runs','pilot','mechanisms','logs','interfaces','human_review_batch_03','human_review_batch_03_blind','private_case_review','private']:
        for p in sorted((ROOT/folder).rglob('*')):
            if not p.is_file() or any(x in ['__pycache__','backend_home','home'] for x in p.relative_to(ROOT).parts):continue
            if p.name in ['auth.json','file_inventory.csv']:continue
            paths.append({'path':str(p.relative_to(ROOT)),'bytes':p.stat().st_size,'section':folder,'scope':'local private research archive' if folder not in ['runtime_source','teachers'] else 'source/artifact; publication uses explicit allowlist'})
    for p in sorted(ROOT.iterdir()):
        if p.is_file() and p.name!='file_inventory.csv':paths.append({'path':p.name,'bytes':p.stat().st_size,'section':'root','scope':'Local deliverable; public copy uses explicit allowlist.'})
    with (ROOT/'file_inventory.csv').open('w') as out:
        w=csv.DictWriter(out,fieldnames=['path','bytes','section','scope']);w.writeheader();w.writerows(paths)
    print('Indexed',len(paths),'actual files without hashes or credentials.')

if __name__=='__main__':main()
