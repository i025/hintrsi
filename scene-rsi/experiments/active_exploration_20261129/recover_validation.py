"""Re-associate an already completed validation after an engineering collection error."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
STUDY = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / 'harness'), str(ROOT / 'analysis')]
from run_research_agent import verify_execution
from usage_summary import summarize

directory = STUDY / 'validation/C/R02'
session = directory / 'session'
raw = json.loads((session / 'workspace/result.json').read_text())
output = verify_execution(session, raw, 'functional_validation')
costs = summarize(session, 'research_functional_validation', root=directory)
costs['request_log_available'] = (session / 'bridge/model_requests.jsonl').exists()
costs['usage_log_available'] = (session / 'bridge/token_usage.jsonl').exists()
costs['missing_logs_mean_unknown'] = True
destination = STUDY / 'analysis/offline_recovery_C_R02.json'
destination.parent.mkdir(exist_ok=True)
destination.write_text(json.dumps({'kind': 'offline_recovery_no_model_calls',
    'original_dispatch_error': str(directory.parent / 'R02.dispatch.log'),
    'original_result': str(session / 'workspace/result.json'),
    'original_session_status': json.loads((session / 'status.json').read_text()),
    'output': output, 'costs': costs}, indent=2, ensure_ascii=False) + '\n')
print(json.dumps({'file': str(destination), 'verified_checks_passed': output.get('verified_checks_passed'),
                  'recorded_checks_passed': output.get('recorded_checks_passed'), 'requests': costs.get('requests')}))
