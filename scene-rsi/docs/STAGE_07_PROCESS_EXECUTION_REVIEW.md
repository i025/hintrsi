# 第七阶段代码审查：配对验证的独立进程执行

基于 `0906627`，2026-11-29（北京时间）。仅修复配对批次中的进程边界及停止语义；不启动正式实验。本次新增模型调用、Student重建和Blender执行均为0。

## 问题与实际修改

原 `run_candidate_validation.run()` 在同一Python进程依次调用 `student.run()`、`evaluation.technical()`、`evaluation.visual()`。`run_sdk_session.execute()` 最后直接读取 `getrusage(RUSAGE_CHILDREN)`：CPU是当前监督器进程迄今已回收子进程的累计值，最大RSS也可能来自此前的子进程。技术评价还会增加该进程的已回收子进程消耗。因此这些字段在重复调用时不能直接视为当前会话独立消耗。

原SDK监督器还会设置SIGTERM处理函数，抛出 `InterruptedError`，且不恢复之前的处理函数。在旧配对进程中，该异常属于 `Exception`，可能被单侧任务异常处理捕获，然后继续下一任务。

| 实际修改文件 | 作用 |
|---|---|
| [harness/run_candidate_validation.py](../harness/run_candidate_validation.py) | 新增短函数 `dispatch()`，用现有CLI启动独立进程并保存命令、PID、退出码和日志；批次SIGTERM/SIGINT以SystemExit终止，等待当前CLI清理，保存全部配对并恢复原信号处理函数。 |
| [analysis/evaluate_student.py](../analysis/evaluate_student.py) | CLI接到SIGTERM时抛出SystemExit，使技术评价能够退出并展开清理；实际视觉执行时仍使用SDK原有SIGTERM处理及清理。 |
| [analysis/evaluate_capability_acquisition.py](../analysis/evaluate_capability_acquisition.py) | 仅在 `invoke()` 的异常展开路径终止并回收其已启动进程组，防止技术评价监督器退出后留下工作进程。子进程刚退出的竞态不覆盖原停止异常。原命令、限制、正常/超时结果及评价算法不变。 |
| [tests/test_candidate_validation.py](../tests/test_candidate_validation.py) | 原结果契约测试明确mock新的派发边界，继续离线检查配对结果；增加正常返回后信号处理函数恢复的断言。 |
| [tests/preflight_candidate_validation.py](../tests/preflight_candidate_validation.py) | 保留旧工程模拟预检可运行；显式mock派发，避免旧的同进程后端mock在新CLI进程中失效而误启动模型。没有修改历史预检结果。 |
| [tests/paired_process_fixture.py](../tests/paired_process_fixture.py)（新增） | 测试专用入口：实际运行现有CLI和原SDK监督器的资源写入/清理路径，将模型服务替换为本地小工作进程；仅使用测试凭据，不访问真实登录凭据或网络。 |
| [tests/test_validation_processes.py](../tests/test_validation_processes.py)（新增） | 独立进程、真实资源写入、单侧失败、三个批次停止阶段及清理竞态测试。 |
| README、本说明、[第七阶段验收目录](../experiments/candidate_validation/stage_07_code_review/) | 调用图、实际差异、测试记录、资源样例与本地文件索引。 |

实际差异见 [implementation.diff](../experiments/candidate_validation/stage_07_code_review/implementation.diff)。没有修改 `run_sdk_session.py`、`run_student.py`、SDK、Bridge、Prompt、能力库、教师Hint、知识提取、GT学习、评价指标、配对规则或Improvement机制。

## 修改后的调用关系

```text
配对控制器（使用原验证配置；串行顺序不变）
  prepare：原 run_student.prepare，原版本/图像快照及配置
  run：
    → 独立进程 A：run_student.py run --directory <原Student目录>
        → 原 run_sdk_session.execute，且此CLI只执行一个SDK会话
        → 原SDK / Bridge / 工具及资源记录
        → 原Student finally collect
    → 原 evaluate_student.prepare（控制器中，仅准备文件）
    → 独立进程 B：evaluate_student.py technical --directory <原评价目录>
        → 原技术函数及其工作进程
    → 独立进程 C：evaluate_student.py visual --directory <原评价目录>
        → 原 execute / SDK / 双图Prompt；此CLI只执行一个视觉会话
        → 未选择视觉或缺少图片时不派发此进程
    → 原 evaluate_student.collect（控制器中，仅读取记录）
  finally：原配对 collect → comparison.json、feedback.json
```

使用同一个 `sys.executable -B` 派发三个CLI，沿用已有分析环境即可。SDK内部Python、模型 `gpt-6.1-terra / low`、预算、CPU、端口、图片、能力库、Prompt和会话参数仍来自原已保存配置，没有新增模型后端或执行框架。准备/收集不调用模型，也不产生被写进SDK会话的子进程资源统计。

调用命令及外部配置不变：

```bash
/srv/lab-disks/disk2/users/xymo/miniforge3/envs/scenemosaic/bin/python -B harness/run_candidate_validation.py prepare \
  --input configs/validation_inputs/historical_candidate.json

# 真实执行命令；本次未启动未替换模型服务的run
/srv/lab-disks/disk2/users/xymo/miniforge3/envs/scenemosaic/bin/python -B harness/run_candidate_validation.py run \
  --directory experiments/candidate_validation/examples/historical-candidate
```

新增 `processes/<job_id>/student|technical|visual_command.json`、同名 `_result.json` 和 `.log`，分别保存实际CLI命令、PID/退出码/耗时及stdout/stderr。原工作区、SDK轨迹、状态、交付、评价反馈和配对JSON结构保持原样；原异常列表会记录CLI非零退出。批次停止信号另外保存在 `validation.json.stop_signal`，已执行侧为interrupted，其余prepared侧保留未执行状态。

## 正常、失败及批次停止

| 事件 | 行为 |
|---|---|
| CLI正常返回 | 按原配置进入后续阶段；正常进程结束不等同交付或质量成功。 |
| 单个CLI非零退出 | 保存退出码、日志及CalledProcessError；按原流程尝试评价已产生文件，保留失败并继续其余计划侧。 |
| 批次控制器收到SIGTERM/SIGINT | 以SystemExit（143/130）绕过单侧 `except Exception`。当前CLI收到SIGTERM，控制器等待其清理/退出，保存已有及未执行侧，随后退出，不再派发后续阶段或下一任务。 |
| 技术评价收到停止信号 | SIGTERM→SystemExit或原SIGINT→KeyboardInterrupt，沿异常展开进入原 `invoke` 的新增清理分支，终止并回收它拥有的进程组。 |

CLI使用新会话启动，终端信号不会同时重复击中控制器和同一CLI。控制器仅终止本次直接启动的当前CLI；原SDK监督器继续清理其自身服务和工具。没有引入新的进程树扫描器、任务重试器或额外调度器。重复批次停止信号不重复打断清理。批次结束后恢复之前的信号处理函数。

要停止整批，应向**配对控制器**发信号；只终止一个子CLI属于单侧异常，不能当作整个批次已停止。SIGKILL或机器断电无法保证Python finally执行；本阶段验证的是可处理的SIGTERM/SIGINT。没有改写历史运行状态来假称已经清理或精确计量。

## 资源统计含义及历史边界

`run_sdk_session.execute()` 的统计代码保持不变。现在每次调用位于一个新的CLI进程，该进程此前没有执行其他Student或技术评价；资源字段描述该会话监督器已回收子进程的消耗，不混入前一CLI。

这仍然不是供应商模型计算量或美元账单。`largest_child_rss_mib` 是Linux已回收子进程的最大RSS，不是整个会话所有进程同时占用内存之和；原 `peak_sampled_rss_sum_mib` 继续是采样口径。没有新增综合成本公式，也没有把旧累计值通过相减、归一化或其他方式“修正”为单次准确数据。

本次配对入口刻意调用分开的 `technical` 和 `visual` 子命令，没有调用 `evaluate_student.py run`。后者的便捷组合行为仍保留原样；在配对入口以外直接使用该组合命令，不能宣称视觉统计排除了同进程技术阶段。其他旧批处理也没有在本阶段整体改造。后续闭环联调应沿用本次独立分步调用边界。

历史 `status.json`、`resources.jsonl`、`costs.json`、实验报告和旧工程统计全部保留。此前同进程统计的限制应保持可见，不能用本次修复重新解释历史数字。原件与历史记录的对照见 [preserved_sources.json](../experiments/candidate_validation/stage_07_code_review/preserved_sources.json)。

## 工程验收

[unit_tests.log](../experiments/candidate_validation/stage_07_code_review/unit_tests.log)：**68项通过**，包含原62项及6项新增检查。最终进程验收在 [final_process_tests](../experiments/candidate_validation/stage_07_code_review/final_process_tests/)；第一次通过的进程记录也原样留在本机索引中。

1. **真实派发和资源记录。** 一对版本实际启动六个不同PID，顺序为Student、技术、视觉、Student、技术、视觉。六个CLI开始时 `RUSAGE_CHILDREN` 的CPU和最大RSS均为0。原SDK监督器真实写入资源字段；测试模型服务被两个本地工作进程替换，故记录的是测试进程资源，没有模型请求。测试技术进程另分配约160MiB，已回收子进程最大RSS约172.91MiB；后续视觉记录约65.96/65.86MiB，下一Student约108.91MiB，没有继承此前技术峰值。完整数据见 [资源验收](../experiments/candidate_validation/stage_07_code_review/final_process_tests/test_cli_dispatch_and_independent_original_supervisor_costs/verification.json)。
2. **单侧失败。** 父版CLI实际退出1，保留部分交付和异常；候选侧继续派发并收集。复制的旧交付仅作接口测试，不是新重建结果。
3. **真实SIGTERM/SIGINT。** 在Student启动服务、技术工作进程执行、视觉启动服务三个阶段分别向真实批次PID发信号；批次实际退出143/143/130。当前CLI及可观察工作进程已退出，下一侧目录没有派发记录，两个计划侧仍保留。技术清理使用的是原 `invoke`，测试工作进程替代Blender，没有运行Blender。
4. **清理竞态。** 工作进程刚退出时，ProcessLookupError不会将原停止异常替换为可继续的单项异常。
5. **原契约。** 原准备、配置、配对、原库/候选保护、反馈接入Improvement及未知值测试继续通过，正常返回后信号处理函数恢复。

本次真实运行的是离线Python工程测试及小工作进程，原SDK监督器在测试服务退出时保存engineering_failure，未冒充SDK Agent解题成功。没有模型、代理网络、实际认证、Blender或正式Student重建；视觉结果仍为null。测试耗时约16.99秒，模型Token消耗为0（不含本对话本身）。没有评估候选收益或执行完整模型工具往返。

复查命令（可选保存测试原始目录，必须使用新目录）：

```bash
PYTHONDONTWRITEBYTECODE=1 \
SCENE_PROCESS_TEST_RECORDS=/absolute/new-process-test-records \
/srv/lab-disks/disk2/users/xymo/miniforge3/envs/scenemosaic/bin/python -B -m unittest discover -s tests -v
```

测试专用fixture会明确记录原CLI命令及实际使用的测试入口，SDK模型服务被替换，不作为研究运行。大型重复副本、测试场景及完整输入保存在本地，通过 [local_file_index.json](../experiments/candidate_validation/stage_07_code_review/local_file_index.json) 定位；GitHub保存实际差异、测试、派发记录、资源/停止验收和选定反馈。

本阶段停在代码审查。审核通过后的下一项工作是使用真实A3能力库进行一次 Student→Evaluation→Improvement→独立配对验证的闭环联调；**本次没有提前启动，也没有继续增加其他研究模块。**
