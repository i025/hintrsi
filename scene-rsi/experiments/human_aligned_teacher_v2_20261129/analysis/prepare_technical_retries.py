"""One fresh attempt for a missing JSON artifact after infrastructure interruption."""
import argparse
from pathlib import Path
from reviews import ROOT,read,write,artifact,output_name

def main():
    p=argparse.ArgumentParser();p.add_argument('manifest');p.add_argument('--name',required=True);a=p.parse_args()
    jobs=read(a.manifest);retries=[];selection=[]
    for job in jobs:
        directory=Path(job['directory']);status=read(directory/'status.json',{})
        if not status.get('finished_at'):raise RuntimeError('Original job still pending: '+job['id'])
        if job.get('mode')=='semantic':
            from normalize_semantic_quotes import normalize
            normalize(directory)
        valid=artifact(directory,output_name(job)) is not None
        errors=read(directory/'bridge/errors.json',[])
        backend_errors=list((directory/'bridge').glob('*error*'))
        retry=directory.with_name(directory.name+'-technical-retry-1')
        if not valid:
            # A missing artifact alone is not proof of a model-routing failure.
            error_file=directory/'bridge/model_errors.jsonl'
            error_text=error_file.read_text() if error_file.exists() else ''
            actual_technical=(status.get('status')=='engineering_failure' or 'backend_timeout' in error_text or 'backend_exit' in error_text or 'proxy' in str(status.get('error','')).lower())
            if actual_technical and not retry.exists():
                item=dict(job,id=job['id']+'-technical-retry-1',directory=str(retry),technical_retry=True,
                          retry_of=job['id'],retry_reason='Missing artifact with actual infrastructure error; same images, prompt and ceilings.')
                if job.get('mode')=='semantic':
                    item['retry_reason']='Missing artifact with actual infrastructure error; same evidence/model/tools/time/request ceilings; compact serialization revision2 is a recorded auxiliary engineering change.'
                retries.append(item)
        selection.append({'id':job['id'],'original_status':status.get('status'),'original_artifact_available':valid,'retry_directory':str(retry) if retry.exists() or any(x.get('retry_of')==job['id'] for x in retries) else None})
    write(ROOT/'configs/jobs'/(a.name+'.json'),retries);write(ROOT/'private'/(a.name+'_selection.json'),selection)
    print('Prepared',len(retries),'bounded technical retries; original outputs retained.')

if __name__=='__main__':main()
