# 合并式研究与推理强度预检

本记录是离线工程检查，不是研究实验，也未调用真实模型。历史轨迹只用于检查数据传递和引用；测试中人为插入的错误引用不是研究发现。检查使用本机 `/srv/lab-disks/disk2/users/xymo/scene-rsi`，未修改人工评价目录或历史记录。

## 角色推理强度

在 `hint-baseline-run/env` Python 3.12 环境运行：

```bash
/srv/lab-disks/disk2/users/xymo/hint-baseline-run/env/bin/python -B \
  /srv/lab-disks/disk2/users/xymo/scene-rsi/tests/test_reasoning_effort.py
```

结果：3 项通过。测试检查 research.prepare 的配置到 session 记录、默认 low、无效配置及非研究会话 high 被拒绝；并发创建 low、medium、high Bridge，使用本地假的 CLI 子进程，检查实际子进程参数及每个请求日志中的模型和推理强度。它没有连接 Codex 服务，不能证明远端服务实际采用了请求的强度。

同一 Python 环境下，已有 Bridge 回归通过 22 项：

```bash
/srv/lab-disks/disk2/users/xymo/hint-baseline-run/env/bin/python -B \
  /srv/lab-disks/disk2/users/xymo/scene-rsi/experiments/experiment_01_natural_trajectories/preflight/regression/test_codex_cli_bridge.py
```

low 保留原有 235 秒单请求与 240 秒代理超时；medium/high 分别为 595 秒和 600 秒。研究会话总体预算仍独立生效，预算较短时单次请求可能先因总体预算结束。

## 合并式引用检查

离线专项测试：

```bash
/srv/lab-disks/disk2/users/xymo/hint-baseline-run/env/bin/python -B \
  /srv/lab-disks/disk2/users/xymo/scene-rsi/tests/test_integrated_check.py
```

结果：2 项通过。测试使用此前已保存的 integrated session_03 中间记录，以工程测试方式临时插入不存在的组编号，检查返回未解决状态；恢复引用后再次检查，并确认两次输入和输出分别保存。另检查会话准备、预算、检查器挂载和原始 GT 不可挂载。

实际隔离预检使用上述 Python、项目现有 `isolation.command()`、真实 integrated session_03 的 3 条历史轨迹 catalog 与中间记录，并只显式挂载 1 项历史证据。预检脚本用 `run_research_agent.prepare()` 准备 `role=integrated` 会话，以现有 bwrap 命令进入同样的文件隔离环境，将最终启动命令替换为：

```bash
/opt/python/bin/python3.12 /inspection/integrated_check.py
```

执行返回 0，标准输出为 `/app/integrated_checks/1`，状态记录显示 states、alignment、ctcd 输入均存在，展开记录包含 2 个对齐组，未挂载 `/development_gt`。首次运行时外层执行沙箱不允许 bwrap 创建网络命名空间；在已授权的隔离预检权限下重试后通过。该检查没有启动学生、Blender 或模型。

此前已运行的原 RSI 工程回归，在 `scenemosaic` Python 环境执行 `tests/test_rsi.py`，32 项通过。

## 尚待验证

- 检查器在同一研究会话中可通过 Bash 调用并保留多次反馈；尚未进行真实模型会话，不能声称模型一定会主动调用它、据此改正或获得有效能力。
- 合并式检查只核对已提供的 catalog 与证据索引。研究 Agent 新生成的事后检查文件不会自动成为已索引事实；要作为关联证据使用仍需建立明确的来源和授权映射。
- 引用可解析不等于语义匹配、技术差异、因果关系、能力功能或迁移效果成立。真实开发数据上的研究结果和匹配预算的模块化比较仍需后续独立实验。
