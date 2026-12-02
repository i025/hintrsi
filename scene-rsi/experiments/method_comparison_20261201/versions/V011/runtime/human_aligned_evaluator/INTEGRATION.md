# 未启用的 pipeline 适配器

默认 `configs/default.json` 中 `integration.enabled=false`。没有修改生产配置、替换评价器、加入主循环、启动Student或RSI轮次。READY文件不会启用任何路径。

本轮实际读取的服务端树为 `/srv/lab-disks/disk2/users/xymo/scene-rsi`。该目录不是Git工作树，不能为它编造当前HEAD；以下是读取时实际存在的代码接口，而非假称历史提交就是最新生产接口：

- `harness/run_rsi.py:Controller.execute_student` 产生job字典，包含 `job_id`, `student_run`, `evaluation_directory`, `task_id`, `reference_image`, `status`, `errors`。
- `Controller.evaluate_job`（读取时约494行）把 `student_run`、`output_directory` 和配置 `budgets.evaluation` 写入独立输入文件，调用 `analysis/evaluate_student.py:prepare`，随后technical/visual/collect。
- `evaluate_student.prepare` 从Student的 `inputs/reference.png` 或 `workspace/reference.png` 取参考图；`workspace/scene.blend` 是当前场景，`workspace/final.png` 是已有Student图像。只有结束后的Student被允许评价。
- `evaluate_student.collect`（读取时约185行）生成旧 `kind=independent_student_evaluation` 反馈，包含 `technical`, `visual`, `inputs`, `costs` 等；不是本模块新schema。
- `harness/run_candidate_validation.py:metrics` 当前读取 `visual.result.overall_fidelity_estimate_0_100` 等；`run_rsi.py:history_evidence/learning_sources` 读取evaluation目录的feedback。

`evaluator.adapter.payload_from_job(job)` 只解析所需路径和run_id，不把完整历史目录、旧反馈、生成源码、旧能力库或GT传给模型。`evaluate_job(..., offline_replay=False)` 默认返回disabled且不调用模型；显式offline_replay才可做旁路兼容性验收，输出到新的独立目录。

离线回放返回 `human_aligned_feedback`、证据索引与执行状态，并明确 `score_mapping=null`, `preference_mapping=null`, `promotion_signal=null`, `downstream_decisions_updated=false`。它不冒充旧评价器的drop-in评分替代。此模块也不会把精确量测自动晋升为主要审美问题。

## 后续正式接入操作（本轮未执行）

收到新的明确授权后，先重新检查当前Controller和消费反馈的版本及未提交修改，再选择一个明确的旁路调用位置。使用现有job字段构造payload，保留原评价输出并写独立命名空间。由消费方明确处理新schema、执行partial/failed及证据范围；不能自动合成旧总分或晋升信号。审查并验证这些改动后，才在单独的接入提交中启用开关。不可仅凭本轮READY自动启用。

本轮真实离线兼容测试见 `acceptance/e2e/E003/adapter_result.json`。它复用历史结束Student的真实输入，不反馈至原Controller、学习、候选选择或原数据统计。
