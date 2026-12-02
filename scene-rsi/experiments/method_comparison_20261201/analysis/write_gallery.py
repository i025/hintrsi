"""Write a local gallery of actual experiment files without selecting or scoring runs."""
import argparse
from datetime import datetime, timezone
from html import escape
import json
import os
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
GROUPS = {'B': 'B00 · 独立开发种子', 'F': 'F · 固定组',
          'N': 'N · 原方法：继承场景修订', 'H': 'H · 代码题风格：语言 Hint 后从头重建'}
STATUS = {'not_started': '未开始', 'started': '进行中', 'running': '进行中',
          'finished': '流程已结束', 'completed': '执行完成', 'failed': '失败',
          'stopped': '已停止', 'interrupted': '已中断', 'timeout': '超时',
          'timed_out': '超时', 'files_present_unvalidated': '交付文件齐全，尚不代表验证通过',
          'partial': '部分完成', 'incomplete': '未完成', 'missing_files': '交付文件缺失',
          'missing': '缺失', 'unknown': '未知', 'not_run': '未执行'}


def read(path, default=None):
    return json.loads(path.read_text()) if path.is_file() else default


def text(value):
    return escape('未知 / 未记录' if value is None else str(value))


def status(value):
    return text(STATUS.get(value, value))


def actual_path(value, root, student=None):
    if not value:
        return None
    path = Path(value)
    if student and str(path).startswith('/capture/'):
        return student / 'capture' / path.relative_to('/capture')
    if student and str(path).startswith('/app/'):
        return student / 'workspace' / path.relative_to('/app')
    return path if path.is_absolute() else root / path


def href(path, output):
    return quote(os.path.relpath(path, output.parent), safe='/')


def link(path, label, output):
    if path and path.is_file():
        return f'<a href="{escape(href(path, output), quote=True)}">{text(label)}</a>'
    return f'<span class="muted">{text(label)}：未保存 / 未提供</span>'


def image(path, label, output):
    if not path or not path.is_file():
        return f'<figure><div class="empty">尚无对应图片</div><figcaption>{text(label)}</figcaption></figure>'
    url = escape(href(path, output), quote=True)
    return (f'<figure><a href="{url}"><img src="{url}" loading="lazy" '
            f'alt="{text(label)}"></a><figcaption>{text(label)}</figcaption></figure>')


def raw(value, title):
    if not value:
        return ''
    return f'<details><summary>{text(title)}</summary><pre>{text(json.dumps(value, ensure_ascii=False, indent=2))}</pre></details>'


def file_links(items, output):
    return '<div class="links">' + ' '.join(link(path, label, output) for path, label in items) + '</div>'


def run_card(run, model, reference, root, output, audit):
    arm, name = run['arm'], run['run_id']
    student = actual_path(run.get('student_directory'), root)
    execution, delivery = run.get('execution') or {}, run.get('delivery') or {}
    workflow, lineage = run.get('workflow') or {}, run.get('lineage') or {}
    plan, job = run.get('planned') or {}, run.get('job') or {}
    files = run.get('files') or {}
    final = actual_path(files.get('final.png'), root, student)
    own_reference = actual_path(run.get('reference_image'), root, student)
    reference_label = '学生本次保存的参考图' if own_reference else '该模型的冻结任务参考图（非交付）'
    parts = [f'<article class="run" id="{text(arm)}-{text(name)}" data-run="{text(arm)}/{text(name)}">',
        f'<h4>{text(name)} <span>{text(model)}</span></h4>',
        '<dl class="facts">', f'<div><dt>计划 / 调度</dt><dd>{status(plan.get("status", job.get("status")))}</dd></div>',
        f'<div><dt>SDK 执行</dt><dd>{status(run.get("sdk_status") or execution.get("sdk_status") or execution.get("status"))}</dd></div>',
        f'<div><dt>交付状态</dt><dd>{status(delivery.get("status"))}</dd></div>',
        f'<div><dt>停止原因</dt><dd>{text(execution.get("stop_reason"))}</dd></div>', '</dl>',
        '<div class="image-pair">', image(own_reference or reference, reference_label, output),
        image(final, '实际交付 final.png（不是评价者重新渲染）', output), '</div>']
    audit_row = audit.get((arm, name)) or {}
    if audit_row.get('run_directory') and student and Path(audit_row['run_directory']) != student:
        audit_row = {}
    activity = audit_row.get('within_round') or run.get('round_activity') or {}
    revisions = activity.get('sequential_observed_source_revisions')
    activity_label = '已完成轨迹审查' if audit_row.get('audit_status') == 'complete' else '当前可用记录，可能尚未完成审查'
    checkpoints = workflow.get('checkpoints') or []
    observations = workflow.get('observations') or []
    selected = workflow.get('selection') or {}
    parts += ['<div class="activity">',
        f'<p>实际修订次数（相邻执行审查）：<strong>{text(revisions) if revisions is not None else "待轨迹审查 / 尚不能确定"}</strong>。'
        f'已记录检查点 {len(checkpoints) if run.get("workflow") is not None else "未知"} 个；'
        f'读图事件 {len(observations) if run.get("workflow") is not None else "未知"} 次。</p>',
        f'<p class="muted">计数状态：{activity_label}。未结束运行的计数不是最终次数。</p>',
        '<p class="muted">修订次数仅描述前图读取后、下一次实际执行前的源码变化；不代表语义修复正确或质量改善。原始 revision_links 数量不作为修订次数。</p>',
        f'<p>学生选中版本：<code>{text(selected.get("checkpoint_id"))}</code></p>',
        raw(selected, '学生的选择记录与理由（原文，不代表评价结论）'),
        raw(activity, '轨迹审查计数与未知项'), '</div>']
    capture = student / 'capture' if student else None
    parts += [file_links([
        (actual_path(files.get('build.py'), root, student), '实际 build.py'),
        (actual_path(files.get('scene.blend'), root, student), '实际 scene.blend'),
        (actual_path(run.get('trajectory'), root, student), 'SDK 轨迹'),
        (capture / 'round_workflow.json' if capture else None, '轮内流程原始记录'),
        (actual_path(lineage.get('input_configuration'), root), '学生实际输入'),
        (actual_path(lineage.get('hint_source'), root), '本次 Hint 来源'),
        (actual_path(execution.get('status_record'), root), '执行状态'),
        (actual_path(execution.get('usage_log'), root), 'Token 原始记录')], output)]
    parts.append(f'<p class="muted">学生调用：{text(execution.get("calls"))}；已报告 Token：{text(execution.get("reported_tokens"))}；'
                 f'学生耗时（秒）：{text(round(execution["student_seconds"], 1) if execution.get("student_seconds") is not None else None)}。</p>')
    attempts = run.get('student_attempts') or []
    parts.append(f'<details><summary>学生执行尝试（全部 {len(attempts)} 次，保留失败与续跑）</summary>')
    for index, attempt in enumerate(attempts, 1):
        attempt_path = actual_path(attempt.get('directory'), root)
        attempt_execution = attempt.get('execution') or {}
        attempt_delivery = attempt.get('delivery') or {}
        parts += [f'<section class="student-attempt" data-attempt="{text(attempt_path)}"><h5>学生尝试 {index} · '
            f'{"当前关联" if attempt.get("current_for_job") else "此前尝试 / 失败保留"} · {text(attempt_path.name if attempt_path else None)}</h5>',
            f'<p>SDK：{status(attempt.get("sdk_status") or attempt_execution.get("sdk_status") or attempt_execution.get("status"))}；'
            f'交付：{status(attempt_delivery.get("status"))}；请求：{text(attempt_execution.get("calls"))}；'
            f'已报告 Token：{text(attempt_execution.get("reported_tokens"))}；'
            f'无用量返回的请求：{text(len(attempt_execution["requests_without_usage"]) if isinstance(attempt_execution.get("requests_without_usage"), list) else None)}；'
            f'进程退出码：{text(attempt_execution.get("exit_code"))}（不代表交付或质量成功）。</p>',
            file_links([(actual_path(attempt_execution.get('status_record'), root), '该次 SDK 状态'),
                (actual_path(attempt.get('input_configuration'), root), '该次实际输入'),
                (actual_path(attempt.get('trajectory'), root), '该次原始轨迹'),
                (actual_path(attempt_execution.get('request_log'), root), '该次真实模型请求'),
                (actual_path(attempt_execution.get('usage_log'), root), '该次用量记录'),
                (attempt_path / 'result.json' if attempt_path else None, '该次交付与执行记录')], output),
            raw(attempt_execution.get('execution_error'), '该次执行异常'),
            raw(attempt.get('continuation'), '该次续跑来源与剩余预算'), '</section>']
    if not attempts:
        parts.append('<p class="muted">结果快照没有学生尝试清单；不据此推断没有历史失败。</p>')
    parts.append('</details>')
    parts.append(f'<details class="checkpoints"><summary>全部已记录中间检查点（{len(checkpoints)}）</summary>')
    if not checkpoints:
        parts.append('<p class="muted">此汇总中没有已保存检查点；不补造中间状态。</p>')
    for index, checkpoint in enumerate(checkpoints, 1):
        checkpoint_id = checkpoint.get('id')
        label = f'检查点 {index} · {checkpoint_id}'
        if checkpoint_id == selected.get('checkpoint_id'):
            label += ' · 学生选中'
        parts += [image(actual_path(checkpoint.get('image'), root, student), label, output),
            file_links([(actual_path(checkpoint.get('command'), root, student), '实际 Blender 命令'),
                        (actual_path(checkpoint.get('execution_result'), root, student), '执行结果')], output)]
    parts.append('</details>')
    evaluations = run.get('evaluations') or []
    parts.append(f'<details><summary>独立评价与意见记录（全部 {len(evaluations)} 次）</summary>')
    if not evaluations:
        parts.append('<p class="muted">尚无评价记录；不补评分。</p>')
    for index, evaluation in enumerate(evaluations, 1):
        path = actual_path(evaluation.get('directory'), root)
        evaluation_record = evaluation.get('record') or {}
        parts += [f'<section class="evaluation"><h5>评价记录 {index} · '
            f'{"当前关联" if evaluation.get("current_for_job") else "此前尝试 / 中断记录"}</h5>',
            f'<p>评价流程：{status(evaluation_record.get("status"))}；RGB 会话：{status((evaluation.get("rgb_session") or {}).get("status"))}；'
            f'人类对齐评价器：{status(evaluation.get("human_review_status"))}。</p>',
            file_links([(actual_path(evaluation.get('feedback'), root), '完整反馈'),
                (path / 'evaluation.json' if path else None, '评价执行记录'),
                (path / 'technical.json' if path else None, '独立技术复现'),
                (actual_path(evaluation.get('human_review_record'), root), '人类对齐模型原始反馈'),
                (actual_path(evaluation.get('human_evidence_index'), root), '评价器检查证据'),
                (actual_path(evaluation.get('assistant_visual_review'), root), 'Assistant 看图意见（非人类评分）'),
                (path / 'continuation.json' if path else None, '续评记录')], output), '</section>']
    parts += ['</details>', raw(plan.get('interruptions'), '调度保留的中断记录'),
              raw({'error': plan['error']} if plan.get('error') else None, '计划任务保留的异常'),
              raw(run.get('errors') or job.get('errors'), '实际异常记录'),
              raw(execution.get('execution_error'), '学生执行异常'),
              raw(workflow.get('missing_requirements'), '未满足的轮内流程项'), '</article>']
    return '\n'.join(parts)


def research_table(stages, root, output):
    parts = ['<details class="research"><summary>全部上层研究、Hint 与复盘记录</summary>',
             '<p>这里只链接实际记录。教师意见、Assistant 意见和人类对齐模型反馈均不是新增人类评分。</p>',
             '<table><thead><tr><th>模型分支 / 阶段</th><th>执行状态</th><th>原始文件</th></tr></thead><tbody>']
    for stage in stages:
        path = actual_path(stage.get('directory'), root)
        items = [(actual_path(stage.get('output'), root), '实际输出'),
                 (actual_path(stage.get('input_manifest'), root), '实际输入'),
                 (actual_path(stage.get('evidence_index'), root), '授权证据索引'),
                 (path / 'session/capture/trajs.json' if path else None, '实际轨迹')]
        items += [(actual_path(value, root), Path(value).name) for value in stage.get('hint_files') or []]
        parts.append(f'<tr><td>{text(stage.get("arm"))} / {text(stage.get("name"))}</td>'
                     f'<td>{status((stage.get("execution") or {}).get("status"))}</td>'
                     f'<td>{file_links(items, output)}</td></tr>')
    return '\n'.join(parts + ['</tbody></table></details>'])


STYLE = '''
*{box-sizing:border-box}body{margin:0;background:#f4f6f8;color:#172a3a;font:16px/1.65 system-ui,sans-serif}
main{max-width:1800px;margin:auto;padding:28px}h1{font-size:30px;line-height:1.3}h2{font-size:26px;margin-top:48px}
h3{font-size:20px;margin-top:28px}h4{font-size:18px;margin:0 0 12px}h4 span{display:block;font-size:13px;color:#627382}
h5{font-size:15px;margin:10px 0}.intro,.model-head{background:#e8eff4;padding:18px 22px;border-radius:10px}
.notice{border-left:4px solid #55788a;padding:8px 16px;background:#fff}.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px}
.run{background:#fff;border:1px solid #d8e0e7;border-radius:10px;padding:18px;min-width:0}.seed{max-width:880px}.muted{color:#637282;font-size:13px}
.facts{font-size:14px;margin:0 0 16px}.facts div{display:flex;gap:12px;border-bottom:1px solid #edf0f3;padding:5px 0}.facts dt{min-width:84px;color:#637282}.facts dd{margin:0;overflow-wrap:anywhere}
figure{margin:0 0 14px}img{display:block;width:100%;height:auto;background:#e7ebee;border-radius:5px}figcaption{font-size:12px;margin-top:6px;overflow-wrap:anywhere}
.image-pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.empty{min-height:140px;display:grid;place-items:center;background:#eff2f4;color:#74818b;border:1px dashed #bdc8d2;border-radius:5px}
.links{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:13px;margin:12px 0}a{color:#1a5f88;text-decoration:underline;text-underline-offset:3px}nav{display:flex;gap:18px;flex-wrap:wrap;margin:18px 0}
details{margin:14px 0;border-top:1px solid #e4e9ee;padding-top:10px}summary{cursor:pointer;font-weight:600}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:12px/1.6 ui-monospace,monospace;background:#f1f4f6;padding:12px;border-radius:5px}
code{font-size:12px;overflow-wrap:anywhere}.activity p{font-size:14px}.checkpoints figure{margin-top:15px}.evaluation{border-bottom:1px solid #e4e9ee;padding:8px 0}
table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:left;border-bottom:1px solid #d8e0e7;padding:10px;vertical-align:top}.research{overflow:auto}
@media(max-width:1150px){.grid{grid-template-columns:1fr}.image-pair{grid-template-columns:1fr 1fr}.run{max-width:950px}.seed{max-width:950px}}@media(max-width:600px){main{padding:16px}.image-pair{grid-template-columns:1fr}h1{font-size:25px}}
'''


def write_gallery(results_path, output):
    results_path, output = results_path.resolve(), output.resolve()
    root = results_path.parent
    data = read(results_path)
    audit_paths = [root / f'analysis/round{number}_trajectory_audit.json' for number in (1, 2, 3)]
    audit_documents = [(path, read(path, {})) for path in audit_paths]
    audit = {(run['arm'], run['run_id']): run for _, document in audit_documents
             for run in document.get('runs', [])}
    runs = {(run['arm'], run['run_id']): run for run in data.get('runs', [])}
    arms = data.get('arms') or []
    usage = data.get('usage') or {}
    parts = ['<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        '<title>Scene RSI · 真实图片与过程浏览</title>', f'<style>{STYLE}</style></head><body><main>',
        '<header class="intro"><h1>Scene RSI：真实图片与过程浏览</h1>',
        '<p>按模型、轮次与 F / N / H 组展示全部计划任务。这里不排名，不挑选最佳结果，不把 RGB 模型分数当作你的喜好。</p>',
        f'<p class="muted">结果采集时间：{text(data.get("collected_at_utc"))}；页面生成时间：{text(datetime.now(timezone.utc).isoformat())}。'
        '流程状态来自结果快照，文件链接在页面生成时核实；运行中数据可能随后更新。</p>',
        '<p class="muted">专项轨迹审查更新时间：' + '；'.join(
            f'第 {number} 轮 {text(document.get("updated_at_utc"))}'
            for number, (_, document) in enumerate(audit_documents, 1)) + '。审查与汇总快照可能不是同一时刻。</p>',
        f'<p>已记录模型请求：{text(usage.get("known_logged_requests"))}；已报告 Token：{text(usage.get("reported_tokens"))}；'
        f'没有用量返回的请求：{text(usage.get("requests_without_usage"))}。实际计费未知。</p>',
        file_links([(results_path, '完整 results.json'), (root / 'protocol.json', '实验协议')] +
                   [(path, f'第 {number} 轮实际轨迹审查') for number, path in enumerate(audit_paths, 1)], output), '</header>',
        '<div class="notice"><p><strong>B00 是独立开发种子</strong>，不是每轮固定组。F 每轮从相同初始化独立重建且不接收教师反馈；'
        'N 第一轮继承 B00，后续继承上一轮 N 场景；H 每轮仅携带语言 Hint，从相同初始化重新构建。</p>',
        '<p>各学生自主选择轮内版本。SDK 结束、文件交付、独立技术复现和视觉质量分别记录。'
        'Assistant 看图意见不是人类标注；人类对齐评价器仍是模型判断，其对用户偏好的有效性尚属 provisional。</p></div>',
        '<nav>' + ' '.join(f'<a href="#model-{text(arm["arm"])}">{text(arm.get("student_model") or arm["arm"])}</a>' for arm in arms) + '</nav>']
    shown = []
    for arm_record in arms:
        arm = arm_record['arm']
        model = arm_record.get('student_model') or arm
        config = read(actual_path(arm_record.get('configuration'), root), {}) if arm_record.get('configuration') else {}
        tasks = (config.get('tasks') or {}).get('development') or []
        reference = actual_path(tasks[0].get('reference_image'), root) if tasks else None
        plans = {row['id']: row for row in arm_record.get('planned_jobs') or []}
        names = list(dict.fromkeys(list(plans) + [name for key, name in runs if key == arm]))
        for name in names:
            runs.setdefault((arm, name), {'arm': arm, 'run_id': name, 'group': name[:1],
                'round': int(name[1:]) if name[1:].isdigit() else None, 'planned': plans.get(name)})
        parts += [f'<section id="model-{text(arm)}"><div class="model-head"><h2>{text(model)}</h2>',
            file_links([(actual_path(arm_record.get('configuration'), root), '分支配置'),
                        (actual_path(arm_record.get('study_record'), root), '调度与所有计划任务'),
                        (actual_path(arm_record.get('comparison_record'), root), '原始比较记录')], output), '</div>']
        seed = runs.get((arm, 'B00'))
        if seed:
            parts += [f'<h3>{GROUPS["B"]}</h3><div class="seed">',
                      run_card(seed, model, reference, root, output, audit), '</div>']
            shown.append((arm, 'B00'))
        rounds = sorted({runs[(arm, name)].get('round') for name in names
            if runs[(arm, name)].get('group') in {'F', 'N', 'H'} and runs[(arm, name)].get('round') is not None})
        for number in rounds:
            parts.append(f'<h3>第 {number} 轮</h3><div class="grid">')
            for group in ['F', 'N', 'H']:
                entries = [runs[(arm, name)] for name in names if runs[(arm, name)].get('group') == group
                           and runs[(arm, name)].get('round') == number]
                parts.append(f'<div><h4>{GROUPS[group]}</h4>')
                if not entries:
                    parts.append('<p class="muted">此结果记录中没有对应计划；不推断已经执行。</p>')
                for run in entries:
                    parts.append(run_card(run, model, reference, root, output, audit))
                    shown.append((arm, run['run_id']))
                parts.append('</div>')
            parts.append('</div>')
        for name in names:
            if (arm, name) not in shown:
                parts += ['<h3>其他已保留尝试</h3>', run_card(runs[(arm, name)], model, reference, root, output, audit)]
                shown.append((arm, name))
        parts.append('</section>')
    parts += [research_table(data.get('research_stages') or [], root, output),
        raw(data.get('read_errors'), '采集时未能读取的记录'),
        '<footer><p class="muted">所有图片直接链接原始文件；没有拼图、重绘、视觉评分重算或研究结论。'
        '点击图片可打开原图。发布时需一并保留对应相对路径下的真实文件。</p></footer></main></body></html>']
    output.write_text('\n'.join(parts), encoding='utf-8')
    return {'output': str(output), 'displayed_runs': [f'{arm}/{name}' for arm, name in shown],
            'research_records': len(data.get('research_stages') or []), 'result_snapshot': str(results_path)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, default=ROOT / 'results.json')
    parser.add_argument('--output', type=Path, default=ROOT / 'REPORT.html')
    args = parser.parse_args()
    print(json.dumps(write_gallery(args.results, args.output), ensure_ascii=False, indent=2))
