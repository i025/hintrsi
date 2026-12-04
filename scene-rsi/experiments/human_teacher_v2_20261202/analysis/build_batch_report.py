"""Build a passive report from one saved progress snapshot, without experiments."""
import collections
import difflib
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'analysis'
p = json.loads((OUT / 'progress.json').read_text())
ledger = p['observed_cost_ledger']
models = {'terra': 'gpt-6.1-terra', 'astra': 'gpt-6-astra', 'sol': 'gpt-6.1-sol'}


def read(path):
    return json.loads(path.read_text()) if path.is_file() else {}


def link(path, title):
    return f'[{title}]({Path(path).relative_to(ROOT).as_posix()})'.replace('](', '](../', 1)


costs = {}
for session in ledger['sessions']:
    stage = session['session'].split('/')[-1]
    group = stage if stage in ('student', 'rgb_evaluation') else 'compressor' if stage.startswith('compress') else 'teacher'
    item = costs.setdefault(group, {'sessions': 0, 'requests': 0, 'usage_records': 0,
        'tokens': {k: 0 for k in ledger['tokens_observed']}, 'supervisor_seconds_known_sum': 0,
        'requests_without_usage': [], 'reported_child_cpu_seconds_known_sum': 0,
        'max_session_sampled_rss_mib': None})
    item['sessions'] += 1
    item['requests'] += session['request_count_observed']
    item['usage_records'] += session['usage_records_observed']
    item['supervisor_seconds_known_sum'] += session['supervisor_seconds'] or 0
    item['requests_without_usage'] += [{'session': session['session'], 'request_id': q} for q in session['requests_without_observed_usage']]
    state = read(Path(session['directory']) / 'status.json')
    item['reported_child_cpu_seconds_known_sum'] += (state.get('child_user_cpu_seconds') or 0) + (state.get('child_system_cpu_seconds') or 0)
    rss = state.get('peak_sampled_rss_sum_mib')
    if rss is not None:
        item['max_session_sampled_rss_mib'] = max(rss, item['max_session_sampled_rss_mib'] or 0)
    for token, value in session['tokens'].items():
        item['tokens'][token] += value

teacher_audit = []
for research in p['research']:
    if research['stage'].startswith('compress'):
        continue
    directory = Path(research['directory'])
    index = read(directory / 'inputs' / 'evidence_index.json')
    grants = index.get('selections', {}).get('development_gt', [])
    gt_paths = [g['path'] for g in grants]
    trajectory = read(directory / 'session' / 'capture' / 'trajs.json')
    tool_inputs = []
    for serialized in [trajectory.get('trajectories', {}).get('main_agent', '')]:
        for line in serialized.splitlines():
            event = json.loads(line)
            if event.get('type') != 'assistant':
                continue
            for block in event.get('message', {}).get('content', []):
                if isinstance(block, dict) and 'name' in block and 'input' in block:
                    tool_inputs.append(block)
    gt_references = [dict(tool_id=t.get('id'), tool=t['name'], input=t['input']) for t in tool_inputs
                     if any(path in json.dumps(t['input']) for path in gt_paths)]
    tools = research['teacher_evidence'].get('tool_records', [])
    teacher_audit.append({
        'arm': research['arm'], 'stage': research['stage'],
        'status_path': str(directory / 'session' / 'status.json'),
        'sdk_session_id': research['status'].get('sdk_session_id'),
        'resumed_from_session_id': research['status'].get('resumed_from_session_id'),
        'fork_session': research['status'].get('fork_session'),
        'actual_sdk_tool_inputs': len(tool_inputs), 'authorized_gt_paths': gt_paths,
        'tool_inputs_explicitly_referencing_gt_paths': gt_references,
        'gt_access_limit': 'Checks explicit selected GT path references in actual tool inputs only. Reading the evidence index is not reading GT content; absence does not prove all possible alias-based access was impossible.',
        'inspection_tools': dict(collections.Counter(t['operation'] for t in tools)),
        'inspection_failures': [t['id'] for t in tools if t.get('exit_code') not in (0, None)],
        'teacher_evidence_path': str(directory / 'human_teacher_evidence.json'),
        'diagnosis_path': str(directory / 'session/workspace/diagnosis.json'),
        'result_path': str(directory / 'session/workspace/result.json'),
    })
technical = []
for run in p['runs']:
    directory = ROOT / run['arm'] / 'study/runs' / run['label'] / 'evaluation'
    record = read(directory / 'technical.json')
    if record:
        technical.append({'arm': run['arm'], 'run': run['label'], 'path': str(directory / 'technical.json'),
                          'stage_seconds': {k: v.get('seconds') for k, v in record.items()},
                          'stage_statuses': {k: v.get('status') for k, v in record.items()}})

completed = [r for r in p['runs'] if r['sdk_state'] == 'completed']
workflow = [{'arm': r['arm'], 'run': r['label'], 'status': r['round_workflow'].get('status'),
             'checkpoint_count': len(r['round_workflow'].get('checkpoints', [])),
             'observation_count': len(r['round_workflow'].get('observations', [])),
             'revision_link_count': len(r['round_workflow'].get('revision_links', [])),
             'reminders': r['round_workflow'].get('reminders'),
             'selection': r['round_workflow'].get('selection'),
             'missing_requirements': r['round_workflow'].get('missing_requirements')} for r in p['runs']]
chain = read(OUT / 'teacher_hint_student_chain.json')['chains']
chain_audit = [{'arm': c['arm'], 'round': c['round'],
                'word_count_reported_by_compressor': c['compression']['word_count_reported_by_compressor'],
                'retention_entries': len(c['compression']['retention_map']),
                'nonmatching_quotes': sum(m['quote_exactly_present_in_saved_hint'] is False for m in c['compression']['retention_map']),
                'saved_hint_matches': c['actual_student_execution']['saved_hint_matches_compressor'],
                'message_roles_containing_hint': c['actual_student_execution']['initial_model_message_roles_containing_exact_saved_hint']} for c in chain]
old = ROOT / 'terra/study/source_snapshot/method_prompts/compression.txt'
new = ROOT / 'versions/V019/prompts/compression.txt'
(OUT / 'compression_H01_H02_vs_H03.diff').write_text(''.join(difflib.unified_diff(old.read_text().splitlines(True), new.read_text().splitlines(True), fromfile=str(old), tofile=str(new))))
summary = {'snapshot_time': p['created_at_utc'], 'scope': 'Passive evidence organization only; no new model or Blender calls.',
           'cost_groups': costs, 'teacher_access_and_session_audit': teacher_audit,
           'technical_stage_costs': technical, 'student_workflows': workflow, 'hint_delivery_audit': chain_audit,
           'limitations': ['Explicit-path GT scan is not a full filesystem access audit.', 'Mechanical workflow links are not semantic proof.', 'RGB model estimates are not user preference.', 'In-flight usage and dollar billing remain unknown.']}
(OUT / 'BATCH_EVIDENCE.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')

rows = ['# 合并人类对齐教师：三模型三轮开发实验记录', '',
        f"本报告冻结于 **{p['created_at_utc']}**，对应[原始状态快照](snapshots/{datetime.fromisoformat(p['created_at_utc']).strftime('%Y%m%dT%H%M%SZ')}.json)。这是阶段性收尾记录：21 次计划 Student 中 **{len(completed)} 次完成**，Astra H03 在此快照中仍运行；阶段末独立人类对齐评价尚未执行。后续状态应由新的真实结果补充，不能把此处未知补为成功。", '',
        '当前证据支持“同一教师会话能够检查实际 Blender 场景、纠正自己的旧诊断并生成下一轮语言指导”。它尚不支持“合并教师必然改善重建”“持续记忆造成提升”或“用户更喜欢 H 组”。实际 F/H 结果有升有降，且存在渲染协议偏离及一次未完整结束的 RGB 评价。', '',
        '## 1. 实验边界、模型和预算', '',
        '只使用一个已有开发场景：参考 RGB 的来源记录为 `office_s1612374791/color.png`。该场景已经用于先前开发，不是新的最终留出测试。本次从同一 RGB 初始化的 camera-only 场景和冻结 K0 库开始；每次 Student 是独立会话，不继承前一轮学生源码、几何或会话。学生看不到原始 GT、GT 相机或 GT 世界坐标。', '',
        '每个模型执行 B00（无 Hint）、三次固定组 F 和三次适配组 H，共21次。F 每轮都独立重建且不接收教师反馈；H 每轮接收重新压缩的语言 Hint。三分支并行，分支内按计划执行；实际顺序包含 F01/H01、H02/F02、F03/H03，不能宣称同轮两组在同一时刻执行。没有运行旧 N 方法、CTCD、Acquisition、能力生成或晋升。', '',
        '| 角色 | 实际请求模型／推理强度 | 每阶段资源与预算 |',
        '|---|---|---|',
        '| Student | Terra、Astra、Sol 三模型，均 low | 900秒、最多24次模型请求、4 CPU；最多2次流程提醒 |',
        '| 初始教师与持续复盘 | gpt-6-astra / medium | 1500秒、18次请求、4 CPU、最多2次检查渲染 |',
        '| 独立 Hint 压缩器 | gpt-6-astra / medium | 600秒、4次请求、4 CPU；Hint 总计最多500词 |',
        '| 独立 RGB 评价器 | gpt-6.1-terra / low | 360秒、4次请求；只评对应匿名图像 |',
        '| 技术评价 | 原冻结本地评价实现 | 每项目180秒；再生成、场景、图像辅助指标及轨迹提取 |', '',
        'CPU 绑定分别为 Terra 2–5、Astra 6–9、Sol 10–13。冻结主渲染为 CPU Cycles、640×360、32 samples、AgX，完整记录见[冻结相机与渲染配置](../terra/study/frozen_views/development/1.json)。资源配置不等于实际CPU核时，实际成本另列。', '',
        '模型身份以实际 session/status 与 Bridge 请求为依据：`study.json` 顶层仍保留 Terra 模板值，不能据此断定 Astra/Sol 用错模型。底层服务没有回报的模型标识仍未知。源码来自已审查 `58e96e7`；HAT-V003 为教师状态描述修正，旧源码与准备记录保留。第三轮的既有 V019 压缩 Prompt 差异见第7节。', '',
        '## 2. 实际执行链路', '',
        '```text\n共享初始教师：参考RGB＋用户优先级＋冻结Jstar＋可选开发GT权限\n  → 冻结完整Hint（只生成和计费一次）\n  → 为三个模型分别分叉教师会话\n每分支：B00 → 同会话复盘 → 压缩H01 → F01/H01独立重建与评价\n  → 同会话复盘H01 → 压缩H02 → H02/F02独立重建与评价\n  → 同会话复盘H02 → 压缩H03 → F03/H03独立重建与评价\n学习结束 → 独立人类对齐评价（本快照尚未执行）\n```', '',
        '实际教师以同一 Agent 同时承担冻结人类对齐知识的使用、图像评价、Blender 查证和 Hint 复盘；压缩器仍是单独会话。教师不获得固定组 F 的反馈。本报告和助手只读观察不回流教师或学生；没有新增人工偏好标签。', '',
        '20个已结束学生的工作流记录均为 completed，均保存2或3个检查点并发生相应图像读取；机械记录检测到读图后的源码变化及学生最终版本选择。`revision_links` 会包含跨检查点关联，不能将其数量当作独立修订次数；读取不证明理解，源码变化不证明有效改进，选择理由是学生自己的判断。详见[BATCH_EVIDENCE.json](BATCH_EVIDENCE.json)中的 `student_workflows`。', '',
        '## 3. 全部计划结果', '',
        '下表分数由独立 RGB 模型产生，**不是人类评分、不是用户偏好**。技术再生成成功也不表示视觉或结构正确。所有运行保留，没有按分数只展示最佳图。', '',
        '| 模型 | 运行 | Student SDK | 三项交付 | 源码再生成 | RGB产物／RGB会话 | Student请求 |',
        '|---|---|---|---|---|---|---:|']
for r in p['runs']:
    score = r['automated_rgb_estimate']
    score_text = str(score) if score is not None else '未知'
    artifact = link(ROOT/r['arm']/'study/runs'/r['label']/'evaluation/feedback.json', score_text) if r['paths']['feedback'] else score_text
    rows.append(f"| {models[r['arm']]} | {r['label']} | {r['sdk_state']} | {(r['delivery'] or {}).get('required_files_present', '未知')} | {r['technical_statuses'].get('reproduction', '未执行')} | {artifact} / {r['visual_sdk_status']} | {r['student_costs'].get('requests', '未知')} |")
rows += ['', '同轮配对差值保留所有9组计划记录；未知不赋零。', '',
         '| 模型 | 轮次 | F | H | H−F | 两侧RGB会话完整 | 两侧冻结协议匹配 |',
         '|---|---:|---:|---:|---:|---|---|']
for pair in p['paired_results']:
    f,h = (pair['results'][s]['automated_rgb_estimate'] for s in ('F','H'))
    values = [models[pair['arm']], pair['round'], f, h, pair['automated_rgb_delta_H_minus_F'], pair['both_rgb_sessions_completed'], pair['both_protocol_checks_matched']]
    rows.append('| '+' | '.join('未知' if v is None else str(v) for v in values)+' |')
rows += ['', '在当前8组已有分数产物的配对中，4组H较高、4组较低；其中包含Astra F01未完整会话和Sol协议偏离，不能当作8组同等质量的有效独立样本。Terra三轮H−F为+7、−7、+4，方向不稳定；Astra前两轮为−6、−4；Sol为−7、+4、+10，但每轮至少一侧违反冻结samples配置。没有计算综合胜率或显著性，也没有从这些变化得出用户偏好结论。', '',
         '实际图片：[B00与参考](B00_contact_sheet.png)、[Terra全部运行](terra_all_runs.png)、[Sol全部运行](sol_all_runs.png)。Astra第三轮未结束，当前提供[第1轮](astra_round_01.png)与[第2轮](astra_round_02.png)。各图的同名JSON保存全部原图来源，处理仅为等比例缩放和排版。', '',
         '## 4. 持续教师会话与真实查证', '',
         '公共初始会话为 `87321640-a00a-4b03-942d-69704b7cfa32`。首次B00复盘从它分叉；之后H01、H02复盘恢复各自分支，`fork_session=false`。', '',
         '| 分支 | B00、H01、H02实际持续SDK ID |', '|---|---|',
         '| Terra | `7f8f07e1-0b04-43be-97ee-2f49e61b6344` |',
         '| Astra | `c4920b7a-1a41-4fad-a8ad-aac703806607` |',
         '| Sol | `37cd43b1-3bbf-4977-95cb-7f5588e29838` |', '',
         '会话身份证明实际恢复关系，但不证明长上下文中每条历史都完整保留，也不证明记忆带来收益。成本与访问核对保存于[BATCH_EVIDENCE.json](BATCH_EVIDENCE.json)。9次复盘保存45次真实Blender检查调用（含12次诊断渲染），这些工具记录未出现非零退出码；工具结果也不能证明未检查的结构正确。', '',
         '### Terra：纠正“填满画面”与数量之间的混淆', '',
         'Teacher 在H01指出，颜色和椅背有所变化，但规则细分和统一朝向仍有问题；更密集的修订被学生自己拒绝。只读核对现有源码与场景结果显示：F01构建9桌/9椅，H01最终构建12桌/16椅。这是构建总量，不能替代参考RGB的可靠可见数量。见[数量与布局证据](terra_round_01_quantity_evidence.md)。', '',
         'H02复盘认为前景占比提高、上方墙线消失，但家具集中左侧、右侧仍空，椅壳形状和桌面/地板外观仍不匹配；左椅轮廓的局部变化值得保留。它没有将历史“数量错误”强行认定为已证实GT事实。真实[H02诊断](../terra/study/research/review-H02/session/workspace/diagnosis.json)及[复盘结果](../terra/study/research/review-H02/session/workspace/result.json)保留优先级、证据和限制。', '',
         '### Astra：可见性、净空和旧诊断的撤回', '',
         'H01教师通过场景列表、对象检查、空间关系量测与诊断图，认为右柜灯重新可见，但柜体与后排桌面可能穿插；并承认上一轮可见性指导缺少整物体净空限定。包围盒和图像只能支持近似判断，不是精确Mesh相交证明。', '',
         'H02教师再次量测当前对象对后，将先前柜/桌冲突标为已不持续，保留椅背尖窄轮廓、桌面浅色区域缺失等新判断。这说明有实际检查后修正旧诊断的行为，不能证明由Hint造成问题解决。见[H01证据](../astra/study/research/review-H01/human_teacher_evidence.json)、[H02证据](../astra/study/research/review-H02/human_teacher_evidence.json)和[H02结果](../astra/study/research/review-H02/session/workspace/result.json)。', '',
         '### Sol：异常暗块的实际对象定位', '',
         'H01教师检查到 `Caster wheel.044`（O0096）异常放大，其世界AABB约为2.24×2×2；在E0009诊断渲染中只隐藏此对象，右前暗块消失。这个操作定位了可见异常的对象来源，不是控制器替学生修复。对照图见[原交付／教师诊断](sol_H01_teacher_diagnostic.png)，原始检查见[E0008](../sol/study/research/review-H01/session/workspace/evidence/E0008/result.json)与[E0009](../sol/study/research/review-H01/session/workspace/evidence/E0009/result.json)。', '',
         'H02教师通过当前椅子的局部图和源码发现，壳体连续性与暗反射是应保留的当前特征，不能机械沿用H01“异常轮子”“方盒椅”诊断；但前景椅脚被裁切、近右桌面浅色区域缺失仍需关注。见[H02结果](../sol/study/research/review-H02/session/workspace/result.json)。这是教师模型判断，不是新的人类标注或独立效果验证。', '',
         '## 5. 从诊断到压缩Hint，再到学生动作', '',
         '所有9份实际压缩Hint都保存完整保留映射；报告核对的非空引用均在对应Hint原文中出现。保存的学生 `inputs/hint.txt` 与压缩产物一致，第一条真实Bridge请求的system消息包含完整Hint。此处确认的是传递链路，不是学生必然执行。', '',
         '| 分支 | H01/H02/H03压缩器报告词数 | 保留映射条目数 |', '|---|---|---|',
         '| Terra | 436 / 440 / 464 | 11 / 22 / 11 |',
         '| Astra | 444 / 446 / 467 | 13 / 11 / 12 |',
         '| Sol | 436 / 452 / 471 | 8 / 15 / 19 |', '',
         '三分支H01与H02的后续复盘均为 `PARTIALLY_USED`：教师将实际源码、执行差异、图像和保留映射相对照，区分压缩遗漏、存在但未观察到采用、已尝试但效果不足。没有据此证明学生有意忽视指导，也没有认定所有问题来自压缩。H03尚无后续教师复盘；传递成功不补写为采用成功。完整逐项记录见[teacher_hint_student_chain.json](teacher_hint_student_chain.json)。', '',
         '## 6. GT授权、实际读取和人类对齐的边界', '',
         '初始教师与各复盘的输入授权包含开发 `scene.blend`、`GT.json`、`objects_in_view.json`、`metadata.json` 和实例分割图，权限存在不代表读取了内容。现有教师结果明确报告未使用GT；本报告进一步检查各阶段实际SDK工具输入，未发现显式引用其授权GT文件路径的调用。证据索引读取只能证明看到权限/路径，不能算GT内容查证。', '',
         '此项检查是显式路径核对，不能排除所有理论上的别名访问；因此结论限于“本批保存的调查证据未显示GT内容使用”，不声称完整文件系统审计。教师查证工具操作的是本分支学生交付的只读场景。GT权限映射、工具输入计数和限制见[BATCH_EVIDENCE.json](BATCH_EVIDENCE.json)。本批不能据此证明GT辅助优于无GT。', '',
         '人类对齐的实际作用是：教师加载冻结Jstar知识和既有用户优先级，自行判断应检查的可见缺陷；并非每轮新增人工评分。Jstar仍为provisional，教师自己的诊断不能替代批次学习结束后的独立评价。RGB评价使用冻结独立入口，和上述教师判断分开记录。', '',
         '## 7. 协议偏离、局部失败与版本差异', '',
         '- Sol B00：samples 32→48；F01：32→40；F02与H02：均32→48；F03：32→40。H01与H03匹配冻结配置。第二轮双方偏差相同，不能写成两侧资源不同，但仍共同违反冻结协议。未修改交付或重跑以消除这些现象。',
         '- Astra F01独立RGB评价到达本阶段4次请求上限，实际ResultMessage含402 `Uniform model-call budget reached`，SDK为incomplete。已有76分真实产物，但它是未完整会话产物，不是正常完成评价；此402不表示账户额度耗尽。原始[状态](../astra/study/runs/F01/evaluation/visual/session/status.json)和[轨迹](../astra/study/runs/F01/evaluation/visual/session/capture/trajs.json)保留。',
         '- H01/H02压缩器使用各分支 `source_snapshot/method_prompts/compression.txt`；H03沿用既有 `versions/V019/prompts/compression.txt`。V019新增主要问题聚焦、最多两个次要问题、可证伪观察及 `guidance_focus` 等记录，同时仍要求覆盖累积纠错。并非本批中途新增修改，但跨轮变化同时包含Prompt差别，不能单独归因于记忆或合并教师。见[实际Prompt差异](compression_H01_H02_vs_H03.diff)。',
         '- `study.json`旧模板模型字段未修改；请求模型以实际会话为准。技术完成、交付完整、视觉会话完整和视觉质量分别记录，不能用批次job finished掩盖局部未完成。',
         '- 真实模型／流程预检与此前工程修复记录保留在原目录，未并入本报告正式请求总数；早期发布脚本Python环境错误及改用原环境后的成功记录见[publication_attempts.jsonl](publication_attempts.jsonl)，它不是Student失败。', '',
         '## 8. 实际成本与资源口径', '',
         f"当前直接会话日志共 **{ledger['request_count_observed']}次请求**。按角色只统计顶层真实日志，公共初始教师计一次，不重复计证据副本或预检。Astra H03仍在途，以下是观测下界，不是最终账单。", '',
         '| 角色 | 会话数 | 请求数／已有用量记录 | 输入Token | 缓存输入Token | 输出Token | 推理输出Token | 已知监督秒数之和 |',
         '|---|---:|---:|---:|---:|---:|---:|---:|']
labels={'student':'Student','rgb_evaluation':'独立RGB评价','teacher':'共享初始＋持续教师','compressor':'压缩器'}
for group in ('student','teacher','compressor','rgb_evaluation'):
    c=costs[group];t=c['tokens']
    rows.append(f"| {labels[group]} | {c['sessions']} | {c['requests']} / {c['usage_records']} | {t['input_tokens']:,} | {t['cached_input_tokens']:,} | {t['output_tokens']:,} | {t['reasoning_output_tokens']:,} | {c['supervisor_seconds_known_sum']:.1f} |")
technical_seconds=sum(v or 0 for t in technical for v in t['stage_seconds'].values())
tokens=ledger['tokens_observed']
rows += ['',f"已记录输入Token {tokens['input_tokens']:,}、输出 {tokens['output_tokens']:,}、缓存输入 {tokens['cached_input_tokens']:,}、推理输出 {tokens['reasoning_output_tokens']:,}；cache-write为{tokens['cache_write_input_tokens']}。这些是日志字段，缓存／推理可能属于对应总量的子类，不将所有字段相加成计费Token。{sum(len(c['requests_without_usage']) for c in costs.values())}条在途请求尚无用量返回。**实际美元账单未知**，不能用CLI会话Token猜成API账单或账户百分比。", '',
         f"20个已有技术评价的项目耗时之和为{technical_seconds:.1f}秒；该部分与模型会话分别记录。全部已知模型监督秒数之和为{sum(c['supervisor_seconds_known_sum'] for c in costs.values()):.1f}秒，因为三分支并行且当前仍运行，不等于总墙钟。按已公布启动02:25:52 UTC到本快照约90.8分钟。", '',
         '各角色报告的子进程CPU和采样RSS明细保存在 `BATCH_EVIDENCE.json/cost_groups`，它们的范围是监督器所记录的子进程和离散采样，不是共享服务器精确全量能耗或独立的渲染CPU核时。不同会话峰值不能相加成同时峰值；不追溯改写旧资源统计。阶段末独立人类对齐评价尚未发生，成本未计入。', '',
         '## 9. 当前可回答与不可回答的问题', '',
         '可以确认：三模型独立学生与固定/Hint配对真实执行；共享初始教师分叉后持续恢复；教师实际使用Blender证据查证并修正诊断；压缩Hint确实进入学生模型上下文；学生实际读图、改源码、再渲染并选择保存版本。', '',
         '尚不能确认：合并教师比旧分离架构更好、持久上下文有独立收益、GT实际提供了收益、RGB提高对应人类偏好、某项Hint导致具体修复、能力或效果能泛化到新场景。单场景重复运行不是多个独立任务；本批没有旧教师架构的同期消融，跨轮还存在Prompt差异及协议偏离。', '',
         '待收尾：Astra H03的实际终止状态、交付与评价；三分支学习关闭后独立人类对齐评价；最终请求/Token/时间和全部图像。收尾应保留失败与未知，不按分数重采样挑选。此报告仅被动读取既有证据，无新实验模型调用、无Blender执行、无学生代码修改，也不向教师输入任何报告结论。', '',
         '证据入口：[progress.json](progress.json)、[成本与会话核对](BATCH_EVIDENCE.json)、[教师到学生传递链](teacher_hint_student_chain.json)、[首轮记录](FIRST_ROUND_REPORT.md)。先前已发布的在途快照为 [b16b40a](https://github.com/i025/hintrsi/commit/b16b40a23c618887102436ef1d2360f69fff45cf)，其采集约03:05；本报告及后续数据不应误写为已经包含在该旧提交中。']
(OUT / 'BATCH_REPORT.md').write_text('\n'.join(rows)+'\n')
print(json.dumps({'report':str(OUT/'BATCH_REPORT.md'),'snapshot':p['created_at_utc'],'completed':len(completed),'teacher_gt_grants':[len(t['authorized_gt_paths']) for t in teacher_audit],'explicit_gt_tool_references':[len(t['tool_inputs_explicitly_referencing_gt_paths']) for t in teacher_audit], 'costs':costs, 'technical_seconds':technical_seconds},ensure_ascii=False))
