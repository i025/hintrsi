# 新增研究代码的逐函数索引

当前信息流修正见 INFORMATION_FLOW_REVIEW.md；其他研究机制仍保留原实现。行号来自当前源码。

## harness/run_rsi.py

| 函数 | 行号 | 作用 |
|---|---:|---|
| `inside` | 33 | 判断显式路径范围，用于数据边界。 |
| `prepare` | 37 | 解析外部输入并创建独立快照/角色会话；不执行模型。 |
| `run_evidence` | 146 | 索引可授权的真实 Student 产物，排除服务凭据目录。 |
| `complete_rows` | 162 | 读取已经结束一行的实际 JSONL，避免误读尚在写入的末行。 |
| `history_evidence` | 169 | 按需开放前轮证据文件，不挂载整个旧会话。 |
| `__init__` | 195 | 读取冻结配置、study 与已有成本；建立本次监控基点。 |
| `save` | 205 | 保存真实 study 状态。 |
| `observe` | 208 | 只汇总本控制器登记的执行会话，避免重复统计证据视图。 |
| `monitor` | 231 | 检查总墙钟、观测调用/Token/CPU 的停止条件。 |
| `launch` | 239 | 保守预留调用槽，并复用旧 dispatch 启动独立 CLI。 |
| `role` | 252 | 准备并派发一个原 SDK 研究角色；只给本次允许的 GT 范围。 |
| `execute_student` | 284 | 复用原 Student.prepare 创建独立会话输入。 |
| `finish_job` | 302 | 实际派发 Student，然后独立评价；保存普通任务异常。 |
| `evaluate_job` | 313 | 复用原 Evaluation，技术与视觉分别用新进程，finally 收集。 |
| `pairs` | 333 | 复用原配对准备/收集与同预算 Student/Evaluation。 |
| `learning_sources` | 364 | 在共同上游选择学习来源、评价及显式派生证据，供各角色复用。 |
| `context` | 413 | 提供有限历史索引和当前版本，不含最终留出。 |
| `round` | 418 | 串接各研究机制、候选生成/验证和实际版本选择。 |
| `explore` | 586 | 消耗 Teacher 的分支计划，准备独立 Hint/共同检查点并支持有界后续。 |
| `run` | 657 | 执行单 study 或单研究角色；保留正常/失败/中断记录。 |
| `stop` | 702 | 批次停止信号转为 SystemExit，绕过单任务异常捕获。 |
| `final_test` | 694 | 仅冻结后打开最终任务，不把反馈接回学习。 |
| `stop` | 702 | 批次停止信号转为 SystemExit，绕过单任务异常捕获。 |
| `main` | 723 | 各文件的 CLI 参数入口。 |

## harness/run_research_agent.py

| 函数 | 行号 | 作用 |
|---|---:|---|
| `prepare` | 22 | 解析外部输入并创建独立快照/角色会话；不执行模型。 |
| `run` | 75 | 执行单 study 或单研究角色；保留正常/失败/中断记录。 |
| `verify_execution` | 118 | 把功能/GT 自报关联实际工具结果，区分未知和未支持的实现断言。 |
| `main` | 168 | 各文件的 CLI 参数入口。 |
| `stop` | 174 | 批次停止信号转为 SystemExit，绕过单任务异常捕获。 |

## harness/rsi_evidence.py

| 函数 | 行号 | 作用 |
|---|---:|---|
| `read` | 8 | 读取已有 JSON，缺失保留指定默认值。 |
| `initial_checkpoint` | 13 | 只定位实际记录且保存的初始检查点，缺失为未知。 |
| `trajectory_catalog` | 24 | 索引真实 SDK/Blender 执行、代码、保存状态和参考图；不虚构 before。 |
| `field` | 85 | 按外部协议路径读取原反馈字段。 |
| `select_candidate` | 93 | 冻结合取门限，输出 accept/reject/keep_parent/insufficient，不算综合分。 |
| `library_form` | 124 | 按原 freeze 格式/大小/语法门限记录候选，不视为学习成功。 |
| `capability_ledger` | 146 | 汇总提出、实际文件、格式、功能和独立采用证据，无法确认的运行与因果信息为 null。 |

178afe4 已有接口变更包括 Student 的可选 Hint/检查点、Improvement 显式候选保存许可及 Validation 独立派发；本轮信息流修正没有再次修改这些入口，也没有改变实际评价、Hint 生成、能力验证和版本选择算法。

## harness/trajectory_execution.py

通用执行事实组织与语义引用关联，调用于 `trajectory_catalog()` 和 `Controller.round()`。

| 函数 | 作用 |
|---|---|
| `sdk_events` | 读取真实 SDK 工具、结果与返回图像的位置；不保留重复 Base64。 |
| `state_extractions` | 按实际评价挂载路径关联旧状态提取；排除独立再生成的场景。 |
| `execution_evidence` | 组织命令、入口源码、保存状态、加载日志、观察和模型图像关联，保留未知。 |
| `link_semantic_evidence` | 保留 Agent 原始判断，对未知引用和未建立的端点关联附加不确定性。 |

本次状态证据链的实际案例、限制与完整输入见 [STATE_EVIDENCE_REVIEW.md](STATE_EVIDENCE_REVIEW.md)。

## harness/contrast_evidence.py

`contrast_input()` 以获授权 catalog 核对组、轨迹、语义引用及真实执行，并保留部分经验；`link_ctcd_evidence()` 检查能力假设的组、组内转换和执行引用，把未建立的对比保留为待验证假设。两者均不判断语义、方法差异或因果。完整审查见 [CTCD_EVIDENCE_REVIEW.md](CTCD_EVIDENCE_REVIEW.md)。

第四轮 CTCD → Acquisition 证据传递与隔离核验见 [CTCD_ACQUISITION_REVIEW.md](CTCD_ACQUISITION_REVIEW.md)。
