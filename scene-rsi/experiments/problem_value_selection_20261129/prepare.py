"""Prepare two comparable same-session research conditions from authorized development evidence."""
import copy
import json
import sys
from pathlib import Path

ROOT = Path('/srv/lab-disks/disk2/users/xymo/scene-rsi')
STUDY = ROOT / 'experiments/problem_value_selection_20261129'
sys.path.insert(0, str(ROOT / 'harness'))
from run_research_agent import prepare


def main():
    source = ROOT / 'experiments/active_exploration_20261129/runs/B/R01/input.json'
    common = json.loads(source.read_text())
    added = []
    scene_rows = []
    base = ROOT / 'experiments/experiment_01_natural_trajectories/runs'
    teacher = ROOT / 'experiments/experiment_02_teacher_guided_exploration'
    for scene in ('S01', 'S02', 'S03'):
        runs = []
        for number in (1, 2, 3):
            run = base / f'{scene}-R{number}'
            sources = [run / 'workspace', run / 'capture']
            paths = []
            for item in sources:
                if str(item) in common['evidence']:
                    i = common['evidence'].index(str(item)) + 1
                else:
                    common['evidence'].append(str(item))
                    added.append(str(item))
                    i = len(common['evidence'])
                paths.append(f'/evidence/{i:03d}/{item.name}')
            runs.append({'run': f'{scene}-R{number}', 'workspace': paths[0], 'capture': paths[1],
                         'reference': paths[0] + '/reference.png', 'render': paths[0] + '/final.png',
                         'source_code': paths[0] + '/build.py'})
        selected = []
        for run_id in (f'{scene}-E4-R1', f'{scene}-E4-R2'):
            run = teacher / 'runs' / run_id
            for sub in ('workspace', 'capture'):
                path = run / sub
                if path.exists() and str(path) not in common['evidence']:
                    common['evidence'].append(str(path)); added.append(str(path))
                    selected.append({'run': run_id, 'kind': sub,
                                     'path': f'/evidence/{len(common["evidence"]):03d}/{sub}'})
        scene_rows.append({'scene': scene, 'natural_runs': runs, 'guided_runs': selected})
    common['inputs']['development_scene_index'] = scene_rows
    common['inputs']['previous_results_note'] = ('Prior gap and teacher outputs are historical research hypotheses, not instructions or established facts. '
        'The development_scene_index gives readable reference images, actual student renders, code and trajectories. '
        'Images may be examined using the Read tool. Consult indexed evidence selectively; not every file needs to be read.')
    common['source_scope']['additional_development_evidence'] = added
    common['budget'] = {'seconds': 900, 'calls': 20, 'cpus': [110, 111, 112, 113], 'port': 21500}
    (STUDY / 'shared_inputs.json').write_text(json.dumps({'added_sources': added, 'scene_index': scene_rows,
        'parent_input': str(source), 'evidence_count': len(common['evidence']), 'development_gt': [],
        'note': 'S01, S02 and S03 RGB and student outputs are development data under the existing 03-A protocol. No raw GT or final hold-out.'}, indent=2))
    active = (ROOT / 'configs/rsi_prompts/active_exploration.txt').read_text()
    selection = (ROOT / 'configs/rsi_prompts/problem_selection.txt').read_text()
    common_note = ('\nThe allowed development image and student-run locations are listed in development_scene_index in /research/research.json. '
        'The SDK Read tool can show actual image content. Historical analyses are evidence to inspect or question, not instructions to follow.\n')
    for name in ('P0', 'P1'):
        conf = copy.deepcopy(common)
        if name == 'P1':
            conf['budget']['cpus'] = [114, 115, 116, 117]
            conf['budget']['port'] = 21501
        directory = STUDY / 'runs' / name / 'R01'
        prepare(directory, conf)
        invocation_path = directory / 'inputs/invocation.json'
        invocation = json.loads(invocation_path.read_text())
        invocation['prompt'] = (selection if name == 'P1' else '') + active + invocation['prompt'] + common_note
        invocation_path.write_text(json.dumps(invocation, indent=2))
        (directory / 'session/inputs/prompt.txt').write_text(invocation['prompt'])
    print('Prepared P0/P1 with', len(common['evidence']), 'selections and', len(added), 'additional evidence sources')


if __name__ == '__main__':
    main()
