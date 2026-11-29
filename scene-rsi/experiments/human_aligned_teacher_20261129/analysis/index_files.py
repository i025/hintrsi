"""Local evidence index by ordinary path/size only, excluding credential/cache homes."""
import csv
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
EXCLUDE={'publication','backend_home','home','tmp','.git','__pycache__'}


def main():
    rows=[]
    for path in ROOT.rglob('*'):
        relative=path.relative_to(ROOT)
        if any(part in EXCLUDE for part in relative.parts) or not path.is_file() or path.is_symlink():continue
        if relative.name in ['local_file_index.csv','local_file_index.json']:continue
        rows.append({'relative_path':str(relative),'absolute_path':str(path),
                     'bytes':path.stat().st_size,'access':'local_private' if relative.parts[0] in ['private','data','runs','learning'] or 'matching_' in str(relative) or relative.name in ['研究报告.md','disagreement_review.html'] else 'local_research'})
    with (ROOT/'local_file_index.csv').open('w') as output:
        writer=csv.DictWriter(output,fieldnames=['relative_path','absolute_path','bytes','access']);writer.writeheader();writer.writerows(rows)
    (ROOT/'local_file_index.json').write_text(json.dumps({'files':len(rows),'bytes':sum(x['bytes'] for x in rows),'index':'local_file_index.csv','excluded':'Credential/cache homes, temporary directories, Git and independent publication checkout. No content hashes.'},indent=2))
    print(len(rows),'local indexed files')


if __name__=='__main__':main()
