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
                item=index[ident]
                if item.get('status','ok')!='ok':errors.append('Unsuccessful evidence '+ident)
                if item.get('delivered') is False:errors.append('Evidence not in answered model request '+ident)
                if item.get('diagnostic_image') and item.get('image_delivered') is False:errors.append('Evidence image not in answered model request '+ident)
                for f in item.get('files',[]):
                    p=Path(root)/f
                    if not p.is_file():errors.append('Missing evidence file '+f)
            if key=='main_defects' and d['visibility_scope']=='technical_only':errors.append('Technical-only finding belongs in technical_findings: '+d['id'])
            if d['visibility_scope']=='inspection_view' and not any(index.get(e,{}).get('diagnostic_image') for e in d['evidence_ids']):errors.append('Inspection claim without actual diagnostic image: '+d['id'])
    return errors

def empty(evaluation_id,capability_version,status,reason):
    return {'schema_version':VERSION,'evaluation_id':evaluation_id,'status':status,'evaluator_version':'0.1.0','capability_version':capability_version,
        'main_defects':[],'additional_observations':[],'technical_findings':[],
        'coverage':{'checked':[],'not_checked':['Evaluation did not complete; empty defects are not evidence of a good scene.']},'uncertainties':[reason]}


def delivery_evidence(requests, responses, evidence, root):
    """Mark evidence present in a model request that received a response.

    This proves the recorded request contained the evidence; it cannot establish
    that a model interpreted it correctly. Initial images may be transcoded by
    the SDK, so their association relies on the adjacent fixed image labels.
    """
    import base64

    answered={r.get('request_id') for r in responses if r.get('request_id') and r.get('response',{}).get('choices')}
    index={item['id']:item for item in evidence}
    for item in evidence:
        item['delivered']=False
        if item.get('diagnostic_image') or item['id'] in ('REF','BASE'):
            item['image_delivered']=False
    for request in requests:
        if request.get('request_id') not in answered:continue
        for message in request.get('request',{}).get('messages',[]):
            content=message.get('content',[])
            if isinstance(content,str):content=[{'type':'text','text':content}]
            if not isinstance(content,list):continue
            if message.get('role')=='user':
                for n,part in enumerate(content[:-1]):
                    if not isinstance(part,dict):continue
                    label=part.get('text','')
                    ident='REF' if label=='Reference image (REF)' else 'BASE' if label=='Current Student normal-view baseline (BASE)' else None
                    next_part=content[n+1]
                    if ident in index and isinstance(next_part,dict) and next_part.get('type')=='image_url':
                        url=next_part.get('image_url',{}).get('url','')
                        if url.startswith('data:image/') and ';base64,' in url:
                            try:data=base64.b64decode(url.split(',',1)[1],validate=True)
                            except (ValueError,TypeError):continue
                            if data:
                                index[ident]['delivered']=True;index[ident]['image_delivered']=True
            if message.get('role')!='tool':continue
            payload=None
            for part in content:
                if not isinstance(part,dict) or part.get('type')!='text':continue
                try:value=json.loads(part.get('text',''))
                except (ValueError,TypeError):continue
                if isinstance(value,dict) and 'evidence_id' in value:payload=value;break
            if not payload:continue
            item=index.get(payload['evidence_id'])
            if not item or payload.get('status')!=item.get('status') or payload.get('result')!=item.get('result'):continue
            item['delivered']=True
            if item.get('diagnostic_image'):
                image_files=[Path(root)/f for f in item.get('files',[]) if f.endswith('/render.png')]
                for part in content:
                    if not isinstance(part,dict) or part.get('type')!='image_url':continue
                    url=part.get('image_url',{}).get('url','')
                    if not url.startswith('data:image/') or ';base64,' not in url:continue
                    try:data=base64.b64decode(url.split(',',1)[1],validate=True)
                    except (ValueError,TypeError):continue
                    if any(p.is_file() and p.read_bytes()==data for p in image_files):item['image_delivered']=True
    return evidence
