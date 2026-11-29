"""Deblind only completed post-hoc machine diagnoses; human validation stays pending."""
import csv
from collections import Counter,defaultdict
from reviews import ROOT,read,write,selected

def main():
    mapping={x['id']:x for x in read(ROOT/'private/pilot_progress_condition_mapping.json')};rows=[]
    for job in read(ROOT/'configs/jobs/pilot_progress_reviews.json'):
        source=selected(job)/'workspace/progress_review.json';result=read(source);identity=mapping[job['case']]
        rows.append({'id':job['case'],'scene':identity['scene'],'condition':identity['condition'],'scope':'blindness_supplement' if identity['scene']=='D03' else 'primary',
            'valid_output':result is not None,'substantive_scene_progress':result.get('substantive_scene_progress') if result else None,
            'presentation_change':result.get('presentation_change') if result else None,'fixed_count':len(result.get('fixed',[])) if result else None,
            'worsened_count':len(result.get('worsened',[])) if result else None,'introduced_count':len(result.get('introduced',[])) if result else None,
            'reason':result.get('reason') if result else None,'next_priority':result.get('next_priority') if result else None,'actual_review':str(source),
            'student_delivered_final_image':identity['actual_final_available'],'human_confirmed':False,
            'interpretation':'Fresh condition-masked original T0 image-only diagnosis; same foundation model as Student, not independent human truth or a promotion criterion.'})
    write(ROOT/'analysis/pilot_machine_progress.json',rows)
    with (ROOT/'analysis/pilot_machine_progress.csv').open('w') as file:
        writer=csv.DictWriter(file,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    totals={}
    for condition in ['S0','S1','S2','S3']:
        selected_rows=[x for x in rows if x['condition']==condition]
        totals[condition]={'planned':len(selected_rows),'valid':sum(x['valid_output'] for x in selected_rows),
            'scene_progress_machine_categories':dict(Counter(x['substantive_scene_progress'] for x in selected_rows if x['valid_output'])),
            'presentation_machine_categories':dict(Counter(x['presentation_change'] for x in selected_rows if x['valid_output'])),
            'human_confirmed':False}
    write(ROOT/'analysis/pilot_machine_progress_aggregate.json',totals);print(totals)

if __name__=='__main__':main()
