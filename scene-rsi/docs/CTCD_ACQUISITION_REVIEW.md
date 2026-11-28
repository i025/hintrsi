# 第四轮：CTCD 到 Acquisition 的证据传递

审查基线 `59b049f`。本轮只修改比较证据的传递与引用范围；没有运行真实模型、Student、Blender 或正式研究，也没有生成研究能力库。保留第三轮的状态整理、语义判断与信息来源配置。

## 实际调用关系

```text
外部来源 → learning_sources() 选中的 catalog / evidence
 → States → link_semantic_evidence → Alignment
 → contrast_input(states, alignment, catalog)
   → expanded_comparisons.json
      ├─ comparison_groups: 组、转换、语义端点、执行、源码、渲染、观察、局限
      └─ evidence_catalog: 当前 catalog 的 ID → 轨迹、类型、文件、SDK 事件定位
 → CTCD（原有 SDK 及证据视图）
 → link_ctcd_evidence(CTCD 原输出, comparisons, CTCD 实际 evidence_index)
 → Acquisition：knowledge 中的原假设及引用状态
    + comparison_evidence 文件（以证据文件单独只读授权）
    + 自己的 evidence_index.json 中各源文件的真实可读路径
```

`research/ctcd/research.json` 继续保存原始输出；`research/ctcd/evidence_linkage.json` 记录核对后的副本。Acquisition 的 `inputs/research.json` 中 `comparison_evidence` 是源文件标识：必须通过它自己会话 `/research/evidence_index.json` 的 `files` 对应到 `/evidence/...` 再读取，不能把宿主路径当容器路径。比较文件只在 capability + 非 GT-only + CTCD 条件单独提供；普通 Summary、aligned summary、none 与 component 不接收该文件。共享源文件仍由原 `learning_sources()` 和 `evidence_view()` 控制；`evidence_catalog.available` 表示宿主文件存在，不代替权限检查。

当 CTCD 和 Acquisition 对原始 GT 的授权不一致时，不会把仅 CTCD 可见的 GT 文件当成两者共享的辅助证据。原有角色 GT 授权及 GT 学习逻辑没有改变。

## 证据引用如何分类

`link_ctcd_evidence()` 使用 CTCD 实际生成的只读文件索引，逐一检查 ID 是否存在、处于所引用技术尝试的轨迹以及其文件是否实际授权。Acquisition 对同一原始来源仍按自身索引定位。兼容旧离线调用时可以不传入 `evidence_index`，此时只核对宿主记录，不能证明文件已授权；正式控制器始终传入 CTCD 实际视图。

| 结果 | 依据与边界 |
|---|---|
| `direct` | 所引用执行、关联的源码快照、输出场景/备份、该场景的事后提取、渲染、已绑定的 SDK 调用及结果、字节匹配的学生观察；语义端点只有记录的端点关联存在时才归入。具体 reason 保留捕获≠执行、字节匹配≠唯一来源等限定。 |
| `auxiliary` | 同一所引用轨迹内其他已授权的事实 ID，需要 Agent 在 `evidence_explanations` 提供关系理由；其他明确挂载文件也可通过 `auxiliary_evidence: [{path, reason}]` 提供。它们不是自动支持该假设的对比证据。 |
| `invalid` | 不存在、文件未挂载、属于未参与组的其他轨迹的 ID 或路径。未知/错误引用及缺失辅助理由使假设保留为 `unresolved_hypothesis`。 |

`citations` 保存编号、类别、理由、轨迹、源路径和可用的 SDK event/content/image locator。两次不同真实执行和对应 ID 的原条件仍需满足；`eligible_for_semantic_assessment` 仅表示引用可以进入语义审查，不证明方法实质不同、可比性、因果或实际收益。来自教师、模型、GT 的来源声明仍是未验证的 Agent 判断。

## 实际文件查找示例（工程占位）

`review_preflight/` 使用历史自然轨迹 S01-R1，合成的 `FAKE-H1`、`FAKE-G1`、`FAKE-T1/2` 是工程接线标识，没有模型研究结论。隔离视图实际按以下路径读取：

1. 在 Acquisition `inputs/research.json` 找到 `comparison_evidence` 和 `knowledge.hypotheses[0]`。
2. 在自身 `evidence_index.json` 将对比文件源路径映射为 `/evidence/012/expanded_comparisons.json`，在该文件找到组 `FAKE-G1`、转换 `FAKE-T1/2` 与语义状态。
3. 假设引用 `R1-X2` 和 `R1-X3` 的真实命令，以及上游转换未直接列出的 `R1-X2-C1` 源码、`R1-X2-IMG1` 渲染、`R1-X2-S2` 场景、`R1-X2-S2-Q2` 事后提取、`R1-T3-0` 工具、`R1-U5-0` 结果、`R1-U7-0-I0` 图像观察。
4. 使用 `evidence_catalog` 找每个事实源路径，再在 Acquisition 自己的 `evidence_index.json` 找 guest 路径并实际读取。SDK 观察还需要事件 7、内容 0、图像 0；只找到整个 `trajs.json` 不能替代此定位。
5. `R1-FINAL-Q1` 是提供了理由的 `auxiliary`，单独保留，不自动算作直接对比证据。

完整实际输入、目录索引、合成核对结果和隔离逐项读取记录见 `experiments/capability_rsi/ctcd_acquisition_review/review_preflight/`；编号只在该次 catalog 内有效。文件原始二进制保留服务器并由索引关联。

## 验证与限制

专项测试覆盖原来未被转换列出的源码/场景/图像/观察、辅助理由、错轨/不存在/未授权、单次尝试、真实控制器接线与四种消融输入。真实隔离进程读取上述 10 个 ID 对应的文件和 SDK 内容，检查独立 GT、留出图像、其他轨迹不可见。完整统计和实际文件清单见审查记录目录中的 `verification.json`、`changed_files.json` 和 `implementation.diff`。工程占位假设不是新能力或模型研究发现。

该实现只校验事实访问和明确的记录关系，不做语义匹配、不审定辅助理由是否正确，不保证模型未来会使用或正确解释这些证据。审查完成后停止。
