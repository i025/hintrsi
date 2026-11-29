# 后续 RSI 接口边界

本目录只说明本轮实际产物如何供未来控制器读取，不修改共享 RSI 主控或其冻结晋升标准。

1. Perceptual Critic：读取冻结 `teacher.md`、参考/候选可见图像，输出 `pair_review.json` 或单图诊断。读取原始人工答案或 GT 的技术记录不属于这一盲评阶段。
2. Technical Diagnostician：在获得授权的独立副本中读取 Student 代码、真实场景、动作与可用技术证据，输出 `guidance_review.json` 的技术诊断及不确定性。技术原因与人类感知判断分开保存。
3. Exploration Teacher：使用已确认的重要缺陷、实际技术调查和可迁移知识给出 `teacher_hint.md`；本轮通过独立 SDK 教师会话实际生成，Student 可检查并决定是否采用。

未来消费者可读取 `configs/candidates/FINAL_V2.json` 的 `instruction_path`、`artifact_directory`、`executable_files` 以及 `configs/final_teacher_freeze.json` 的 `retained_from`。有文件不代表功能已验证；功能和调用证据须同时检查 `functional/`、实际模型请求、工具事件、执行返回和 Student 场景变化。

不自动将模型语义匹配升级为人工真值，不将人工未提到的问题记为误报。Capability Gap Discovery、Knowledge Exploration 或 CTCD 的接入应保留每个缺陷的来源、对象/关系、可见证据、严重程度、优先级、未知字段，以及感知评价和技术诊断之间的信息边界。

本轮不因独立评价结果调整教师，不把第三批待填页面当作已有人工反馈，也不发布原始私有标签、完整私人轨迹或来源映射。
