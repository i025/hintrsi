# 新增研究代码的逐函数索引

以下行号来自本次实际源码；完整调用关系见 CAPABILITY_RSI_REVIEW.md。

## harness/run_rsi.py

| 函数 | 行号 | 作用 |
|---|---:|---|
| `inside` | 32 | 判断显式路径范围，用于数据边界。 |
| `prepare` | 36 | 解析外部输入并创建独立快照/角色会话；不执行模型。 |
| `run_evidence` | 126 | 索引可授权的真实 Student 产物，排除服务凭据目录。 |
| `complete_rows` | 133 | 读取已经结束一行的实际 JSONL，避免误读尚在写入的末行。 |
| `history_evidence` | 140 | 按需开放前轮证据文件，不挂载整个旧会话。 |
| `main` | 645 | 各文件的 CLI 参数入口。 |
| `__init__` | 162 | 读取冻结配置、study 与已有成本；建立本次监控基点。 |
| `save` | 172 | 保存真实 study 状态。 |
| `observe` | 175 | 只汇总本控制器登记的执行会话，避免重复统计证据视图。 |
| `monitor` | 198 | 检查总墙钟、观测调用/Token/CPU 的停止条件。 |
| `launch` | 206 | 保守预留调用槽，并复用旧 dispatch 启动独立 CLI。 |
| `role` | 219 | 准备并派发一个原 SDK 研究角色；只给本次允许的 GT 范围。 |
| `execute_student` | 243 | 复用原 Student.prepare 创建独立会话输入。 |
| `finish_job` | 261 | 实际派发 Student，然后独立评价；保存普通任务异常。 |
| `evaluate_job` | 272 | 复用原 Evaluation，技术与视觉分别用新进程，finally 收集。 |
| `pairs` | 292 | 复用原配对准备/收集与同预算 Student/Evaluation。 |
| `context` | 323 | 提供有限历史索引和当前版本，不含最终留出。 |
| `round` | 328 | 串接各研究机制、候选生成/验证和实际版本选择。 |
| `explore` | 511 | 消耗 Teacher 的分支计划，准备独立 Hint/共同检查点并支持有界后续。 |
| `run` | 579 | 执行单 study 或单研究角色；保留正常/失败/中断记录。 |
| `final_test` | 616 | 仅冻结后打开最终任务，不把反馈接回学习。 |
| `stop` | 624 | 批次停止信号转为 SystemExit，绕过单任务异常捕获。 |
| `stop` | 624 | 批次停止信号转为 SystemExit，绕过单任务异常捕获。 |

## harness/run_research_agent.py

| 函数 | 行号 | 作用 |
|---|---:|---|
| `prepare` | 22 | 解析外部输入并创建独立快照/角色会话；不执行模型。 |
| `run` | 74 | 执行单 study 或单研究角色；保留正常/失败/中断记录。 |
| `verify_execution` | 117 | 把功能/GT 自报关联实际工具结果，区分未知和未支持的实现断言。 |
| `main` | 167 | 各文件的 CLI 参数入口。 |
| `stop` | 173 | 批次停止信号转为 SystemExit，绕过单任务异常捕获。 |

## harness/rsi_evidence.py

| 函数 | 行号 | 作用 |
|---|---:|---|
| `read` | 6 | 读取已有 JSON，缺失保留指定默认值。 |
| `trajectory_catalog` | 11 | 索引真实 SDK/Blender 执行、代码、保存状态和参考图；不虚构 before。 |
| `contrast_input` | 35 | 按实际对齐组 ID 展开转换/状态，保留未知和未匹配。 |
| `field` | 56 | 按外部协议路径读取原反馈字段。 |
| `select_candidate` | 64 | 冻结合取门限，输出 accept/reject/keep_parent/insufficient，不算综合分。 |
| `library_form` | 95 | 按原 freeze 格式/大小/语法门限记录候选，不视为学习成功。 |
| `capability_ledger` | 117 | 汇总提出、实际文件、格式、功能和独立采用证据，无法确认的运行与因果信息为 null。 |

已有文件改动仅为 Student.prepare 的 Hint/检查点可选输入、Improvement.candidate_directory/collect 的显式外部保存许可、Validation.prepare 的显式无库父版及 dispatch 的可选 argv/monitor。它们的默认接口与旧实验路径由 68 项既有测试检查。
