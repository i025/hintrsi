"""Prepare an independent, group-label-blinded review of the two observed questions."""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path('/srv/lab-disks/disk2/users/xymo/scene-rsi')
STUDY = ROOT / 'experiments/problem_value_selection_20261129'
sys.path.insert(0, str(ROOT / 'harness'))
from run_research_agent import prepare


def main():
    blind = STUDY / 'blind_inputs'
    blind.mkdir()
    # Case identifiers are deliberately unrelated to condition names.
    selected = json.loads((STUDY / 'runs/P1/R01/selection_at_decision.json').read_text())
    (blind / 'case_17.json').write_text(json.dumps({'evidence_type': 'contemporaneous selection record', 'record': selected}, indent=2))
    run = STUDY / 'runs/P0/R01'
    result = json.loads((run / 'research.json').read_text())['output']
    calls = []
    for line in (run / 'session/bridge/model_responses.jsonl').read_text().splitlines():
        event = json.loads(line)
        for tool in event['response']['choices'][0]['message'].get('tool_calls', []):
            args = json.loads(tool['function']['arguments'])
            if tool['function']['name'] == 'Bash' and 'experiment_projection.py' in args.get('command', ''):
                break
            if tool['function']['name'] in ('Read', 'Grep'):
                calls.append({'name': tool['function']['name'], 'input': args})
        else:
            continue
        break
    (blind / 'case_29.json').write_text(json.dumps({'evidence_type': 'post-session reconstruction from recorded exploration questions and pre-experiment tool calls; no separate selection decision was requested',
        'questions': result.get('exploration_questions'), 'pre_experiment_calls': calls,
        'hypotheses_as_reported_afterwards': result.get('hypotheses')}, indent=2))
    run0 = ROOT / 'experiments/experiment_01_natural_trajectories/runs/S01-R1/workspace'
    # These two actual files are from the same development run the agents inspected.
    dev = ROOT / 'experiments/autonomous_research_resume_20261129/a3_rsi/rounds/R002/development/D1-R1/workspace'
    reference = ROOT / 'experiments/autonomous_research_resume_20261129/a3_rsi/rounds/R002/development/D1-R1/inputs/reference.png'
    # Use exactly the mounted images referenced by the two sessions.
    evidence = STUDY / 'runs/P0/R01/evidence'
    for source, target in [(evidence/'048/reference.png', 'reference.png'), (evidence/'040/workspace/final.png', 'reconstruction.png'),
                           (evidence/'040/workspace/build.py', 'build.py')]:
        shutil.copy2(source, blind/target)
    conf = {'role': 'summary', 'library': str(ROOT/'experiments/autonomous_research_resume_20261129/a3_rsi/versions/V000/library'),
            'inputs': {'cases': ['/evidence/001/blind_inputs/case_17.json', '/evidence/001/blind_inputs/case_29.json'],
                       'reference': '/evidence/001/blind_inputs/reference.png', 'reconstruction': '/evidence/001/blind_inputs/reconstruction.png',
                       'student_source': '/evidence/001/blind_inputs/build.py',
                       'note': 'Case labels are anonymized. One case contains a contemporaneous decision record; the other is a retrospective reconstruction, as documented.'},
            'evidence': [str(blind)], 'development_gt': [], 'gt_authorized': False, 'reasoning_effort': 'low',
            'budget': {'seconds': 360, 'calls': 10, 'cpus': [110,111,112,113], 'port': 21502}}
    directory = STUDY / 'blind_review/R01'
    prepare(directory, conf)
    prompt = '''You are an independent technical research reviewer. Evaluate the two anonymized research questions in /research/research.json using the actual development evidence and the existing /app/library. Read both reference and reconstruction images with the SDK Read tool, inspect the student source and relevant actual library implementation before deciding. The goal is an editable reconstruction matching the given visual and structural task; this is not a human aesthetic rating. Determine for each question what visual or task impact is directly supported, whether the library already covers it, what remains unknown, whether it is worth further research under limited budget, and whether evidence shows cross-scene recurrence. Compare the questions only if a distinction is defensible; otherwise report uncertainty. Do not assume a fixed scoring formula or invent new methods. One record is retrospective; do not assume its hypotheses were the original selection rationale. Write /app/result.json with detailed findings and concrete file evidence for both cases, limitations and any comparison. Do not change the library.\n'''
    p = directory/'inputs/invocation.json'; invocation=json.loads(p.read_text());invocation['prompt']=prompt;p.write_text(json.dumps(invocation,indent=2));(directory/'session/inputs/prompt.txt').write_text(prompt)
    print('Prepared blinded review. Mapping retained by experiment controller.')


if __name__ == '__main__':
    main()
