# 人类对齐教师：初始指导与持续复盘

本目录实现代码题风格 Scene H 分支的新教师。初始 Hint 生成、对学生结果的检查和复盘，都由 `gpt-6-astra / medium` 承担。教师使用冻结的人类对齐知识，并在复盘会话中直接调用已有 Blender 检查工具。

**真实开发实验已于 2026-12-03 02:25:52 UTC 启动。** 三个学生模型分别执行 B00 以及三轮固定组 F／适配组 H；每轮从同一 RGB 初始化独立重建。当前三个 B00 均完成，后续教师复盘与 F/H 配对正在进行，详见 [实时记录](analysis/PROGRESS.md) 和 [基线图像](analysis/B00_contact_sheet.png)。

本轮按用户授权持续推进，最晚截止时间为实际额度重置时刻 **2026-12-09 05:46:31 UTC**。每阶段和本批调用／Token 上限保持原样；额度不足、失败或中断保留实际记录，不替换模型。授权与时间变更记录见 `duration_authorization.json`、`deadline.json`。当前运行版本 HAT-V003 只在已审查提交 `58e96e7` 上修正教师状态描述，原版本与准备记录已保留。

此前工程预检使用明确标记的中性记忆测试 Prompt，验证会话、分支和图像传递；它不构成指导效果或人类偏好研究结果。当前实验尚未建立新教师收益结论。

## 执行关系

```text
参考 RGB＋用户要求＋冻结评价知识＋授权开发 GT
                         ↓
              公共初始教师 → 完整 Hint
                         ↓
      为 Terra、Astra、Sol 分叉独立教师会话
                         ↓
本分支学生结果 → 同一教师检查场景、调查轨迹、复盘
                         ↓
完整 Hint＋累计复盘 → 独立压缩器 → 下一轮学生
                         ↑                 ↓
                         └──────持续复盘────┘

学习阶段结束 → 原冻结评价器匿名评价所有结果
```

- 初始教师只接收参考输入，不对不存在的学生作品编造诊断；完成后冻结 `hint_full.md`，三个学生模型共用，初始调用成本只记一次。
- 各分支教师从公共初始会话分叉，之后恢复本分支会话。不同分支不共享后续结果。每阶段使用独立监督进程，实际 SDK 会话 ID 和历史存档分别保存。
- 教师在同一会话里读图、查询只读场景、调查源码与工具轨迹，再写 `diagnosis.json` 和兼容原压缩器的 `result.json`。后者继续使用 `corrective_hint`、`feedback_trace`、`retained_lessons`。
- 压缩器仍单独运行，使用原始完整 Hint、累计复盘及来源映射，输出最多 500 词的 Hint。学生每轮从相同初始化独立重建，不继承教师会话、上一轮场景或原始 GT。
- 教师每阶段最多 18 次模型请求、1,500 秒、4 CPU、两次检查渲染。它自主决定检查对象和指导重点，允许不更新或判断证据不足。
- 用户实际提供的反馈与助手／模型评价分别记录；新教师不要求每轮另有人先写一份视觉评语。

## 使用入口

继续使用原 Claude Agent SDK → Codex CLI Bridge。Codex 只作为模型调用后端，工具与执行循环仍由 SDK 管理。已存在的环境与数据被复用，没有重新安装依赖或下载场景。

以下是本版本的准备与执行入口。**当前批次已经准备并运行，请勿重复执行 prepare 覆盖它。** 准备命令默认登记五个半小时窗口；本批随后依用户授权将最晚截止延长至实际额度重置时刻，具体以 `duration_authorization.json` 为准：

```bash
cd /srv/lab-disks/disk2/users/xymo/Documents/Codex/2026-11-18/files-mentioned-by-the-user-hint/scene-rsi-human-teacher-01
/srv/lab-disks/disk2/users/xymo/miniforge3/envs/scenemosaic/bin/python -B run_comparison.py prepare --human-aligned-teacher
```

新模式默认登记三个学生模型，每个模型 `B00` 加三轮 `F/H`：固定组不接收教师反馈，H 组使用新教师。为避免改变原 N 方法，新模式不调度 N。不开启新选项时保留旧 `F/N/H` 默认准备方式；原实验目录与旧源码不变。

后续分阶段入口示例：

```bash
# 公共初始 Hint 只生成一次；记录在 Terra 分支，供三组分叉。
python run_comparison.py initial-teacher --arm terra

# 每个学生模型先建立自己的 B00，然后复盘并分叉教师会话。
python run_comparison.py student --arm terra --label B00
python run_comparison.py review --arm terra --label B00

# 例：第 1 轮。后续轮次使用对应编号，Astra／Sol 使用各自 --arm。
python run_comparison.py compress --arm terra --round 1
# 沿用原 Hint 边界审核：检查实际压缩结果后才可派发 H01，见下文。
python run_comparison.py student --arm terra --label F01
python run_comparison.py student --arm terra --label H01
python run_comparison.py review --arm terra --label H01

# 所有计划尝试均结束后，关闭学习并运行独立评价。
python run_comparison.py final-human-review --arm terra
```

以上 `python` 指已存在的 `scenemosaic` 环境；实际模型子进程继续使用原 SDK 环境。驱动通过独立命令执行各阶段，不新增自动多轮调度或自动晋升。

H 学生仍要求对应压缩目录中的 `hint_boundary_review.json` 记录实际审核通过（`allowed_for_student=true`）。审核应检查真实 Hint 是否带入 GT 答案参数、代码或历史私有路径；没有完成审核时不能只为启动实验而填写通过。当前批次已生成公共初始 Hint；每份压缩 Hint 在实际产生后沿用该审核要求，没有预填未来结果。

通用研究入口通过可选 `human_aligned_teacher` 配置接入：

```json
{
  "phase": "review",
  "stage_id": "terra-review-H01",
  "scope": {"scene": "S01", "branch": "terra"},
  "knowledge_library": "/absolute/path/to/frozen/Jstar",
  "reference_image": "/absolute/path/to/reference.png",
  "student_run": "/absolute/path/to/student/run",
  "history_session": "/absolute/path/to/preceding/teacher/session",
  "fork_session": false
}
```

初始阶段使用 `phase=initial`，不提供 `student_run` 或历史会话。首次从初始会话分叉时设置 `fork_session=true`；之后保持 `false`。既有研究配置继续明确提供开发 GT 授权、模型和预算。变更场景、分支来源、GT 权限或冻结知识时不能静默沿用旧会话。

## 输入、记录与版本

主要实现：

| 文件 | 作用 |
|---|---|
| `run_comparison.py` | 新模式入口、公共初始指导、分支续接、原压缩链路、阶段末独立评价 |
| `runtime/harness/human_aligned_teacher.py` | 冻结知识与真实场景准备、同会话检查配置、图片与证据接收记录 |
| `runtime/harness/run_research_agent.py` | 可选教师配置、稳定的跨轮证据路径、真实历史授权与输出收集 |
| `runtime/harness/sdk_student.py` | 原 SDK 的恢复／分叉参数、六种检查工具注册、真实会话 ID |
| `runtime/harness/isolation.py` | 每阶段独立目录、只读证据、教师历史复制及稳定路径挂载 |
| `runtime/harness/run_sdk_session.py` | 独立进程、时间和请求限制、工具截止时间与会话状态保存 |
| `prompts/human_teacher_initial.txt`、`prompts/human_teacher_review.txt` | 完整英文教师 Prompt |

每阶段保留实际输入配置、Prompt、SDK 轨迹、模型请求与返回、Token、工具执行及图像、教师输出、会话存档和异常。旧证据保留 `/teacher/<阶段>/...` 路径及带阶段的证据编号；不会把上一轮 `E0001` 当成本轮检查。

原始版本来源为 `scene-rsi-method-comparison-01`，已发表提交 `28e426eb92b03c47d67aa211c28410bd5d1d9084`。`source_origin.json` 记录来源；`versions/before/` 保存修改前的驱动与相关运行文件，`versions/V019/` 保留已有第三轮 Prompt。`inputs` 引用原冻结输入，不修改其内容。历史 VM 清理与本次教师修改无关。

## 验收和限制

详见 `preflight/ACCEPTANCE_REPORT.md` 与 `acceptance/reconciled_results.json`。

- 真实六种 Blender 工具预检通过，生成两张 128×72 图像；输入只读且原文件不变。
- 四个真实 SDK 会话阶段共 11 次请求：公共初始 → A 分叉 → A 恢复 → B 独立分叉。A 保持会话 ID，B 看不到 A 的私有记录，模型真实接收检查工具图像。
- 原汇总因将“原视角渲染”误要求为“改变视角的诊断渲染”而标为失败。原记录保留；修复接收判定后仅复核原请求，新增模型调用为零。补充记录通过不表示重新采样取得更好研究结果。
- 冻结人类对齐知识仍是 provisional。代码不能保证教师判断符合用户偏好，也没有证明 Hint 改善重建。模型预检只确认原视角工具图像传输；改变视角的图像传给模型尚未单独验证。
- 长会话会受到 SDK 自动压缩影响，结构化经验和原始文件同时保留。教师仍可修正自己的旧结论。
- 教师可以读取授权开发 GT；学生不能读取 GT 相机、世界坐标或 GT 场景。正式相机保持冻结，包围盒关系仍为近似量测。
- 工程预检期间没有启动正式重建；本轮真实开发实验已启动三个模型的 B00＋三轮 F/H。没有开展 CTCD、Acquisition、能力库生成或晋升，也没有更改原冻结独立评价标准或人工标注。
