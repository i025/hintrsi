"""Optional real executable check; never invent an executable for a text-only candidate."""
import argparse
import shutil
from reviews import ROOT,read,write

PROMPT='''You verify the executable functionality of an already frozen Teacher candidate, not human aesthetics and not preference alignment. Read /capability/teacher.md and the actual candidate documentation/code. Tools are mounted read-only: do not alter or repair them. Supplied images and editable scenes are development mechanism examples, not human preference truth. Inspect the candidate's actual claims and prerequisites, independently choose suitable inputs, execute its claimed entrypoint when possible, and compare observed outputs to its stated function. The technical intervention record in /app/mechanism_facts.json may be used to check scene-state claims, but is not an aesthetic label. Report failure, missing dependencies or non-assessability honestly. Do not write new Teacher rules or a replacement implementation.
Write /app/function_check.json with status:verified|partial|failed|not_assessable, executable_files:[], actual_commands:[], input_paths:[], output_paths:[], observed_results:[], claim_checks:[{claim,status,evidence,limitations}], limitations:[]. A written file or a model assertion alone does not verify execution. Use the existing local SDK tools and CPU Blender only; no other models, downloads or human answers are available.'''

def main():
    p=argparse.ArgumentParser();p.add_argument('condition');a=p.parse_args();candidate=read(ROOT/'configs/candidates'/(a.condition+'.json'));jobs=[]
    if candidate.get('executable_files'):
        seed=ROOT/'functional/seeds'/a.condition;seed.mkdir(parents=True)
        shutil.copytree(ROOT/'mechanisms/states/office',seed/'states')
        shutil.copytree(ROOT/'mechanisms/blind_inputs/MD01',seed/'images')
        write(seed/'mechanism_facts.json',[x for x in read(ROOT/'private/mechanism_truth.json') if x['purpose']=='development'])
        prompt=ROOT/'prompts'/('functional-'+a.condition+'.txt');prompt.write_text(PROMPT)
        config=ROOT/'configs/sessions'/('functional-'+a.condition+'.json')
        write(config,{'role':'functional_verifier','condition':a.condition,'tools':['Bash','Read','Write','Edit','Glob','Grep'],'initial_images':[],
            'readonly_mounts':[{'source':candidate['artifact_directory'],'target':'/capability'}],'hint_enabled':False,'persistent_capability_enabled':False})
        jobs.append({'id':'functional-'+a.condition,'condition':a.condition,'mode':'functional','split':'mechanism','directory':str(ROOT/'functional/runs'/a.condition),
            'seed':str(seed),'image':str(seed/'images/reference.png'),'prompt':str(prompt),'session_config':str(config),'seconds':300,'calls':16})
    write(ROOT/'configs/jobs'/('functional_'+a.condition+'.json'),jobs);print('Executable verification jobs',len(jobs))

if __name__=='__main__':main()
