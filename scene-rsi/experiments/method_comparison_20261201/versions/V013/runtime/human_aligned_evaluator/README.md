# Fixed Human-Aligned Evaluator

独立、固定的单Student评价程序：`F = Evaluator(reference, current Student blend; frozen J, fixed tools)`。本轮为工程验收，不是新一轮RSI研究。J为provisional/development-derived，功能跑通不等于人类对齐已验证。

## 入口

在本目录运行既有Python环境：

```sh
/srv/lab-disks/disk2/users/xymo/hint-baseline-run/env/bin/python -m evaluator --help
```

任意目录也可以通过绝对路径运行本目录的 `evaluate_scene.py`。实际参数为 `--reference-image`, `--student-blend`, `--capability-library`, `--output-dir`, 可选 `--config`, `--student-render`。每次使用新的输出目录，失败尝试也不覆盖。

Python接口：

```python
from evaluator import evaluate
feedback = evaluate(reference_image, student_blend, capability_library,
                    output_dir, config, optional_student_render=None)
```

输入仅包括参考图、当前Student场景、可选已有渲染、冻结J和显式授权的当前Student资源。默认不提供Student源码、历史轨迹、旧评价或人工答案。没有目标三维GT也可以评价可见问题及当前场景自身结构；未知的目标尺寸与背面保持未知。

## 工具和输出

SDK使用原Claude Agent SDK → Codex CLI Bridge → gpt-6.1-terra/low。Bridge与SDK库源码未修改；仅独立的SDK启动入口注册六个固定MCP工具并传递真实图像。没有Bash/任意Blender编程工具；Read/Write用于读取证据和交付反馈。场景、J及工具源码在Agent环境只读挂载，工具在临时Blender进程中检查，不保存输入场景。

工具为inspect_scene、inspect_object、inspect_material、render_view、render_closeup、measure_relation。Blender 5.2.2 LTS CPU，串行工具执行，每次最多四线程；不升级环境、不使用他人GPU。原相机/灯光/材质/色彩/引擎保留；额外相机、显式隔离、隐藏与分辨率限制记录于证据。包围关系只是近似，不能自动叫穿模、接触或语义真值。

每次输出：feedback.json、report.md、evidence/、evidence_index.json、tool_trace.jsonl、run_summary.json，以及本地完整SDK/Bridge日志。原模型输出留在runtime/workspace/feedback.json，程序验证失败时写明确failed，而不伪造干净成功。

单次上限12个模型请求、4张额外视图。基准图生成单列。输入与J不写回，原文件与只读副本直接比较；没有哈希或签名系统。Token缺失保持未知/用量下界，金额未知。外层Codex控制会话用量不计入实验请求上限。

## 适配与验收

默认integration.enabled=false。见 [INTEGRATION.md](INTEGRATION.md)。没有正式接入主pipeline，不自动生成总分、A/B偏好或晋升信号。离线回放不是主系统已经启用。

合成工具测试：`acceptance/tool_tests.py`，真实输入清单在私有acceptance_inputs.json预先冻结；3个状态、至少2个源场景，并对其中一个复跑。测试资料与真实图像只留本地。仅最终验收报告和当前版本READY/NOT_READY文件决定工程状态，不以本README预先宣称成功。

依赖复用现有Python/Blender/Codex安装和认证环境，不下载数据或把凭据写入输出。公开分支只包含通用源码、J、schema和脱敏验收报告；私有原图、场景、人工反馈和原始模型轨迹不上传。
