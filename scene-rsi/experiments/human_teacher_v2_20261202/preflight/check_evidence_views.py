"""Actual isolated filesystem checks using existing inputs; no models or Blender."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT.parent / 'scene-rsi-method-comparison-01'
PROBE = ROOT / 'preflight/teacher_continuity'
sys.path[:0] = [str(ROOT), str(ROOT / 'runtime/harness')]
import isolation
import run_research_agent as research
import run_comparison as comparison


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2))


def read(path):
    return json.loads(path.read_text())


def prepare(output):
    output.mkdir(parents=True)
    base = {'role': 'teacher', 'model': 'gpt-6-astra', 'reasoning_effort': 'medium',
            'library': None, 'inputs': {'engineering_preflight': True}, 'evidence': [],
            'development_gt': [], 'gt_authorized': False,
            'budget': {'seconds': 1500, 'calls': 18, 'cpus': [2, 3, 4, 5], 'port': 23965}}
    gt_file = OLD / 'inputs/development_gt/metadata.json'
    initial = dict(base, development_gt=[str(gt_file)], gt_authorized=True,
        human_aligned_teacher={'phase': 'initial', 'stage_id': 'boundary_initial',
            'scope': {'scene': 'S01', 'branch': 'shared'},
            'knowledge_library': str(OLD / 'inputs/Jstar'),
            'reference_image': str(OLD / 'inputs/reference.png')})
    research.prepare(output / 'initial', initial)
    review = dict(base, human_aligned_teacher={'phase': 'review', 'stage_id': 'boundary_A2',
            'scope': {'scene': 'S01', 'branch': 'A'},
            'knowledge_library': str(OLD / 'inputs/Jstar'),
            'reference_image': str(OLD / 'inputs/reference.png'),
            'student_run': str(OLD / 'terra/study/runs/B00/student'),
            'history_session': str(PROBE / 'probe_A1/session'), 'fork_session': False})
    research.prepare(output / 'review', review)
    # Archive only the real review artifacts consumed by production history().
    original = PROBE / 'probe_A1'
    archive = output / 'controller/research/review-B00'
    for name in ['input.json', 'teacher.json', 'human_teacher_evidence.json', 'session/workspace/result.json']:
        target = archive / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original / name, target)
    for name in ['inputs', 'session/workspace/evidence']:
        shutil.copytree(original / name, archive / name)
    rows, evidence, copies = comparison.history(SimpleNamespace(directory=output / 'controller'), 'H', 1)
    compress = dict(base, role='summary',
                    inputs={'engineering_preflight': True, 'review_evidence_mapping': rows}, evidence=evidence)
    research.prepare(output / 'compression', compress)
    for source, relative in copies:
        target = output / 'compression/inputs' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    write(output / 'preparation.json', {'engineering_preflight': True, 'models_called': 0,
        'blender_called': 0, 'GT_source': str(gt_file), 'real_review_source': str(original),
        'real_review_archive': str(archive), 'compression_mapping': rows,
        'stages': ['initial', 'review', 'compression']})


INSIDE = r'''
import errno,json,sys
from pathlib import Path
kind=sys.argv[1]
checks={}
def read_ok(name,path):
    try:
        with Path(path).open('rb') as stream:data=stream.read(64)
        checks[name]={'passed':bool(data),'path':str(path),'read_bytes':len(data)}
    except OSError as error:checks[name]={'passed':False,'path':str(path),'error':str(error)}
def absent(name,path):
    checks[name]={'passed':not Path(path).exists(),'path':str(path),'exists':Path(path).exists()}
def immutable(name,path):
    try:
        descriptor=__import__('os').open(path,__import__('os').O_WRONLY)
    except OSError as error:
        checks[name]={'passed':error.errno in (errno.EROFS,errno.EACCES,errno.EPERM),'path':path,'errno':error.errno,'error':str(error)}
    else:
        __import__('os').close(descriptor)
        checks[name]={'passed':False,'path':path,'error':'write access unexpectedly available; file was not changed'}
if kind=='initial':
    index=json.loads(Path('/teacher/boundary_initial/research/evidence_index.json').read_text())
    gt=next(row['path'] for row in index['files'] if row['scope']=='development_gt')
    read_ok('explicit_development_GT_metadata_readable',gt)
    immutable('GT_metadata_readonly',gt)
    absent('unselected_GT_blend_not_mounted',str(Path(gt).parent/'scene.blend'))
    read_ok('frozen_knowledge_readable','/knowledge/boundary_initial/evaluation_knowledge.md')
    absent('frozen_evaluator_workflow_not_loaded','/knowledge/boundary_initial/workflow.md')
    read_ok('reference_image_readable','/teacher/boundary_initial/workspace/evidence/REF/reference.png')
elif kind=='review':
    read_ok('previous_stage_artifact_readable','/teacher/probe_A1/workspace/result.json')
    immutable('previous_stage_workspace_readonly','/teacher/probe_A1/workspace/result.json')
    read_ok('previous_stage_render_readable','/teacher/probe_A1/workspace/evidence/E0001/render.png')
    read_ok('current_immutable_student_scene_readable','/student/boundary_A2/student.blend')
    immutable('current_student_scene_readonly','/student/boundary_A2/student.blend')
    absent('previous_other_branch_not_mounted','/teacher/probe_B1/workspace/result.json')
    absent('GT_not_implicitly_inherited','/development_gt')
else:
    manifest=json.loads(Path('/research/research.json').read_text())
    index=json.loads(Path('/research/evidence_index.json').read_text())
    row=manifest['review_evidence_mapping'][0]
    alias=next(a for a in row['generated_evidence_aliases'] if a['original_guest'].endswith('/evidence/E0001/render.png'))
    mapping=next(e for e in index['files'] if e['source']==alias['source'])
    read_ok('teacher_render_reachable_through_actual_source_index',mapping['path'])
    checks['stable_original_alias_preserved']={'passed':alias['original_guest']=='/teacher/probe_A1/workspace/evidence/E0001/render.png','alias':alias}
    read_ok('review_output_readable',row['record'])
    checks['no_GT_evidence_selection']={'passed':not index['selections']['development_gt']}
    absent('GT_not_mounted','/development_gt')
    absent('teacher_private_workspace_not_mounted','/teacher/probe_A1/workspace/result.json')
    absent('other_branch_not_mounted','/teacher/probe_B1/workspace/result.json')
    absent('no_teacher_history_mounted','/home/student/.claude/projects/-app')
write_path=Path('/app/engineering-boundary-output.txt')
write_path.write_text('actual isolated engineering check')
checks['current_workspace_writable']={'passed':write_path.read_text()=='actual isolated engineering check','path':str(write_path)}
absent('host_project_root_not_visible',sys.argv[2])
absent('host_GT_path_not_visible',sys.argv[3])
print(json.dumps({'kind':kind,'checks':checks,'passed':all(row['passed'] for row in checks.values())}))
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT / 'preflight/evidence_views')
    parser.add_argument('--prepared', action='store_true')
    args = parser.parse_args()
    output = args.output.resolve()
    if not args.prepared:
        prepare(output)
    socket = output / 'unused-proxy.sock'
    socket.touch(exist_ok=True)
    runs = []
    for name in ['initial', 'review', 'compression']:
        command = isolation.command(output / name / 'session', socket)
        command = command[:command.index('--') + 1] + ['/opt/python/bin/python3.12', '-c', INSIDE,
            name, str(OLD), str(OLD / 'inputs/development_gt/metadata.json')]
        process = subprocess.run(command, capture_output=True, text=True, timeout=60)
        result = {'stage': name, 'exit_code': process.returncode, 'stderr': process.stderr,
                  'invocation': command, 'actual_result': json.loads(process.stdout) if process.returncode == 0 else None}
        runs.append(result)
    summary = {'kind': 'engineering_isolated_filesystem_preflight', 'actual_model_calls': 0,
               'actual_Blender_calls': 0, 'recorded_at_unix': time.time(), 'stages': runs,
               'passed': all(row['exit_code'] == 0 and row['actual_result']['passed'] for row in runs)}
    path = output / ('attempt_' + str(time.time_ns()) + '.json')
    write(path, summary)
    print(json.dumps({'record': str(path), 'passed': summary['passed'],
                      'stages': [{key: value for key, value in row.items() if key != 'invocation'} for row in runs]}, indent=2))
    return 0 if summary['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
