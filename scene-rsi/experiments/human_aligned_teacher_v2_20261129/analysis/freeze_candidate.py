"""Freeze actual learner output without changing its evaluation knowledge."""
import argparse
import re
import shutil
from datetime import datetime,timezone
from pathlib import Path
from reviews import ROOT,read,write

def main():
    p=argparse.ArgumentParser();p.add_argument('condition');a=p.parse_args();name=a.condition
    workspace=ROOT/'learning/runs'/name/'workspace';source=workspace/'candidate';target=ROOT/'teachers'/name
    assert not target.exists(),'Never overwrite a frozen candidate.'
    proposal=read(source/'candidate.json',{});instruction=source/'teacher.md'
    issues=[]
    if not instruction.exists():issues.append('Missing operational teacher.md.')
    text=instruction.read_text() if instruction.exists() else ''
    words=len(text.split())
    if words>1600:issues.append('Operational instruction exceeds common1600word ceiling.')
    for file in source.rglob('*'):
        if file.suffix in ['.md','.txt','.py','.json']:
            content=file.read_text()
            if re.search(r'\b(?:P\d{3}|Q\d{3}|M[DC]\d{2}|office_s\d+|bedroom_s\d+)\b',content):issues.append('Case/source identifier in runtime artifact: '+file.name)
    if not proposal:issues.append('Missing candidate.json.')
    shutil.copytree(source,target)
    config={'condition':name,'artifact_directory':str(target),'instruction_path':str(target/'teacher.md'),
        'executable_files':proposal.get('executable_files',[]),'entrypoint_words':words,'proposal':proposal,
        'artifact_present':instruction.exists(),'audit_issues':issues,'frozen_at_utc':datetime.now(timezone.utc).isoformat(),
        'learning_workspace':str(workspace),'root_changed_operational_content':False,'independent_answers_used':False}
    write(ROOT/'configs/candidates'/(name+'.json'),config)
    print(name,'frozen; words',words,'audit issues',issues,'executables',config['executable_files'])

if __name__=='__main__':main()
