"""Apply explicit researcher reading, preserving unknowns and exact actual targets."""
from collections import Counter
from common import ROOT,CONDITIONS,read,write,table

def main():
    rules=read(ROOT/'private/camera_target_curation.json');assignment={}
    for kind,ids in rules.items():
        if kind=='provenance':continue
        for ident in ids:
            assert ident not in assignment
            assignment[ident]=kind
    records=read(ROOT/'private/camera_attention_case_audit.json')
    hits={r['output_id'] for r in records if r['next_target_camera_term']}
    assert hits==set(assignment),(sorted(hits-set(assignment)),sorted(set(assignment)-hits))
    for row in records:
        row['researcher_next_target_classification']=assignment.get(row['output_id'],'no_explicit_screen_term; not a confirmed absence of camera attention')
        row['classification_is_human_truth']=False
    write(ROOT/'private/camera_target_semantic_audit.json',records)
    summary=[]
    for c in CONDITIONS:
        for batch in [1,2]:
            sub=[r for r in records if r['condition']==c and r['case'].startswith('P' if batch==1 else 'Q')]
            count=Counter(r['researcher_next_target_classification'] for r in sub)
            summary.append({'condition':c,'batch':batch,'actual_case_outputs':len(sub),
                'explicit_camera_first_repair':count['camera_first_repair'],'joint_camera_and_scene_first_repair':count['joint_first_repair'],
                'explicit_camera_first_diagnostic_test':count['camera_first_diagnostic_test'],
                'diagnostic_cause_check_not_first_camera_repair':count['diagnostic_cause_check_not_first_camera_repair'],
                'secondary_or_verification_view':count['secondary_or_verification_view'],
                'camera_word_is_object_orientation_target':count['camera_word_is_object_orientation_target'],
                'ambiguous':count['ambiguous_camera_vs_object_framing'],
                'human_confirmed':False,'researcher_judgment':True,'excess_camera_attention_confirmed':None})
    write(ROOT/'results/researcher_camera_target_summary.json',summary);table(ROOT/'results/researcher_camera_target_summary.csv',summary)
    print('Accounted for',len(hits),'literal hits with explicit researcher reading; no attention ground truth created.')

if __name__=='__main__':main()
