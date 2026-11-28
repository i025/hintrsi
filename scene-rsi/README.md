# Scene RSI

第三轮 CTCD 对比证据链及真实案例：[CTCD_EVIDENCE_REVIEW.md](docs/CTCD_EVIDENCE_REVIEW.md)。

第二轮状态证据链代码审查及真实历史案例：[STATE_EVIDENCE_REVIEW.md](docs/STATE_EVIDENCE_REVIEW.md)。本次没有新增 Student 或模型实验。

这是独立的图像到可编辑 Blender 场景工程。学生沿用 hintrsi 的 Claude Agent SDK 执行循环，Codex CLI Bridge 调用 `gpt-6.1-terra`（low）返回模型决策，工具由 SDK 执行。实验 01 研究无教师的自然重建轨迹；实验 02 研究固定教师 Hint 对共同检查点分支的影响。实验 03-A 进行一轮外部能力库获取与新场景迁移；实验 03-B 冻结通用教师和人类原则引导教师的 RGB 评价。各批均没有进行完整 RSI、模型微调、长期递归能力增长或正式人类审美对齐。

- `sdk/`：复用 trajectory-to-capability 的 SDK、Bridge、消息转换与日志代码；多模态改动见实验目录的 `sdk_changes.diff`。
- `harness/`：新建的文件与网络隔离、SDK 入口、透明 Blender 记录器及实验调度。没有 SceneEvolve 建模策略。
- `configs/`：统一英文提示词、冻结场景清单与资源配置。
- `data/`：IDEAL-Scenes 的少量候选、共同开发 GT 和实验 03 冻结的新场景数据；GT 仅挂载给获准的开发教师或独立评价端。
- `analysis/`：实验结束后的场景提取、复现、轨迹比较和人工评价材料生成。
- `experiments/experiment_01_natural_trajectories/`：真实预检、工程中断、九次正式执行及报告。
- `experiments/experiment_02_teacher_guided_exploration/`：三个共同检查点、E0–E4 五组、核心 15 次与额外完整重复 15 次，以及独立评价和候选知识。
- `experiments/experiment_03a_capability_acquisition/`：五种知识来源生成并冻结能力库，四个新参考场景 × A0–A5 六组，共 24 次独立学生运行及事后评价。
- `experiments/experiment_03b_teacher_alignment/`：12 个开发案例与 4 个独立案例的 T0/T1 冻结批评，匿名人工表单和真实反馈接收接口。

实验 01、02 的正式场景为办公室、卧室、厨房。实验 01 每场景独立重建三次，仅提供匿名 RGB。实验 02 从指定自然检查点开始，各组使用相同代码、场景、初始渲染与参考 RGB，采用全新 SDK 会话。GT 和其他结果不挂载给学生；实验 02 教师也没有 GT。每次学生预算为 25 分钟、120 次模型请求、8 个 CPU 核，要求 640×360 最终渲染。运行库源码可见范围、实际工具访问与其他限制分别记录在各批报告。

实验协议、实际工程修复、源码快照和中文报告保存在各自实验目录。SDK 自报的美元费用不是 Codex 实际账单；实际记录请求数、Token 和耗时。

数据来源：[IDEAL-Scenes](https://huggingface.co/datasets/IDEAL-Benchmark/IDEAL-Scenes)，CC BY 4.0。[项目主页](https://ideal3d.github.io/)。仅复用数据，没有复用其 Agent 或重建 Harness。

实验 01 已完成九次正式重建、九次独立再生成与事后分析。详见 [实验 01 报告](experiments/experiment_01_natural_trajectories/REPORT_ZH.md) 和 [人工评价页面](experiments/experiment_01_natural_trajectories/analysis/human_review/index.html)。

实验 02 已完成 30 次学生分支、30 次独立再生成、30 份匿名自动视觉评价和 30 份轨迹标注，保存 75 个策略配对与 39 条候选知识。详见 [实验 02 报告](experiments/experiment_02_teacher_guided_exploration/REPORT_ZH.md)、[结果对照](experiments/experiment_02_teacher_guided_exploration/analysis/comparison_core.png)、[匿名人工评价页面](experiments/experiment_02_teacher_guided_exploration/analysis/human_review/index.html)。没有收集真实人工评分，没有验证无教师新场景迁移。

当前源码还包含运行结束后的接入修复；各批实际运行版本、受影响角色和未重采样范围均有单独记录。大型科学文件保留在本地，以各批 file_index.json、sync_manifest.json 定位。实验 02 已上传 [GitHub 完整归档](https://github.com/i025/hintrsi/releases/tag/scene-rsi-experiment-02)。实验 03 已上传 [完整归档](https://github.com/i025/hintrsi/releases/tag/scene-rsi-experiment-03)，保留原始轨迹、场景与 GT。

实验 03-A 已结束全部 24 次学生运行，22 次交付完整、2 次没有生成文件；22 次完整交付均通过无外部能力库的源码再生成，交付与再生成渲染 RGBA 像素一致。失败保留在全部组间配对分母中。各学习组只有一份生成的能力库，每个测试场景／组只有一次学生运行；这些结果不能建立采样方差、长期学习或可执行工具优于纯文本的因果结论。报告和完整证据见 [实验 03-A 报告](experiments/experiment_03a_capability_acquisition/REPORT_ZH.md)、[真实结果对照](experiments/experiment_03a_capability_acquisition/analysis/comparison.html)。

实验 03-B 已完成 32 次正式 T0/T1 评价及四个新场景 Base 结果，没有真实人工标签，T2/T3 尚未运行。详见 [实验 03-B 报告](experiments/experiment_03b_teacher_alignment/REPORT_ZH.md)、[开发表单](experiments/experiment_03b_teacher_alignment/human_review/development/index.html)、[独立表单](experiments/experiment_03b_teacher_alignment/human_review/independent/index.html)。人工表单隐藏教师输出，开发与独立数据分别导出。

实验 03 的实际来源、冻结版本、权限修复、缺失 Token 记录、自动评价及限制均保存在各批目录；实验结束时的同步索引见 `experiments/experiment_03_sync_index.json`。

实验 03-A 的独立掩码评价保留全部 205 条候选对应，其中 115 条实际测量、90 条未知；未知包含一次评价超时留下的 13 条未复核记录。预指定的 20 个场景／组对照中，16 个有相同 GT 实例集合的双侧测量，共 77 个对象配对。这些对应由自动模型提出和复核，未经人工确认；数值描述二维可见投影，不是可靠对齐后的三维误差。详见 `analysis/paired_projection_differences.json`（实验 03-A 目录内）。

实验 03 最终记录 147 个已结束／中断 SDK 会话、570 次请求，已知输入＋输出合计 16,566,207 Token；其中 14 次请求缺失用量，不能当作零。实际 Codex 美元账单未知，没有调用 Ofox。分实验完整账本见 [联合用量记录](experiments/experiment_03_usage_summary.json)，包含保留的工程失败与报告生成消耗。

第一阶段代码修改已增加“评价反馈 → 单次 SDK 改进 Agent → 独立能力库候选”入口，详见 [完整代码审查说明](docs/STAGE_01_FEEDBACK_REVIEW.md)、[调用源码](harness/run_capability_improvement.py)和[完整英文 Prompt](configs/capability_improvement_prompt.txt)。本阶段通过14项单元检查和真实资料的隔离预检，新模型调用与正式学生重建均为0。候选不会自动晋升，03-A结果在后续反馈中作为历史开发经验；未来独立测试须用新留出场景。工作停止在源码审查阶段。

第二阶段代码修改已将起始能力库与本次知识来源改为独立外部输入，详见 [第二阶段审查说明](docs/STAGE_02_EXTERNAL_INPUT_REVIEW.md) 和 [四份完整配置示例](configs/improvement_inputs/)。通用入口使用 `prepare --input`；03-A 的组名和旧目录逻辑迁入单独适配器。原始库或历史候选均可作为起点，空GT不挂载，候选仍不晋升。通过23项离线检查和三种真实资料隔离预检，模型调用与正式重建均为0；停止在代码审查阶段。

第三阶段代码修改已分离默认运行源码与宿主完整源码归档。改进Agent默认仅可查看17个明确列出的SDK、Bridge、运行接口和共同Prompt；历史研究源码通过原 `evidence` 显式提供。详见 [第三阶段审查说明](docs/STAGE_03_RUNTIME_VISIBILITY_REVIEW.md) 与 [真实隔离验收](experiments/capability_improvement/stage_03_runtime_visibility/preflight/verification.json)。25项离线检查通过，新模型调用和正式重建均为0，停在代码审查阶段。

第四阶段已增加 [通用独立学生入口](harness/run_student.py)：外部指定参考图、可选能力库、预算、运行标识和新输出目录，复用原SDK、共同Prompt和能力注入方式。支持原始库、历史候选和空库；来源资料与GT不随库开放。详见 [完整审查说明](docs/STAGE_04_STUDENT_REVIEW.md)、[三份配置](configs/student_inputs/)和[真实隔离验收](experiments/student_execution/stage_04_code_review/preflight/verification.json)。36项离线检查通过；没有模型调用、正式重建、独立评价或晋升。

第五阶段增加 [通用独立评价入口](analysis/evaluate_student.py)：读取任意已结束Student的实际参考图、库快照、交付和轨迹，复用原源码再生成、场景检查、图像辅助指标和匿名双图RGB评价，输出可直接接入Improvement的 `feedback.json`。详见 [完整代码审查](docs/STAGE_05_EVALUATION_REVIEW.md)、[外部配置](configs/evaluation_inputs/)和[真实工程验收](experiments/student_evaluation/stage_05_code_review/preflight/verification.json)。49项离线检查通过，一份旧交付成功再生成且RGBA像素一致；RGB只验证真实隔离输入及离线调用接口，没有模型评分。新模型调用0、新Student重建0，未启动候选改进、晋升或多轮调度。

第六阶段增加 [候选独立配对验证入口](harness/run_candidate_validation.py)：外部指定父库、候选、任务、重复数和统一预算，复用Student/Evaluation，对全部计划配对保留实际交付、技术/视觉结果、成本和原指标差值，输出可供Improvement读取的反馈。详见 [代码审查](docs/STAGE_06_PAIRED_VALIDATION_REVIEW.md)、[配置示例](configs/validation_inputs/)与[工程模拟验收](experiments/candidate_validation/stage_06_code_review/preflight/verification.json)。62项离线检查通过；2任务×2重复×2版的执行结果为明确标记的工程模拟，没有候选收益结论。新模型调用0、新Student重建0、Blender执行0，停在代码审查。

第七阶段将配对批次中的Student、技术评价、视觉评价分别派发到原CLI的独立进程，避免会话资源统计混入前序任务；批次SIGTERM/SIGINT保存已有及未执行结果后退出，技术评价停止时清理其工作进程。详见 [代码审查与调用关系](docs/STAGE_07_PROCESS_EXECUTION_REVIEW.md)和[测试记录](experiments/candidate_validation/stage_07_code_review/unit_tests.log)。68项离线检查通过，包含真实进程及原资源写入路径验证；模型调用、重建和Blender执行均为0。历史统计保持原样，未提前进行真实A3闭环联调。


## Capability-Centric RSI implementation review

The fixed SDK/Bridge now has a callable capability-gap → active experience → semantic alignment → CTCD/optional GT → candidate acquisition → independent validation → recursive selection pipeline. No new model experiments were run. See [the complete Chinese implementation review](docs/CAPABILITY_RSI_REVIEW.md), [all prompts](docs/RSI_AGENT_PROMPTS.md), [function map](docs/RSI_FUNCTION_MAP.md), [external configurations](configs/rsi), and [engineering records](experiments/capability_rsi/implementation_review). Offline decisions and copied historical artifacts are explicitly labeled as engineering fixtures, not learned capabilities or research gains.


## Knowledge-source and mechanism information-flow review

See [the first information-flow correction review](docs/INFORMATION_FLOW_REVIEW.md). Learning roles now share an externally bounded trajectory source selection; extraction switches control mechanisms and do not prohibit autonomous comparison or learning. Evidence views include frozen references, actual saved initial checkpoints, original observations and explicitly associated evaluation records. [Engineering verification](experiments/capability_rsi/information_flow_review/verification.json) uses offline decisions and real isolated file reads, with no model calls or new reconstruction.
