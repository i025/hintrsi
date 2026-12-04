"""Read live records and write passive reports; never provide research feedback."""
import json
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'analysis'
ARMS = {'terra': 'gpt-6.1-terra', 'astra': 'gpt-6-astra', 'sol': 'gpt-6.1-sol'}


def read(path):
    return json.loads(path.read_text()) if path.is_file() else {}


def collect_run(arm, label, planned):
    run = ROOT / arm / 'study' / 'runs' / label
    student = run / 'student'
    status = read(student / 'status.json')
    result = read(student / 'result.json')
    feedback = read(run / 'evaluation' / 'feedback.json')
    technical = feedback.get('technical', {})
    visual = feedback.get('visual', {})
    visual_session = run / 'evaluation' / 'visual' / 'session'
    visual_state = read(visual_session / 'status.json')
    visual_terminal = read(visual_session / 'capture' / 'trajs.json').get('metadata', {}).get('ResultMessage', {})
    image_results = technical.get('images', {}).get('result', {})
    workflow = result.get('round_workflow', {})
    request_log = student / 'bridge' / 'model_requests.jsonl'
    model_records = []
    if request_log.is_file():
        for line in request_log.read_text().splitlines():
            event = json.loads(line)
            model_records.append({k: event.get(k) for k in ('request_id', 'requested_model', 'cli_requested_model', 'actual_model', 'backend_reported_model', 'reasoning_effort')})
    return {
        'arm': arm, 'model': status.get('requested_model', ARMS[arm]), 'label': label,
        'actual_model_request_records': model_records,
        'model_source': 'Student status and actual bridge request records; unstarted rows use planned arm model.',
        'planned_state': planned.get('status', 'not_started'),
        'sdk_state': status.get('status', 'not_started'),
        'stop_reason': status.get('stop_reason'),
        'delivery': result.get('delivery'),
        'protocol_check': read(student / 'camera_render_comparison.json'),
        'student_costs': read(student / 'costs.json'),
        'evaluation_costs': read(run / 'evaluation' / 'costs.json'),
        'technical_statuses': {k: v.get('status') for k, v in technical.items()},
        'source_reproduction': technical.get('reproduction', {}).get('result'),
        'visual_status': visual.get('status', 'not_executed'),
        'visual_sdk_status': visual_state.get('status', 'not_executed'),
        'visual_sdk_result': {k: visual_terminal.get(k) for k in ('is_error', 'result', 'terminal_reason', 'api_error_status')},
        'automated_rgb_estimate': visual.get('result', {}).get('overall_fidelity_estimate_0_100'),
        'auxiliary_reference_comparison': image_results.get('reference_comparison'),
        'round_workflow': workflow,
        'paths': {name: str(path) if path.is_file() else None for name, path in {
            'final_image': student / 'workspace' / 'final.png',
            'code': student / 'workspace' / 'build.py',
            'scene': student / 'workspace' / 'scene.blend',
            'feedback': run / 'evaluation' / 'feedback.json',
            'trajectory': student / 'capture' / 'trajs.json',
            'input': student / 'input.json',
        }.items()},
    }


def contact_sheet(entries, destination, columns=2):
    width, height, pad, caption = 640, 360, 16, 48
    rows = (len(entries) + columns - 1) // columns
    sheet = Image.new('RGB', (columns * (width + pad) + pad,
                             rows * (height + caption + pad) + pad), 'white')
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 19)
    sources = []
    for index, (label, path) in enumerate(entries):
        x = pad + index % columns * (width + pad)
        y = pad + index // columns * (height + caption + pad)
        draw.text((x, y + 9), label, font=font, fill='black')
        if path and path.is_file():
            im = Image.open(path).convert('RGB')
            im.thumbnail((width, height), Image.Resampling.LANCZOS)
            sheet.paste(im, (x + (width - im.width) // 2, y + caption + (height - im.height) // 2))
            sources.append({'label': label, 'source': str(path), 'original_size': Image.open(path).size})
        else:
            draw.text((x + 20, y + caption + 140), 'No delivered image', font=font, fill='black')
            sources.append({'label': label, 'source': None})
    sheet.save(destination)
    destination.with_suffix('.json').write_text(json.dumps({
        'kind': 'passive_contact_sheet', 'sources': sources,
        'processing': 'RGB conversion, aspect-preserving resize and whitespace layout only; no scene correction',
    }, indent=2) + '\n')


def hint_chains(runs):
    records = []
    for arm in ARMS:
        study = ROOT / arm / 'study'
        research = study / 'research'
        for number in (1, 2, 3):
            label = f'H{number:02}'
            preceding = 'B00' if number == 1 else f'H{number - 1:02}'
            before = research / f'review-{preceding}' / 'session' / 'workspace'
            compact = research / f'compress-{label}' / 'session' / 'workspace'
            after = research / f'review-{label}' / 'session' / 'workspace'
            before_result = read(before / 'result.json')
            compressed = read(compact / 'result.json')
            followup = read(after / 'result.json')
            text_path = compact / 'hint_compact.md'
            hint = text_path.read_text() if text_path.is_file() else None
            retention = []
            for item in compressed.get('retention_map', []):
                quote = item.get('hint_quote')
                retention.append({**item, 'quote_exactly_present_in_saved_hint': quote in hint if isinstance(quote, str) and isinstance(hint, str) else None})
            student = next(r for r in runs if r['arm'] == arm and r['label'] == label)
            student_directory = study / 'runs' / label / 'student'
            student_hint = student_directory / 'inputs' / 'hint.txt'
            initial_request_path = student_directory / 'bridge' / 'model_requests.jsonl'
            hint_message_roles = None
            if initial_request_path.is_file() and hint is not None:
                with initial_request_path.open() as stream:
                    messages = json.loads(stream.readline())['request']['messages']
                hint_message_roles = []
                for message in messages:
                    content = message.get('content', [])
                    texts = [content] if isinstance(content, str) else [b.get('text', '') for b in content if isinstance(b, dict)]
                    if any(hint in text for text in texts):
                        hint_message_roles.append(message['role'])
            feedback = read(study / 'runs' / label / 'evaluation' / 'feedback.json')
            observed_calls = feedback.get('technical', {}).get('evidence', {}).get('result', {}).get('observed_tool_calls')
            records.append({
                'arm': arm, 'round': number, 'student_run': label,
                'source_review': str(before / 'result.json') if before_result else None,
                'teacher_claims_not_verified_facts': {
                    'diagnosis': read(before / 'diagnosis.json'),
                    'key_error_summary': before_result.get('key_error_summary'),
                    'feedback_trace': before_result.get('feedback_trace'),
                    'retained_lessons': before_result.get('retained_lessons'),
                },
                'compression': {
                    'record': str(compact / 'result.json') if compressed else None,
                    'hint': hint,
                    'word_count_reported_by_compressor': compressed.get('word_count'),
                    'retention_map': retention,
                    'limitations': compressed.get('limitations'),
                },
                'actual_student_execution': {
                    'state': student['sdk_state'],
                    'saved_hint_matches_compressor': student_hint.read_text() == hint if student_hint.is_file() and hint is not None else None,
                    'initial_model_message_roles_containing_exact_saved_hint': hint_message_roles,
                    'tool_call_counts': observed_calls,
                    'round_workflow': student['round_workflow'],
                    'source_and_trajectory': student['paths'],
                    'limits': 'Tool calls and source changes are observable actions, not proof of Hint adoption or semantic improvement.',
                },
                'followup_teacher_assessment': {
                    'record': str(after / 'result.json') if followup else None,
                    'used_hint': followup.get('used_hint'),
                    'used_hint_evidence': followup.get('used_hint_evidence'),
                    'hint_gap_analysis': followup.get('hint_gap_analysis'),
                    'feedback_trace': followup.get('feedback_trace'),
                    'limitations': followup.get('limitations'),
                    'attribution': 'Same branch Teacher interpretation, not independent human confirmation.',
                },
            })
    return records


def cost_ledger(runs, research):
    sessions = []
    for run in runs:
        directory = ROOT / run['arm'] / 'study' / 'runs' / run['label']
        sessions += [(f"{run['arm']}/{run['label']}/student", directory / 'student'),
                     (f"{run['arm']}/{run['label']}/rgb_evaluation", directory / 'evaluation' / 'visual' / 'session')]
    sessions += [(f"{r['arm']}/{r['stage']}", Path(r['directory']) / 'session') for r in research]
    ledger = []
    for label, session in sessions:
        requests_path = session / 'bridge' / 'model_requests.jsonl'
        usage_path = session / 'bridge' / 'token_usage.jsonl'
        if not requests_path.is_file():
            continue
        requests = [json.loads(line) for line in requests_path.read_text().splitlines()]
        usages = [json.loads(line) for line in usage_path.read_text().splitlines()] if usage_path.is_file() else []
        totals = {key: sum(item['usage'].get(key, 0) for item in usages)
                  for key in ['input_tokens', 'cached_input_tokens', 'cache_write_input_tokens', 'output_tokens', 'reasoning_output_tokens']}
        responded = {item['request_id'] for item in usages}
        state = read(session / 'status.json')
        ledger.append({'session': label, 'directory': str(session), 'state': state.get('status'),
                       'request_count_observed': len(requests), 'usage_records_observed': len(usages),
                       'requests_without_observed_usage': [r['request_id'] for r in requests if r['request_id'] not in responded],
                       'tokens': totals, 'supervisor_seconds': state.get('total_seconds'),
                       'actual_billing_usd': None})
    return {'sessions': ledger,
            'request_count_observed': sum(s['request_count_observed'] for s in ledger),
            'tokens_observed': {key: sum(s['tokens'][key] for s in ledger)
                                for key in ['input_tokens', 'cached_input_tokens', 'cache_write_input_tokens', 'output_tokens', 'reasoning_output_tokens']},
            'scope': 'Actual top-level Student, RGB-evaluator and research session logs only; no copied evidence or preflight sessions. Shared initial Teacher counted once.',
            'limits': 'Incomplete in-flight requests have unknown usage; token categories are recorded separately and not added into a billing estimate. Stage-end human-aligned evaluation is not yet included.'}


def paired_results(runs):
    pairs = []
    for arm in ARMS:
        for number in (1, 2, 3):
            fixed = next(r for r in runs if r['arm'] == arm and r['label'] == f'F{number:02}')
            adapted = next(r for r in runs if r['arm'] == arm and r['label'] == f'H{number:02}')
            scores = [r['automated_rgb_estimate'] for r in (fixed, adapted)]
            protocol = [r['protocol_check'].get('matches') for r in (fixed, adapted)]
            visual_states = [r['visual_sdk_status'] for r in (fixed, adapted)]
            sides = {}
            for side, run in [('F', fixed), ('H', adapted)]:
                sides[side] = {key: run[key] for key in ('label', 'sdk_state', 'delivery', 'protocol_check',
                    'visual_sdk_status', 'visual_status', 'automated_rgb_estimate', 'auxiliary_reference_comparison',
                    'student_costs', 'evaluation_costs', 'paths')}
            pairs.append({'arm': arm, 'round': number, 'results': sides,
                          'automated_rgb_delta_H_minus_F': scores[1] - scores[0] if all(isinstance(s, (int, float)) for s in scores) else None,
                          'both_rgb_sessions_completed': all(s == 'completed' for s in visual_states) if all(s in ('completed', 'incomplete', 'engineering_failure') for s in visual_states) else None,
                          'both_protocol_checks_matched': all(protocol) if all(isinstance(s, bool) for s in protocol) else None,
                          'observed_protocol_deviation_records_equal': fixed['protocol_check'].get('differences') == adapted['protocol_check'].get('differences') if all(isinstance(s, bool) for s in protocol) else None,
                          'limits': 'A descriptive difference on one development scene; not a preference score, causal estimate, final test or independent task sample.'})
    return pairs


def main():
    now = datetime.now(timezone.utc)
    runs, research = [], []
    for arm in ARMS:
        study = ROOT / arm / 'study'
        state = read(study / 'study.json')
        jobs = state.get('jobs', {})
        planned = state.get('planned_jobs', [])
        labels = [j['id'] for j in planned]
        for label in dict.fromkeys(['B00'] + labels + list(jobs)):
            runs.append(collect_run(arm, label, jobs.get(label, {})))
        for stage in sorted((study / 'research').glob('*')):
            if not stage.is_dir():
                continue
            session = stage / 'session'
            actual_input = read(stage / 'input.json')
            research.append({
                'arm': arm, 'stage': stage.name,
                'actual_configuration': {k: actual_input.get(k) for k in ('model', 'reasoning_effort', 'prompt_source', 'budget', 'human_aligned_teacher')},
                'status': read(session / 'status.json'),
                'costs': read(stage / 'costs.json'),
                'diagnosis': read(session / 'workspace' / 'diagnosis.json'),
                'result': read(session / 'workspace' / 'result.json'),
                'teacher_evidence': read(stage / 'human_teacher_evidence.json'),
                'directory': str(stage),
            })
    report = {
        'created_at_utc': now.isoformat(), 'kind': 'passive_live_snapshot',
        'research_scope': 'One development scene; no held-out generalization claim.',
        'annotation_limits': 'RGB model estimates are not user preferences or human labels. No assistant visual judgment is added by this script.',
        'metadata_limit': 'study.json top-level model retains the gpt-6.1-terra template for all arms. This report uses Student session configuration and actual bridge request model records; backend_reported_model may remain unknown.',
        'runs': runs, 'research': research,
        'observed_cost_ledger': cost_ledger(runs, research),
        'paired_results': paired_results(runs),
        'stage_end_independent_human_review': 'Read actual review outputs separately; never infer completion from teacher diagnosis.',
    }
    OUT.mkdir(exist_ok=True)
    snapshots = OUT / 'snapshots'
    snapshots.mkdir(exist_ok=True)
    serialized = json.dumps(report, ensure_ascii=False, indent=2) + '\n'
    (snapshots / (now.strftime('%Y%m%dT%H%M%SZ') + '.json')).write_text(serialized)
    (OUT / 'progress.json').write_text(serialized)
    (OUT / 'teacher_hint_student_chain.json').write_text(json.dumps({
        'created_at_utc': now.isoformat(),
        'purpose': 'Passive provenance record; no new advice or human labels.',
        'chains': hint_chains(runs),
    }, ensure_ascii=False, indent=2) + '\n')
    baseline = [r for r in runs if r['label'] == 'B00']
    reference = ROOT / 'terra' / 'study' / 'references' / 'development' / '1.png'
    terminal = ('completed', 'incomplete', 'engineering_failure')
    if len(baseline) == 3 and all(r['sdk_state'] in terminal and r['paths']['final_image'] for r in baseline):
        contact_sheet([('Reference RGB', reference)] + [(r['model'] + ' | B00 (no Hint)', Path(r['paths']['final_image'])) for r in baseline], OUT / 'B00_contact_sheet.png')
    for arm in ARMS:
        arm_runs = {r['label']: r for r in runs if r['arm'] == arm}
        for i in (1, 2, 3):
            pair = [arm_runs.get(f'{group}{i:02}') for group in ('F', 'H')]
            if all(pair) and all(r['sdk_state'] in terminal for r in pair):
                contact_sheet([('Reference RGB', reference)] + [(f"{r['model']} | {r['label']}", Path(r['paths']['final_image']) if r['paths']['final_image'] else None) for r in pair], OUT / f'{arm}_round_{i:02}.png', columns=3)
        ordered = [arm_runs[label] for label in ['B00', 'F01', 'H01', 'F02', 'H02', 'F03', 'H03']]
        if all(r['sdk_state'] in terminal for r in ordered):
            contact_sheet([('Reference RGB', reference)] + [(f"{r['model']} | {r['label']}", Path(r['paths']['final_image']) if r['paths']['final_image'] else None) for r in ordered], OUT / f'{arm}_all_runs.png', columns=2)
    rows = ['# 合并人类对齐教师实验：实时记录', '', f'记录时间：{now.isoformat()}', '',
            '本文件只读取真实记录，不向教师或学生提供额外反馈。所有计划运行、失败与未知均保留。RGB 模型估计不是用户偏好分数；本批独立人类对齐评价安排在学习结束后。', '',
            '| 模型 | 运行 | SDK | 交付三文件 | 技术再生成 | RGB 模型估计／评价 SDK | 请求数 | 渲染配置检查 |',
            '|---|---|---|---|---|---|---:|---|']
    for r in runs:
        delivery = r['delivery'] or {}
        check = r['protocol_check']
        fidelity = r['automated_rgb_estimate']
        rows.append('| ' + ' | '.join(map(str, [r['model'], r['label'], r['sdk_state'],
                    delivery.get('required_files_present', '未知'),
                    r['technical_statuses'].get('reproduction', '未执行'),
                    f"{fidelity} / {r['visual_sdk_status']}" if fidelity is not None else f"未知 / {r['visual_sdk_status']}",
                    r['student_costs'].get('requests', '未知'),
                    '一致' if check.get('matches') is True else '存在偏差' if check.get('matches') is False else '未知'])) + ' |')
    deviations = [r for r in runs if r['protocol_check'].get('matches') is False]
    rows += ['', '协议偏差记录：']
    rows += [f"- {r['model']} {r['label']}：`{json.dumps(r['protocol_check']['differences'], ensure_ascii=False)}`。保留实际输出，没有替学生修改或重跑。" for r in deviations] or ['- 当前已检查输出没有记录偏差。']
    for pair in report['paired_results']:
        if pair['both_protocol_checks_matched'] is False and pair['observed_protocol_deviation_records_equal'] is True:
            rows.append(f"- {ARMS[pair['arm']]} 第 {pair['round']} 轮 F/H 的上述偏差记录相同；两侧在该检查项上一致，但仍共同偏离冻结协议。")
    partial_visual = [r for r in runs if r['visual_sdk_status'] in ('incomplete', 'engineering_failure')]
    if partial_visual:
        rows += ['', '独立 RGB 评价未正常完成的记录：']
        for r in partial_visual:
            rows.append(f"- {r['model']} {r['label']}：SDK 状态 `{r['visual_sdk_status']}`，产物状态 `{r['visual_status']}`，原始错误 `{r['visual_sdk_result'].get('result')}`。已有评分仅为未完整会话中的实际产物，不改写为正常完成。`Uniform model-call budget reached` 表示本阶段请求预算上限，并不表示账户额度耗尽。")
    ledger = report['observed_cost_ledger']
    tokens = ledger['tokens_observed']
    rows += ['', f"实际调用日志已记录 **{ledger['request_count_observed']} 次请求**；输入 Token {tokens['input_tokens']:,}，输出 Token {tokens['output_tokens']:,}，其中另列缓存输入 {tokens['cached_input_tokens']:,} 与推理输出 {tokens['reasoning_output_tokens']:,}。分类不相加为账单。共享初始教师只计一次，证据副本与预检不重复计费；在途调用尚未返回的用量未知，实际美元账单未知。阶段末独立人类对齐评价用量后续另列。", '',
             '| 分支 | 研究阶段 | SDK 状态 | 实际已记录请求 |', '|---|---|---|---:|']
    for r in research:
        cost = next((s for s in ledger['sessions'] if s['session'] == f"{r['arm']}/{r['stage']}"), {})
        rows.append(f"| {r['arm']} | {r['stage']} | {r['status'].get('status', '未知')} | {cost.get('request_count_observed', '未知')} |")
    if any(r['stage'] == 'compress-H03' for r in research):
        rows += ['', '既有 Prompt 版本差异：前两轮压缩使用 `source_snapshot/method_prompts/compression.txt`，第三轮沿原驱动使用 `versions/V019/prompts/compression.txt`（增加主问题聚焦等记录）。这不是本轮运行中的临时修改，但跨轮变化不能全部归因于教师记忆；每阶段实际路径在 JSON 中保留。']
    rows += ['', '同轮 F/H 配对（保留所有计划配对；分数差只是描述性数值）：', '',
             '| 模型 | 轮次 | F 的 RGB 产物 | H 的 RGB 产物 | H−F | 两侧 RGB 会话完整 | 两侧冻结配置均匹配 |',
             '|---|---:|---:|---:|---:|---|---|']
    for pair in report['paired_results']:
        scores = [pair['results'][side]['automated_rgb_estimate'] for side in ('F', 'H')]
        delta = pair['automated_rgb_delta_H_minus_F']
        rows.append('| ' + ' | '.join(map(str, [ARMS[pair['arm']], pair['round'],
            scores[0] if scores[0] is not None else '未知', scores[1] if scores[1] is not None else '未知',
            delta if delta is not None else '未知',
            pair['both_rgb_sessions_completed'] if pair['both_rgb_sessions_completed'] is not None else '未知',
            pair['both_protocol_checks_matched'] if pair['both_protocol_checks_matched'] is not None else '未知'])) + ' |')
    rows += ['', '元数据限制：`study.json` 顶层 `model` 仍保留 Terra 模板值；本报告使用各 Student 实际会话配置和 Bridge 请求日志。底层服务未回报的模型标识保留未知，不修改历史记录。', '', '可追踪记录：[教师诊断／经验→压缩保留映射→真实学生操作→后续教师判断](teacher_hint_student_chain.json)。这里保留各角色原判断及不确定性，不将这些判断改写成独立核验事实。', '', '图像：', '', '- [三模型 B00 与参考图](B00_contact_sheet.png)']
    rows += [f'- [{path.stem}]({path.name})' for path in sorted(OUT.glob('*_round_*.png'))]
    rows += [f'- [{path.stem}：全部运行]({path.name})' for path in sorted(OUT.glob('*_all_runs.png'))]
    if (OUT / 'terra_round_01_quantity_evidence.md').is_file():
        rows += ['', '[Terra 第一轮数量与布局的实际源码／场景证据](terra_round_01_quantity_evidence.md)：F01 构建 9 桌／9 椅，H01 构建 12 桌／16 椅。参考图可靠可见数量未知，不据部分画面变化宣称全面改善。']
    rows += ['', '限制：单个开发场景、每轮独立采样；仅凭一次分数变化不能证明因果收益或泛化。SDK 正常退出、文件交付、独立再生成及视觉质量是分别记录的事件。请求与 Token 以保存的模型日志为准，实际美元账单未知。']
    (OUT / 'PROGRESS.md').write_text('\n'.join(rows) + '\n')
    print(json.dumps({'at': report['created_at_utc'], 'runs': len(runs), 'completed_students': sum(r['sdk_state'] == 'completed' for r in runs), 'research_stages': len(research), 'report': str(OUT / 'PROGRESS.md')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
