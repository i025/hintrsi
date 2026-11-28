# Capability-Centric RSI：完整实现审查

> 本文记录 178afe4 的实现审查。知识来源与消融信息流已在后续修正；当前解释、外部输入及实际权限以 [第一轮信息流审查](INFORMATION_FLOW_REVIEW.md) 为准，原单轨迹局部规则不再作为当前协议。

审查基线：`26be7b0`。本次交付是可调用的研究流程和工程验证，停在代码审查。没有新增真实模型调用、学生重建、Blender 执行或 GPU 使用；没有生成或宣称新的重建能力、CTCD 研究发现和迁移收益。离线模拟明确使用 `ENGINEERING_FIXTURE_ONLY_NOT_RESEARCH` 标记。

## 1. 实际执行流程

```mermaid
flowchart TD
  K[当前只读版本 K_t] --> S[原 Student CLI：开发任务]
  S --> E[原 Evaluation：技术和 RGB 分开进程]
  E --> G[Gap Agent]
  G --> T[Teacher：transfer / explore / none]
  T --> B[不同 Hint 的独立 Student 分支]
  B --> ST[State Agent：真实保存状态与执行]
  ST --> A[Alignment Agent：语义转换对应]
  A --> X[确定性展开 before / action / after]
  X --> C[CTCD Agent]
  G --> GT[可选、授权的 GT Query Agent]
  C --> L[Acquisition Agent：实际写候选库]
  GT --> L
  L --> F[原格式检查 + 独立功能验证 Agent]
  F --> P[原配对验证：父库和候选库]
  P --> Q[外部冻结的合取选择规则]
  Q --> V[接受 / 拒绝 / 保持 / 证据不足]
  V --> K
  V --> Z[完成后冻结版本，再显式开启最终留出测试]
```

控制器是 `harness/run_rsi.py`。每个研究角色均通过 `run_research_agent.py` 启动独立进程，内部继续调用原 `run_sdk_session.execute()`；原 Claude Agent SDK 执行工具，Codex CLI Bridge 只充当模型后端。`sdk/`、`sdk_student.py`、`run_sdk_session.py`、隔离实现和评价算法未修改。模型标识仍为 `gpt-6.1-terra / low`，外部填入其他模型会明确报错。

Base 跳过所有学习模块，固定外部指定的初始版本执行开发任务。示例 Base 与两种 RSI 都从同一 A3 起点比较冻结与更新；若研究原始无库基线，应显式配置 initial_library=null 和 without_library=true，不能将带 A3 的固定对照称为无知识学生。Component 对照直接从反馈及获授权的证据修改同一种能力库，跳过 gap、teacher、alignment 和 CTCD；仍经过格式、功能、配对和选择。两种 RSI 的模型、可修改范围、外部信息权限、学生/评价预算、角色预算表及总预算相同。实际调用量会因机制不同而不同，必须结合成本报告比较，不能宣称已经做了计算量匹配的研究实验。

## 2. 既有源码审查和复用界限

| 既有代码或记录 | 核实到的实际行为 | 本次处理 |
|---|---|---|
| `run_student.py`、`run_sdk_session.py`、`sdk_student.py`、`isolation.py`、`sdk/run_cc_sdk.py`、`sdk/codex_cli_bridge.py` | 原 SDK 会话、工具执行、图像消息、会话隔离、模型预算与原始请求记录 | 保留执行循环；新模块调用它们 |
| `run_capability_improvement.py` | 显式反馈、外部初始库和证据视图；独立候选、diff、实际成本保存 | 复用 evidence_view、RUNTIME_FILES 和 collect |
| `run_capability_acquisition.py` | 03-A 固定 A 组、固定能力目标；freeze 检查格式/大小/语法；SKILL 注入 | 只复用注入、工具列表、保存工具；不把旧固定技术目标放入新 Prompt |
| `run_experiment.py`、`run_exploration.py` | 历史任务和资源编排、固定 CASES、教师指导和共同检查点 | 不运行旧编排，不自动开放含历史知识的源码 |
| `evaluate_student.py`、`evaluate_capability_acquisition.py`、`review_capability_acquisition.py` | 独立源码再生成、场景事实、已有图像指标、两张匿名 RGB 的视觉评价 | 原入口和标准保持；逐阶段独立 CLI 调用 |
| `run_candidate_validation.py` | 外部任务配对、所有计划侧及失败、候选减父版原指标差值；原本无选择 | 复用 prepare/collect/dispatch，新增选择放在新控制器 |
| `inspect_scene.py`、`inspect_gt_03.py`、`acquisition_scene_metrics.py`、`extract_checkpoints.py` | 可提取实际保留场景；旧检查点提取不产生未保存状态 | 默认仅开放前 3 个通用检查器，供 Agent 自主按需查询 |
| `method_lifecycle.py`、`compare_trajectories.py` | 历史提出/写入/执行/保留区分；Jaccard 和编辑序列比较；state_trajectory_similarity 原为 null | 不把旧指标称为语义状态对齐；旧结果不重算 |
| `annotate_experiment.py`、`exploration_state_changes.py`、`summarize_exploration.py` | 含实际历史标注、按对象名的检查点差异或固定研究场景 | 不作为默认运行源码挂载；须外部显式授权 |
| `human_teacher_alignment.py`、03-B Prompt/记录 | 真实人工反馈导入和教师评价材料；空模板不是人工评分 | 保留，本次不生成或虚构人工标注 |
| Experiment 01–03 的配置、Prompt、源码快照、SDK 轨迹、场景事实和能力库 | 可作为已发生的开发经验和真实输入文件 | 通过外部 evidence / historical_runs 提供，不自动全部审计或注入 |
| 代码题 `source_parallel_13/benchmark/deepswe/gen_review_hint.py` 及 trajectory-to-capability followup 源码 | 已有题目/补丁/评价/旧反馈到 Hint 的机制；后续有文本提取和知识使用编排 | 复用信息边界与反馈思想；不接回旧 API 调用或文本分析器来替代当前 SDK Agent |

语义状态 Agent、跨轨迹对齐、消费转换的 CTCD、独立功能状态、预定选择及真正递归版本继承是本次新增。它们在工程层由独立 Agent 调用、结构化文件和下游消费者实现；具体语义判断、技术假设和能力实现需要研究 Agent 实际运行才能验证质量。

## 3. 修改文件

### 新增核心代码

- `harness/run_rsi.py`：外部研究配置、数据边界、模块编排、独立进程派发、预算与停止、候选配对与版本继承、冻结后的最终测试入口。
- `harness/run_research_agent.py`：十种研究角色共用原 SDK；显式证据/GT 挂载；候选保存、原始轨迹和成本；执行事件链接检查。
- `harness/rsi_evidence.py`：实际轨迹索引、语义转换展开、原格式检查、无加权合取选择、能力与采用证据分层。

### 修改已有代码

- `harness/run_student.py`：新增可选 `hint_file`、`checkpoint` 输入，冻结检查点并构造原形式的指导上下文；普通参考图入口保持不变。没有在线插话或强制调用能力。
- `harness/run_capability_improvement.py`：`collect(..., allow_external=True)` 允许新控制器在自己创建的候选目录复用保存代码；默认原 CLI 的历史目录保护保持不变。
- `harness/run_candidate_validation.py`：显式 `parent_without_library` 支持从 Base 开始配对；缺失候选仍是 unavailable。`dispatch` 允许外部 argv 和可选预算监测回调，默认原调用方式不变。
- `.gitignore`：忽略新流程的本地证据视图、GT、运行环境副本和完整源码归档。
- `README.md`：新增本次审查入口，保留原内容。

### Prompt、配置、测试和审查材料

- `configs/rsi_prompts/{gaps,teacher,states,alignment,ctcd,summary,gt,acquisition,component_update,functional_validation}.txt`：十份独立英文 Prompt。
- `configs/rsi/*.json`：25 份完整外部配置，见第 7 节和配置索引。
- `tests/rsi_fixture.py`：只替换真实服务派发的离线模型决策夹具，使用真实历史输入与不含建模知识的工程标记。
- `tests/test_rsi.py`：模块数据流、权限、继承、消融、预算、失败与停止测试。
- `tests/rsi_stop_fixture.py`：真实进程停止预检用工作进程，不启动 SDK/模型。
- `tests/preflight_rsi.py`：保存两轮离线例子和真实历史输入索引。
- `tests/preflight_rsi_permissions.py`：实际文件隔离、通用检查器可用性、SDK 导入和客户端构造，不连接模型。
- 本文件、`docs/RSI_AGENT_PROMPTS.md`、`docs/RSI_FUNCTION_MAP.md` 及 `experiments/capability_rsi/implementation_review/`：完整 Prompt、逐函数调用表、原始工程记录、实际差异和本地大文件索引。

## 4. 研究机制与实际消费者

| 机制 | 实际入口和输入 | 结构化输出与下游消费者 | 启用条件 / 验证 |
|---|---|---|---|
| Gap Discovery | `Controller.round → role(gaps)`，当前库、实际开发反馈、图像/源码/状态/轨迹入口、获准历史 | `gaps`、证据、竞争解释、已有能力关系、请求；Teacher、GT、Acquisition 消费 | capability 模式；空 gaps 合法；两轮离线输入检查 |
| Transfer / Exploration | `Controller.explore → role(teacher)`，gaps、原始证据、剩余分支、可用真实检查点 | 决策、知识来源、竞争假设、branch hints、后续请求；分支 Student 和 Acquisition 消费 | 配置确定干预方式，Teacher 可决定 none；有界后续教师轮次测试 |
| Hint 多样化 | `execute_student` 准备全部独立输入，再逐个运行；相同初始库、参考图、预算 | Hint 文件、假设关联、独立 SDK 轨迹和交付；状态/CTCD 消费 | 同 Hint、不同 Hint、内部比较、共同检查点均有实际数据流测试；不同 ID/文字不等于已证明语义多样化 |
| Semantic States | `role(states)`，真实执行 catalog 和按需文件访问 | `states`、`transitions(before,action,after)`、证据与未知；Alignment 消费 | 开启 alignment；不自动构造未保存状态；检查器操作必须标为事后读取 |
| Alignment | `role(alignment)`，上一步实际 states/transitions 与任务身份 | `groups.transition_ids`、可比性、混杂、unmatched；`contrast_input` 消费 | 一对多/多对一、不同长度、缺失状态支持；离线仅检验表示和传递 |
| CTCD | `contrast_input` 展开对应组真实转换，再 `role(ctcd)` | 带 group/transition/gap 引用的 hypotheses、正负/未知证据、适用性；Acquisition 消费 | `extraction=ctcd` 且 alignment=true；没有对应证据不应产出有支持的对比结论 |
| GT Acquisition | `role(gt)`，显式 GT 文件和角色授权、gaps/假设 | findings、queries、实际 Blender capture 和工具结果入口；Acquisition 消费 | gt/joint 且授权；无实际成功 Blender 执行及工具链接的实现结论移入 unverified_claims |
| Executable Acquisition | `role(acquisition)` 或对照 `component_update`，当前库、获准知识和评价 | 实际 `/app/library`、报告、候选 copy、diff；格式与独立功能验证消费 | 可 modify/no_change/insufficient；没有声明且写出的更新不进入配对 |
| Validation & Transfer | 独立功能角色；原配对 prepare/Student/Evaluation/collect | 实际检查、所有配对侧、已有指标差值、采用证据、成本；选择器消费 | 不修复候选，不强制使用；缺失保持 null；验证后仍由冻结协议判定 |
| Recursive Growth | `Controller.run/round` 与 `select_candidate` | 选择理由、不可覆盖版本、历史索引、下一轮 input_library | first_acceptable 固定顺序；实际下一轮 Student、Gap 和 Acquisition 用新版本；两轮测试含拒绝候选 |

## 5. I/O、权限与保存

### 外部研究输入

完整可解析配置在 `configs/rsi/capability_full.json`，所有路径支持相对输入文件解析。关键字段：

```json
{
  "initial_library": "/absolute/library/or/candidate/library",
  "without_library": false,
  "mode": "capability",
  "tasks": {"development": [], "selection": [], "final": []},
  "evidence": ["/explicit/file/or/directory"],
  "historical_runs": ["/explicit/old/student/run"],
  "development_gt": [],
  "gt_roles": [],
  "use_history": true,
  "mechanisms": {
    "experience": "different_hints", "extraction": "ctcd", "alignment": true,
    "gt": false, "knowledge_source": "trajectory", "representation": "executable"
  },
  "limits": {
    "rounds": 3, "candidates_per_round": 2, "total_candidates": 6,
    "branches_per_round": 3, "teacher_rounds": 2,
    "natural_repeats": 2, "selection_repeats": 2
  },
  "budgets": {"student": {}, "evaluation": {}, "roles": {}, "total": {}},
  "selection_protocol": {},
  "output_directory": "/new/study"
}
```

这是字段结构示意，不是可直接运行的空任务配置；完整示例提供真实文件、预算和选择规则。无库起点要求 `initial_library=null, without_library=true`；指定库不存在会报错，候选生成失败不会被变成 Base。

每个任务是 `{id, reference_image}`；final 可额外登记宿主 GT 路径供信息边界检查，学习和最终 RGB/技术评价都不自动挂载它。development/selection 参考图在准备时冻结，final 图像只登记在宿主配置中。路径交叉的任务划分或证据目录覆盖已登记留出/GT 时拒绝准备。不同路径的语义同源数据和外部证据内容仍需实验设计者正确划分，程序不声称识别所有间接知识污染。

### 研究角色输入/输出

`run_research_agent.prepare` 接受：

```json
{
  "role": "ctcd",
  "library": "/current/frozen/library",
  "inputs": {"gaps": {}, "comparisons": {"comparison_groups": []}},
  "evidence": ["/explicit/actual/records"],
  "development_gt": [], "gt_authorized": false,
  "budget": {"seconds": 600, "calls": 40, "cpus": [0, 1], "port": 19967}
}
```

Agent 读取 `/research/research.json` 与 `/research/evidence_index.json`。后者将宿主来源映射到实际可读文件；记录中的其他路径字符串不授予访问权限。父库复制至该会话 `/app/library`。通用运行源码仅原 RUNTIME_FILES 的 17 项；另有 3 个通用检查器挂载到 `/inspection` 和其内部依赖使用的 `/analysis`。完整系统快照只保存在宿主 `source_snapshot`，不挂载给 Agent。

统一会话输出是 `/app/result.json`，由角色运行器保存到 `research.json.output`，并分别记录 SDK 状态、异常、原始输出、costs、工具轨迹。Acquisition 还实际写 library、text_library 和 update_report；原 collect 保存 `candidate/library`、diff 和文件变化。JSON 缺失或无效不会被补成研究发现；结构不符合接口导致的真实异常保留，不自动重新采样“直到成功”。

所有角色完整字段要求见 [完整 Prompt](RSI_AGENT_PROMPTS.md)。核心关系：

```text
states.states[].id ← transitions[].before / after（可以 null）
transitions[].id ← alignment.groups[].transition_ids（可多对多、部分）
alignment.groups[] + transitions + states → expanded_comparisons.comparison_groups
expanded_comparisons → CTCD.hypotheses[].alignment_group_ids / transition_ids
CTCD.hypotheses + optional GT.findings → acquisition.inputs.knowledge / gt
acquisition candidate/library → functional_validation → paired Student inputs
paired comparison + frozen protocol → selection → versions/Vxxx/library → next round
```

### GT 与留出边界

`gt_roles` 控制原始 GT 挂载及历史 GT 查询档案访问。默认只授权 `gt` 角色；trajectory 条件不执行 GT 查询。joint/gt 配置明确将有来源的派生 findings 交给 Acquisition；这不代表其他角色自动取得原 GT 文件。普通角色不能通过整个实验根目录、完整源码快照或另一个 Agent 的家目录取得 GT。

初始库和外部历史证据自身已有的知识属于外部授权输入；没有程序能够从一个公开库的任意文字自动证明其知识起源。严格无 GT 对照必须选择无 GT 来源的初始库及历史输入，不能拿已学 GT 的库改一个开关就称为无 GT。

最终留出任务不进入学习、选择或研究角色输入。仅 `status=completed`、版本冻结后，显式 `final-test` 才打开；最终结果不接回本 study 的学习。已用于选择和改进的结果属于历史开发经验，旧 03-A 测试不能因此重新成为独立终测。

### 候选与能力状态

原格式门限不变：SKILL.md、capabilities.json、仅 md/py/json、6000 字词、1200 非空 Python 行、120 KiB、Python 可解析。独立 `library_form` 按相同规则记录，不改变旧 freeze 和历史库。

格式通过后，独立功能 Agent 自主设计并执行检查，不能修复候选。原始候选不被其工作区修改覆盖。结果必须区分 parseable/callable/functional；功能通过还要求实际 Bash 工具调用和返回 ID 的链接、检查期间库不变、公共内容资格的明确判断。text 条件还要求独立记录文字与完整库的内容匹配判断。工具链接能证明记录了执行，不能自动证明断言正确、GT 因果解释正确或知识无场景答案泄露；这些仍须真实语义审查。

`capability_ledger.json` 分别保留提出、实际文件、语法、功能检查和独立配对证据；采用证据分为 Skill 入 Prompt、原始 Read、静态调用入口、运行时调用、重新实现、场景影响和迁移收益。没有增加函数级运行插桩，无法确认的调用/效果/因果收益保持 unknown/null，不能由代码提及或自报补成 true。

### 选择与停止

在 prepare 时保存 `selection_protocol.json`。示例使用完整交付、独立源码再生成、独立功能验证，以及 SSIM 和原 RGB 视觉估计的合取门限；不构造加权分数。所有计划配对都保留，缺失数值为 null。任一明确失败门限拒绝；缺失则证据不足；无退化但未达预定改善条件则保持父版；有足够证据才接受。多个候选按冻结顺序选择第一个可接受者，仍保存其余尝试，不按事后最大分数排序。

示例门限是待人工审查的外部协议示意，不是经验证的普适质量标准。真实功能、RGB 和保留能力要求必须在实验前审查固定。

全局限制包括最大轮数、每轮/总候选数、教师轮数、总分支数、学生及评价预算、墙钟、实际已记录调用、已报告 Token 和本批次 CPU；可选 `stop_after_unchanged_rounds`。调用槽位采用保守预留，预留量与实际调用分开。已报告 Token 只累加 input+output，缓存/推理子项不重复加；未报告部分未知，不能保证供应商侧严格 Token 或费用上限。CPU 监测有采样延迟，历史累计统计不重解释。

每个 Student、技术评价、视觉评价和研究角色都独立 CLI；复用旧 dispatch 的 finally 清理；每次真实派发有独立编号，避免跨轮同名监督日志覆盖。批次 SIGTERM/SIGINT 及 BudgetStop 绕过单任务 Exception 捕获，等待当前进程停止，保存失败/未执行计划，不再启动后续任务。不支持自动恢复中断 study；可以显式从已保存版本或候选开始新 study，原尝试不重跑覆盖。

## 6. 完整两轮工程例子：真实历史输入，模拟模型决策

本次执行并保存的是 `experiments/capability_rsi/implementation_review/final_review_two_rounds/`，不是新的模型实验。

真实文件来源：

- 原 A3 能力库：`experiments/experiment_03a_capability_acquisition/libraries/A3`。
- 原自然轨迹：`experiments/experiment_01_natural_trajectories/runs/S01-R1`，包括实际 SDK 事件、Blender 命令、执行前代码版本、保存状态及渲染。
- 已有评价：`experiments/experiment_03a_capability_acquisition/analysis/observed_results.json`，作为显式历史开发证据。
- 为测试交付记录而复制的真实旧文件：`experiments/experiment_03a_capability_acquisition/runs/A-T01-A3/workspace/{build.py,scene.blend,final.png}`。这些文件没有重新执行，不能冒充本轮重建。
- 实际输入索引：`final_review_two_rounds/real_input_catalog.json`，含旧捕获、原参考图、真实已保存状态和来源路径。

实际工程数据流：

1. `prepare` 从指定 A3 复制 V000，准备独立开发 Student；离线派发器复制上述旧交付，原 Student collect 和 Evaluation prepare/collect 生成本次工程记录。模拟评价文件均标注非真实评价。
2. Gap 夹具返回空 gaps；Teacher 夹具返回两个 `SYNTHETIC-H*` 分支，Hint 只有醒目的工程标签，没有人造建模方法。原 Student prepare 实际创建两个独立 Prompt、能力快照及输入目录。
3. 状态角色的实际输入读取旧轨迹 catalog 和可访问证据；其模拟输出只有 `SYNTHETIC-S* / T*` 占位符，不是假装来自场景的语义标注。Alignment 产生工程用对应组和 unmatched，部分 before/after 为 null。
4. 真正的 `contrast_input` 将对应组展开为两个实际传入的转换对象，缺失 before 保持 null。CTCD 输入文件确实包含展开的转换；夹具 `SYNTHETIC-K1` 不含知识发现。
5. Acquisition 输入确实收到 `SYNTHETIC-K1`。夹具仅在原库添加 `ENGINEERING_VERSION.md`，不修改任何建模函数。原 collect 实际生成候选 copy、文件差异、来源和成本记录。
6. 原配对 prepare 对父库、候选库生成同参考图、同预算 Student/Evaluation 输入。离线执行仍复制旧文件。功能门限和数值差值是明确标注的合成控制量，只用于经过冻结规则的 accept/reject 分支，不能当作视觉评分或收益。
7. 第一轮合成门限触发 accept，实际生成 V001。第二轮开发 Student 的库快照实际包含 round=1 标记，Gap 和 Acquisition 的 library 输入实际指向 V001；不是重新读取 A3。
8. 第二轮合成门限触发 reject，候选、比较和失败理由仍保存，最终保持 V001。两个 experience_index 实际保存并可进入下一轮按需证据读取。

核对入口：

- [工程断言与边界](../experiments/capability_rsi/implementation_review/final_review_two_rounds/dataflow_verification.json)。
- [真实输入 catalog](../experiments/capability_rsi/implementation_review/final_review_two_rounds/real_input_catalog.json)。
- [实际模块派发顺序](../experiments/capability_rsi/implementation_review/final_review_two_rounds/study/offline_dispatches.json)。
- [第一轮展开输入](../experiments/capability_rsi/implementation_review/final_review_two_rounds/study/rounds/R001/expanded_comparisons.json)。
- [第一轮 CTCD 输入](../experiments/capability_rsi/implementation_review/final_review_two_rounds/study/rounds/R001/research/ctcd/inputs/research.json)。
- [能力获取输入](../experiments/capability_rsi/implementation_review/final_review_two_rounds/study/rounds/R001/candidates/C01/acquisition/inputs/research.json)。
- [两轮版本及选择记录](../experiments/capability_rsi/implementation_review/final_review_two_rounds/study/study.json)。

## 7. 完整配置与消融的实际作用

| 配置文件（均在 configs/rsi） | 实际行为差异 |
|---|---|
| `capability_full.json`、`no_gt.json` | 完整轨迹路径、主动不同 Hint、语义对齐和 CTCD；无 GT |
| `component.json` | 同可修改范围、输入授权、预算；直接 component_update，不调用主动研究中间模块 |
| `base.json` | 固定初始库，只执行和评价；不创建能力候选 |
| `experience_natural_single.json` | 每开发任务只准备一个自然 Student |
| `experience_natural_multiple.json` | 自然重复，不调用 Teacher |
| `experience_transfer.json` | Teacher 必须 transfer 或 none；每教师轮次至多一个传递分支 |
| `experience_exploration.json`、`experience_different_hints.json` | Teacher 必须 explore 或 none；分支具有不同声明假设与 Hint，真实技术差异另行核验 |
| `experience_same_hint.json` | 同一 Hint 复制到多个独立会话 |
| `experience_internal_comparison.json` | 竞争方法在单个学生 Hint 内，由该学生自主比较 |
| `experience_checkpoint.json` | 使用 catalog 中真实存在且与参考图对应的同一检查点，独立空会话继续 |
| `experience_none.json` | 只采样一次开发执行，不做教师经验扩展 |
| `extraction_single_summary.json` | Summary 只取得一条被选轨迹的证据；不执行对齐/CTCD |
| `extraction_multi_summary.json` | Summary 取得多轨迹；不执行对齐/CTCD |
| `extraction_aligned_summary.json` | 状态及对齐结果进入 Summary，关闭 CTCD |
| `extraction_ctcd.json` | 对齐组展开后进入 CTCD |
| `extraction_none.json` | 不执行知识提取角色；不存在的提取结果为 null |
| `knowledge_gt.json` | GT-only：Gap 得到任务结果/图像入口，Acquisition 不获得轨迹方法；不做教师或轨迹提取 |
| `knowledge_joint.json` | 轨迹、CTCD 与授权 GT 查询结合 |
| `representation_text.json` | 只验证/使用 Agent 实际提供的 text_library；保留同内容 SKILL 与文字元数据，无可执行文件；匹配未知不能通过功能门限 |
| `representation_executable.json` | 使用 Agent 完整 library；不删除文字知识 |
| `single_round.json` | 最大一轮；与默认多轮共享相同代码 |
| `without_library.json` | 显式 Base 起点，父侧无库；缺失候选不替换为 Base |
| `no_accumulated_history.json` | 不把本 study 前轮成功/拒绝记录开放给下一轮；外部显式历史输入仍按授权保留 |

全部 25 份 JSON 通过真实文件准备测试，相关行为经过离线调用路径测试；并未真实运行 25 组模型实验。示例 final=[]，原因是没有指定新的真正留出场景，不能将已用历史任务换名充当终测。示例输出名以 proposed 开头，本次没有启动它们。

## 8. 执行入口（供审核后使用，本次未执行模型流程）

在本机工程目录运行，使用已有 analysis Python，它可以导入已有图像评价依赖；底层 SDK 仍使用原 SDK 环境：

```bash
cd /srv/lab-disks/disk2/users/xymo/scene-rsi
ANALYSIS_PY=/srv/lab-disks/disk2/users/xymo/miniforge3/envs/scenemosaic/bin/python
"$ANALYSIS_PY" -B harness/run_rsi.py prepare --input configs/rsi/capability_full.json
"$ANALYSIS_PY" -B harness/run_rsi.py run --directory experiments/capability_rsi/proposed_capability_full
```

后续补齐真正 final 任务、完成学习并冻结后，才可以显式：

```bash
"$ANALYSIS_PY" -B harness/run_rsi.py final-test --directory /absolute/completed/study
```

单角色也有独立调用入口：

```bash
"$ANALYSIS_PY" -B harness/run_research_agent.py prepare --directory /new/role/attempt --input /absolute/role.json
"$ANALYSIS_PY" -B harness/run_research_agent.py run --directory /new/role/attempt
```

真实过程中的调用关系：

```text
run_rsi.prepare → 冻结外部输入、协议、V000、宿主源码归档
Controller.run → round → execute_student → run_student.prepare
                    → launch → 原 dispatch → 新进程 run_student.py run → 原 SDK
                    → evaluate_job → evaluate_student.prepare
                                    → 新进程 technical
                                    → 新进程 visual → 原 SDK
                                    → evaluate_student.collect
                    → role → run_research_agent.prepare
                           → 新进程 run_research_agent.py run → 原 execute → 原 SDK
                           → acquisition/component 的原 improvement.collect
                    → pairs → 原 validation.prepare
                            → 同一 Student / Evaluation 独立进程路径
                            → 原 validation.collect
                    → select_candidate → copy chosen library → next round
```

原 Student、Evaluation、Improvement 和配对 CLI 仍可单独使用。配对结果的 `feedback.json` 仍是既有 Improvement 接受的结构化输入；本次已实际执行原 Improvement.prepare 读取两轮例子的配对反馈并逐内容核对，见 feedback_bridge.json（仅 prepare，没有模型调用）；研究控制器还将本轮知识对象直接放进 Acquisition 的显式 research 输入，不把整条 Pipeline 塞到单个 Prompt。

## 9. 验证、未验证路径与限制

工程记录目录：`experiments/capability_rsi/implementation_review`。最终计数与用时以 `verification.json` 和原始日志为准。

- 最终 96 项测试通过（既有 68 项回归与本次 28 项）；原始日志保留此前单独运行的 27 项检查。涵盖两轮传递、多个候选、失败和未修改、空库、所有配置、不同经验/提取/GT/表示/历史消融、共享检查点、教师有界追问、调用预算和未完成状态。
- 新控制器真实 SIGTERM 测试启动本地工作进程，实际停止该进程，保存首轮中断并确认没有下一轮。旧回归保留 Student/技术/视觉的独立 CLI、单侧失败和 SIGTERM/SIGINT 清理测试。
- 真实文件隔离预检见 `final_permissions/verification.json`：普通角色不见 GT，授权角色读取指定文件；宿主库与留出图片不可访问；历史研究源码默认不可见；通用检查器可见；运行源码只读；原 SDK/Bridge 导入并构造客户端但未连接。
- 预检首次对 GT 文件头作了错误的未压缩格式假设。该 GT 实际使用 Blender 支持的压缩格式；已将工程预检改为可读性测试，未修改 GT 或重建代码。失败日志保留，最后一次真实隔离测试通过。这不是新的 Blender GT 打开验证，已有实际打开记录仍由原实验保留。
- 历史资源和源码保全直接比较文件内容，不使用哈希；具体数量和逐文件列表保存在 `preserved_sources.json`。

尚未验证的研究问题：

1. 这些角色在真实多轮模型交互中能否稳定遵守 JSON、预算及信息边界，是否形成有价值的能力缺口和互补技术实验。
2. Hint 的技术差异是否实际改变学生行为；语义状态和跨轨迹对应是否正确；CTCD 假设是否有证据、能否迁移。工程夹具中的占位符不回答这些问题。
3. GT 查询语义是否与结论一致。当前链接检查不能证明某条查询输出足以支持某条技术因果结论，也不能把 GT 当唯一正确解。
4. 独立功能 Agent 的断言是否充分，是否遗漏退化；公开候选是否泄露场景答案；文字与可执行表示是否真正内容匹配。现有机制要求记录具体证据和未知，不能把自动模型判断称为人类审查。
5. 无函数插桩时，静态源码与工具事件不能证明每个能力函数真正运行；重写采用、可见影响、因果收益仍可能未知。
6. 一个开发库可能携带先前获授权知识。无 GT / 单轨迹等条件需要外部正确选择初始库与证据，不能仅靠开关抹去已有知识。
7. 样本量、噪声、选择偏差和重复观察的统计处理尚无研究结论；示例阈值必须在真实实验前审查。选择任务的经验不能再称最终独立测试。
8. 本次没有真实模型端到端执行、GT Blender 查询、功能学习或新的再生成。现有 SDK/多模态先前验证不能替代新研究角色的真实联调。后续应先用小规模受控调用审核语义质量，再决定正式实验规模。

没有实现 Meta-Agent 演化、任意 Harness 修改、并行搜索或演化树；这些不属于本次能力库范围。当前流程串行运行，可降低跨进程停止和信息泄漏复杂度；没有把并行调度的速度作为研究贡献。

完整代码差异见 `implementation.diff`，文件清单见 `changed_files.json`，完整 Prompt 和逐函数入口分别见下列文档。模型调用为 0 仅指本工程研究执行器；外层编程会话自身的服务用量不在项目调用账本内。
