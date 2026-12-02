"""Engineering fixtures only: current Student identity versus retained review attempts."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'analysis'))
import summarize_human_review_usage as usage

def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value))

class UsageIdentityTests(unittest.TestCase):
    def test_current_success_and_prior_failures_are_distinct(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);run=root/'astra/study/runs/H03';old=run/'student';current=run/'student-continued-01'
            save(old/'status.json',{'status':'incomplete'});save(current/'status.json',{'status':'completed'})
            save(run.parents[1]/'study.json',{'jobs':{'H03':{'student_run':str(current)}}})
            original=run/'evaluation/human_review/review';continued=run/'evaluation-continued-01/human_review/review'
            save(original/'run_summary.json',{'status':'failed'});save(original.parents[1]/'evaluation.json',{'student_run':str(old)})
            save(continued/'run_summary.json',{'status':'complete'});save(continued/'feedback.json',{})
            save(continued.parents[1]/'evaluation.json',{'student_run':str(current)})
            before={p:p.read_bytes() for p in root.rglob('*.json')}
            with patch.object(usage,'inspect_review',return_value={'actual_blender_tools':[],'diagnostic_delivery_checks':[],'cost':{},'review_directory':str(continued)}), contextlib.redirect_stdout(io.StringIO()):
                usage.summarize(root,root/'out.json')
            d=json.loads((root/'out.json').read_text());row=d['per_run'][0];failure=d['pending_reviews'][0]
            self.assertEqual(row['student_status'],'completed');self.assertEqual(row['current_student'],str(current))
            self.assertEqual(row['reviewed_student'],str(current));self.assertEqual(failure['reviewed_student'],str(old))
            self.assertEqual(failure['review_status'],'failed');self.assertEqual(failure['student_status'],'completed')
            self.assertEqual({Path(x['directory']).name:x['status'] for x in row['student_attempts']},{'student':'incomplete','student-continued-01':'completed'})
            self.assertIn('not the number of unfinished logical',d['pending_reviews_meaning'])
            self.assertTrue(all(p.read_bytes()==value for p,value in before.items()))
    def test_unstarted_review_and_legacy_student_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);run=root/'sol/study/runs/H01';save(run/'student/status.json',{'status':'completed'})
            with contextlib.redirect_stdout(io.StringIO()):usage.summarize(root,root/'out.json')
            d=json.loads((root/'out.json').read_text());row=d['pending_reviews'][0]
            self.assertEqual(row['student_status'],'completed');self.assertEqual(row['current_student'],str(run/'student'))
            self.assertEqual(d['completed_reviews'],0);self.assertIn('No human-aligned review directory',row['reason'])

if __name__=='__main__':unittest.main()
