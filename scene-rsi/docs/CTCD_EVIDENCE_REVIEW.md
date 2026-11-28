# 第三轮 CTCD 对比证据链代码审查

审查基线 `a953eb6`。本轮仅修正 States → Alignment → CTCD → Acquisition 的证据关联；保留外部知识来源权限和原始记录。没有启动新学生、模型、Blender 或正式研究。

## 1. 调用关系与输入

```text
授权轨迹与评价 → trajectory_catalog()
 → States Agent 输出原件
 → link_semantic_evidence() 给副本加每次执行的端点证据标记
 → Alignment Agent 自主提出语义对应组
 → contrast_input(states, alignment, catalog) 核对并展开真实成员和尝试
 → CTCD Agent 自主判断技术差异、局限并提出能力假设
 → link_ctcd_evidence() 保留原件、给副本附引用与来源状态
 → Acquisition Agent 获得标记副本及原先授权证据，可自主质疑/另提假设
```

`research.json` 保留各 Agent 原始输出；States 和 CTCD 的 `evidence_linkage.json` 为控制器附证据状态后的副本。`expanded_comparisons.json` 保存 CTCD 的实际对比输入。完整 Prompt 逐字见 `RSI_AGENT_PROMPTS.md` 和 `configs/rsi_prompts/{states,alignment,ctcd,acquisition}.txt`。普通 Summary 的输入与 Prompt 未加比较限制。

## 2. 一次执行和不同类型经验

`link_semantic_evidence()` 对每个引用执行分别列出 `attempt_checks`：实际加载的前置场景、前一次保存的历史参考、当前保存场景、当前图像或学生图像观察。前后端点必须由同一次执行各自关联，两个不同执行不能分别凑成一个转换。历史参考只表明保存记录与事实上的顺序，不代表实际加载、相同问题或因果关系。

语义状态可以引用保存场景、真实渲染或学生观察。图像状态只支持部分视觉观察，3D 未知；未保存的状态、失败、诊断与不完整端点保留。每次尝试仍有源码版本、命令、输出、SDK 结果、提示、原始记录入口和异常。学生观察与输出图像的字节一致只是可查询的关联，不能保证来源唯一或观察时序。

这些事实不自动把每个经历归入固定语义类别：是直接修改、完整重建、共同检查点分支、图像实验、失败还是其他可比较经验，仍由 Agent 查看事实并判断。多个候选文件不自动形成连续编辑链。

## 3. 对比和假设的引用核对

`contrast_input()` 核对组 ID、成员转换、轨迹与允许证据是否存在，确保组内至少两个不同转换声明、两个不同真实执行；一条转换涉及多个执行无法自动归属时标为不确定，保留实际成员。组内至少两次执行也只意味着 `eligible_for_semantic_assessment`——有待语义评估；不证明技术方法不同、条件可比、正负效果或因果成立。跨轨迹与同轨迹范围单独标记。缺失/重复/错轨/组外引用记在 `uncertainties` 或 `unresolved`；实际部分轨迹继续传递。

CTCD 假设须指向实际输入组、组内转换与至少两个对应执行 ID。缺失或不一致时为 `unresolved_hypothesis`，保留原假设及其不确定性；通过引用检查同样只表示 `eligible_for_semantic_assessment`，不是已证实发现。`knowledge_origins` 按执行对比、教师先验、模型先验、GT 分别记录 Agent 声明；缺失为 unknown，来源归因不会因字段出现而被证明。Acquisition 仍可读取许可证据、质疑或提出其他想法。

## 4. 真实历史案例及资料入口

以下是保存记录与事实索引，非本次模型发现或新的人类标注。完整真实 catalog、包含模拟语义声明的角色输入与隔离读取证明：
`experiments/capability_rsi/ctcd_evidence_review/review_preflight/`。

| 案例 | 可追溯事实及边界 |
|---|---|
| 自然 S01-R1 | `R1-X2/X3` 两次运行不同快照的 build.py，各保存场景/渲染并被学生读取；X3 有历史保存参考，未记录加载旧场景。 |
| 共同检查点椅子 S01-E4-R1 | `R3` 起自 S01 共同检查点，X1/X2 各运行 candidate_a.py、candidate_b.py；实际保存结果按各捕获记录，不能假设 candidate_b.blend 在 X2 被捕获。该条件提示词 `prompts/S01-E4.txt` 提供了探索方向，须区分教师先验与观察。 |
| 门板 S02-E4-R1 | `R4` 有多个 candidate_a…g 的独立源码与输出，以及只输出诊断图像的调用；不得自动串成增量链，也不能仅凭文件名判断不同方法或优劣。 |
| 厨房 S03-E4-R1 | `R5-X2/X3/X5–X8` 保存图像但无对应场景；SDK 返回的对应图像及请求附件可查。X1/X4 记录 Python traceback 且没有产物，即使进程退出码 0。 |
| Experiment 03-A 学习记录 | `experiments/experiment_03a_capability_acquisition/learning_inputs/A3/`、`learning/A3/capture/trajs.json` 和 `libraries/A3`；A3 明确使用教师引导和探索记录，A5 含开发 GT。历史学习资料不自动加入本次输入，仍需外部显式授权。 |

测试目录中的 `SYNTHETIC-*` 是仅用于数据流核验的声明，不包含对椅子、门板、厨房的真实语义判断，不是 CTCD 或能力学习的研究结果。Alignment、CTCD、Acquisition 的实际准备输入及权限视图可逐文件审查；没有执行这些 Agent。

## 5. 验收边界

测试与实际文件视图统计见 `verification.json`；完整本轮变更见 `implementation.diff`。历史捕获没有记录加载时字节、未保存中间状态或模型隐藏推理。缺失的事实不能补造；图像一致、日志和保存路径的证明范围按原记录保留。代码审查到此停止；Hint 公平性、GT 学习、能力表示消融、功能验证、候选选择与递归经验继承未在本轮修改。
