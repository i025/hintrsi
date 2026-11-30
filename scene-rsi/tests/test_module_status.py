"""Offline status contracts; synthetic outputs are not research findings."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'tests'),str(ROOT/'harness'),str(ROOT/'analysis')]
from run_rsi import module_outcome
from rsi_fixture import OfflineController, configuration
from run_capability_acquisition import write
from rsi_evidence import read
import run_rsi

COMPLETE = {'status': 'completed', 'sdk_status': 'completed', 'exit_code': 0}


class StatusContracts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='module-status-')
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'research.json'

    def classify(self, record, role='ctcd'):
        write(self.path, record)
        return module_outcome(role, self.path)

    def record(self, output, session=COMPLETE, **extra):
        return dict(status='collected', output=output, output_status='available',
                    session_state=copy.deepcopy(session), execution_error=None, **extra)

    def test_incomplete_ctcd_is_partial_without_modifying_output(self):
        record = self.record({'hypotheses': [{'id': 'ENGINEERING_FIXTURE'}]},
            {'status': 'incomplete', 'sdk_status': 'incomplete', 'exit_code': 0})
        write(self.path, record)
        original = self.path.read_bytes()
        result = module_outcome('ctcd', self.path)
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['output_status'], 'available')
        self.assertEqual(result['sdk_status'], 'incomplete')
        self.assertEqual(self.path.read_bytes(), original)

    def test_explicit_incomplete_overrides_success_and_insufficient_claims(self):
        for state in [{'status':'incomplete','sdk_status':'incomplete','exit_code':0},
                      {'status':'completed','sdk_status':'failed','exit_code':0},
                      {'status':'engineering_failure','sdk_status':'completed','exit_code':0},
                      {'status':'completed','sdk_status':'completed','exit_code':1}]:
            for output in [{'hypotheses':[{'id':'ENGINEERING_FIXTURE'}]},
                           {'status':'insufficient_evidence','hypotheses':[]}]:
                with self.subTest(state=state, output=output):
                    self.assertEqual(self.classify(self.record(output,state))['status'],'partial')

    def test_execution_exception_or_uncollected_result_is_partial(self):
        record=self.record({'hypotheses':[{}]})
        record['execution_error']={'type':'fixture','message':'fixture'}
        self.assertEqual(self.classify(record)['status'],'partial')
        record=self.record({'hypotheses':[{}]})
        record['status']='started'
        self.assertEqual(self.classify(record)['status'],'partial')

    def test_session_absent_or_unconfirmed_is_unknown(self):
        for state in [None, {}, {'status':'completed','sdk_status':'completed'},
                      {'status':'completed','exit_code':0},
                      {'status':'unknown','sdk_status':'unknown','exit_code':None}]:
            self.assertEqual(self.classify(self.record({'hypotheses':[{}]},state))['status'],'unknown')
        record=self.record({'hypotheses':[{}]})
        record.pop('status')
        self.assertEqual(self.classify(record)['status'],'unknown')

    def test_confirmed_completion_preserves_prior_declared_meanings(self):
        for output, expected in [({'hypotheses':[{}]},'completed'),
                                 ({'hypotheses':[]},'no_findings'),
                                 ({'status':'insufficient_evidence','hypotheses':[]},'insufficient_evidence'),
                                 ({'status':'partial','hypotheses':[{}]},'partial')]:
            self.assertEqual(self.classify(self.record(output))['status'],expected)

    def test_missing_output_and_disabled_keep_original_semantics(self):
        self.assertEqual(self.classify(self.record(None))['status'],'failed')
        self.assertEqual(module_outcome('ctcd',enabled=False)['status'],'not_enabled')
        self.assertEqual(module_outcome('gt',requested=False)['status'],'not_requested')

    def test_partial_hypotheses_reach_actual_acquisition_input(self):
        class Fixture(OfflineController):
            def research(self, directory):
                super().research(directory)
                config=read(directory/'input.json')
                if config['role']=='ctcd':
                    record=read(directory/'research.json')
                    record['session_state']={'status':'incomplete','sdk_status':'incomplete','exit_code':0}
                    write(directory/'research.json',record)
        work=Path(self.tmp.name)
        config=configuration(work/'study')
        config['limits']['rounds']=1
        write(work/'input.json',config)
        directory=run_rsi.prepare(work/'input.json')
        Fixture(directory).run()
        research=read(directory/'rounds/R001/candidates/C01/acquisition/inputs/research.json')
        self.assertEqual(research['module_outcomes']['ctcd']['status'],'partial')
        self.assertEqual(research['module_outcomes']['ctcd']['sdk_status'],'incomplete')
        self.assertEqual(research['knowledge']['hypotheses'][0]['id'],'SYNTHETIC-K1')
        self.assertTrue(research['knowledge']['hypotheses'][0]['not_a_knowledge_claim'])


if __name__=='__main__':
    unittest.main()
