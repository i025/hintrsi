"""Local retrospective analysis only: no model client, subprocess or network."""
import csv
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
V1=ROOT.parents[1]/'2026-11-29/scene-human-alignment'
V2=V1.with_name('scene-human-alignment-v2')
CONDITIONS=['T0','T1','T2','T3','A_R1','B_R1','C_R1','R2','FINAL_V2']

def read(p,default=None):
    p=Path(p)
    return json.loads(p.read_text()) if p.exists() else default

def write(p,value):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')

def table(p,rows):
    if not rows:return
    fields=list(dict.fromkeys(k for r in rows for k in r))
    with Path(p).open('w') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        w.writerows({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v for k,v in r.items()} for r in rows)

def strings(value):
    if isinstance(value,str):yield value
    elif isinstance(value,dict):
        for v in value.values():yield from strings(v)
    elif isinstance(value,list):
        for v in value:yield from strings(v)

def quoted(quote,value):
    return isinstance(quote,str) and bool(quote) and any(quote in s for s in strings(value))
