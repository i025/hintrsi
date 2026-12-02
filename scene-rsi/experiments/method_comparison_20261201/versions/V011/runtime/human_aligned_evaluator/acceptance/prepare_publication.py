"""Explicit source/J/schema/aggregate allowlist; never publish scene or human data."""
import ast
import re
from pathlib import Path
import shutil
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evaluator.environment import ROOT
from evaluator.tools import write

def main():
    target=ROOT/'publication/scene-rsi/human_aligned_evaluator';target.mkdir(parents=True,exist_ok=True)
    for folder in ['evaluator','runtime_source','capabilities','schemas']:
        shutil.copytree(ROOT/folder,target/folder,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    for name in ['README.md','INTEGRATION.md','requirements.txt','evaluate_scene.py']:
        shutil.copyfile(ROOT/name,target/name)
    for p in (ROOT/'acceptance').glob('*.py'):
        destination=target/'acceptance'/p.name;destination.parent.mkdir(exist_ok=True);shutil.copyfile(p,destination)
    for name in ['default.json','runtime_versions.json','development.json']:
        destination=target/'configs'/name;destination.parent.mkdir(exist_ok=True);shutil.copyfile(ROOT/'configs'/name,destination)
    destination=target/'acceptance/public_acceptance_summary.json';shutil.copyfile(ROOT/'acceptance/public_acceptance_summary.json',destination)
    shutil.copyfile(ROOT/'acceptance/tool_test_02/results.json',target/'acceptance/tool_test_results.json')
    shutil.copyfile(ROOT/'PUBLIC_ACCEPTANCE_REPORT.md',target/'ACCEPTANCE_REPORT.md')
    (target/'.gitignore').write_text('private/\nacceptance/e2e/\nacceptance/tool_test*/\nacceptance/resource_summary.json\n*.blend\n*.png\n*.jpg\n*.zip\n__pycache__/\nREADY_FOR_INTEGRATION.json\nNOT_READY.json\n')
    flags=[]
    patterns=[r'sk-[A-Za-z0-9_-]{20,}',r'gh[pousr]_[A-Za-z0-9]{20,}',r'github_pat_[A-Za-z0-9_]{20,}',r'-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----']
    for p in target.rglob('*'):
        if not p.is_file():continue
        text=p.read_text()
        if p.suffix=='.py':ast.parse(text,filename=str(p))
        if any(re.search(pattern,text) for pattern in patterns):flags.append(str(p.relative_to(target)))
        if p.suffix.lower() in ['.png','.jpg','.blend','.zip']:flags.append(str(p.relative_to(target)))
    assert not flags
    write(ROOT/'private/publication_review.json',{'public_files':sum(p.is_file() for p in target.rglob('*')),'credential_or_private_media_flags':flags,
        'human_labels_or_private_mapping_published':False,'full_model_trajectories_published':False,'actual_signal_remains_local_for_current_version':True})
    print('Public source allowlist prepared; files',sum(p.is_file() for p in target.rglob('*')),'private media/credential flags',flags)

if __name__=='__main__':main()
