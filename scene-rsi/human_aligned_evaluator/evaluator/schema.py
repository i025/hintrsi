"""Versioned structural and actual-evidence validation."""
import json
from pathlib import Path
import jsonschema

VERSION='human-aligned-evaluator-feedback-v1'
DEFECT={'type':'object','additionalProperties':False,'required':['id','object_ids','object_description','relation','problem','expected_state','severity','priority','importance_reason','confidence','visibility_scope','evidence_ids','possible_causes','uncertainty'],
 'properties':{'id':{'type':'string','minLength':1},'object_ids':{'type':'array','items':{'type':'string'},'uniqueItems':True},
 'object_description':{'type':'string'},'relation':{'type':['string','null']},'problem':{'type':'string','minLength':1},
 'expected_state':{'type':['string','null']},'severity':{'enum':['high','medium','low','unknown']},
 'priority':{'anyOf':[{'type':'integer','minimum':1},{'type':'null'}]},'importance_reason':{'type':'string'},
 'confidence':{'type':'number','minimum':0,'maximum':1},'visibility_scope':{'enum':['main_view','inspection_view','technical_only']},
 'evidence_ids':{'type':'array','minItems':1,'items':{'type':'string'},'uniqueItems':True},
 'possible_causes':{'type':'array','items':{'type':'object','additionalProperties':False,'required':['description','status','evidence_ids'],
    'properties':{'description':{'type':'string'},'status':{'enum':['hypothesis','verified']},'evidence_ids':{'type':'array','items':{'type':'string'}}}}},
 'uncertainty':{'type':'string'}}}
SCHEMA={'$schema':'https://json-schema.org/draft/2020-12/schema','type':'object','additionalProperties':False,
 'required':['schema_version','evaluation_id','status','evaluator_version','capability_version','main_defects','additional_observations','technical_findings','coverage','uncertainties'],
 'properties':{'schema_version':{'const':VERSION},'evaluation_id':{'type':'string'},'status':{'enum':['complete','partial','failed']},
 'evaluator_version':{'type':'string'},'capability_version':{'type':'string'},
 'main_defects':{'type':'array','items':DEFECT},'additional_observations':{'type':'array','items':DEFECT},'technical_findings':{'type':'array','items':DEFECT},
 'coverage':{'type':'object','additionalProperties':False,'required':['checked','not_checked'],'properties':{'checked':{'type':'array','items':{'type':'string'}},'not_checked':{'type':'array','items':{'type':'string'}}}},
 'uncertainties':{'type':'array','items':{'type':'string'}}}}

def validate(value,evidence,root,objects=None):
    errors=[e.json_path+': '+e.message for e in jsonschema.Draft202012Validator(SCHEMA).iter_errors(value)]
    if errors:return errors
    index={e['id']:e for e in evidence};seen=set()
    for key in ['main_defects','additional_observations','technical_findings']:
        for d in value[key]:
            if d['id'] in seen:errors.append('Duplicate defect id '+d['id'])
            seen.add(d['id'])
            if objects is not None and set(d['object_ids'])-set(objects):errors.append('Unknown object ID in '+d['id'])
            for ident in d['evidence_ids']+[x for c in d['possible_causes'] for x in c['evidence_ids']]:
                if ident not in index:errors.append('Nonexistent evidence id '+ident);continue
                for f in index[ident].get('files',[]):
                    p=Path(root)/f
                    if not p.is_file():errors.append('Missing evidence file '+f)
            if key=='main_defects' and d['visibility_scope']=='technical_only':errors.append('Technical-only finding belongs in technical_findings: '+d['id'])
            if d['visibility_scope']=='inspection_view' and not any(index.get(e,{}).get('diagnostic_image') for e in d['evidence_ids']):errors.append('Inspection claim without actual diagnostic image: '+d['id'])
    return errors

def empty(evaluation_id,capability_version,status,reason):
    return {'schema_version':VERSION,'evaluation_id':evaluation_id,'status':status,'evaluator_version':'0.1.0','capability_version':capability_version,
        'main_defects':[],'additional_observations':[],'technical_findings':[],
        'coverage':{'checked':[],'not_checked':['Evaluation did not complete; empty defects are not evidence of a good scene.']},'uncertainties':[reason]}
