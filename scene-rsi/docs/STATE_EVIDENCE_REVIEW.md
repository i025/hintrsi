# 第二轮：语义状态对齐的真实执行证据链

审查基线：`cc43e7d`。只修改执行事实组织、States 输入和语义引用的不确定性标记。没有新增 Student 重建、真实模型调用、Blender 执行或 GPU 使用，没有覆盖历史记录。没有新匹配算法、固定语义类别或技术指导。

## 1. 实际调用关系

```text
外部来源配置 → Controller.learning_sources()（原有来源限制）
  → trajectory_catalog(selected_runs, explicit_evaluations)
    → execution_evidence()
      ├─ SDK 原始工具及结果、实际返回图像、底层图像附件
      ├─ 捕获命令、真实入口源码/表达式、日志、保存产物
      ├─ 已记录的共同检查点、最终交付
      └─ 原 state_open_results 与结构化提取文件
  → States：inputs/research.json + 原 evidence_index 的只读路径映射
  → 原始 research.json.output 保留
  → link_semantic_evidence() → 单独 evidence_linkage.json
  → Alignment：带关联标记的 states + 同一事实 catalog
  → 原 CTCD/总结调用（算法未改）
```

`run_evidence()`、权限选择、角色 GT 授权、隔离、SDK/Bridge、学生、评价器、功能验证及选择代码均未更改。新证据组织器不执行 Blender、不创建学生状态，也不挂载新目录。真实文件读取仍须通过原外部来源选择和 evidence_view。

## 2. 数据与引用

每条轨迹保留原字段，并新增以下事实：

| 字段 | 内容及边界 |
|---|---|
| `executions` | 原捕获顺序、argv/cwd、退出状态、异常日志、实际源码快照、脚本入口或表达式；捕获到的其他源码不被自动视为执行源码。 |
| `previous_saved_state_ids` | 前一次有非备份场景产物的捕获（首项可为共同检查点），只是保存历史，不代表实际输入。 |
| `loaded_inputs` / `state_before` | `Read blend` 真实日志中的路径；仅在关联唯一时指向最新可用路径快照。未捕获加载瞬间字节，明确保留版本限定。存在中间拷贝、同一工具内可能的场景写入或 SDK 顺序不明时只保留候选，`state_before=null`。 |
| `scene_states` | 初始检查点、主交付路径的捕获、备份、其他用途未知的场景、最终交付分别保存，不机械连成状态链。 |
| `structured_records` | 实际提取 manifest 行号、opened、错误、结构化 JSON 路径；独立再生成的 `/app` 状态不充当原学生状态。 |
| `identical_saved_artifact_ids` | 只比较同一允许轨迹内真实保存文件的直接字节相等，帮助定位拷贝/备份及复用查询；不说明先后、加载或语义连续性。没有哈希系统。 |
| `sdk_tools` / `sdk_result_ids` | 原 tool_use_id、事件及 content 下标、调用输入、结果位置。优先唯一完整 stdout 匹配；重定向输出时可用唯一明确脚本/版本参数匹配，匹配依据单独记录。不按时间位置强配。 |
| `student_observations` | SDK 实际返回的图像，媒体类型、原事件位置、同字节渲染对应及模型请求附件 ID；文本观察保留在 SDK 结果入口。交付图存在不等于学生看过。 |
| `model_image_attachments` | 底层请求 ID、媒体类型、附件 manifest 和消息关联；包括初始图像及之后的工具图像。返回或请求不证明注意、诊断或隐藏推理。 |
| `independent_evaluations` | 仅外部显式关联的独立评价路径，未授权评价不会自动提供。 |
| `evidence_records` | 上述事实的 ID、类型、实际路径及是否存在，供语义输出引用。ID 只在本次 catalog 内使用，须结合 trajectory_id，不能把其他 catalog 中同名 ID 直接当作同一来源。 |

States 的 `states` 与 `transitions` 新增 `evidence_ids`。原语义实体、关系、缺陷、操作和对齐判断仍由 Agent 自主产生。States 完整 Prompt 见 `configs/rsi_prompts/states.txt`；Alignment 完整 Prompt 见 `configs/rsi_prompts/alignment.txt`，也逐字收录于 `RSI_AGENT_PROMPTS.md`。

`link_semantic_evidence()` 不修改原始模型输出，另存带标记的副本。不存在、不可用、跨轨迹的事实引用，缺失语义端点或没有加载/输出对应的转换均标为 `uncertain`。即使全部引用可定位，状态仍为 `references_resolved_semantics_unverified`，不会认定语义判断或真实转换已经验证。Alignment 收到这些标记后继续自主比较，程序不生成匹配、排名、相似度或成功结论。

## 3. 真实历史案例

完整 catalog、原样的角色输入、完整 invocation/Prompt 和实际隔离读取记录见：

`experiments/capability_rsi/state_evidence_review/verified_preflight/`

这些输入由真实 `run_research_agent.prepare()` 创建，但没有执行模型。Alignment 中 `states=null` 且状态为 `not_executed_engineering_input_preflight_only`；没有伪造语义状态。单元测试中的 Controller 替身另以 SYNTHETIC 标记，只验证实际调用接线。

### 自然轨迹 S01-R1

| 事实 ID | 命令/输出 | 正确解释 |
|---|---|---|
| `R1-X1` | `blender --version`；无场景、无渲染 | 版本查询，不能当作建模转换。SDK 版本参数有唯一对应，完整 stdout 被管道截断。 |
| `R1-X2` | 执行捕获的 build.py；保存 final.png、scene.blend | `R1-X2-S2` 与其真实提取 JSON 关联；程序入口含清空物体代码，无加载前序场景的日志。 |
| `R1-X3` | 再次执行另一版 build.py；保存 final.png、scene.blend、scene.blend1 | 前次保存为 `R1-X2-S2`，但 `state_before=null`；没有把前一 `.blend` 当作输入。 |

两份主场景的旧结构化提取各记录 616 个对象。这个数量不是恢复质量，也不代表状态相同。最后的 `.blend1` 与前次保存文件字节相同；它是备份，不是第三个新的构建状态。最终交付与 X3 主场景字节相同。两次 Read 的真实图像返回分别与 X2、X3 的捕获图像字节相同，且可追到后续模型图像请求。完整脚本重复执行与场景增量编辑没有被混淆。

### 共同检查点 S01-E3-R1

初始状态为 Experiment 02 的实际 `checkpoints/S01/scene.blend`，单列 `R1-INITIAL`。本运行 X1 的备份与这个初始文件字节相同，已有备份提取可作为同版本事后查询（616 对象），不需要读取另一条轨迹。X1 重新执行完整 build.py 后的主场景提取记录 626 对象。初始检查点可用，不等于该脚本直接加载它。

X2–X5 的 `Read blend: "/app/scene.blend"` 日志证明实际加载路径，用于接触查询或额外视角检查；没有新的捕获场景。X2 的唯一工具/版本关联可以定位 X1 路径快照，其余不能唯一建立版本的调用保留未知。最后 `/tmp/chair_side_check.png` 确实进入 Read 结果和底层图像请求，但未被原 Blender 捕获器保存；它没有可杜撰的 `.blend` 之后状态。

### 多候选 S02-E4-R1

13 次真实 Blender 调用，包含版本查询、candidate_a 至 candidate_g、test_final、主交付和只做诊断的脚本。其他命名场景统一为 `other_scene_role_unknown`，具体“候选/诊断”语义留给 Agent 从真实脚本与工具上下文判断。它们互不自动成为增量链。重定向的 Blender 日志未返回到 SDK stdout 时，使用实际脚本参数建立唯一工具关联，并保留该较弱依据。最终保留文件通过直接字节相等关联实际产物，而不是选最后一个文件名或时间最新的候选。

### 错误与缺失 S03-E4-R1

X1、X4 有 Python traceback，退出码却为 0；两次都没有保存场景。记录同时保留 command_succeeded（仅指退出码）、异常事实和空产物，不宣称模型操作成功。最后实际保存的主交付另有自己的状态 ID。

本次检查的 Experiment 01–02 捕获中，没有“日志记录加载某 `.blend`，同一调用又保存新 `.blend`”的正例。因此不声称已用真实历史轨迹验证直接增量保存；离线工程用例仅验证这条输入/输出关联及中间 `cp` 替换时转为未知。没有制造真实实验案例。

## 4. 验证与限制

验证统计及全部实际修改列表见 `verification.json` 和 `changed_files.json`；代码差异见 `implementation.diff`。

- 原有回归检查加状态证据专项检查覆盖：完整重建、版本查询、共同检查点、备份、多候选、未保存诊断、异常与缺失、引用不存在/跨轨迹、Controller 到 Alignment 的实际输入接线。
- 四条真实轨迹、8 个 States/Alignment 文件视图，实际打开索引文件 2,006 次；每个视图核对事实引用的可读文件，GT、其他轨迹与留出数据仍不可见，通用源码只读。
- 底层模型图像附件属于既有历史请求。没有本次模型调用、Student、Blender 或 GPU 工作，也没有新语义对齐研究结果。
- 旧捕获器没有加载瞬间的文件字节、任意 Python 动态调用的细粒度运行跟踪或未保存的运行时状态。本次不假装补齐。日志、唯一参数对应、路径版本与字节相等的证明范围分别保留。
- 没有改动历史资源统计、知识来源规则、CTCD 算法、Hint、GT 学习、能力生成、功能验证、候选选择或递归策略。

代码修改已停在审查阶段。
