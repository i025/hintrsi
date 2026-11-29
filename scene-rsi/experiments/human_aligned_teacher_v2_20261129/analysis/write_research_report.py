"""Write actual aggregate/public and detailed/private reports after experiments."""
from collections import defaultdict
from datetime import datetime,timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from reviews import ROOT,OLD,read,write,score,find_review,regression,artifact

def table(headers,rows):
    return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+['| '+' | '.join(str(x).replace('|','/') for x in row)+' |' for row in rows])

def main():
    freeze=read(ROOT/'configs/final_teacher_freeze.json');assert freeze,'Final Teacher must be frozen.'
    conditions=['T0','T1','T2','T3','A_R1','B_R1','C_R1','R2','R3']
    dev={c:score(c) for c in conditions if c in ['T0','T1','T2','T3'] or (ROOT/'configs/candidates'/(c+'.json')).exists()}
    independent={c:score(c,'independent') for c in ['T0','T1','T2','T3','A_R1','B_R1','C_R1','FINAL_V2']}
    write(ROOT/'analysis/final_development_metrics.json',dev);write(ROOT/'analysis/final_independent_metrics.json',independent)
    costs=read(ROOT/'analysis/attempt_metrics.json',[]);total=read(ROOT/'analysis/cost_totals.json',{})
    learner=read(ROOT/'analysis/learning_evidence.json',[]);adoption=read(ROOT/'analysis/pilot_adoption_evidence.json',[]);changes=read(ROOT/'analysis/pilot_state_changes.json',[])
    rows=[]
    for c,s in dev.items():
        k=s['mechanisms']['check'];rows.append([c,f'{s["paired_correct"]}/8',f'{s["paired_available"]}/8',f'{s["regression"]["correct"]}/12',f'{s["regression"]["available"]}/12',f'{k["scene_correct"]}/4',f'{k["scene_answered"]}/4',s['single_available']])
    dev_table=table(['教师','新开发偏好一致','有效配对','旧12题一致','旧题有效','MC场景改变正确','MC非unknown','单图有效'],rows)
    rows=[]
    for c,s in independent.items():
        uncertainty=f'{s["uncertain"]["correct"]}/{s["uncertain"]["total"]}' if s['uncertain']['total'] else '无标注'
        rows.append([c,f'{s["paired_correct"]}/{s["paired_total"]}',f'{s["paired_available"]}/{s["paired_total"]}',f'{s["similar"]["correct"]}/{s["similar"]["total"]}',uncertainty,f'{s["high_confidence"]["correct"]}/{s["high_confidence"]["total"]}'])
    test_table=table(['教师','独立偏好一致','有效配对','similar一致','uncertain一致','人工高置信度一致'],rows)
    proxy_rows=[];proxies=read(ROOT/'analysis/provisional_semantic_metrics.json',[])
    for condition in ['T0','T1','T2','T3','A_R1','B_R1','C_R1','R2','FINAL_V2']:
        columns=[condition]
        for split in ['development','independent']:
            group=[x for x in proxies if x['condition']==condition and x['split']==split and x['quote_verified_model_derived_human_units'] is not None]
            if not group:columns.append('未评估');continue
            full=sum(x['proposed_full_matches_with_real_quotes'] for x in group);partial=sum(x['proposed_partial_matches_with_real_quotes'] for x in group);units=sum(x['quote_verified_model_derived_human_units'] for x in group)
            columns.append(f'{full}完全建议 + {partial}部分建议 / {units}派生单位；{len(group)}例')
        proxy_rows.append(columns)
    proxy_table=table(['教师','开发：引用可核对的模型建议','独立：引用可核对的模型建议'],proxy_rows)
    selections=[]
    for number in [1,2,3]:
        v=read(ROOT/'analysis/selection'/('round_'+str(number)+'.json'),{});selections.append([number,v.get('parent'),v.get('retained'),v.get('reason')])
    rounds=table(['轮次','实际父版本','保留版本','证据决定'],selections)
    source_rows=[]
    for v in learner:
        source_rows.append([v['condition'],v['status']['status'],v.get('operational_instruction_words'),len(v['actual_tool_actions']),len(v['bash_actions']),len(v['actual_blender_executions']),','.join(v.get('functional_tool_claims_pending_verification',[])) or '无'])
    learning_table=table(['学习者','状态','入口词数','工具调用','Bash调用','Blender实际执行','候选可执行文件'],source_rows)
    groups=defaultdict(list)
    for c in costs:groups[c['role']].append(c)
    costrows=[]
    for role,records in groups.items():
        costrows.append([role,len(records),sum(x['model_requests'] for x in records),sum(x['input_tokens'] for x in records),sum(x['output_tokens'] for x in records),sum(x['cached_input_tokens'] for x in records),round(sum(x.get('elapsed_seconds') or 0 for x in records)),sum(x['backend_errors'] for x in records)])
    cost_table=table(['角色','尝试','请求','已记录Input','已记录Output','其中Cached Input','累计会话秒','后端错误'],costrows)
    pilot_rows=[]
    for v in adoption:
        status=read(ROOT/'pilot/students'/f'pilot-student-{v["scene"]}-{v["condition"]}/status.json',{})
        state=next((x for x in changes if x['scene']==v['scene'] and x['condition']==v['condition']),{})
        pilot_rows.append([v['scene'],v.get('scope','primary'),v['condition'],status.get('status'),v.get('actual_teacher_text_verbatim_in_initial_request'),v.get('teacher_guidance_words'),v['successful_blender_executions'],v.get('student_captured_new_scene'),v['final_render_present'],state.get('camera_changed'),state.get('materials_changed'),len(state.get('changed_geometry_objects',[]))])
    pilot_table=table(['开发起点','范围','条件','SDK状态','指导原文进入请求','指导词数','成功Blender调用','实际捕获新场景','学生最终图','相机变更','材质变更','同名几何对象变更数'],pilot_rows)
    machine=read(ROOT/'analysis/pilot_machine_progress_aggregate.json',{})
    machine_table=table(['Student条件','实际T0诊断数','机器场景进展类别','人类确认'],[
        [condition,summary['valid'],summary['scene_progress_machine_categories'],'未收到'] for condition,summary in machine.items()])
    generated=datetime.now(ZoneInfo('Asia/Shanghai')).isoformat();studied=read(ROOT/'configs/study.json')
    environment=read(ROOT/'configs/resource_environment.json',{})
    planned=read(ROOT/'analysis/planned_vs_actual.json',[])
    description=f'''# Human-Aligned Teacher V2 中文研究报告

生成时间：{generated}。目录记录开始：{studied['started_at_beijing']}。本轮为一个用户的 fidelity 教师对齐研究；正式 plausibility 标签仍缺失。模型权重固定，学习结果保存为可迁移操作工作流；这不是完整Scene RSI或模型微调。

## 真实结果概况

最终保留教师为 **{freeze['retained_from']}**，冻结时间为 {datetime.fromisoformat(freeze['frozen_at_utc']).astimezone(ZoneInfo('Asia/Shanghai')).isoformat()}（北京时间）。独立6题中FINAL_V2一致 {independent['FINAL_V2']['paired_correct']}/6，T0为 {independent['T0']['paired_correct']}/6，T3为 {independent['T3']['paired_correct']}/6；开发拟合改善没有在这批源场景留出上得到支持。最终冻结后没有根据独立答案修改或重新选择教师。是否产生候选、是否加载、是否实际调用工具、功能是否工作、Teacher 指标是否改善、Student 是否改善分别记录，不能互相替代。Student 的人类质量确认尚待第三批标注。

## 数据与信息隔离

复用第一批12条真实开发反馈及其48个历史 T0/T1/T2/T3 评价，不重复运行已有基线。第二批10个开发案例中8个是配对、2个是单图；6个源场景留出配对在最终冻结后评价。原始 uncertain/similar、空字段、结构化与文字冲突、跨题引用及盲评/揭示阶段均保留。合理性与审美出现在理由中，不自动生成正式 plausibility 标签。独立来源场景此前参与过机器研究，研究者有历史接触；这里只声称本轮人类反馈学习的源场景留出，不是整个项目全历史未见测试。

A=GT-only 学习：参考图、候选图、真实开发反馈；不提供 Student 代码/场景/轨迹。B=Trajectory-only：真实 Student 图、代码、状态、动作和返回及相同22条反馈，不提供目标参考图像素；第一批受控 GT 不是 Student 轨迹，因此只提供其反馈/T0文字。文字和代码可能间接泄露目标信息。C=GT+Trajectory 合并两者。名称中的 GT-only 是图像反馈来源，初始学习并未向 A 提供完整3D GT。

三种初始条件均从 T0 出发，统一1200秒/48请求/2逻辑CPU上限、模型与推理级别。核心评价统一300秒/16请求、Read/Write和相同可见图像，能力入口统一1600英语词上限；实际长度和耗时不同，见下表。额外代码/状态推理不混入图像评价对照。

## 开发与回归结果

{dev_table}

这里是开发拟合及筛选结果，不是泛化结论。缺失输出不能当正常错误；正确数与有效数分别列出。MC 的 unknown 保留为不确定回答，不将其解释为正常视觉错误。

## 实际学习与递归记录

{learning_table}

第一轮三个来源学习者实际选择图像/代码/动作定性调查，没有执行 Blender，也没有新增可执行工具。这是实际行为及限制，不包装为复杂主动探索。后续轮次要求其自主设计并实际执行可证伪技术实验；具体问题、方法和 Teacher 内容均由真实 Learner 产生，控制器未编写审美权重或替 Student 建模。

R2实际执行Python状态记录比较和Blender图像实验：在一个办公室的两种固定相机下，目标Mesh移除改变约3%–4.5%的像素，而相机平移改变约49%–51%（任一RGB通道差值>0.05）。它只支持该样本的像素覆盖差异，不是人类重要性或质量分数。R2追加局部变化检查，实际验证发生退化并被拒绝。R3实际执行独立Student状态比较，但跨独立实现的对象名、数量和矩阵不构成可靠语义对齐。模型最终文字建议no_change，同时承认没有保存规定的候选和研究文件；预算未耗尽、SDK正常结束。这是实际交付失败，不是已完成的no_change候选，也未伪造其能力或继续晋升。其真实代码、实验输出和最终原文保留在本地。

{rounds}

筛选协议在来源候选评价前保存：第一批回归一致数、新8题一致数、MC场景变化正确数与回答覆盖均不得下降，且至少一项严格改善。只用开发与机制证据；未采用人造加权总分。模型辅助语义匹配不能单独作为晋升真值。

## 相机与场景受控机制

使用已有办公室和卧室真实 GT 场景。每源场景复用一个基准，实际生成 full_shift、missing_base、missing_shift 三个 Blender 状态及CPU渲染。相机作局部平移(0.26,0.10,0)，旋转不变；相对原参考相机的平移误差由0变为约0.2786 Blender单位。保存了实际对象矩阵、材质绑定和修改记录。移除的是选定的真实可见 Mesh；办公室椅子仍可能留下其他 Mesh，不能声称完整语义对象全被删除。

E1仅相机变化；E2相机不变而目标 Mesh 恢复；E3相机与原参考姿态一致性改善但 Mesh 被移除；E4反向组合。物体完整性和已知姿态是技术约束，不是人类审美总分。办公室 MD 用于开发探索，卧室 MC 是未向初始 Learner 提供的机制筛选图；它们仍来自历史开发源场景，不是新增独立人工标签。图像本身未必能唯一识别潜在3D变化，unknown 有合理依据。重复用于递归选择的 MC 不再是全研究未知测试。

## 冻结后的独立评价

{test_table}

所有核心基线均保留。FINAL_V2 如等于历史版本，是同一操作知识的新会话评价，不能冒充新的算法。小样本、同源场景相关性和单个标注者均限制推断，不宣称统计显著或普遍人类审美对齐。

缺陷召回、语义一致、严重程度、优先级、容忍度、进展及退化分析见私有逐例材料。只有存在真实对应字段时才能计算严格标签指标；原始严重程度稀疏、明确数值优先级缺失，模型派生匹配均标待人工确认。没有从稀疏人工描述计算严格缺陷 precision。引用检查只证明原文存在，不能证明对象/关系匹配为真。

{proxy_table}

上表不是缺陷召回率：证据单位由模型从真实原文中提取，包含缺陷、关系、权衡与进展，不是穷尽的人工缺陷清单。完全/部分匹配也是机器建议，只在真实引文可核对时计数。空预测不填零；FINAL_V2没有另做开发会话，其开发操作知识就是A，不能计作额外独立比较。R2只补入开发分歧分析，没有伪造它的独立测试。

开发只有7条、独立只有1条结构化严重程度字段，明确数值优先级均为0；没有人工确认缺陷对应，因而不报告假定严格的Severity/Priority总分。自然语言中的权衡和优先关注仍逐例保留，不因缺少数值字段而丢弃。辅助匹配发生一次引文JSON序列化错误，只原样封装非法引文片段为字符串，原输出保留；部分长响应超时后只调整辅助输出紧凑程度。输入证据与语义标准不变，两版及费用均记录，不混入Teacher终测或晋升。

## 真实 Student 纠错 pilot

两个起点在候选结果前已固定，四条件各自使用相同初始源码、.blend与渲染，新的SDK会话，空初始能力库，900秒/64请求/4逻辑CPU上限。一个起点来自历史自然轨迹，另一个来自历史教师引导轨迹的首个保存状态；后者代码可能体现旧研究经验，但四条件均复用相同文件，当前会话不带旧Hint或Memory，不能称为从零自然重建。S0无教师，S1实际T0指导，S2实际V1 T3指导，S3实际最终保留教师指导。教师在独立的技术指导模式中均可查看当前代码/场景，区别于前面的图像盲评。教师额外600秒/24请求上限及成本单独记录，因此这是相同Student预算而非相同总资源预算。

{pilot_table}

同名对象数只是实现事实，不是语义结构或质量分数。实际教师指导原文直接进入 Student 初始请求并另存文件；加载或被 Read 只证明接触，后续代码、实际执行与场景变化才是动作证据，也不能单独证明因果改善。保存真实最终画面，并在不改交付场景的情况下保留各起点初始相机、实际画幅及像素比例（原两起点640×360），做32采样CPU评估渲染。若Student改变了坐标/尺度，统一视角的可比性需复核。没有由控制器修复Student场景。

原八次均生成新场景与最终图。额外四次中的一个指导条件在两次请求、只Read源码/Bash查看环境后提前结束，没有修改、没有Blender执行或最终图；代码和.blend与起点内容相同、无后端错误，预算未耗尽。它是模型交付失败，不是正常重建成功，也未选择性重跑。SDK completed不等于实验交付完成。统一视角渲染对所有实际停止时场景生成，未修改场景也原样评估；该画面是评价端渲染，不冒充学生生成。学生可自主选择实际交付分辨率，离线统一渲染另外控制画幅和采样，两者不混淆。

第三批离线盲评包含实际四条件的匿名两两结果，展示参考、共同起点、真实视角、统一视角和可用中间状态；原始条件映射私有保存。人工答案初始为空。人工返回前，只能报告真实修改与待确认质量，不能宣称最终Teacher或Student改善已获人工验证。

一次办公室技术检查拼图错误带有S0–S3标签，原办公室四结果因此不能作为完全未曝光条件的人工盲评。原八次数据全部保留。为修复材料匿名性，额外预先固定一个来自不同历史Student轨迹的完整办公室起点，使用冻结教师另生成三份真实指导，四条件各执行一次；未按输出效果挑选或无限重试，独立答案未用于这次选择或指导。额外四次与原八次按scope分开报告，成本全部计入。最终正式盲评包使用补充办公室与原卧室的十二个匿名配对；原办公室只用于已披露条件的技术分析。该补充改变了盲评办公室起点，不能把新增人工结果直接追认为原八次试验中办公室四次的标签。

第三批正式入口为 `human_review_batch_03_blind/index.html` 与同名zip。图像和答题映射在发布前保存，页面不含条件、教师身份或机器预测。独立的原始T0图像评价只作为Student进展诊断，不代替人工确认，也不反馈修改已冻结Teacher。

{machine_table}

这是条件盲化的新会话，但评价者与Student仍是同一个基础模型；T0自身在独立人类偏好集只有2/6，不能把该表作为可靠人类质量总分。它也未给出最终对齐教师稳定改善的模式。实际Teacher工具轨迹显示九次指导都读取了图像/源码，唯一记录的Blender调用是版本查询，没有执行.blend检查或诊断渲染；因此不能宣称本轮已经验证了完整三维技术诊断能力。

## 实际运行与成本

{cost_table}

本轮实际记录请求总数 {total.get('model_requests')}，Input {total.get('input_tokens')}，Output {total.get('output_tokens')}，Cached Input {total.get('cached_input_tokens')}，后端错误 {total.get('backend_errors')}。Cached是Input的子项，不另加一次。{total.get('incomplete_usage_attempts')}个尝试存在未记录完整usage的请求，这些数是已观察用量下界，未知部分不补零。没有可靠计费记录，金额保持未知。历史复用结果不算成本轮新调用。累计会话秒含并行重叠，不等于本轮墙钟时间。

以上统计来自被监督的实验角色原始日志，不包含无法取得usage的外层Codex聊天控制器调用；不冒充整个账户的完整账单。墙钟统计从最早环境审查开始算，包含数据与工程准备，而非仅模型解题阶段。实际最早审查记录为2026-11-29 22:36:11北京时间，初始目录清单晚约两分钟建立。

所有实验模型角色为 Claude Agent SDK → 原有Bridge → gpt-6.1-terra/low，CLI仅模型后端，SDK负责工具。复用18个执行文件，17个内容未改；唯一隔离准备选项用于 B 的非参考 bootstrap 文件名。实际指令和媒体加载检查见注入审计。CPU亲和性为每评价/学习者2核、每Student4核，nice15、GPU禁用；32GiB是单进程虚拟地址上限，不是物理内存预留，也不保证整个后端进程树限于该亲和性。实际采样RSS、CPU秒与停止原因逐尝试保留。

宿主快照为 {environment.get('logical_cpu_count')} 逻辑CPU、{environment.get('host_memory',{}).get('MemTotal_GiB')} GiB总内存；这不是本实验申请或独占的配置。SDK版本 {environment.get('claude_agent_sdk')}，Python {environment.get('python')}。SDK会话CPU统计不包括独立启动的历史场景检查、受控GT渲染与离线评估渲染；这些保留实际命令、状态和日志，但没有完整独立CPU用量，不伪造补齐。总体墙钟时间包含全部阶段。

去重任务清单中计划尝试 {len(planned)}，已启动 {sum(x['started'] for x in planned)}，已结束 {sum(x['finished'] for x in planned)}，其中技术重试 {sum(x['technical_retry'] for x in planned)}。组合任务清单按实际目录去重，不把重复列出的同一个任务算作额外运行；失败和中断不覆盖。

## 实际新增代码和运行方式

`analysis/prepare_inputs.py` 显式适配实际导出；`prepare_trajectory_evidence.py` 与 `inspect_student_assets.py` 整理真实开发轨迹和图像隔离；`prepare_mechanisms.py`/`render_mechanism.py` 产生受控场景；`prepare_source_learning.py`/`prepare_recursive_learning.py` 准备真实学习输入；`freeze_candidate.py`/`select_teacher.py` 冻结实际产物并执行预存筛选；`run_jobs.py` 仅调用旧SDK监督器，不另建Agent循环。`prepare_evaluations.py`/`prepare_checks.py` 固定可比推理输入；`prepare_pilot.py` 与 `assess_pilot.py` 运行并检查真实Student；语义匹配、引用检查和离线页面为独立后处理。`prompts/teacher_learner.txt` 要求自主调查而不指定审美规则；实际通用评价知识来自 `teachers/` 中的模型产物。未修改共享控制器或原有独立候选晋升标准。

实际核心命令（在本实验独立目录执行，Python为复用的3.12环境）：

```sh
python analysis/prepare_evaluations.py --conditions T0,T1,T2,T3 --list-name development_baselines --include-progress
python analysis/run_jobs.py configs/jobs/development_baselines.json --workers 4 --port-base 21665 --cpu-base 80
python analysis/prepare_checks.py --conditions T0,T1,T2,T3 --name baseline_mechanisms --mechanisms
python analysis/run_jobs.py configs/jobs/baseline_mechanisms.json --workers 1 --port-base 21685 --cpu-base 94
python analysis/start_learning_after_baselines.py
python analysis/prepare_candidate_suite.py --conditions A_R1,B_R1,C_R1 --name source_candidates
python analysis/run_jobs.py configs/jobs/source_candidates.json --workers 3 --port-base 21675 --cpu-base 88
python analysis/run_recursive_study.py
```

后续冻结独立测试、真实教师指导、Student、语义复核的具体命令及每次SDK启动参数均另存日志、会话配置和 `sdk_command.json`，不将模拟命令当作已执行。离线页面不调用在线服务，浏览器功能检查不生成真实人工实验标签。

## 能够与不能够支持的结论

本研究能够报告真实反馈如何改变候选评价工作流、实际开发/留出表现、机制推断、技术探索及Student动作；不预设每轮进步。来源对比每种只有一个实际学习样本，实际选择的定性调查相似，不能据此单独断言来源具有普遍优势。反馈文本包含常识与审美，不等于独立场景合理性标签。受控Mesh/相机事实不替代人工视觉判断；机器语义匹配不替代人工确认；Student生成与保存不替代质量提升。第三批真实反馈缺失仍是后续验证需求。

## 交付与公开边界

完整原始人工导出、真实学习/评价轨迹、来源映射、具体逐例分析、全部Blender状态、渲染和成本保留本地。公开研究分支只包含允许的代码、可迁移教师产物和脱敏汇总。未改公共RSI控制器、原始独立晋升标准或其他分支，未使用哈希系统。
'''
    (ROOT/'研究报告.md').write_text(description)
    # Aggregate report has no raw human quotes, per-case labels or private source mapping.
    (ROOT/'公开研究报告.md').write_text(description)
    details=['# 私有逐例分析','只用于本地复核。原始标签未改；模型匹配待人工确认。']
    prior_human=read(ROOT/'data/originals/batch01.json')['annotations']
    for ident,human in prior_human.items():
        details.extend(['\n## 历史开发 '+ident,'原始结构化选择：'+str(human.get('preference')),'原始理由：'+str(human.get('reason')),
            '历史四基线逐例语义复核沿用原研究，本轮未将这些题当新独立样本。'])
        for condition in ['T0','T1','T2','T3','A_R1','B_R1','C_R1','R2','R3']:
            if condition not in dev:continue
            row=next((x for x in regression(condition) if x['id']==ident),None)
            output=artifact(row['source'],'pair_review.json') if row and row.get('source') else None
            details.extend([f'### {condition}',f'实际输出：{row.get("source") if row else None}',str(output.get('preference') if output else 'missing'),str(output.get('reason') if output else ''),'下一优先项：'+str(output.get('next_priority') if output else '')])
    labels=dict(read(ROOT/'private/development_annotations.json'),**read(ROOT/'private/sealed_independent_annotations.json'))
    for c in read(ROOT/'configs/development_cases.json')+read(ROOT/'configs/independent_case_inputs.json'):
        human=labels[c['id']+'-F'];details.extend(['\n## '+c['id'],f'集合：{c["split"]}；类型：{c["kind"]}',f'原始盲评：{human.get("blind_stage",human).get("preference")}；最终字段：{human.get("preference")}',
            '人工盲评原文：'+str(human.get('blind_stage',human).get('reason')),'揭示后原文：'+str(human.get('reason'))])
        for condition in ['T0','T1','T2','T3','A_R1','B_R1','C_R1']+(['R2','R3'] if c['split']=='development' else ['FINAL_V2']):
            review,path=find_review(condition,c['id'],split=c['split'])
            details.extend([f'### {condition}',f'实际输出：{path}',str(review.get('preference') if review else 'missing'),str(review.get('reason') if review else ''), '下一优先项：'+str(review.get('next_priority') if review else '')])
        details.extend(['完整字段/具体匹配：[离线复核页](private_case_review/index.html)。其建议不是人工真值。'])
    (ROOT/'私有逐例分析.md').write_text('\n\n'.join(details))
    print('Wrote actual aggregate and private reports; no private labels in public report.')

if __name__=='__main__':main()
