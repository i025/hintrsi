"""Engineering reference checks using actual saved teacher output; no research finding."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'harness'))
from contrast_evidence import teacher_evidence, link_ctcd_evidence
from run_rsi import module_outcome


class TeacherEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = ROOT / 'experiments/autonomous_research_resume_20261129/a3_rsi/rounds/R002/teachers/T1/teacher/research.json'
        cls.output = json.loads(cls.path.read_text())['output']

    def test_real_teacher_entries_resolve_to_exact_input_values(self):
        teachers = [{'record': str(self.path), 'output': self.output}]
        records = teacher_evidence(teachers)
        self.assertTrue(records)
        root = {'teacher': teachers}
        for row in records:
            value = root
            for part in row['pointer'].split('#/', 1)[1].split('/'):
                value = value[int(part)] if isinstance(value, list) else value[part]
            self.assertEqual(value, row['content'])
        self.assertEqual(len([r for r in records if r['kind'] == 'teacher_hint']), len(self.output['branches']))
        self.assertTrue(any(r['kind'] == 'teacher_hypothesis' for r in records))

    def test_teacher_reference_is_auxiliary_and_cannot_substitute_for_two_executions(self):
        teachers = [{'record': str(self.path), 'output': self.output}]
        records = teacher_evidence(teachers)
        evidence = {'comparison_groups': [], 'teacher_evidence': records}
        hypothesis = {'id': 'fixture', 'teacher_evidence_ids': [records[0]['id']],
                      'alignment_group_ids': [], 'transition_ids': [], 'evidence_ids': []}
        found = link_ctcd_evidence({'hypotheses': [hypothesis]}, evidence)['hypotheses'][0]['contrast_evidence_linkage']
        self.assertEqual(found['status'], 'unresolved_hypothesis')
        self.assertEqual(found['teacher_citations'][0]['category'], 'teacher_context')
        missing = copy.deepcopy(hypothesis)
        missing['teacher_evidence_ids'] = ['teacher-does-not-exist']
        found = link_ctcd_evidence({'hypotheses': [missing]}, evidence)['hypotheses'][0]['contrast_evidence_linkage']
        self.assertEqual(found['teacher_citations'][0]['category'], 'invalid')
        self.assertTrue(any('Unknown or unauthorized' in s for s in found['uncertainties']))

    def test_missing_module_does_not_equal_not_enabled(self):
        base = ROOT / 'experiments/autonomous_research_resume_20261129/a3_rsi/rounds/R002/research'
        self.assertEqual(module_outcome('ctcd', base / 'ctcd/research.json')['status'], 'failed')
        self.assertEqual(module_outcome('ctcd', enabled=False)['status'], 'not_enabled')
        self.assertEqual(module_outcome('gt', requested=False)['status'], 'not_requested')
        self.assertEqual(module_outcome('gt', base / 'gt/research.json')['status'], 'completed')
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'research.json'
            for output, expected in [({'hypotheses': []}, 'no_findings'),
                                     ({'status': 'partial', 'hypotheses': []}, 'partial'),
                                     ({'status': 'insufficient_evidence', 'hypotheses': []}, 'insufficient_evidence')]:
                path.write_text(json.dumps({'output': output, 'output_status': 'available'}))
                self.assertEqual(module_outcome('ctcd', path)['status'], expected)


if __name__ == '__main__':
    unittest.main()
