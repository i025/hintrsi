# 独立 Human-Aligned Evaluator 工程验收记录

状态：**NOT_READY**。独立代码与本地工具测试已经完成；必须的真实模型端到端验收尚未完成。不得据此声称人类审美对齐已验证，主 pipeline 未接入。

开发基线为 `da7656be60096adab16bf1bc8a31c400782df64f`；独立分支 `human-aligned-evaluator`。既有执行环境为 Claude Agent SDK → Codex CLI Bridge，计划 `gpt-6.1-terra / low`；本轮未成功启动任何模型请求，因此尚未重新验证实际模型可用性。Blender 为 5.2.2 LTS，使用 CPU 和最多四线程；真实模型调用预算上限 96，本轮实际调用 0，token 和费用没有实际模型记录，不能从 0 次推算价格。

## 本地完成项目

- 独立入口 `human_aligned_evaluator.evaluate(...)` 和 `python -m human_aligned_evaluator`，输出结构化反馈、报告、工具轨迹、证据与运行摘要；真实模型执行尚未验收。
- 固定、只读输入的检查工具：场景、物体、材质、关系、原相机/额外视角及局部视图。诊断图有独立标记；网格包围盒或近似量测不是碰撞真值。工具使用场景副本，不保存学生场景；相对外链资产可能不完整，应检查具体工具警告。
- `capability_library` 是通用的 provisional / development-derived J；不是已验证的人类偏好模型，不含逐例人工答案。
- 关闭的 `integration.json` 和独立 adapter，不修改或运行主流程，不产生总分、A/B 偏好或晋升信号。使用真实 Student job 的本地 adapter→实际入口零预算拒绝测试返回 failed，未请求模型；stub 测试不代表真实评价。
- 按资产可用性在评价前选择三份学生状态、覆盖三个不同场景，并计划对其中一份重复一次。三份场景的 Blender 场景概况已在本地生成；一份还实际执行了对象、材质、关系、原相机、整体和局部检查。四线程 CPU 渲染按顺序运行；额外视图保留了检查相机和 CPU 设置记录。这些不是模型观察到证据的证明。
- 当前离线单元测试覆盖输入不变、几何变换和修改器、实例、隐藏对象、缺纹理、视图预算、无效对象、缺文件、超时、渲染失败、禁用适配器、证据 ID/实际转发及无效输出等。检查图和真实场景记录不公开，保存在本地私有交付目录。执行结果见同目录 NOT_READY 状态和私有报告。

## 阻塞与恢复

一次请求对预选学生数据运行真实评价的受控执行被自动审批拒绝：其理由是将私有参考图、学生场景或场景信息及渲染图发送给外部模型服务前，尚需用户明确授权。该拒绝发生在进程创建前，没有已发起的模型会话；未尝试通过其他路径外发。

在明确授权且运行环境允许后，按 [README](README.md) 的实际 CLI 接口运行三个预选状态及一次重复，逐次保留 SDK 工具调用、图像回传到后续模型请求、证据索引、失败记录和消耗；核对总预算、原始场景/J 未改变，再运行 adapter 的真实离线 replay。仍须分别确认完整 schema、证据引用、关键错误及没有遗留进程。只有全部硬条件满足后才能产生 READY；当前不产生。

从 `scene-rsi` 目录查看可运行入口：

```bash
/srv/lab-disks/disk2/users/xymo/miniforge3/envs/scenemosaic/bin/python -m human_aligned_evaluator --help
/srv/lab-disks/disk2/users/xymo/miniforge3/envs/scenemosaic/bin/python -m unittest discover -s human_aligned_evaluator/tests -v
```

正式接入仍须之后单独明确指令；上述恢复验收不启动任何 Student 或 RSI 轮次。

## 已知限制

图片和模型请求的真实关联尚未在本次真实模型会话中验证；离线模拟仅验证代码分支。诊断视图预算由固定检查工具和工作区计数执行，不能宣称能够阻止模型绕开工具手动生成其他图；未来真实验收必须检查实际调用及所有生成图。单会话运行监督器启动和清理可能使实际总墙钟稍微超过设定值。渲染锁属于单次隔离会话，跨会话需要外部串行调度。该版本不能据此宣称对场景的主缺陷召回率、人类排序或泛化能力达标。
