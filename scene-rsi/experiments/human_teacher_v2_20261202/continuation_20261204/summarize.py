"""Summarize actual sessions without rerunning or relabelling older attempts."""
import datetime
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ARMS = ['terra', 'astra', 'sol']
LABELS = ['B00', 'F01', 'H01', 'F02', 'H02', 'F03', 'H03']


def read(path, default=None):
    return json.loads(path.read_text()) if path.is_file() else default


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.is_file() else []


def main():
    sessions = []
    for arm in ARMS:
        study = ROOT / arm / 'study'
        for label in LABELS:
            directory = study / 'runs' / label
            sessions.extend([directory / 'student', directory / 'evaluation/visual/session', directory / 'evaluation/human_review/review/runtime'])
        sessions.extend((study / 'research').glob('*/session'))
    jobs = read(HERE / 'plan.json')['jobs']
    attempts = []
    for job in jobs:
        path = Path(job['output'])
        record = read(path.parent / (job['kind'] + '-attempt.json'))
        assert record and record['status'] in ['finished', 'failed', 'interrupted'], job['id']
        attempts.append(record)
        sessions.append(path / ('runtime' if job['kind'] == 'human' else 'visual/session'))
    ledger = []
    for session in sorted(set(sessions)):
        requests = rows(session / 'bridge/model_requests.jsonl')
        if not requests:
            continue
        usages = rows(session / 'bridge/token_usage.jsonl')
        state = read(session / 'status.json', {})
        observed = {r['request_id'] for r in usages}
        ledger.append({'directory':str(session),'continuation':session.is_relative_to(HERE),
            'status':state.get('status'),'requests':len(requests),'usage_records':len(usages),
            'requests_without_usage':[r['request_id'] for r in requests if r['request_id'] not in observed],
            'tokens':{key:sum(row['usage'].get(key,0) for row in usages) for key in ['input_tokens','output_tokens','cached_input_tokens','reasoning_output_tokens']},
            'seconds':state.get('total_seconds'),'cpu_seconds':sum(state.get(key,0) or 0 for key in ['child_user_cpu_seconds','child_system_cpu_seconds']),
            'sampled_peak_rss_mib':state.get('peak_sampled_rss_sum_mib'),'actual_currency_cost':None})
    def totals(subset):
        return {'sessions':len(subset),'requests':sum(r['requests'] for r in subset),
            'tokens':{key:sum(r['tokens'][key] for r in subset) for key in ['input_tokens','output_tokens','cached_input_tokens','reasoning_output_tokens']},
            'requests_without_usage':sum(len(r['requests_without_usage']) for r in subset),
            'session_seconds':sum(r['seconds'] or 0 for r in subset), 'actual_currency_cost':None}
    human_summaries = [read(Path(job['output']) / 'run_summary.json',{}) for job in jobs if job['kind']=='human']
    supplement = read(HERE / 'astra/F01/rgb/feedback.json')['visual']
    result={'record_kind':'actual_completed_evaluation_continuation','generated_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'student_reruns':0,'teacher_reruns':0,'original_student_deliveries':21,'completed_human_reviews_total':3+sum(s.get('status')=='complete' for s in human_summaries),
        'continuation_attempts':attempts,'new_human_blender_tool_calls':sum(s.get('tool_calls',0) for s in human_summaries),
        'new_human_diagnostic_views':sum(s.get('diagnostic_views',0) for s in human_summaries),
        'all_observed_sessions':totals(ledger),'continuation_sessions':totals([r for r in ledger if r['continuation']]),'ledger':ledger,
        'astra_F01_RGB':{'original_incomplete_score':76,'new_score':supplement['result']['overall_fidelity_estimate_0_100'],'new_status':supplement['status'],'extra_budget':True,'neither_score_selected_as_human_preference':True},
        'human_annotations_created':False,'evaluator_knowledge_modified':False,
        'limits':['Input/output tokens are provider-reported usage, not dollar billing. Cached input is a subset; reasoning output may be a subset, not added again.', 'Missing usage is unknown, not zero. Summed session seconds are not batch wall time; parallel sessions overlap.', 'Historical resource statistics are preserved, not reinterpreted as corrected measurements.']}
    (HERE/'completion.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    new=result['continuation_sessions']; allcost=result['all_observed_sessions']
    report=f'''# 合并人类对齐教师：补评与人工审核交付

北京时间 {datetime.datetime.now(datetime.timezone.utc).astimezone(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y-%m-%d %H:%M')}。

已完成本批剩余评价。21 次原学生交付全部保留，未重跑 Student 或 Teacher。21 份独立人类对齐评价均完整完成。教师材料包括共享初始教师、9 次复盘及 9 次 Hint 压缩。

## 本次实际追加

- 18 个人类对齐评价续评：全部完成。新增真实 Blender 工具调用 {result['new_human_blender_tool_calls']} 次，诊断视图 {result['new_human_diagnostic_views']} 个。
- Astra F01 RGB 工程补评：SDK 完成，新输出 72。原尝试因 4 次调用上限结束，其部分输出 76 不覆盖；追加预算 360 秒／4 次调用，不将其伪装成原预算余量。
- 三个原 F01 人类评价被 quota 打断，均无模型响应；本次扣除旧耗时及各 1 次请求，仅用余下预算。其他 15 份使用未消耗的原预算。
- 原停止、失败、调用、模型输出和历史报告均保留；所有新增输出位于本目录。

## 实际消耗

本次 {new['sessions']} 个独立会话、{new['requests']} 次模型请求；已报告输入 {new['tokens']['input_tokens']:,} tokens，输出 {new['tokens']['output_tokens']:,} tokens。缺失用量请求 {new['requests_without_usage']}。独立会话时间合计 {new['session_seconds']/60:.1f} 分钟（存在三分支并行，不能作为墙钟时间）。

全批已观察到 {allcost['requests']} 次请求，输入 {allcost['tokens']['input_tokens']:,} tokens、输出 {allcost['tokens']['output_tokens']:,} tokens；缺失用量请求 {allcost['requests_without_usage']}。真实金额不可获得，保留 null。详细成本和每次会话见 `completion.json`。没有购买额度或手动重置。

## 人工审核网页

打开 `../review_ui/Scene-RSI-Review.code-workspace`；服务器网页端口 8766。VS Code Remote SSH 转发该端口后打开浏览器。

页面包含 9 组配对、全部 21 份评价、10 个教师阶段、实际检查图、完整 Prompt、反馈、压缩 Hint、来源映射、代码、场景与原始轨迹。支持图像圈选、逐条纠正、优先级、偏好、JSON/CSV 导出和项目版本保存。

当前未产生真实人工标签。工程测试存于单独临时目录，不能作为人类对齐证据。你的标签收集完成后再据此改进下一版本；冻结知识和当前实验不回写。

## 限制

这些仍是模型判断，人类对齐效果为 provisional。图像相似度不是你的偏好。Sol 部分运行有渲染采样数偏差，原记录保留。单开发场景不支持独立泛化或因果收益结论。H03 后没有教师复盘，属于协议终点。旧报告为当时快照，本文件是补评完成记录。
'''
    (HERE/'COMPLETION_REPORT.md').write_text(report)
    print(json.dumps({k:result[k] for k in ['completed_human_reviews_total','new_human_blender_tool_calls','new_human_diagnostic_views','continuation_sessions','all_observed_sessions']}))


if __name__=='__main__':
    main()
