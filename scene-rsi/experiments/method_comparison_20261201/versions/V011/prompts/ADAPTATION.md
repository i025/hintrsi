# Scene Hint Prompt 的来源与最小改写

这三份英文 Prompt 复用原代码题 Hint 外循环的教师生成、完整指导压缩及失败复盘结构。没有新 Agent 循环、Blender 建模算法或真实模型调用。预算由执行入口追加。

## 原始来源

优先使用 `hint-codex-experiments/source_parallel_13/benchmark/deepswe/` 的实际源码。原 Python 字符串值逐字保存，未翻译、删改；另保留复盘用户输入函数原文和来源行号。原始模板仅为审查档案，不是 Scene 的活动 Prompt。

| 原符号 | 实际源码 | 本目录原文副本 |
|---|---|---|
| HINT_AGENT_SYSTEM_PROMPT | [get_hint_by_task.py:85](../../../publication/external-references.json) | `original_code/HINT_AGENT_SYSTEM_PROMPT.txt` |
| HINT_AGENT_USER_PROMPT | [get_hint_by_task.py:98](../../../publication/external-references.json) | `original_code/HINT_AGENT_USER_PROMPT.txt` |
| COMPRESS_SYSTEM_PROMPT | [compress_hint.py:75](../../../publication/external-references.json) | `original_code/COMPRESS_SYSTEM_PROMPT.txt` |
| COMPRESS_USER_TEMPLATE | [compress_hint.py:106](../../../publication/external-references.json) | `original_code/COMPRESS_USER_TEMPLATE.txt` |
| REVIEW_FEEDBACK_SYSTEM_ADDENDUM | [compress_hint.py:113](../../../publication/external-references.json) | `original_code/REVIEW_FEEDBACK_SYSTEM_ADDENDUM.txt` |
| USAGE_GUIDELINES | [compress_hint.py:64](../../../publication/external-references.json) | `original_code/USAGE_GUIDELINES.txt` |
| REVIEW_SYSTEM_PROMPT | [review_hint_traj.py:297](../../../publication/external-references.json) | `original_code/REVIEW_SYSTEM_PROMPT.txt` |
| build_user_prompt | [review_hint_traj.py:419](../../../publication/external-references.json) | `original_code/review_build_user_prompt.py` |

`USAGE_GUIDELINES` 中的隐藏 Hint 来源和约束内部思考等规则作为历史原文保留，但不拼入任何新 Prompt 或学生指导。成功后只审“来源泄漏”的旧 Prompt 不用于 Scene 复盘。DeHint 不运行，不改写学生原始记录。

## 三个活动 Prompt

- `generation.txt`：由原 HINT_AGENT_SYSTEM/USER 改写。参考补丁和仓库检查替换为参考 RGB、已授权开发 GT 与实际独立反馈/学生证据；保留 Problem Essence、Key Files and Locations、Solution Approach、Implementation Directions、Pitfalls and Edge Cases。写 `/app/hint_full.md` 和私有 `/app/result.json` 来源报告。没有原始代码的 fresh workspace 不应被编造固定文件位置。
- `compression.txt`：由 COMPRESS_SYSTEM/USER 与 REVIEW_FEEDBACK_ADDENDUM 改写。保留问题分析、方向、可验证位置线索、移除代码与精确行号、方向性表达；500 词从原“通常”改为明确总上限。每轮重新压缩**原完整指导＋全部按时间排序的 corrective reviews**，不只压缩上轮 compact。Critical Warnings 不超过 200 词，计入总 500 词；合并重复纠错但保留不同问题和不确定性。写 `/app/hint_compact.md` 和简短 `/app/result.json`。
- `review.txt`：由原 REVIEW_SYSTEM_PROMPT 的 Hint 使用核对、关键偏离定位、Hint／执行归因及 corrective_hint 改写。删去“是否暴露 Hint 来源”的审查，允许 UNKNOWN、没有确认错误及空纠错，不预设失败。明确读取实际 technical、RGB、人类对齐反馈、源码、轨迹、场景与图像；模型判断不冒充人类评分、技术完成不冒充视觉恢复。写 `/app/result.json`，corrective_hint 为两至四句英文方向性反馈，证据字段保留真实路径或事件。

## 统一的信息与执行边界

所有阶段先读小型 `/research/research.json`，再按实际需要访问对应原始证据；可通过 evidence_index 定位额外资料，但不要求全量读取巨大索引或全部历史轨迹。完整指导和私有来源报告留在教师端，Student 只得到经过压缩的 Hint。

GT 仅在明确授权的研究角色中只读可用。任何学生指导不得提供 GT 资产、GT 相机／世界坐标、精确目标数量或其他目标专用答案参数；来源报告可以诚实记录使用了什么证据。保留公开指导来源，不添加“隐藏 Hint”规则。

学生每轮使用新 SDK 会话、相同 RGB camera-only 初始化、相同 K0；不继承旧学生代码、渲染或会话，只迁移语言指导。正式相机、渲染与颜色设置冻结，诊断视角不能替换主视角。学生自主决定重建方法和是否采用建议。没有新的能力库获取、自动晋升或算法实现要求。

本改写未规定某个 Blender 函数、材质算法、空间算法、固定对象类别、固定建模阶段或必须执行的渲染次数。禁止哈希／校验和验证。

## 离线检查与限制

`verification.json` 记录八项原文／源码摘录与真实源文件的一致性（直接内容比较，无哈希），三份活动 Prompt 均为英文。模型调用数为 0。三个 Prompt 的完整原文分别为 369、381、432 词；该数是 Prompt 本身长度，**不是未来 Hint 输出长度**。

尚未发生实际指导生成、压缩或复盘，不能把准备检查解释为模型已生成有效 Hint。未来需检查实际保存的 compact 总词数、真实注入位置与请求，以及实际来源边界。评价器 provisional 限制继续有效。

## GT-informed completion (V005)
The first real teacher draft explicitly used RGB/K0 only and used teacher-workspace library paths. It is retained. Before any Student run, a separately recorded generation_gt stage supplies the actual Student location contract and requests real read-only GT investigation. No Student outcome has been seen; no modeling solution is prescribed. Both full guide versions and their actual provenance remain available.
