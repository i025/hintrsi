# 合并人类对齐教师实验：实时记录

记录时间：2026-12-03T03:02:38.123338+00:00

本文件只读取真实记录，不向教师或学生提供额外反馈。所有计划运行、失败与未知均保留。RGB 模型估计不是用户偏好分数；本批独立人类对齐评价安排在学习结束后。

| 模型 | 运行 | SDK | 交付三文件 | 技术再生成 | RGB 模型估计／评价 SDK | 请求数 | 渲染配置检查 |
|---|---|---|---|---|---|---:|---|
| gpt-6.1-terra | B00 | completed | True | completed | 63 / completed | 8 | 一致 |
| gpt-6.1-terra | F01 | completed | True | completed | 65 / completed | 8 | 一致 |
| gpt-6.1-terra | H01 | completed | True | completed | 72 / completed | 7 | 一致 |
| gpt-6.1-terra | F02 | not_started | 未知 | 未执行 | 未知 / not_executed | 未知 | 未知 |
| gpt-6.1-terra | H02 | not_started | 未知 | 未执行 | 未知 / not_executed | 未知 | 未知 |
| gpt-6.1-terra | F03 | not_started | 未知 | 未执行 | 未知 / not_executed | 未知 | 未知 |
| gpt-6.1-terra | H03 | not_started | 未知 | 未执行 | 未知 / not_executed | 未知 | 未知 |
| gpt-6-astra | B00 | completed | True | completed | 72 / completed | 8 | 一致 |
| gpt-6-astra | F01 | completed | True | completed | 76 / incomplete | 10 | 一致 |
| gpt-6-astra | H01 | completed | True | completed | 70 / completed | 11 | 一致 |
| gpt-6-astra | F02 | not_started | 未知 | 未执行 | 未知 / not_executed | 未知 | 未知 |
| gpt-6-astra | H02 | not_started | 未知 | 未执行 | 未知 / not_executed | 未知 | 未知 |
| gpt-6-astra | F03 | not_started | 未知 | 未执行 | 未知 / not_executed | 未知 | 未知 |
| gpt-6-astra | H03 | not_started | 未知 | 未执行 | 未知 / not_executed | 未知 | 未知 |
| gpt-6.1-sol | B00 | completed | True | completed | 70 / completed | 8 | 存在偏差 |
| gpt-6.1-sol | F01 | completed | True | completed | 69 / completed | 8 | 存在偏差 |
| gpt-6.1-sol | H01 | completed | True | completed | 62 / completed | 9 | 一致 |
| gpt-6.1-sol | F02 | not_started | 未知 | 未执行 | 未知 / not_executed | 未知 | 未知 |
| gpt-6.1-sol | H02 | not_started | 未知 | 未执行 | 未知 / not_executed | 未知 | 未知 |
| gpt-6.1-sol | F03 | not_started | 未知 | 未执行 | 未知 / not_executed | 未知 | 未知 |
| gpt-6.1-sol | H03 | not_started | 未知 | 未执行 | 未知 / not_executed | 未知 | 未知 |

协议偏差记录：
- gpt-6.1-sol B00：`[{"field": "cycles.samples", "expected": 32, "actual": 48}]`。保留实际输出，没有替学生修改或重跑。
- gpt-6.1-sol F01：`[{"field": "cycles.samples", "expected": 32, "actual": 40}]`。保留实际输出，没有替学生修改或重跑。

独立 RGB 评价未正常完成的记录：
- gpt-6-astra F01：SDK 状态 `incomplete`，产物状态 `reported`，原始错误 `API Error: 402 litellm.APIError: APIError: OpenAIException - Uniform model-call budget reached. Received Model Group=default_model
Available Model Group Fallbacks=None`。已有评分仅为未完整会话中的实际产物，不改写为正常完成。`Uniform model-call budget reached` 表示本阶段请求预算上限，并不表示账户额度耗尽。

实际调用日志已记录 **152 次请求**；输入 Token 5,235,335，输出 Token 84,948，其中另列缓存输入 84,992 与推理输出 6,964。分类不相加为账单。共享初始教师只计一次，证据副本与预检不重复计费；在途调用尚未返回的用量未知，实际美元账单未知。阶段末独立人类对齐评价用量后续另列。

| 分支 | 研究阶段 | SDK 状态 | 实际已记录请求 |
|---|---|---|---:|
| terra | compress-H01 | completed | 4 |
| terra | initial-shared | completed | 4 |
| terra | review-B00 | completed | 7 |
| terra | review-H01 | running | 5 |
| astra | compress-H01 | completed | 4 |
| astra | review-B00 | completed | 6 |
| astra | review-H01 | running | 4 |
| sol | compress-H01 | completed | 4 |
| sol | review-B00 | completed | 6 |
| sol | review-H01 | completed | 10 |

同轮 F/H 配对（保留所有计划配对；分数差只是描述性数值）：

| 模型 | 轮次 | F 的 RGB 产物 | H 的 RGB 产物 | H−F | 两侧 RGB 会话完整 | 两侧冻结配置均匹配 |
|---|---:|---:|---:|---:|---|---|
| gpt-6.1-terra | 1 | 65 | 72 | 7 | True | True |
| gpt-6.1-terra | 2 | 未知 | 未知 | 未知 | 未知 | 未知 |
| gpt-6.1-terra | 3 | 未知 | 未知 | 未知 | 未知 | 未知 |
| gpt-6-astra | 1 | 76 | 70 | -6 | False | True |
| gpt-6-astra | 2 | 未知 | 未知 | 未知 | 未知 | 未知 |
| gpt-6-astra | 3 | 未知 | 未知 | 未知 | 未知 | 未知 |
| gpt-6.1-sol | 1 | 69 | 62 | -7 | True | False |
| gpt-6.1-sol | 2 | 未知 | 未知 | 未知 | 未知 | 未知 |
| gpt-6.1-sol | 3 | 未知 | 未知 | 未知 | 未知 | 未知 |

元数据限制：`study.json` 顶层 `model` 仍保留 Terra 模板值；本报告使用各 Student 实际会话配置和 Bridge 请求日志。底层服务未回报的模型标识保留未知，不修改历史记录。

可追踪记录：[教师诊断／经验→压缩保留映射→真实学生操作→后续教师判断](teacher_hint_student_chain.json)。这里保留各角色原判断及不确定性，不将这些判断改写成独立核验事实。

图像：

- [三模型 B00 与参考图](B00_contact_sheet.png)
- [astra_round_01](astra_round_01.png)
- [sol_round_01](sol_round_01.png)
- [terra_round_01](terra_round_01.png)

[Terra 第一轮数量与布局的实际源码／场景证据](terra_round_01_quantity_evidence.md)：F01 构建 9 桌／9 椅，H01 构建 12 桌／16 椅。参考图可靠可见数量未知，不据部分画面变化宣称全面改善。

限制：单个开发场景、每轮独立采样；仅凭一次分数变化不能证明因果收益或泛化。SDK 正常退出、文件交付、独立再生成及视觉质量是分别记录的事件。请求与 Token 以保存的模型日志为准，实际美元账单未知。
