"""Repair only observed raw literal quote serialization; preserve original judgments."""
import json
import re
from pathlib import Path
from reviews import ROOT,write

def normalize(directory):
    directory=Path(directory);source=directory/'workspace/semantic_review.json'
    if not source.exists():return False
    text=source.read_text()
    try:json.loads(text);return False
    except json.JSONDecodeError as error:original_error=str(error)
    changes=[]
    def literal(match):
        raw=match.group(2).strip()
        try:json.loads(raw);return match.group(0)
        except json.JSONDecodeError:pass
        # The observed failure writes a JSON field fragment as an unescaped quote.
        # Keep every character; do not infer, replace or complete any judgment.
        changes.append({'original_literal':raw,'operation':'Wrap the exact invalid literal as a JSON string; no characters added to its value.'})
        return match.group(1)+json.dumps(raw,ensure_ascii=False)+match.group(3)
    repaired=re.sub(r'("teacher_quote"\s*:\s*)(.*?)(,\s*"teacher_path"\s*:)',literal,text,flags=re.S)
    try:value=json.loads(repaired)
    except json.JSONDecodeError:return False
    if not changes:return False
    value['_controller_serialization_normalization']={'original_file':'semantic_review.json','operation':'Invalid teacher_quote literal enclosed as a string, original literal characters preserved.',
        'judgments_or_human_annotations_changed':False,'original_parse_error':original_error}
    write(directory/'workspace/semantic_review.normalized.json',value)
    write(ROOT/'analysis/semantic_normalization'/str(directory.name+'.json'),{'source':str(source),'original_parse_error':original_error,'changes':changes,
        'derived_file':str(directory/'workspace/semantic_review.normalized.json'),'human_truth_verified':False})
    return True

if __name__=='__main__':
    total=0
    for directory in (ROOT/'analysis/semantic_runs').glob('*'):
        if directory.is_dir():total+=normalize(directory)
    print('Mechanically normalized',total,'actual quote-serialization files; originals unchanged.')
