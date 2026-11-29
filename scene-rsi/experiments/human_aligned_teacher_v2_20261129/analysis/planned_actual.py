"""Deduplicate composed manifests by physical attempt directory; keep all failures."""
from reviews import ROOT,read,write

def main():
    unique={}
    for path in sorted((ROOT/'configs/jobs').glob('*.json')):
        for row in read(path,[]):
            key=row['directory']
            if key not in unique:unique[key]=dict(row,manifests=[])
            unique[key]['manifests'].append(path.name)
    rows=[]
    for path,job in unique.items():
        status=read(ROOT/path/'status.json',{})
        rows.append({'attempt':job['id'],'mode':job.get('mode','learning'),'condition':job.get('condition'),'case':job.get('case'),
            'planned':True,'started':bool(status),'finished':bool(status.get('finished_at')),'status':status.get('status','not_started'),
            'stop_reason':status.get('stop_reason',status.get('error')),'technical_retry':job.get('technical_retry',False),'retry_of':job.get('retry_of'),
            'seconds_limit':job.get('seconds'),'requests_limit':job.get('calls'),'directory':path,'manifests':job['manifests']})
    write(ROOT/'analysis/planned_vs_actual.json',rows)
    print('Unique planned attempts',len(rows),'started',sum(x['started'] for x in rows),'finished',sum(x['finished'] for x in rows),'technical retries',sum(x['technical_retry'] for x in rows))

if __name__=='__main__':main()
