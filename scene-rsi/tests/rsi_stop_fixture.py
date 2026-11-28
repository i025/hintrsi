"""Real controller/process stop test. No SDK, Bridge, Blender or model is launched."""
import json
from pathlib import Path
import sys
import time

if sys.argv[1] == 'worker':
    import os
    Path(sys.argv[2]).write_text(json.dumps({'pid': os.getpid(), 'kind': 'offline_engineering_fixture'}))
    time.sleep(30)
else:
    ROOT = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(ROOT / 'harness'), str(ROOT / 'analysis')]
    import run_rsi
    class StopController(run_rsi.Controller):
        def launch(self, label, argv, calls=0, seconds=0):
            super().launch(label, [sys.executable, '-B', str(Path(__file__).resolve()), 'worker', sys.argv[3]], calls, seconds)
    StopController(sys.argv[2]).run()
