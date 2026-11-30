"""Fixed local tools shared by CLI, SDK tools and deterministic acceptance."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import time

OPERATIONS=['inspect_scene','inspect_object','inspect_material','render_view','render_closeup','measure_relation']

def load(path,default=None):return json.loads(Path(path).read_text()) if Path(path).exists() else default
def write(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value,ensure_ascii=False,indent=2))

def execute(operation,arguments,context):
    root=Path(context['workspace']);evidence=root/'evidence';evidence.mkdir(parents=True,exist_ok=True)
    with (root/'.tool.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        trace=root/'tool_trace.jsonl'
        # SDK callers provide the session's in-memory records.  The workspace
        # trace is visible to the model and must not control its render budget.
        previous=context.get('trusted_tool_records')
        if previous is None:previous=[json.loads(s) for s in trace.read_text().splitlines()] if trace.exists() else []
        ident='E'+str(len(previous)+1).zfill(4);folder=evidence/ident;folder.mkdir()
        result_path=folder/'result.json';image_path=folder/'render.png';started=time.time()
        request={'operation':operation,'arguments':arguments,'result_path':str(result_path),'image_path':str(image_path),'render_max_dimension':context.get('render_max_dimension',640)}
        write(folder/'request.json',request);argv=None;exit_code=None
        renders=sum(x['operation'] in ['render_view','render_closeup'] and not x.get('baseline',False) and x['status']!='budget_exhausted' for x in previous)
        baseline=bool(context.get('baseline',False));render=operation in ['render_view','render_closeup']
        if operation not in OPERATIONS:result={'status':'failed','error':'Unsupported operation'}
        elif not Path(context['student_blend']).is_file():result={'status':'failed','error':'Missing Student .blend input'}
        elif time.time()>=context.get('deadline',float('inf')):result={'status':'budget_exhausted','error':'Evaluation wall-clock deadline'}
        elif render and not baseline and renders>=context.get('max_extra_views',4):result={'status':'budget_exhausted','error':'Extra diagnostic view budget reached'}
        else:
            argv=[context['blender'],'--background',context['student_blend'],'--disable-autoexec','--threads','4','--python',str(Path(__file__).with_name('blender_worker.py')),'--',str(folder/'request.json')]
            env=dict(os.environ,CUDA_VISIBLE_DEVICES='',OMP_NUM_THREADS='4',OPENBLAS_NUM_THREADS='1')
            limit=min(float(context.get('tool_timeout_seconds',150)),max(.001,context.get('deadline',time.time()+150)-time.time()))
            with (folder/'stdout.log').open('wb') as stdout,(folder/'stderr.log').open('wb') as stderr:
                process=subprocess.Popen(argv,stdout=stdout,stderr=stderr,env=env,start_new_session=True)
                try:exit_code=process.wait(timeout=limit);result=load(result_path,{'status':'failed','error':'Blender produced no tool result'})
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid,signal.SIGKILL);process.wait();result={'status':'timeout','error':'Blender tool time budget reached'}
            if exit_code not in [0,None]:result={'status':'failed','error':'Blender exited '+str(exit_code),'worker_result':result}
        result.setdefault('limitations',[]);result['evidence_id']=ident
        write(result_path,result)
        files=[str(p.relative_to(root)) for p in folder.iterdir() if p.is_file()]
        record={'id':ident,'operation':operation,'arguments':arguments,'status':result['status'],'baseline':baseline,'started_at':started,'seconds':time.time()-started,
            'argv':argv,'exit_code':exit_code,'files':files,'result_path':str(result_path),'image_path':str(image_path) if image_path.exists() else None,
            'diagnostic_image':image_path.exists() and not baseline and result.get('diagnostic',True),'result':result}
        with trace.open('a') as f:f.write(json.dumps(record,ensure_ascii=False)+'\n')
        return record

def cli():
    p=argparse.ArgumentParser();p.add_argument('operation',choices=OPERATIONS);p.add_argument('--context',required=True);p.add_argument('--arguments',default='{}');a=p.parse_args()
    print(json.dumps(execute(a.operation,json.loads(a.arguments),load(a.context)),ensure_ascii=False))

if __name__=='__main__':cli()
