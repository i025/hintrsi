"""Offline report-layer checks against real saved files; no experiment mutation."""
import copy
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from urllib.parse import unquote
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'analysis'))
from write_gallery import write_gallery, run_card

class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.targets=[]
    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in ('href', 'src') and value and not value.startswith('#'):
                self.targets.append(value)

class GalleryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.output=Path(cls.temp.name)/'gallery.html'
        cls.metadata=write_gallery(ROOT/'results.json', cls.output)
        cls.html=cls.output.read_text()
        cls.data=json.loads((ROOT/'results.json').read_text())
    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()
    def card(self, arm, run):
        return re.search(r'<article[^>]+data-run="'+arm+'/'+run+r'">(.*?)</article>',self.html,re.S).group(1)
    def test_all_round_audits_and_timestamps(self):
        for n in (1,2,3):
            p=ROOT/f'analysis/round{n}_trajectory_audit.json';d=json.loads(p.read_text())
            self.assertIn(p.name,self.html); self.assertIn(d['updated_at_utc'],self.html)
            for run in d['runs']:
                if run['audit_status']=='complete':
                    self.assertIn('已完成轨迹审查', self.card(run['arm'],run['run_id']))
        self.assertIn('实际修订次数（相邻执行审查）：<strong>1</strong>',self.card('sol','N02'))
        self.assertIn('实际修订次数（相邻执行审查）：<strong>2</strong>',self.card('astra','H03'))
    def test_original_failed_attempt_is_visible_separately(self):
        card=self.card('astra','H03')
        old=re.search(r'<section class="student-attempt" data-attempt="[^"]+/H03/student">(.*?)</section>',card,re.S).group(1)
        self.assertIn('此前尝试 / 失败保留',old);self.assertIn('SDK：未完成',old)
        self.assertIn('交付：交付文件缺失',old);self.assertIn('请求：11',old)
        self.assertIn('/H03/student/status.json',old);self.assertIn('/H03/student/bridge/model_requests.jsonl',old)
        self.assertIn('student-continued-01',card)
        self.assertIn('进程退出码：0（不代表交付或质量成功）',old)
    def test_audit_for_old_attempt_does_not_certify_continuation(self):
        row=next(x for x in self.data['runs'] if x['arm']=='astra' and x['run_id']=='H03')
        bad={('astra','H03'):{'run_directory':str(ROOT/'astra/study/runs/H03/student'),'audit_status':'complete','within_round':{'sequential_observed_source_revisions':99}}}
        html=run_card(row,'astra',None,ROOT,self.output,bad)
        self.assertNotIn('已完成轨迹审查',html);self.assertNotIn('<strong>99</strong>',html)
    def test_all_generated_links_are_local_existing_files(self):
        parser=Links();parser.feed(self.html)
        self.assertTrue(parser.targets)
        for value in parser.targets:
            self.assertNotIn('://',value)
            self.assertTrue((self.output.parent/unquote(value)).is_file(),value)
    def test_planned_missing_run_keeps_card_and_unknowns(self):
        html=run_card({'arm':'sol','run_id':'H99','planned':{'status':'not_started'}},'sol',None,ROOT,self.output,{})
        self.assertIn('尚无对应图片',html);self.assertIn('未开始',html)
        self.assertIn('待轨迹审查 / 尚不能确定',html)
        self.assertNotIn('已完成轨迹审查',html)

if __name__=='__main__':unittest.main()
