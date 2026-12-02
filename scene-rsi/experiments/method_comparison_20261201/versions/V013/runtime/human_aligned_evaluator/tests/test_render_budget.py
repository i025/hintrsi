"""Offline checks of the evaluator's session-scoped rendering budget."""
import asyncio
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'evaluator'))
import sdk_tools
import tools


class RenderBudgetTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.workspace=self.root/'workspace';self.workspace.mkdir()
        self.blend=self.root/'scene.blend';self.blend.write_text('fixture')
        self.blender=self.root/'fake_blender'
        self.blender.write_text('#!'+sys.executable+'\nimport json,sys\nfrom pathlib import Path\nr=json.loads(Path(sys.argv[-1]).read_text())\nPath(r["result_path"]).write_text(json.dumps({"status":"ok","diagnostic":True}))\nPath(r["image_path"]).write_bytes(b"fixture")\n')
        self.blender.chmod(0o755)
        self.context={'workspace':str(self.workspace),'student_blend':str(self.blend),'blender':str(self.blender),
                      'max_extra_views':2,'deadline':time.time()+60,'tool_timeout_seconds':5}
        self.context_path=self.root/'context.json';self.context_path.write_text(json.dumps(self.context))
        self.capture=self.root/'trusted_tool_trace.jsonl'

    def tearDown(self):self.tmp.cleanup()

    def session(self):return sdk_tools.ToolSession(self.context_path,self.capture,register_exit=False)

    def run_session(self,coroutine):
        # Keep these tests independent of the host's thread-pool runtime while
        # still interleaving concurrent requests at the SDK await boundary.
        async def run_sync(function):
            await asyncio.sleep(0)
            return function()
        with patch.object(sdk_tools.anyio.to_thread,'run_sync',run_sync):return asyncio.run(coroutine)

    def test_model_cannot_reset_count_or_evidence_ids_by_editing_workspace_trace(self):
        session=self.session()
        async def exercise():
            first=await session.run('render_view',{'view':'front'})
            (self.workspace/'tool_trace.jsonl').write_text('')
            second=await session.run('render_closeup',{'object_ids':['O0001']})
            (self.workspace/'tool_trace.jsonl').write_text('not valid json')
            third=await session.run('render_view',{'view':'top'})
            return first,second,third
        records=self.run_session(exercise())
        self.assertEqual([r['id'] for r in records],['E0001','E0002','E0003'])
        self.assertEqual([r['status'] for r in records],['ok','ok','budget_exhausted'])
        self.capture.write_text('forged')
        session.save()
        self.assertEqual([json.loads(s)['status'] for s in self.capture.read_text().splitlines()],['ok','ok','budget_exhausted'])

    def test_concurrent_requests_respect_budget(self):
        session=self.session()
        async def exercise():return await asyncio.gather(*(session.run('render_view',{'view':'front'}) for _ in range(6)))
        records=self.run_session(exercise())
        self.assertEqual(sum(r['status']=='ok' for r in records),2)
        self.assertEqual(sum(r['status']=='budget_exhausted' for r in records),4)
        self.assertEqual(len({r['id'] for r in records}),6)

    def test_baseline_does_not_spend_extra_budget(self):
        baseline=tools.execute('render_view',{'view':'original'},dict(self.context,baseline=True))
        self.assertEqual(baseline['status'],'ok')
        session=self.session()
        async def exercise():return [await session.run('render_view',{'view':'front'}) for _ in range(3)]
        records=self.run_session(exercise())
        self.assertEqual([r['status'] for r in records],['ok','ok','budget_exhausted'])
        self.assertEqual(records[0]['id'],'E0002')

    def test_failed_attempt_consumes_budget(self):
        self.blend.unlink();session=self.session()
        async def exercise():
            failed=await session.run('render_view',{'view':'front'})
            self.blend.write_text('fixture')
            return failed,await session.run('render_view',{'view':'front'}),await session.run('render_view',{'view':'top'})
        records=self.run_session(exercise())
        self.assertEqual([r['status'] for r in records],['failed','ok','budget_exhausted'])

    def test_normal_process_exit_overwrites_forged_capture(self):
        script=('import sys;sys.path.insert(0,sys.argv[1]);from sdk_tools import ToolSession;'
                's=ToolSession(sys.argv[2],sys.argv[3]);'
                's.records.append({"id":"E0001","status":"ok"});'
                'open(sys.argv[3],"w").write("forged")')
        subprocess.run([sys.executable,'-c',script,str(Path(sdk_tools.__file__).parent),str(self.context_path),str(self.capture)],check=True,timeout=5)
        self.assertEqual(json.loads(self.capture.read_text()),{'id':'E0001','status':'ok'})


if __name__=='__main__':unittest.main()
