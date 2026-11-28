"""Real role file isolation and SDK construction; no model or Blender process."""
import argparse
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'harness'), str(ROOT / 'analysis')]
import run_research_agent as research
from isolation import command
from run_capability_acquisition import write

PROBE = '''import json, os, sys
from pathlib import Path
config = json.loads(Path('/research/research.json').read_text())
index = json.loads(Path('/research/evidence_index.json').read_text())
assert Path('/app/library/SKILL.md').is_file()
assert not Path(config['heldout_host_path']).exists()
assert not Path(config['source_library']).exists()
assert not Path('/runtime_source/analysis/annotate_experiment.py').exists()
assert not Path('/runtime_source/harness/run_exploration.py').exists()
assert Path('/analysis/inspect_scene.py').is_file()
assert Path('/analysis/inspect_gt_03.py').is_file()
assert Path('/analysis/acquisition_scene_metrics.py').is_file()
assert Path('/development_gt').exists() == config['expect_gt']
read_gt = []
for row in index['files']:
    if row['scope'] == 'development_gt':
        path = Path(row['path'])
        with path.open('rb') as stream:
            assert len(stream.read(16)) == 16
        read_gt.append(row['path'])
try:
    os.open('/runtime_source/sdk/run_cc_sdk.py',os.O_WRONLY)
except OSError:
    pass
else:
    raise AssertionError('Runtime source must be read-only.')
os.environ['LITELLM_LOCAL_MODEL_COST_MAP']='True'
os.environ['LITELLM_TELEMETRY']='False'
sys.path.insert(0,'/harness')
import sdk_student, run_cc_sdk, codex_cli_bridge, claude_code_proxy
from claude_agent_sdk import ClaudeSDKClient
assert codex_cli_bridge.MODEL == 'gpt-6.1-terra' and codex_cli_bridge.EFFORT == 'low'
options=run_cc_sdk.create_agent_options('/app')
options.tools=json.loads(Path('/inputs/session.json').read_text())['tools']
client=ClaudeSDKClient(options=options)
assert options.tools == ['Bash','Read','Write','Edit','Glob','Grep']
Path('/app/permission_probe.json').write_text(json.dumps({'kind':'real_filesystem_engineering_probe_not_research',
    'gt_visible':config['expect_gt'],'gt_files_read':read_gt,'host_library_and_heldout_hidden':True,
    'history_sources_hidden_by_default':True,'generic_inspection_helpers_available':True,
    'runtime_readonly':True,'sdk_and_bridge_imported':True,'sdk_client_constructed_not_connected':True,
    'model':'gpt-6.1-terra','effort':'low','new_model_calls':0,'blender_executions':0},indent=2))
'''


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    output=args.output.resolve()
    output.mkdir(parents=True)
    scenes=json.loads((ROOT/'configs/scenes.json').read_text())['scenes']
    library=ROOT/'experiments/experiment_03a_capability_acquisition/libraries/A3'
    records=[]
    for role in ['gaps','gt']:
        directory=output/role
        research.prepare(directory, {'role':role,'library':str(library),'inputs':{
            'expect_gt':role=='gt','heldout_host_path':scenes[2]['reference'],'source_library':str(library)},
            'evidence':[],'development_gt':[scenes[0]['blend']] if role=='gt' else [],
            'gt_authorized':role=='gt','budget':{'seconds':30,'calls':1,'cpus':[0,1],'port':19967}})
        with tempfile.TemporaryDirectory(prefix='rsi-role-permission-') as temporary, socket.socket(socket.AF_UNIX) as channel:
            endpoint=Path(temporary)/'proxy.sock'
            channel.bind(str(endpoint))
            argv=command(directory/'session',endpoint,1)
            argv=['nice','-n','15']+argv[:argv.index('--')]+['--','/opt/python/bin/python3.12','-c',PROBE]
            write(directory/'probe_command.json',argv)
            with (directory/'probe.log').open('wb') as log:
                subprocess.run(argv,stdout=log,stderr=subprocess.STDOUT,timeout=45,check=True)
        records.append(json.loads((directory/'session/workspace/permission_probe.json').read_text()))
    write(output/'verification.json', {'kind':'real_filesystem_sdk_construction_engineering_not_research',
        'roles':records,'new_model_calls':0,'blender_executions':0,
        'limits':'No model request, model-guided tool roundtrip, semantic GT query or functional learning was executed.'})
    print(json.dumps({'roles':len(records),'real_isolation_checks':True,'new_model_calls':0}))


if __name__=='__main__':
    main()
