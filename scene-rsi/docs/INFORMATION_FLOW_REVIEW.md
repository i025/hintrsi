# 第一轮信息流修正审查

审查基线：`178afe4`。本次只修正知识来源、派生证据、实际文件访问及消融解释。SDK/Bridge、Student、独立评价算法、Hint 规则、CTCD 的语义/引用算法、候选功能验证和版本选择实现没有修改。没有真实模型调用、正式重建、Blender 执行或 GPU 使用。

## 1. 修正结果

原来 `single_summary` 仅使 Summary 的 catalog 取第一项，Gap/Teacher/Acquisition 仍看到全部轨迹。现在由 `Controller.learning_sources()` 在学习链共同上游生成唯一的来源选择：

```text
外部原始轨迹 + 本轮开发执行
       ↓ 外部 trajectory_limit / evidence 来源声明
共同 source bundle：catalog、评价内容、实际证据路径、source scope
       ├─ Gap
       ├─ Teacher（后续追问也重新使用同一选择规则）
       ├─ State / Alignment / CTCD 或普通 Summary
       ├─ 可选 GT Query（原 GT 仍须角色授权）
       └─ Acquisition / Component Update
```

研究机制开关不再决定数据权限。Summary 和 CTCD 条件能够拥有同样的原始证据；普通总结也可以自主比较。`extraction=none` 只是不调用独立提取角色，不等于没有发生任何轨迹知识提取；Gap、Teacher、Acquisition 仍可调查、比较、学习和拒绝不充分结论。

## 2. 两类配置分别控制什么

### 知识来源条件

新增外部 `trajectory_limit`，为 null 时不限制当前可用轨迹集合，为正整数时选择共享来源池的前 N 条。顺序为显式 `historical_runs`，随后本轮开发运行及实际完成的探索分支。选择后的同一个集合贯穿相关学习角色；新生成但未被选中的分支只留在宿主记录中，不会通过教师追问、原始文件或评价内容绕回学习。

限制的是一条完整 Student 会话的证据来源，不是模型请求、工具次数或该会话内部的方法数量。不会自动抹去基础模型权重、显式初始库或继承版本中已有的知识。

有限来源条件要求 `use_history=false`，不能自动把整个前轮经验档案汇入。需要使用历史结论时，外部通过已有 evidence 列表逐项提供文件/目录，并声明来源。这样不需要建立新的实验组权限框架，也不会因一个单轨迹标签自动授予整段历史。

```json
{
  "trajectory_limit": 1,
  "use_history": false,
  "initial_library": null,
  "without_library": true,
  "historical_runs": ["/allowed/run-1", "/available/but-unselected/run-2"],
  "evidence": [
    {
      "path": "/explicit/history-or-derived-record.json",
      "trajectory_sources": ["/allowed/run-1"],
      "gt_sources": []
    }
  ]
}
```

`trajectory_sources=[]` 表示外部声明该证据不来自某条 Student 轨迹，例如共同任务要求或独立技术先验。`gt_sources` 声明 GT 知识来源；不是把这些 GT 路径自动挂载。源自未选轨迹的报告不会开放；轨迹模式不会开放声明有 GT 来源的报告。GT-only 不接受轨迹方法或来源未声明的旧 evidence 字符串。

有限来源下，未声明来源的字符串 evidence 会在 prepare 明确报错；不静默当作独立先验。旧字符串接口在不限制来源的普通配置中保留兼容，并记录在 `unscoped_external_evidence`，因此不能凭这些配置宣称严格来源消融。声明是外部研究输入，程序不会从任意文本自动证明其真实知识起源；错误的来源声明不能由文件可读性测试纠正。

### 研究机制条件

`mechanisms.extraction` 和 `mechanisms.alignment` 决定实际调用哪些模块与提供哪些结构化结果，不阻止 Agent 自主使用任何已授权原始材料。

- `multi_summary`：普通提取，原始证据可读。
- `aligned_summary`：同样的原始证据，额外提供 State/Alignment 结果。
- `ctcd`：同样的原始证据，实际提供展开的对应状态转换给 CTCD。
- `none`：跳过独立提取角色，其他角色继续自主调查与学习。
- `single_summary`：保留的旧机制名称，不再在内部截断 catalog。严格单轨迹应使用外部 `trajectory_limit=1`。原 `extraction_single_summary.json` 已同时设置全链来源限制、空初始库及关闭自动历史；不能再把名字本身视为权限协议。

本次没有声称 CTCD 独占“比较能力”，也没有为制造 CTCD 优势而禁止其他 Agent 比较。

## 3. 每个角色的实际可读范围

所有范围以会话 `inputs/evidence_index.json`、`inputs/invocation.json` 和实际只读挂载为准。`source_scope.visible_evidence` 对应该角色实际 evidence 选择；`files[].source → files[].path` 给出宿主原文件到隔离内文件的映射。JSON 中的其他绝对路径不授予访问权限。

| 角色 | 可读原始资料 | 结构化输入 / 额外权限 |
|---|---|---|
| Gap | 共同选择的 Student 原始记录、图像、源码、已保存状态和关联独立评价；获准额外证据和历史 | 当前库、所选评价内容和来源声明；GT-only 只有任务 RGB/结果反馈，没有 Student 实现轨迹 |
| Teacher | 同一来源选择；后续批次只加入仍在来源范围内的探索结果 | Gap、所选 catalog、实际检查点、允许的先前反馈；没有其他分支的提前结果 |
| State | 同一选择中的原始 SDK、Blender 捕获、源码、场景与实际保存状态 | Gap；可以自己查询已授权场景，不构造缺失状态 |
| Alignment | 同样的原始证据 | 实际 State 输出与 catalog；语义对齐算法本次未修改 |
| CTCD | 同样的原始证据 | Gap、Teacher、展开的语义转换；引用/有效性问题留待后续审查 |
| Summary | 同样的原始证据，允许自行检查与比较 | 普通模式或额外 State/Alignment；不冒称 CTCD 已运行 |
| GT Query | joint 时为上述来源；GT-only 为结果反馈和获准 GT 来源证据 | 只有外部 `gt_roles` 授权才挂载 `/development_gt` |
| Acquisition / Component | 同一来源、相应关联评价、显式来源合格的额外证据；当前库 | 允许的上游知识输出与 GT 派生发现；none 仍可从原始材料学习 |
| Functional Validation | 原有父/候选公开库和能力生成报告 | 保持原设计，不因全局来源配置自动挂载所有原始轨迹或 GT |
| Student | 原参考图、所选公开能力库、可选原 Hint/检查点 | 原执行机制不变；不会自动获得研究证据 |
| 独立 RGB 评价 | 原匿名参考图与实际重建图 | 原 Prompt/权限不变，没有库、条件或 GT |

GT-origin 报告是派生知识，只有允许 GT 知识的条件才会开放。原始 GT 仍走 development_gt / gt_roles；不能将原 GT 或包含其原路径的目录伪装成普通 evidence 的另一条挂载入口。历史记录也保存 `learning_sources`；无 GT 读取路径不自动开放已声明使用 GT 的历史档案，GT-only 历史读取不开放旧 Student 的代码/SDK/Blender 执行目录。未声明来源的旧历史在有限来源条件中不会被自动接入。

## 4. 实际证据访问修复

### 冻结参考图

`trajectory_catalog()` 优先指向真实存在的 `run/inputs/reference.png`，其次才是 workspace 中的参考图。`run_evidence()` 现在显式开放这个冻结文件，原图路径在 catalog 中出现时可通过 evidence_index 找到对应文件，不再只提供不可访问的宿主地址。

### 已保存的初始状态与保留结果

`initial_checkpoint()` 仅使用真实存在的 `run/checkpoint`，或者原 invocation/status 中记录且确实包含 scene.blend 的检查点。相对记录按该 run 解析。原 Experiment 02 的实际 checkpoint 也能正常进入视图。

catalog 分开记录：

- `initial_checkpoint`：实际保存/记录的初始检查点，缺失为 null。
- `checkpoint` / `retained_scene`：原有保留结果，`checkpoint_kind=retained_student_state`。不再把它当作缺失初始状态的替代证据。
- `existing_state_records`：实际最终/检查点状态文件及其原始记录。
- `state_record_origin`：明确这些状态是事后读取已保存场景，不代表学生当时观察过。
- `sdk_trajectory`：未保存时为 null，`sdk_trajectory_status=not_saved`，不制造轨迹文件。

### 独立评价

本轮运行的 evaluation_directory 与所选 run 关联后开放，包含技术检查文件、原始观察及视觉评价材料，结构化反馈也只来自被选运行。

历史独立评价通过新外部映射显式提供，不猜测实验组目录，也不自动开放整个评价实验根目录：

```json
{
  "historical_evaluations": {
    "/selected/historical/student-run": ["/explicit/matching/evaluation-directory"]
  }
}
```

允许缺失资料保留为未知；显式评价路径即使尚不存在，也会在证据索引中留下 unavailable 记录，而不是伪造评价。

### 原始记录与研究资料分开

`run_evidence()` 不再自动开放整个 run/analysis。默认保留 Student 原 workspace、capture、bridge、实际输入参考图/Prompt、运行记录，以及已知的 Student 场景提取状态、状态打开记录。历史研究分析、GT 投影或其他衍生发现需要通过外部 evidence 或明确关联的历史评价目录提供。原分析文件和研究内容没有修改。

## 5. 实际配置与调用关系

新增六个完整来源/机制对照配置，预算、模型和工具沿用原设置：

| 文件（configs/rsi） | 对照目的 |
|---|---|
| `source_single.json` | 全学习链选同一个原始自然轨迹；普通总结；空初始库；无隐式历史 |
| `source_multiple.json` | 相同可用池选两条；其余同 single |
| `mechanism_summary.json` | 固定相同两条原始轨迹，普通总结 |
| `mechanism_alignment.json` | 相同原始来源，增加 State/Alignment 给总结 |
| `mechanism_ctcd.json` | 相同原始来源，使用 State/Alignment 和 CTCD |
| `mechanism_no_extractor.json` | 相同原始来源，不调用独立提取角色，保留其他自主学习 |

旧配置新增明确的来源字段与解释；原 single_summary 条件已修正为全链来源限制。GT-only/joint 示例改为空初始库、关闭自动历史，避免仅改知识来源开关却继承 A3 的多轨迹知识。其他旧的冻结 A3 起点仍允许使用，但不能当作“从无知识开始”的来源消融。

实际链路：

```text
prepare
  → 解析 evidence 来源、trajectory_limit、historical_evaluations
  → 检查显式来源不包含已登记 GT/留出路径
round
  → 原 Student / Evaluation（不变）
  → learning_sources
      → 选择共享轨迹集合
      → 关联原始文件、冻结图、初始检查点和独立评价
      → 筛选外部派生/历史资料
  → role → 原 run_research_agent.prepare
           → evidence_view → 只读文件映射和来源索引
  → 原各研究机制 / 候选保存 / 配对验证 / 版本选择
```

审查后可用原 CLI 的 prepare 查看配置；本次仅执行工程夹具与文件读取预检，没有调用模型执行 run。

## 6. 真实工程验证

完整记录位于 `experiments/capability_rsi/information_flow_review/`。

- 完整回归与新测试：最终数量和耗时见 `verification.json` 与 `unit_tests.log`。
- 新 `test_information_flow.py` 不只比较 catalog 数量，实际读取每个角色证据视图中的原始 SDK、状态、图像、检查点和独立评价文件，并与所选历史文件直接比较；确认未选轨迹、无 GT 条件的 GT 派生报告不可读。
- 同原始来源的 summary/alignment/CTCD/none 条件检查实际可读文件集合一致、调用模块不同；none 夹具仍能产生候选工程标记，证明未把关闭模块误作禁学。
- `preflight_final_read` 用真实隔离环境执行 **10 个配置、51 个角色视图** 的文件读取，实际打开已索引文件和所需原文件、核对读取内容、确认禁用来源和宿主根目录不可见、共同源码只读。没有连接模型，也没有把这些工程读取称为 Agent 的实际研究行为。
- 真实历史来源包括 Experiment 01 自然轨迹、Experiment 02 已保存的初始 checkpoint，以及此前独立技术评价预检及其准确对应的兼容运行快照。后者保留 source_student_run 指向原 A3 运行；本次没有将它伪称新正式实验。
- 补测新会话冻结图时，离线夹具未生成 SDK 轨迹。现明确保留 not_saved，而不是补造事件。此前工程目录和失败记录留在本地，最终通过记录单独保存。

所有 Gap/Teacher/State/Alignment/CTCD/候选与评分输出均为醒目的工程 mock，不是新研究判断、能力提取或收益结果。实际执行的是准备、索引、保存、原收集接口与隔离文件读取。真实语义有效性、CTCD 引用质量、Hint 公平性、具体能力验证及递归继承仍按要求留待后续审查。

## 7. 文件范围与限制

核心修改：`harness/run_rsi.py`、`harness/rsi_evidence.py`、`harness/run_research_agent.py`、普通 Summary Prompt。新增测试与预检入口，以及配置、文档和访问矩阵。

SDK、Bridge、Student、评价算法、Hint Prompt、CTCD Prompt、独立功能验证实现、候选准入与选择函数保持原样。历史实验、旧 review 运行结果和资源记录不重算、不覆盖。大文件保留本地并索引，GitHub 保存必要配置、角色输入、证据映射、读取结果和差异。

来源声明无法自动证明文档真实内容、基础模型先验或已有能力库的知识起源。当前来源限制不能被解释为完成了跨所有递归轮次的知识纯度证明。本次没有扩展版本继承、语义算法、自动修复或新的权限框架；也没有引入哈希/校验和系统。
