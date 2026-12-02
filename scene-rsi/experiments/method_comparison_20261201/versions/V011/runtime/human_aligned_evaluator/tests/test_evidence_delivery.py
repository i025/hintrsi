"""Offline checks of tool failures and evidence actually in model requests."""
import base64
import json
import tempfile
import unittest
from pathlib import Path
from evaluator.runner import coverage_issues, model_identifiers, model_library_view
from evaluator.schema import delivery_evidence, empty, validate


class EvidenceDelivery(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        folder=self.root/'evidence/E0001';folder.mkdir(parents=True)
        (folder/'result.json').write_text('{}');(folder/'render.png').write_bytes(b'png-test')
        self.item={'id':'E0001','kind':'render_view','status':'ok','diagnostic_image':True,
                   'files':['evidence/E0001/result.json','evidence/E0001/render.png'],
                   'result':{'status':'ok','evidence_id':'E0001'}}
        self.payload={'evidence_id':'E0001','status':'ok','result':self.item['result']}
        self.text={'type':'text','text':json.dumps(self.payload)}
        self.image={'type':'image_url','image_url':{'url':'data:image/png;base64,'+base64.b64encode(b'png-test').decode()}}
        self.ref={'id':'REF','files':[]};self.base={'id':'BASE','files':[]}
        self.responses=[{'request_id':'R1','response':{'choices':[{}]}}]
    def tearDown(self):self.tmp.cleanup()
    def deliver(self,tool_content=None,responses=None):
        parts=[{'type':'text','text':'Reference image (REF)'},self.image,{'type':'text','text':'Current Student normal-view baseline (BASE)'},self.image]
        messages=[{'role':'user','content':parts},{'role':'tool','content':tool_content if tool_content is not None else [self.text,self.image]}]
        evidence=[self.ref,self.base,self.item]
        delivery_evidence([{'request_id':'R1','request':{'messages':messages}}],self.responses if responses is None else responses,evidence,self.root)
        return evidence
    def feedback(self):
        result=empty('test','J','complete','')
        result['main_defects']=[{'id':'D1','object_ids':[],'object_description':'','relation':None,'problem':'example',
             'expected_state':None,'severity':'unknown','priority':None,'importance_reason':'','confidence':0.5,
             'visibility_scope':'inspection_view','evidence_ids':['E0001'],'possible_causes':[],'uncertainty':''}]
        return result
    def test_blind_labels_hide_run_and_library_version(self):
        manifest={'capability_version':'private-version','status':'provisional'}
        self.assertEqual(model_identifiers({'blind_capability_version':True},'condition-H-task',manifest),('evaluation','evaluation-capability','fixed'))
        self.assertEqual(model_identifiers({},'condition-H-task',manifest),('condition-H-task','private-version','provisional'))
    def test_blind_library_hides_manifest_metadata_preserving_snapshot_and_entries(self):
        snapshot=self.root/'snapshot';snapshot.mkdir()
        manifest={'capability_version':'J0-0.1','status':'provisional','source_type':['baseline'],
                  'source_versions':['private-research-version'],'entries':['neutral.md']}
        (snapshot/'manifest.json').write_text(json.dumps(manifest))
        (snapshot/'neutral.md').write_text('unaltered content')
        result=model_library_view(snapshot,self.root/'visible',True)
        self.assertEqual(json.loads((result/'manifest.json').read_text()),{'capability_version':'evaluation-capability','status':'fixed'})
        self.assertEqual((result/'neutral.md').read_text(),'unaltered content')
        self.assertEqual(json.loads((snapshot/'manifest.json').read_text()),manifest)
        self.assertEqual(model_library_view(snapshot,self.root/'not-created',False),snapshot)
    def test_actual_message_and_image(self):
        index=self.deliver();self.assertTrue(self.item['delivered']);self.assertTrue(self.item['image_delivered'])
        self.assertFalse(validate(self.feedback(),index,self.root))
    def test_missing_image_rejects_claim(self):
        index=self.deliver([self.text]);self.assertTrue(self.item['delivered']);self.assertFalse(self.item['image_delivered'])
        self.assertTrue(any('image not in answered' in x for x in validate(self.feedback(),index,self.root)))
    def test_unanswered_request_is_not_delivery(self):
        index=self.deliver(responses=[]);self.assertFalse(self.item['delivered'])
        self.assertTrue(any('not in answered' in x for x in validate(self.feedback(),index,self.root)))
    def test_other_result_cannot_borrow_image_or_id(self):
        bad=dict(self.payload,result={'evidence_id':'E0002','status':'ok'})
        index=self.deliver([{'type':'text','text':json.dumps(bad)},self.image])
        self.assertFalse(self.item['delivered']);self.assertTrue(validate(self.feedback(),index,self.root))
    def test_image_must_match_actual_evidence(self):
        other={'type':'image_url','image_url':{'url':'data:image/png;base64,'+base64.b64encode(b'other').decode()}}
        index=self.deliver([self.text,other]);self.assertFalse(self.item['image_delivered']);self.assertTrue(validate(self.feedback(),index,self.root))
    def test_failed_evidence_is_not_support(self):
        index=self.deliver();self.item['status']='failed'
        self.assertTrue(any('Unsuccessful evidence' in x for x in validate(self.feedback(),index,self.root)))
    def test_unreferenced_failure_keeps_results_partial(self):
        index=self.deliver();index.append({'id':'E2','kind':'inspect_scene','status':'ok','delivered':True})
        for status in ('failed','partial','timeout','budget_exhausted'):
            self.assertTrue(any(status in x for x in coverage_issues([{'id':'E3','status':status}],index,True)))
        self.assertTrue(any('Trusted' in x for x in coverage_issues([],index,False)))
    def test_real_e003_recorded_model_delivery(self):
        runtime=Path('/srv/lab-disks/disk2/users/xymo/Documents/Codex/2026-11-30/human-aligned-evaluator/acceptance/e2e/E003/runtime')
        if not runtime.exists():self.skipTest('real historical acceptance unavailable')
        lines=lambda p:[json.loads(s) for s in p.read_text().splitlines() if s.strip()]
        records=lines(runtime/'workspace/tool_trace.jsonl')
        index=[{'id':'REF'},{'id':'BASE'}]+[{'id':r['id'],'kind':r['operation'],'status':r['status'],
            'diagnostic_image':r['diagnostic_image'],'files':r['files'],'result':r['result']} for r in records]
        delivery_evidence(lines(runtime/'bridge/model_requests.jsonl'),lines(runtime/'bridge/model_responses.jsonl'),index,runtime/'workspace')
        self.assertTrue(all(e['delivered'] for e in index))
        self.assertTrue(all(e['image_delivered'] for e in index if e.get('diagnostic_image') or e['id'] in ('REF','BASE')))

if __name__=='__main__':unittest.main()
