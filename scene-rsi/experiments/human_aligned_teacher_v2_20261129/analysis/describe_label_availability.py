"""Report original field availability without inventing labels from prose."""
from reviews import ROOT,read,write

def main():
    sets={'first_development':read(ROOT/'data/originals/batch01.json')['annotations'],
          'second_development':read(ROOT/'private/development_annotations.json')}
    # Independent answers may only be opened for final comparison, after freeze.
    if (ROOT/'configs/final_teacher_freeze.json').exists():sets['independent']=read(ROOT/'private/sealed_independent_annotations.json')
    rows={}
    for name,annotations in sets.items():
        defects=[d for a in annotations.values() for d in a.get('defects',[]) if isinstance(d,dict)]
        rows[name]={'original_annotation_count':len(annotations),'structured_defect_entries':len(defects),
            'defects_with_object':sum(bool(d.get('object')) for d in defects),'defects_with_relation':sum(bool(d.get('relation')) for d in defects),
            'defects_with_region':sum(bool(d.get('region')) for d in defects),'defects_with_description':sum(bool(d.get('description')) for d in defects),
            'defects_with_explicit_severity':sum(bool(d.get('severity')) for d in defects),
            'defects_with_explicit_numeric_priority':sum(d.get('priority') is not None for d in defects),
            'case_next_priority_nonempty':sum(bool(a.get('next_priority')) for a in annotations.values()),
            'cases_with_transition_effects':sum(bool(a.get('transition_effects')) for a in annotations.values()),
            'formal_plausibility_annotations':0,'derived_semantic_labels_are_human_truth':False}
    write(ROOT/'analysis/label_field_availability.json',rows);print(rows)

if __name__=='__main__':main()
