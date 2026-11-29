# 独立 Human-Aligned Teacher 研究

已完成本阶段真实开发反馈研究：T0/T1/T2/T3各12次直接A/B盲评，均为9/12一致，没有观察到偏好一致率提升。实际学得的知识和工作流已冻结，确认进入真实模型请求。模型固定gpt-6.1-terra/low，沿用原Claude Agent SDK与Codex CLI Bridge。

- [中文公开报告](reports/PUBLIC_REPORT_ZH.md)
- [第二批标注包](human-review-batch02.zip)：下载后解压，打开index.html，16组真实Student案例。
- [冻结知识](knowledge/T2_V1.md)与[冻结工作流](knowledge/T3_V1.md)
- [汇总指标](analysis/comparison_metrics.json)、[实际尝试成本](analysis/attempt_metrics.csv)
- configs/teacher_interfaces.json：未来感知、技术诊断、探索接口；没有接入共享RSI控制器。

第二批页面1.1支持图片放大、最多三个缺陷及排序、可选点选、固定A/B盲评后揭示真实状态关系、浏览器保存、JSON恢复及JSON/CSV导出。1.1仅移除具体物体示例并记录UI版本，题目、图片和A/B映射不变。开发场景10组，留出6组仅对本批人类对齐学习留出；全部有历史机器研究暴露，不是整个项目全新测试。

## 本地完整证据与公开边界

本目录只发布不含逐字人工反馈或来源映射的通用研究代码、原有冻结SDK/Bridge快照、教师正文、标注材料及脱敏报告。没有修改公共框架代码。原始导出、包含真实理由的学习/匹配提示与输入、逐例分析、私有来源映射、真实模型/SDK轨迹、标注材料来源生成代码和完整中文报告保存在服务器独立目录：

`/srv/lab-disks/disk2/users/xymo/Documents/Codex/2026-11-29/scene-human-alignment`

公开副本有意不包含完整私有复现数据。调用/汇总代码依赖显式提供的本地真实人工数据，不能用空模板替代。实际采样执行命令及完整源码见本地logs/actual_commands.txt与analysis/；原始人工导出未被改写。学习提示和报告生成脚本含逐字案例内容，因此也仅本地保留。

当前仅12条development/fidelity反馈，来自一位用户和两个源场景；尚无独立集、plausibility或第二批人工答案。保留GT-only、Trajectory-only、GT+Trajectory接口，后两者未学习。第二批标注页面没有预填答案；浏览器检查使用隔离合成输入，不是人工标签。语义缺陷匹配仅是待用户复核的模型建议，不充当人工真值。
