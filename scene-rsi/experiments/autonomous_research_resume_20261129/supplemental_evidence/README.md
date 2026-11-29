# 证据链修复后的补充续试

这里记录一次无 GT、从 V000 出发的探索性续试，与两轮原始闭环分开保存：

- `alignment_model_output.json`：Alignment 真实输出的语义对应候选。
- `expanded_comparisons.json`：传给 CTCD 的比较记录；事实引用和状态来源需结合本机原始轨迹核对。
- `ctcd_model_output.json`：CTCD 模型输出；`ctcd_reference_review.json` 是事后引用检查副本。引用关联有效不等于语义正确或因果成立。
- `acquisition_model_output.json`：Acquisition 自主生成决定及依据。
- `parent_SKILL.md` 与 `candidate_library/`：父库文本及补充候选库；该候选尚未自动晋升。原有 Python 模块来自父库，本次候选只修改了 SKILL 文字。

为减少公开数据中的服务器账号路径，比较记录和引用检查副本中的本机根目录以 `<LOCAL_XYMO>/` 表示。真实路径、完整执行轨迹、后续功能与配对评价均以中文报告中的本机索引为准。模型输出和引用检查属于不同记录，不应将检查状态当成最终研究结论。
