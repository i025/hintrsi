"""Explicit adapter for the pairwise human-review export, not 03-B ratings."""
import csv
import json
from collections import Counter
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
SCENE = Path('/srv/lab-disks/disk2/users/xymo/scene-rsi')


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def main():
    raw = json.loads((ROOT / 'data/human_batch_01/scene-human-review.original.json').read_text())
    page = SCENE / 'experiments/autonomous_research_resume_20261129/human_review'
    cases = json.loads((page / 'cases.json').read_text())
    mapping = json.loads((SCENE / 'experiments/autonomous_research_20261128/human_alignment/private_mapping.json').read_text())
    exported = {x['id']: x for x in raw['cases']}
    private = {x['id']: x for x in mapping}
    rows, annotated = [], []
    for case in cases:
        ident = case['id']
        assert all(case[k] == exported[ident][k] == private[ident][k] for k in ('id', 'split', 'objective'))
        checks = {}
        for role in ('a', 'b', 'reference'):
            if role in case:
                checks[role] = (page / case[role]).read_bytes() == Path(private[ident]['sources'][role]).read_bytes()
                assert checks[role], (ident, role)
        answer = raw['annotations'].get(ident)
        rows.append({'id': ident, 'split': case['split'], 'objective': case['objective'],
                     'source_scene': private[ident]['source_scene'], 'annotated': answer is not None,
                     'preference': answer.get('preference', '') if answer else '',
                     'image_association_direct_byte_equality': checks})
        if answer is None:
            continue
        assert case['split'] == 'development' and case['objective'] == 'fidelity'
        annotated.append(ident)
        target = ROOT / 'data/blind_inputs' / ident
        target.mkdir(parents=True, exist_ok=True)
        for role, name in [('reference', 'reference.png'), ('a', 'A.png'), ('b', 'B.png')]:
            shutil.copyfile(page / case[role], target / name)
    write(ROOT / 'private/batch01_source_mapping.json', mapping)
    write(ROOT / 'private/human_development.json', {k: raw['annotations'][k] for k in annotated})
    write(ROOT / 'configs/batch01_cases.json', [{'id': k, 'split': 'development', 'objective': 'fidelity'} for k in annotated])
    write(ROOT / 'data/human_batch_01/import_audit.json', {
        'original_preserved': True, 'adapter': 'pairwise schema_version=1 annotations dict; no conversion to legacy ratings',
        'counts': {'planned': len(cases), 'annotated': len(annotated), 'blank': len(cases)-len(annotated)},
        'preference_counts': dict(Counter(raw['annotations'][k].get('preference') for k in annotated)),
        'P024_preserved': raw['annotations']['P024'], 'cases': rows,
        'independent_answers': 0, 'plausibility_answers': 0,
        'reason_scope': 'Original free text preserved verbatim, not converted into invented severity or defect labels.'})
    with (ROOT / 'data/human_batch_01/case_inventory.csv').open('w') as out:
        writer = csv.DictWriter(out, fieldnames=['id','split','objective','source_scene','annotated','preference'])
        writer.writeheader()
        writer.writerows({k: row[k] for k in writer.fieldnames} for row in rows)
    print('Imported', len(annotated), 'real answers;', len(cases)-len(annotated), 'blank cases remain blank.')


if __name__ == '__main__':
    main()
