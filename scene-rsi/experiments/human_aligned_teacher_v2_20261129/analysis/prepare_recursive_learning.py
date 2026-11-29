"""Give the next learner the actual retained parent and measured development evidence."""
import argparse
import shutil
from reviews import ROOT,read,write,addition,find_review,score,regression,artifact

def main():
    p=argparse.ArgumentParser();p.add_argument('--round',type=int,required=True);p.add_argument('--previous',required=True);a=p.parse_args()
    prior=read(ROOT/'analysis/selection'/('round_'+a.previous+'.json'));parent=prior['retained'];condition='R'+str(a.round)
    seed=ROOT/'learning/seeds'/condition;assert not seed.exists(),'Preserve recursive inputs.'
    shutil.copytree(ROOT/'learning/seeds/C_R1',seed)
    learning_input=read(seed/'learning_input.json');learning_input.update(condition=condition,recursive_parent=parent,recursive_round=a.round)
    write(seed/'learning_input.json',learning_input)
    (seed/'parent_teacher.md').write_text(addition(parent))
    # No reserved-check images or per-case labels copied. Development intervention facts may be investigated.
    mechanism=[x for x in read(ROOT/'private/mechanism_truth.json') if x['purpose']=='development']
    shutil.copytree(ROOT/'mechanisms/states/office',seed/'mechanism_states/office')
    shutil.copytree(ROOT/'mechanisms/blind_inputs',seed/'_temporary_mechanism_images',ignore=shutil.ignore_patterns('MC*'))
    (seed/'_temporary_mechanism_images').rename(seed/'mechanism_images')
    write(seed/'development_mechanism_facts.json',mechanism)
    dev_reviews={c['id']:{'blind':find_review(parent,c['id'])[0],'progress':find_review(parent,c['id'],'progress')[0]} for c in read(ROOT/'configs/development_cases.json')}
    write(seed/'parent_development_outputs.json',dev_reviews)
    write(seed/'parent_regression_outputs.json',{r['id']:artifact(r['source'],'pair_review.json') if r.get('source') else None for r in regression(parent)})
    previous_name='R'+str(a.round-1)
    previous=ROOT/'learning/runs'/previous_name/'workspace'
    if previous.exists():
        evidence=seed/'previous_proposal';evidence.mkdir()
        for name in ['research.json','evidence.json']:
            if (previous/name).exists():shutil.copyfile(previous/name,evidence/name)
        for name in ['candidate','research_experiment']:
            if (previous/name).exists():shutil.copytree(previous/name,evidence/name)
        write(evidence/'selection_context.json',{'previous_proposal':previous_name,'actual_retained_parent':parent,'previous_candidate_is_parent':previous_name==parent,
            'measured_candidates':[{'condition':x['condition'],'vector':x['vector'],'eligible':x['eligible']} for x in prior['candidates']]})
        write(evidence/'actual_development_outputs.json',{
            'second_batch':{c['id']:{'blind':find_review(previous_name,c['id'])[0],'progress':find_review(previous_name,c['id'],'progress')[0]} for c in read(ROOT/'configs/development_cases.json')},
            'first_batch':{r['id']:artifact(r['source'],'pair_review.json') if r.get('source') else None for r in regression(previous_name)}})
    # Full selection contains only development labels, but reserve per-check prediction details from learner.
    measured=score(parent)
    parent_vector=[measured['regression']['correct'],measured['paired_correct'],measured['mechanisms']['check']['scene_correct'],measured['mechanisms']['check']['scene_answered']]
    feedback={'actual_retained_parent':parent,'parent_vector':parent_vector,'decision':prior['reason'],
        'prior_candidates':[{'condition':x['condition'],'vector':x['vector'],'eligible':x['eligible'],'artifact_valid':x['artifact_valid']} for x in prior['candidates']],
        'available_inference_mode':'Core fixed image-only; code/state assistance is a separate mode.',
        'human_feedback':'Same genuine22 development records in learning_input.json; no new synthetic human answers.',
        'mechanism_scope':'MD office interventions are researcher-defined technical constraints, not human preferences. Reserved MC images/labels withheld; aggregate gate results are selection evidence, not a new human holdout.'}
    write(seed/'recursive_feedback.json',feedback)
    (seed/'information_condition.txt').write_text('Recursive combined-development condition with actual retained parent '+parent+'. Reference/candidate images, genuine human feedback, actual Student code/states/actions, real parent failures and office development mechanism interventions. No independent human labels or reserved mechanism images supplied.')
    extra='''This is recursive round __ROUND__. Read /app/parent_teacher.md, /app/parent_development_outputs.json and /app/recursive_feedback.json. These are the actual retained Teacher and actual measurements, not a hypothetical improvement. Research whether anything should change. Development mechanism states/images/facts are available for real experiments; they are technical intervention records, not human aesthetic answers. Do not require a camera-specific improvement if your investigation finds another gap. Explicitly preserve, modify, replace or reject actual parent capabilities based on evidence. A rejected earlier proposal is not the retained parent. It is valid to propose no_change. Initial source learners performed qualitative image/code inspection without executing a new technical experiment. In this recursive round, independently design and actually execute at least one falsifiable local technical experiment with the supplied Python/Blender tools; choose its question and method yourself. Save commands, real outputs, interpretation, counterevidence and whether it supports changing the parent. Reading feedback or writing an unexecuted tool alone does not fulfill this experiment requirement.\n'''.replace('__ROUND__',str(a.round))
    extra+='Read /app/parent_regression_outputs.json for actual retained-parent first-batch outputs. If /app/previous_proposal exists, it contains the previous actual research, executable experiment records and proposal, clearly labeled as retained or rejected. Reuse completed evidence rather than repeating the same experiment for appearance; choose a falsifiable follow-up or necessary verification yourself. A rejected proposal is evidence, not the parent.\n'
    prompt=ROOT/'prompts'/('learner-'+condition+'.txt');prompt.write_text(extra+(ROOT/'prompts/teacher_learner.txt').read_text().replace('__CONDITION__',(seed/'information_condition.txt').read_text()).replace('All source conditions start from T0 (no inherited V1 skill)','Initial source conditions started from T0; this recursive round starts from its actual retained parent'))
    config=ROOT/'configs/sessions'/('learner-'+condition+'.json')
    write(config,{'role':'teacher_learner','condition':condition,'tools':['Bash','Read','Write','Edit','Glob','Grep'],'initial_images':[], 'primary_image_name':'bootstrap_student_render.png','hint_enabled':False,'persistent_capability_enabled':False})
    write(ROOT/'configs/jobs'/('learning_'+condition+'.json'),[{'id':'learner-'+condition,'condition':condition,'directory':str(ROOT/'learning/runs'/condition),'image':str(ROOT/'data/blind_images/Q001/A.png'),'seed':str(seed),'prompt':str(prompt),'session_config':str(config),'seconds':1200,'calls':48}])
    print('Prepared actual recursive round',a.round,'retained parent',parent)

if __name__=='__main__':main()
