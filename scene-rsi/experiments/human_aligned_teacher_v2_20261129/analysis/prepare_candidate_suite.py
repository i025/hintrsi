"""Compose the same development/regression/mechanism budget for actual candidates."""
import argparse
import subprocess
from reviews import ROOT,read,write
PYTHON='/srv/lab-disks/disk2/users/xymo/hint-baseline-run/env/bin/python'

def main():
    p=argparse.ArgumentParser();p.add_argument('--conditions',required=True);p.add_argument('--name',required=True);a=p.parse_args()
    cmds=[['analysis/prepare_evaluations.py','--conditions',a.conditions,'--list-name',a.name+'_development','--include-progress'],
          ['analysis/prepare_checks.py','--conditions',a.conditions,'--name',a.name+'_checks','--regression','--mechanisms']]
    for cmd in cmds:subprocess.run([PYTHON,*cmd],cwd=ROOT,check=True)
    write(ROOT/'configs/jobs'/(a.name+'.json'),read(ROOT/'configs/jobs'/(a.name+'_development.json'))+read(ROOT/'configs/jobs'/(a.name+'_checks.json')))
    print('Combined equal-budget candidate suite',a.name)

if __name__=='__main__':main()
