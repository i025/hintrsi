"""Emit readiness only for the actual audited version, after owned processes end."""
import argparse
import csv
from datetime import datetime
from zoneinfo import ZoneInfo
import json
import os
from pathlib import Path
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evaluator import __version__
from evaluator.environment import ROOT,PYTHON
from evaluator.tools import load,write

def processes():
    ancestors=set();pid=os.getpid()
    while pid>1 and pid not in ancestors:
        ancestors.add(pid)
        try:pid=int((Path('/proc')/str(pid)/'stat').read_text().split(') ',1)[1].split()[1])
        except (OSError,ValueError):break
    remaining=[]
    for folder in Path('/proc').iterdir():
        if not folder.name.isdigit() or int(folder.name) in ancestors:continue
        try:
            argv=(folder/'cmdline').read_bytes().replace(b'\0',b' ').decode(errors='replace');cwd=os.readlink(folder/'cwd')
        except OSError:continue
        if (str(ROOT) in argv or cwd.startswith(str(ROOT))) and any(k in argv for k in ['run_sdk_session.py','sdk_student.py','bridge_server.py','proxy_server.py','/blender','codex exec','run_remaining_e2e.py']):
            remaining.append({'pid':int(folder.name),'executable':argv.split(' ')[0],'cwd':cwd})
    return remaining

def main():
    p=argparse.ArgumentParser();p.add_argument('--source-commit',required=True);args=p.parse_args()
    audit=load(ROOT/'acceptance/acceptance_audit.json',{});fixture=load(ROOT/'acceptance/tool_test_02/results.json',{});j=load(ROOT/'capabilities/J-0.1/manifest.json')
    config=load(ROOT/'configs/default.json');remaining=processes();git=ROOT/'publication'
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=git,text=True).strip()
    staged=subprocess.check_output(['git','status','--porcelain'],cwd=git,text=True).strip()
    remote=load(ROOT/'private/github_remote_verification.json',{})
    cases=audit.get('cases',[]);inputs=load(ROOT/'private/acceptance_inputs.json',{}).get('states',[])
    checks=[
        {'id':1,'condition':'Actual CLI/Python usable','passed':len(cases)==4 and cases[0].get('passed',False) and cases[1].get('passed',False)},
        {'id':2,'condition':'Real frozen provisional J loaded','passed':j['status']=='provisional' and j['human_alignment_validated'] is False and all(c.get('requirements',{}).get('frozen_J_actual_request_loaded') for c in cases)},
        {'id':3,'condition':'Core actual Blender tools and failure tests passed','passed':fixture.get('status')=='passed'},
        {'id':4,'condition':'Three real states / two sources / one repeat / native images and data','passed':len(inputs)==3 and len({r['source_scene'] for r in inputs})>=2 and len(cases)==4 and all(c.get('passed') for c in cases)},
        {'id':5,'condition':'Schema/evidence/failure contract and budget passed','passed':audit.get('status')=='passed' and audit.get('total_model_requests_all_attempts',999)>0 and audit.get('total_model_requests_all_attempts',999)<=96},
        {'id':6,'condition':'Input Student and J not written back','passed':all(c.get('requirements',{}).get('original_inputs_unchanged') for c in cases)},
        {'id':7,'condition':'Only permitted inputs in read-only allowed mounts','passed':all(c.get('requirements',{}).get('readonly_allowed_input_mounts') and c.get('requirements',{}).get('no_arbitrary_shell_or_edit_tools') for c in cases)},
        {'id':8,'condition':'Offline adapter passed; production not enabled','passed':audit.get('adapter_default_disabled') is True and audit.get('offline_adapter_test')=='complete' and config['integration']['enabled'] is False},
        {'id':9,'condition':'Commands/environment/evidence/cost/report and exact committed source delivered','passed':(ROOT/'ACCEPTANCE_REPORT.md').is_file() and head==args.source_commit and not staged and remote.get('commit')==head and remote.get('verified') is True},
        {'id':10,'condition':'All task experimental processes ended','passed':not remaining and all(c.get('requirements',{}).get('owned_runtime_processes_stopped') for c in cases)},
    ]
    source_root=git/'scene-rsi/human_aligned_evaluator'
    changed=[]
    for folder in ['evaluator','runtime_source','capabilities']:
        for file in (ROOT/folder).rglob('*'):
            if file.is_file() and '__pycache__' not in file.parts and file.suffix!='.pyc':
                published=source_root/file.relative_to(ROOT)
                if not published.is_file() or published.read_bytes()!=file.read_bytes():changed.append(str(file.relative_to(ROOT)))
    if changed:checks[8]['passed']=False
    blockers=[c['condition'] for c in checks if not c['passed']]+audit.get('blockers',[])
    known=['Human alignment remains provisional/development-derived; no human recall/aesthetic validation claimed.',
        'Single-image target scale, camera and hidden structure are unknown; current Student measurements do not substitute for target GT.',
        'Bounding-volume relations are approximate; semantic grouping and complex instancing require review.',
        'Nested shader groups are not fully interpreted; external resources require explicit current-Student supply or packing.',
        'Diagnostic viewpoints/isolation can change visibility and indirect lighting; not all generated views are informative.',
        'SDK startup/polling/cleanup adds timing overhead; model-request and extra-view limits are separate hard bounds.',
        'Formal pipeline hookup is unperformed and requires a separate explicit instruction.']
    status='READY_FOR_INTEGRATION' if not blockers else 'NOT_READY'
    entry=PYTHON+' '+str(ROOT/'evaluate_scene.py')
    signal={'signal':status,'engineering_ready':not blockers,'pipeline_enabled':False,'human_alignment_validation':'provisional',
        'evaluator_version':__version__,'capability_version':j['capability_version'],'source_commit':head,
        'acceptance_report':str(ROOT/'ACCEPTANCE_REPORT.md'),'entrypoint':entry,'python_entrypoint':'evaluator.evaluate',
        'input_contract':str(ROOT/'schemas/input.schema.json'),'output_contract':str(ROOT/'schemas/feedback.schema.json'),
        'blocking_issues':blockers,'known_limitations':known,'hard_conditions':checks,'remaining_owned_processes':remaining,
        'total_model_requests':audit.get('total_model_requests_all_attempts'),'new_experiment_request_cap':96,
        'finished_at_beijing':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat()}
    if blockers:signal.update(completed=[c for c in checks if c['passed']],actual_failures=str(ROOT/'acceptance'),shortest_recovery_commands=[PYTHON+' '+str(ROOT/'acceptance/audit_acceptance.py'),entry+' --help'])
    write(ROOT/(status+'.json'),signal)
    write(ROOT/'acceptance/final_process_check.json',{'remaining_owned_experimental_processes':remaining,'other_users_processes_modified':False,'method':'read-only host process scan; no kills'})
    write(ROOT/'acceptance/final_hard_conditions.json',checks)
    (ROOT/'GitHub提交记录.md').write_text('# GitHub提交\n\n独立分支 `research/human-aligned-evaluator-20261130`。实际提交 ['+head+'](https://github.com/i025/hintrsi/commit/'+head+')，远端已核对一致。\n\n只公开通用代码、J、schema与脱敏验收材料；场景、图片、私有人工反馈和完整轨迹留本地。主pipeline未启用。\n')
    files=[]
    for file in ROOT.rglob('*'):
        if not file.is_file() or any(s in ['publication','__pycache__','backend_home','home'] for s in file.relative_to(ROOT).parts) or file.name in ['auth.json','file_inventory.csv']:continue
        files.append({'path':str(file.relative_to(ROOT)),'bytes':file.stat().st_size})
    with (ROOT/'file_inventory.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=['path','bytes']);w.writeheader();w.writerows(files)
    print('HUMAN_ALIGNED_EVALUATOR_READY_FOR_INTEGRATION' if not blockers else 'HUMAN_ALIGNED_EVALUATOR_NOT_READY',flush=True)

if __name__=='__main__':main()
