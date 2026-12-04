"""Package real outputs for human review; never alter experiments or create labels."""
import datetime
import gzip
import importlib.util
import json
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PUBLIC = HERE / 'public'
ARMS = {'terra': 'gpt-6.1-terra', 'astra': 'gpt-6-astra', 'sol': 'gpt-6.1-sol'}
LABELS = ['B00', 'F01', 'H01', 'F02', 'H02', 'F03', 'H03']
spec = importlib.util.spec_from_file_location('existing_publication', ROOT.parent / 'scene-rsi-method-comparison-01/publish_results.py')
publication = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publication)
MANIFEST = []


def read(path, default=None):
    return json.loads(path.read_text()) if path.is_file() else default


def asset(path):
    if not path or not path.is_file():
        return None
    relative = path.relative_to(ROOT)
    target = PUBLIC / 'assets' / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    compressed = path.suffix in ('.json', '.jsonl') and path.stat().st_size > 1024 * 1024
    if compressed:
        target = target.with_name(target.name + '.gz')
    if not target.exists() or target.stat().st_mtime < path.stat().st_mtime:
        if path.suffix in ('.json', '.jsonl', '.md', '.txt', '.log', '.py'):
            raw, _ = publication.redact(path.read_bytes())
            if compressed:
                with gzip.open(target, 'wb') as stream:
                    stream.write(raw)
            else:
                target.write_bytes(raw)
        else:
            shutil.copy2(path, target)
    url = target.relative_to(PUBLIC).as_posix()
    MANIFEST.append({'source': str(path), 'url': url, 'gzip': compressed})
    return url


def document(path, title):
    return {'title': title, 'text': publication.redact(path.read_bytes())[0].decode() if path.is_file() else None,
            'url': asset(path), 'source': str(path)}


def evidence(records, directory):
    result = []
    for row in records:
        files = [{'name': name, 'url': asset(directory / name)} for name in row.get('files', [])]
        result.append({'id': row['id'], 'qualified_id': row.get('qualified_id'), 'kind': row.get('kind', row.get('operation')),
            'status': row.get('status'), 'image_delivered': row.get('image_delivered'),
            'images': [f['url'] for f in files if f['url'] and Path(f['name']).suffix == '.png'],
            'files': files, 'source_record': row})
    return result


def human_review(arm, label):
    original = ROOT / arm / 'study/runs' / label / 'evaluation/human_review/review'
    continued = ROOT / 'continuation_20261204' / arm / label / 'human'
    attempts = []
    for path in (original, continued):
        if not path.exists():
            continue
        record = read(path / 'integration_result.json', {})
        state = read(path / 'runtime/status.json', {})
        attempts.append({'source': str(path), 'kind': 'original' if path == original else 'continuation',
            'status': record.get('status', state.get('status', 'prepared')),
            'sdk': state, 'summary': read(path / 'run_summary.json'),
            'feedback': record.get('result', read(path / 'feedback.json')),
            'evidence': evidence(read(path / 'evidence_index.json', []), path),
            'documents': [document(path / 'prompt.txt', '评价器完整 Prompt'),
                document(path / 'report.md', '评价器完整报告')],
            'raw': asset(path / 'integration_result.json'),
            'trajectory': asset(path / 'runtime/capture/trajs.json')})
    active = next((a for a in reversed(attempts) if a['feedback']), attempts[-1] if attempts else None)
    return {'attempts': attempts, 'active': active}


def run(arm, label):
    directory = ROOT / arm / 'study/runs' / label
    student = directory / 'student'
    result = read(student / 'result.json', {})
    workflow = read(student / 'capture/round_workflow.json', {})
    images = []
    for checkpoint in workflow.get('checkpoints', []):
        path = student / checkpoint['image'].removeprefix('/')
        images.append({'id': checkpoint['id'], 'image': asset(path), 'source': str(path)})
    review = human_review(arm, label)
    rgb = read(directory / 'evaluation/feedback.json', {}).get('visual')
    supplement = ROOT / 'continuation_20261204' / arm / label / 'rgb'
    return {'id': arm + '-' + label, 'arm': arm, 'model': ARMS[arm], 'label': label,
        'reference': asset(student / 'inputs/reference.png'), 'image': asset(student / 'workspace/final.png'),
        'code': asset(student / 'workspace/build.py'), 'scene': asset(student / 'workspace/scene.blend'),
        'status': read(student / 'status.json', {}), 'delivery': result.get('delivery'),
        'protocol': read(student / 'camera_render_comparison.json'),
        'costs': read(student / 'costs.json'), 'workflow': workflow, 'checkpoints': images,
        'raw_trajectory': asset(student / 'capture/trajs.json'),
        'technical': asset(directory / 'evaluation/technical.json'),
        'student_prompt': document(student / 'inputs/prompt.txt', '学生实际完整输入'),
        'student_hint': document(student / 'inputs/hint.txt', '学生实际收到的 Hint'),
        'rgb_original': rgb,
        'rgb_original_status': read(directory / 'evaluation/visual/session/status.json', {}).get('status'),
        'rgb_supplement': read(supplement / 'feedback.json', {}).get('visual'),
        'rgb_supplement_source': asset(supplement / 'feedback.json'), 'human': review}


def teacher(arm, stage):
    directory = ROOT / arm / 'study/research' / stage
    workspace = directory / 'session/workspace'
    record = read(directory / 'human_teacher_evidence.json', {})
    label = stage.removeprefix('review-') if stage.startswith('review-') else None
    number = 1 if label == 'B00' else int(label[1:]) + 1 if label else None
    compressed = ROOT / arm / 'study/research' / f'compress-H{number:02}' if number else None
    return {'id': arm + '-' + stage, 'arm': arm, 'stage': stage, 'run_id': arm + '-' + label if label else None,
        'next_run': arm + '-H' + str(number).zfill(2) if number else None,
        'status': read(directory / 'session/status.json'),
        'costs': read(directory / 'costs.json'),
        'diagnosis': read(workspace / 'diagnosis.json'), 'result': read(workspace / 'result.json'),
        'evidence': evidence(record.get('evidence', []), workspace),
        'tool_calls': record.get('tool_records', []),
        'evidence_record': asset(directory / 'human_teacher_evidence.json'),
        'trajectory': asset(directory / 'session/capture/trajs.json'),
        'documents': [document(workspace / 'hint_full.md', '初始完整 Hint'),
            document(directory / 'session/inputs/prompt.txt', '教师实际完整 Prompt'),
            document(workspace / 'result.json', '教师完整结果'),
            document(workspace / 'diagnosis.json', '教师完整诊断')],
        'compression': None if not compressed else {
            'hint': document(compressed / 'session/workspace/hint_compact.md', '下一轮压缩 Hint'),
            'result': read(compressed / 'session/workspace/result.json'),
            'costs': read(compressed / 'costs.json'),
            'boundary': read(compressed / 'hint_boundary_review.json'),
            'prompt': document(compressed / 'session/inputs/prompt.txt', '压缩器实际完整 Prompt'),
            'trajectory': asset(compressed / 'session/capture/trajs.json')}}


def build():
    PUBLIC.mkdir(exist_ok=True)
    runs = [run(a, label) for a in ARMS for label in LABELS]
    teachers = [teacher('terra', 'initial-shared')] + [teacher(a, stage) for a in ARMS for stage in ['review-B00', 'review-H01', 'review-H02']]
    pairs = []
    for ai, arm in enumerate(ARMS):
        for number in (1, 2, 3):
            versions = [arm + '-F' + str(number).zfill(2), arm + '-H' + str(number).zfill(2)]
            if (ai + number) % 2:
                versions.reverse()
            pairs.append({'id': arm + '-pair-' + str(number), 'arm': arm, 'round': number, 'left': versions[0], 'right': versions[1]})
    data = {'schema': 'scene-human-teacher-review-v1', 'experiment': 'human-teacher-01',
        'generated_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'runs': runs, 'teachers': teachers, 'pairs': pairs,
        'labels': {'human': '独立人类对齐评价器（模型判断）', 'teacher': '合并人类对齐教师（模型判断）'},
        'frozen_knowledge': [document(ROOT / 'inputs/Jstar' / name, title) for name, title in
            [('evaluation_knowledge.md', '冻结评价知识'), ('importance_knowledge.md', '冻结重要性知识'), ('workflow.md', '冻结评价流程')]],
        'limits': ['本页无预填人类标签。模型判断不是你的偏好。', '相机固定；场景来自同一个已有开发任务，不是独立泛化测试。',
            '先看图模式仅减少信息提示，不是经过验证的严格盲评。', 'H03之后没有教师复盘，这是原协议终点，不是缺失记录。',
            '继续评价不更新教师或学生；人类标注只保存供后续审查。'],
        'completion_plan': read(ROOT / 'continuation_20261204/plan.json'),
        'completion_report': document(ROOT / 'continuation_20261204/COMPLETION_REPORT.md', '补评完成报告与实际消耗'),
        'completion_records': asset(ROOT / 'continuation_20261204/completion.json'),
        'source_root': str(ROOT)}
    serialized = json.dumps(data, ensure_ascii=False)
    (PUBLIC / 'data.js').write_text('window.REVIEW_DATA = ' + serialized.replace('</', '<\\/') + ';\n')
    (PUBLIC / 'data.json').write_text(serialized + '\n')
    (PUBLIC / 'asset_manifest.json').write_text(json.dumps(MANIFEST, ensure_ascii=False, indent=2) + '\n')
    counts = {'student_runs': len(runs), 'teachers': len(teachers), 'pairs': len(pairs),
        'human_complete': sum(bool(r['human']['active']) and r['human']['active']['status'] == 'complete' for r in runs),
        'raw_asset_entries': len(MANIFEST), 'generated_at': data['generated_at']}
    (HERE / 'build_status.json').write_text(json.dumps(counts, indent=2) + '\n')
    print(json.dumps(counts))


if __name__ == '__main__':
    build()
