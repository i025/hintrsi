# 功能证据链工程预检

本文件记录功能验证与学生能力采用记录的工程验证。这里的样例程序、模拟 SDK 事件和模拟 Blender 捕获均为工程 fixture，不是研究 Agent 产生的能力，不代表能力获取、迁移收益或候选晋升。

## 1. 真正运行的 Blender 探针预检

使用本机 Blender **5.2.2 LTS**，单线程、后台运行，未调用模型、未运行 Student、未访问 GT。工作目录为项目根目录。执行命令：

```bash
/srv/lab-disks/disk2/users/xymo/environments/image-to-3d-harness/opt/blender-5.2.2-linux-x64/blender \
  --background --threads 1 --python-exit-code 1 \
  --python analysis/trace_capability_calls.py \
  --python-expr "exec(compile('def check(): return 1\nassert check() == 1', '/app/library/fixture.py', 'exec'))"
```

命令正常结束，stdout 中实际出现：

```text
CAPABILITY_CALL {"file": "/app/library/fixture.py", "function": "<module>"}
CAPABILITY_CALL {"file": "/app/library/fixture.py", "function": "check"}
Blender 5.2.2 LTS ...
Blender quit
```

这是合成的 `check()`，虚拟源码名用于触发探针路径匹配，不是从候选能力库加载的真实模块，也没有经过 SDK、隔离环境或控制器的真实端到端模型会话。该检查验证 Blender 中的 `sys.setprofile` 可以记录指定路径的 Python 入口；它没有验证探针在真实模型会话中的整体运行效果、功能正确性或迁移收益。

独立功能评价时，评价者可在一次 Blender 命令中依次传入 `--python /inspection/trace_capability_calls.py` 和 `--python /app/<test script>`。控制器需要在同一次 SDK 工具调用中找到对应的真实 Blender 捕获、实际参数、被捕获的测试源码及 stdout，才记录可执行能力的入口事件。单有静态调用、命令文本或返回中的标记不够。记录入口不证明断言正确、能力有用或学生自然采用；评价脚本是否对应所声称功能仍需审查。探针改变了检查时的 Python profiling 环境，若被测程序本身依赖 profiler，观察可能受影响。

## 2. 离线专项与回归结果

使用现有 `scenemosaic` Python 环境执行：

```bash
/srv/lab-disks/disk2/users/xymo/miniforge3/envs/scenemosaic/bin/python \
  -m unittest discover -s tests -p 'test_functional_evidence_boundaries.py' -v

cd tests
/srv/lab-disks/disk2/users/xymo/miniforge3/envs/scenemosaic/bin/python \
  -m unittest -v test_rsi.EvidenceContracts
```

上述执行结果分别为 **5 项通过**、**6 项通过**。5 项专项覆盖：

1. 模拟的独立功能检查中，区分命令执行与目标 Python 入口；测试真实运行了探针的 Python 工程样例，并用模拟 SDK 事件与捕获验证关联规则。目标不匹配、缺少捕获、缺少回归、错误文件关联及将纯 Python 变化标记为文字工作流均保持未知。
2. 使用已保存的真实 R002 配对历史记录检查技能进入上下文、实际执行及原始静态证据入口；没有把该历史记录中未观测到的调用或迁移写成已发生。
3. 对模拟删除的能力检查实际删除、行为测试和独立回归的记录；缺失删除测试时保持未知，不要求进入已删除函数。
4. 使用模拟的学生 SDK 事件和 Blender 捕获检查自然采用 ledger：能够对应捕获时记录入口，去除捕获里的探针参数后保持未知。
5. 使用模拟的文字工作流检查非 Python 文件能力；无父库时不虚构旧能力回归，有父库而无回归证据时保持未知。

原有 6 项 `EvidenceContracts` 回归还覆盖真实历史 GT 工具结果读取、缺少配对时不晋升、停止语义和无效引用等。这里的测试不是新的正式研究实验，也没有调用真实模型。

## 3. 功能、回归和晋升的边界

- 控制器区分候选源码变化、语法状态、实际执行入口、评价者断言、Student 自然采用、独立迁移效果与候选选择。已改变的现存 Python 文件需要关联其目标入口的有效执行记录；文字技能和工作流不要求拥有 Python 文件，但需要执行独立测试并记录输入、输出与断言。
- 有父库时，缺少已关联的独立旧能力回归检查时，功能验证保持未知；没有父库时回归记为不适用。当前实现要求作为单独旧能力回归证据的 ID 不属于本次声明的修改能力 ID。因此，如果系统只有同一能力 ID 可供回归，即使已测试其旧行为，仍会保守地保持未知。不同 ID 本身不证明能力语义对应正确，也不证明覆盖全部旧能力。
- 对真正删除的文件，功能验证要求实际删除记录以及单独的、已执行的行为检查。对删除的 Python 文件不要求出现不存在的函数入口；删除影响无法确认时保持未知。行为检查的语义充分性仍是独立评价者的判断。
- 捕获到已关联的 Blender Python 错误时，不能仅凭工具未报错或返回文本声明功能通过；测试脚本自身错误、修正后的检查与候选错误应分别保留。保存的工作区测试文件本身不保证其内容与执行时完全相同；Blender 捕获中的源码版本可供进一步核对。
- 候选的选择协议、独立学生重建和独立视觉评价标准没有因为本次修改而改变。功能检查达到记录条件不是自动晋升，也不是因果效果证明；缺少配对结果或其他固定门槛证据仍不能视为晋升成功。评价者提供的能力 ID、能力与变化文件的语义关系、断言质量、文字工作流对应关系均不能由控制器机械证明。

## 4. 自然学生采用记录的限制

能力 ledger 可记录技能是否进入初始上下文、已记录的能力路径工具请求、可用源码中的静态入口线索、Blender 执行、保存状态与学生观察入口。显式使用探针且其标记与同次 Blender 捕获相符时，可以记录相应 Python 入口；这仍不是能力功能正确或带来收益的证明。

**现有自然 Student 默认不挂载 `/inspection/trace_capability_calls.py`，也不会被强制调用能力。** 因此原有自然轨迹没有此类运行时探针时，函数调用保持未知，不能推断为未使用。独立功能评价中的探针事件是评价者操作，不是 Student 行为。文字策略的采用、重新实现和状态变化与策略的联系，仍需结合真实轨迹作审慎分析；语义相似或静态 import 不等于实际采用。

现有能力清单有多种历史结构；ledger 的入口枚举支持现有 `capabilities`、`units`、`modules`，以及模块名位于清单顶层的形式。运行时事件的能力 ID 关联目前仍主要读取 `capabilities` 条目中的 `id`；未声明或使用其他结构的 ID 可能保持未知。静态入口列表为空也不能解释为没有使用。原始源码、工具轨迹和场景证据仍可供人工或研究 Agent 检查。
