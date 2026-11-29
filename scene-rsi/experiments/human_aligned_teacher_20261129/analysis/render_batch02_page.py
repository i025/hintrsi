import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
page=ROOT/'human_review_batch_02'
cases=json.loads((page/'cases.json').read_text())
source=(page/'template.html').read_text()
(page/'index.html').write_text(source.replace('__CASES__',json.dumps(cases,ensure_ascii=False)))
print('Standalone offline page built; no fetch or external dependencies.')
