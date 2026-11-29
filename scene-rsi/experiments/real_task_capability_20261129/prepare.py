"""Prepare three isolated research views of one real development checkpoint."""
import copy
import json
import shutil
import sys
from pathlib import Path

ROOT = Path('/srv/lab-disks/disk2/users/xymo/scene-rsi')
STUDY = ROOT / 'experiments/real_task_capability_20261129'
EXP = ROOT / 'experiments/experiment_02_teacher_guided_exploration'
CHECKPOINT = EXP / 'checkpoints/S03'
A3 = ROOT / 'experiments/autonomous_research_resume_20261129/a3_rsi/versions/V000/library'
sys.path.insert(0, str(ROOT / 'harness'))
from run_research_agent import prepare


def main():
    common = [CHECKPOINT/'reference.png', CHECKPOINT/'final.png', CHECKPOINT/'build.py',
              ROOT/'experiments/experiment_01_natural_trajectories/runs/S03-R2/capture/trajs.json']
    guided = EXP/'runs/S03-E4-R1'
    extra = [guided/'capture/trajs.json', guided/'analysis/sdk_events.json', guided/'workspace/build.py',
             guided/'workspace/final.png', guided/'workspace/test_procedural.png',
             guided/'workspace/test_roughness.png', guided/'workspace/test_image.png']
    # Explicit files avoid exposing other runs, later evidence, GT or history summaries.
    for path in common + extra:
        if not path.is_file():
            raise FileNotFoundError(path)
    active = (ROOT/'configs/rsi_prompts/active_exploration.txt').read_text()
    common_task = '''The research task concerns a real editable 3D reconstruction. Compare the development reference image with the current reconstruction and inspect the original student source and trajectory. Decide which actual technical difficulties warrant investigation and whether the existing A3 library already addresses them. Use the indexed evidence selectively. The reference and baseline are also supplied as initial images. Do not treat appearance differences alone as proof of a cause or generalizable capability. The historical scene was created without the current A3 library. Blender 5.2.2 on CPU and the SDK tools are available. Use `blender` on PATH for Blender commands so the normal recorder can capture them.\n\n'''
    notes = {
        'M0': '''You have the baseline source, images and pre-checkpoint student trajectory, but no prepositioned editable scene file. Investigate and consider acquisition as usual. You may run experiments or reconstruct from the source if useful. Do not assume an improvement or library change is required.\n\n''',
        'M1': '''In addition to the initial evidence, /research/research.json indexes a real later teacher-guided student attempt, including actual trajectory, source and renders. The historical change has only a partial-improvement assessment, not a verified complete solution. Investigate what, if anything, this experience supports, its uncertainties and potential reusable knowledge. You may experiment and may leave the library unchanged.\n\n''',
        'M2': '''An independent writable copy of the original student checkpoint is available in /app: reference.png, final.png, scene.blend and build.py. Investigate actual unresolved construction difficulties and, if justified, work in this real scene to improve them. You may inspect and modify the scene, code and materials, run Blender, view renders, compare options, preserve intermediate files, or decide the evidence does not justify a change. Do not use external scene data. Clearly record what was actually attempted, before-and-after scene and render paths, observations, failures and uncertainty. Afterwards decide whether any demonstrated method warrants a reusable candidate. Keep task-specific scenes, assets and full reconstruction code outside /app/library; only genuinely reusable library changes belong inside it. A scene improvement is not itself proof of a transferable capability.\n\n'''
    }
    manifest = {}
    for i, label in enumerate(('M0','M1','M2')):
        sources = common + (extra if label == 'M1' else [])
        index = [{'kind': 'initial reference', 'path': '/evidence/001/reference.png'},
                 {'kind': 'initial student render', 'path': '/evidence/002/final.png'},
                 {'kind': 'initial student source', 'path': '/evidence/003/build.py'},
                 {'kind': 'initial student trajectory', 'path': '/evidence/004/trajs.json'}]
        if label == 'M1':
            index += [{'kind': 'later teacher-guided student trajectory', 'path': '/evidence/005/trajs.json'},
                      {'kind': 'later student event index', 'path': '/evidence/006/sdk_events.json'},
                      {'kind': 'later student source', 'path': '/evidence/007/build.py'},
                      {'kind': 'later student final render', 'path': '/evidence/008/final.png'},
                      {'kind': 'later student candidate render', 'path': '/evidence/009/test_procedural.png'},
                      {'kind': 'later student candidate render', 'path': '/evidence/010/test_roughness.png'},
                      {'kind': 'later student candidate render', 'path': '/evidence/011/test_image.png'}]
        configuration = {'role': 'acquisition', 'library': str(A3), 'inputs': {
            'context': 'Development reconstruction research. Original natural student did not use current A3. The same starting task is supplied to all conditions.',
            'evidence': index, 'history_note': 'Historical feedback and method suggestions are unverified evidence, not ground truth or human preference.'},
            'evidence': [str(p) for p in sources], 'development_gt': [], 'gt_authorized': False,
            'reasoning_effort': 'low', 'budget': {'seconds': 1200, 'calls': 25,
                'cpus': list(range(120+4*i,124+4*i)), 'port': 21600+i},
            'source_scope': {'source_scene': 'S03-R2 development checkpoint', 'condition': label,
                             'later_guided_attempt_available': label=='M1', 'raw_gt_available': False}}
        directory = STUDY/'runs'/label/'R01'
        prepare(directory, configuration)
        if label == 'M2':
            for name in ('reference.png','final.png','scene.blend','build.py'):
                shutil.copy2(CHECKPOINT/name, directory/'seed'/name)
        invocation_path = directory/'inputs/invocation.json'
        invocation = json.loads(invocation_path.read_text())
        invocation['session']['initial_images'] = [
            {'path': '/evidence/001/reference.png', 'label': 'Development reference image'},
            {'path': '/evidence/002/final.png', 'label': 'Student reconstruction at the initial checkpoint'}]
        invocation['prompt'] = common_task + notes[label] + active + invocation['prompt']
        invocation_path.write_text(json.dumps(invocation, indent=2))
        (directory/'session/inputs/prompt.txt').write_text(invocation['prompt'])
        manifest[label] = {'evidence_sources': [str(p) for p in sources], 'input_index': index,
                           'task_files_in_writable_seed': ['reference.png','final.png','scene.blend','build.py'] if label=='M2' else [],
                           'budget': configuration['budget']}
    (STUDY/'manifest.json').write_text(json.dumps(manifest, indent=2))
    print('Prepared M0/M1/M2 with explicit separate evidence scopes.')


if __name__ == '__main__':
    main()
