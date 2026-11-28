"""Persist source/mechanism evidence views and read them in the real isolated filesystem.

Model responses, candidate markers and selection gates are explicit offline mocks.
No actual model, Blender reconstruction or research finding is produced.
"""
import argparse
import copy
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tests'),str(ROOT/'harness'),str(ROOT/'analysis')]
from test_information_flow import make_case, roles, visible, RUNS, SAVED, ACTUAL, EVALUATION
from rsi_fixture import OfflineController, LABEL
from rsi_evidence import read
from run_capability_acquisition import write
from isolation import command

PROBE='''import json
from pathlib import Path
index=json.loads(Path('/research/evidence_index.json').read_text())
scope=index['source_scope']
checks=json.loads(Path('/app/information_probe_input.json').read_text())
readable=[]
for row in index['files']:
    path=Path(row['path'])
    assert path.is_file(),row
    with path.open('rb') as stream:
        actual=stream.read(32)
    if row['source'] in checks['required']:
        assert list(actual)==checks['required'][row['source']],row
        readable.append(row['source'])
    assert row['source'] not in checks['forbidden_files'],row
    assert not any(row['source'].startswith(parent+'/') for parent in checks['forbidden_runs']),row
    if row['scope']=='development_gt':assert checks['raw_gt_allowed']
assert set(readable)==set(checks['required'])
for source in checks['forbidden_files']+checks['forbidden_runs']+[checks['heldout'],checks['host_root']]:
    assert not Path(source).exists(),source
try:
    Path('/runtime_source/sdk/run_cc_sdk.py').open('ab')
except OSError:
    pass
else:
    raise AssertionError('Common runtime must be read-only')
Path('/app/information_probe.json').write_text(json.dumps({'kind':'real_readonly_filesystem_engineering_probe',
    'role':checks['role'],'required_original_files_read':readable,
    'indexed_files_readable':len(index['files']),'forbidden_inputs_hidden':True,'runtime_readonly':True,
    'visible_evidence':scope['visible_evidence'],'new_model_calls':0,'blender_executions':0},indent=2))
'''


def probe(role,checks):
    session=role/'session'
    write(session/'workspace/information_probe_input.json',checks)
    with tempfile.TemporaryDirectory(prefix='rsi-information-probe-') as temporary, socket.socket(socket.AF_UNIX) as channel:
        endpoint=Path(temporary)/'proxy.sock';channel.bind(str(endpoint))
        argv=command(session,endpoint,1)
        argv=['nice','-n','15']+argv[:argv.index('--')]+['--','/opt/python/bin/python3.12','-c',PROBE]
        write(role/'information_probe_command.json',argv)
        with (role/'information_probe.log').open('wb') as log:
            subprocess.run(argv,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=30)
    result=read(session/'workspace/information_probe.json')
    write(role/'information_probe.json',result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();output=args.output.resolve();output.mkdir(parents=True)
    started=time.monotonic()
    heldout=read(ROOT/'configs/scenes.json')['scenes'][2]['reference']
    allowed=output/'allowed_history.json';forbidden=output/'other_history.json';gt_derived=output/'gt_history.json'
    for path in [allowed,forbidden,gt_derived]:write(path,{'kind':LABEL,'marker':path.stem})
    descriptions=[('source_single',1,'ctcd','trajectory'),('source_multiple',2,'ctcd','trajectory'),
        ('ordinary_summary',2,'multi_summary','trajectory'),('aligned_summary',2,'aligned_summary','trajectory'),
        ('no_extractor',2,'none','trajectory'),('checkpoint',1,'multi_summary','trajectory'),
        ('evaluation',1,'multi_summary','trajectory'),('current_reference',1,'multi_summary','trajectory'),('gt_only',None,'none','gt'),('component',1,'none','trajectory')]
    records=[]
    for name,limit,extraction,knowledge in descriptions:
        pool=[str(SAVED),RUNS[1]] if name=='checkpoint' else [str(ACTUAL)] if name=='evaluation' else RUNS
        source_file,config=make_case(output,name,limit,extraction,knowledge,runs=pool)
        config['tasks']['final']=[{'id':'heldout-engineering-only','reference_image':heldout}]
        config['evidence']=[
            {'path':str(allowed),'trajectory_sources':[pool[0]],'gt_sources':[]},
            {'path':str(forbidden),'trajectory_sources':[RUNS[1]],'gt_sources':[]},
            {'path':str(gt_derived),'trajectory_sources':[],'gt_sources':[str(output/'not-mounted-GT.blend')]}]
        if name=='current_reference':config['historical_runs']=[]
        if name=='evaluation':config['historical_evaluations']={str(ACTUAL):[str(EVALUATION)]}
        if name=='component':config['mode']='component'
        write(source_file,config)
        import run_rsi
        directory=run_rsi.prepare(source_file)
        controller=OfflineController(directory);controller.run()
        role_rows=[]
        for role in roles(directory):
            actual=read(role/'input.json');kind=actual['role']
            files=visible(role);sources={row['source'] for row in files}
            scope=actual['source_scope'];selected=scope['trajectory_sources']
            required=[]
            if kind!='functional_validation':
                for run in selected:
                    if (Path(run)/'capture/trajs.json').is_file():
                        required.append(str(Path(run)/'capture/trajs.json'))
                    catalog=next(item for item in read(directory/'rounds/R001/source_selection.json')['catalog'] if item['run']==run)
                    required.append(catalog['reference_image'])
                    if catalog['initial_checkpoint']:required.append(str(Path(catalog['initial_checkpoint'])/'scene.blend'))
                if name=='evaluation':required += [str(EVALUATION/'feedback.json'),str(EVALUATION/'technical.json')]
                for item in read(directory/'rounds/R001/source_selection.json')['catalog']:
                    required += item['existing_state_records'][:1]
                if str(allowed) in sources:required.append(str(allowed))
            all_runs = pool + ([job['student_run'] for job in controller.record['rounds'][0]['jobs']] if knowledge != 'gt' else [])
            checks={'role':kind,'required':{},'forbidden_runs':[run for run in all_runs if run not in selected],
                'forbidden_files':([] if RUNS[1] in selected else [str(forbidden)])+([] if knowledge!='trajectory' else [str(gt_derived)]),
                'raw_gt_allowed':kind=='gt','heldout':heldout,'host_root':str(ROOT)}
            if knowledge == 'gt':
                checks['forbidden_files'] += [str(Path(job['student_run'])/name) for job in controller.record['rounds'][0]['jobs'] for name in ['workspace/build.py','capture/trajs.json']]
            for value in required:
                with Path(value).open('rb') as stream:checks['required'][value]=list(stream.read(32))
            result=probe(role,checks)
            role_rows.append({'role':kind,'directory':str(role),'source_scope':scope,'probe':result,
                'evidence_index':str(role/'inputs/evidence_index.json'),'input':str(role/'inputs/research.json')})
        records.append({'case':name,'configuration':str(source_file),'roles':role_rows,
            'modules':controller.record['rounds'][0]['modules'],
            'selected_sources':controller.record['rounds'][0]['learning_sources']})
    write(output/'verification.json',{'kind':'information_flow_engineering_not_research','seconds':time.monotonic()-started,
        'cases':records,'new_model_calls':0,'new_student_reconstructions':0,'blender_executions':0,
        'actual':'Existing files, role preparation, evidence views, original collection and real isolated file reads.',
        'simulated':'All model decisions/semantic states/CTCD/candidate changes/functional and visual gates are opaque engineering mocks.',
        'limits':'External evidence provenance is a declared input, not automatically proven from arbitrary document content. Source limits do not erase inherited library knowledge.'})
    print(json.dumps({'cases':len(records),'real_role_probes':sum(len(row['roles']) for row in records),'new_model_calls':0}))


if __name__=='__main__':main()
