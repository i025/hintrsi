"""Prepare a future alignment input from a genuine, manually exported JSON file."""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--input', required=True, help='JSON exported from the human review page')
parser.add_argument('--split', required=True, choices=['development','independent'])
parser.add_argument('--output', required=True)
args = parser.parse_args()
export = json.loads(Path(args.input).read_text())
if export.get('annotation_kind') != 'human':
    raise SystemExit('Expected an export from the human review page.')
mapping = {row['id']:row for row in json.loads((HERE/'private_mapping.json').read_text())}
public_cases = {row['id']:row for row in json.loads((HERE/'review/cases.json').read_text())}
rows=[]
for case_id, annotation in export['annotations'].items():
    case = mapping[case_id]
    if case['split'] == args.split and annotation.get('preference'):
        rows.append({'case_id':case_id,'split':case['split'],'objective':case['objective'],
                     'source_scene':case['source_scene'],'human_annotation':annotation,
                     'anonymized_images':{key:str(HERE/'review'/public_cases[case_id][key])
                                          for key in (('a','b','reference') if case['objective']=='fidelity' else ('a','b'))}})
if not rows:
    raise SystemExit('No completed human preferences in the selected split.')
output=Path(args.output)
if output.exists():
    raise SystemExit('Output already exists; choose a new file to preserve prior evidence.')
output.parent.mkdir(parents=True,exist_ok=True)
output.write_text(json.dumps({'source_human_export':str(Path(args.input).resolve()),'split':args.split,
    'purpose': 'Future human alignment input; no model has been run.', 'cases':rows},ensure_ascii=False,indent=2)+'\n')
print('Prepared',len(rows),'human preferences for',args.split)
