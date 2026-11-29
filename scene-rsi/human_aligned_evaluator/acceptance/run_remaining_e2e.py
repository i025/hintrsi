"""Three additional bounded sessions: Python API, offline adapter, fixed repeat."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evaluator import evaluate
from evaluator.adapter import evaluate_job,payload_from_job
from evaluator.environment import ROOT
from evaluator.tools import load,write

def observed_requests():
    return sum(len(p.read_text().splitlines()) for p in (ROOT/'acceptance/e2e').glob('*/runtime/bridge/model_requests.jsonl'))

def main():
    rows=load(ROOT/'private/acceptance_inputs.json')['states'];library=ROOT/'capabilities/J-0.1';config=load(ROOT/'configs/default.json')
    disabled=evaluate_job({'student_run':'not_read_when_disabled'},library,ROOT/'acceptance/disabled_must_not_run',config)
    assert disabled['status']=='disabled' and not (ROOT/'acceptance/disabled_must_not_run').exists()
    write(ROOT/'acceptance/adapter_disabled_test.json',{'status':'passed','result':disabled,'model_calls':0})
    for ident,index,entry in [('E002',1,'Python'),('E003',2,'offline_adapter'),('E001-repeat',0,'Python_repeat')]:
        assert observed_requests()+12<=96,'Do not exceed total hard request budget'
        row=rows[index];output=ROOT/'acceptance/e2e'/ident
        assert not output.exists(),'Existing attempts must never be overwritten'
        print('START',ident,'entry',entry,'actual_requests_before',observed_requests(),flush=True)
        if entry=='offline_adapter':
            job={'student_run':row['student_run'],'reference_image':row['reference'],'job_id':ident}
            payload=payload_from_job(job);assert payload['student_blend']==row['student_blend']
            result=evaluate_job(job,library,output,config,offline_replay=True)
            status=result['status'];assert not result['pipeline_enabled'] and result['promotion_signal'] is None and not result['downstream_decisions_updated']
        else:status=evaluate(row['reference'],row['student_blend'],library,output,config,row['optional_render'])['status']
        write(ROOT/'acceptance'/('entry_'+ident+'.json'),{'entry':entry,'status':status,'actual_requests_so_far':observed_requests()})
        print('END',ident,status,'actual_requests_total',observed_requests(),flush=True)
    print('All planned real sessions ended; acceptance audit must decide readiness.',flush=True)

if __name__=='__main__':main()
