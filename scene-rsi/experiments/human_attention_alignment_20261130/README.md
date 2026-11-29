# Human Attention Alignment

回顾性研究，基于V1 `10b69293c4bc7988dfdb1a10f287587024780044` 与V2 `2cd0ff0d464c79c8f8acd57be6da7fb312024905`。本轮新增实验模型调用0、Blender执行0，未改冻结教师、历史实验或公共RSI控制器。

见[脱敏中文报告](专项报告.md)。公开范围仅通用分析/离线页面源码、汇总统计和方法。原始人工反馈、逐例缺陷、原始教师输出、完整私人轨迹、图片/场景、来源映射、实际复核页面及其条件映射均保留本地。这里没有第三批Student盲评标签或映射。

`analysis/curation.example.py` 仅展示私有研究者分类的数据接口，不是假装实际人工或语义标签。实际私有curation、相机逐条判断和含原文的报告生成器未公开；执行需要获授权的本地V1/V2档案。公开源场景分组使用匿名SourceScene编号，真实场景对应表未提交。

主要输出Human Defect Units区分current_defect/progress/hidden inference/tolerance等；Teacher Defect Units保留实际JSON字段；矩阵区分full/partial/missed/contradictory/uncertain/missing_output。已有模型建议没有升级为人工真值，Top-K平局不按原文顺序打破，没有部分匹配加权总分、严格Precision或补造Priority Alignment。

历史独立场景现在属于回顾性分析，不能再作为下一代教师的新留出。匿名关注点复核任务与第三批Student质量盲评分开；人工答案尚未返回。
