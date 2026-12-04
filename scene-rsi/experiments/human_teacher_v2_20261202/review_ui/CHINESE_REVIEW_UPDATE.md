# 中文对照与模型意见审核更新

本次只更新人工审核网页，不改变学生、教师、评价器和冻结实验结果。原始 `public/data.json` 与此前发布副本逐字节一致；没有读取、上传或预填人工标注。

## 页面改动

- 评价正文、教师诊断、初始完整 Hint、压缩 Hint、字段名及状态增加中文阅读版，英文原文完整保留。
- 长 Prompt、报告和技术文档提供 61 份明确标记的中文概述，不冒充逐句翻译。
- 原始路径、证据编号、模型名称和代码继续保留。左侧增加常见术语对照。
- 展开模型信息后，可对整份反馈、具体 RGB 维度、教师诊断、Hint 及边界检查分别填写认可程度、看法和修正。
- 原有逐条缺陷审核增加“我的看法”，保留原有修正。旧标注键、浏览器存储键和文件格式继续兼容。
- 新字段 `opinion`、`translation_version_seen` 进入 JSON 和 CSV，模型原始输出与人工意见分开保存。

## 文件与版本

修改 `public/app.js`、`public/index.html`、`public/style.css`、`public/fonts/NotoSansSC-review.woff` 和 `README.md`。新增 `public/translations.json`、`public/translations.js`、`translation_labels.json`、`translate_review.py`、`check_chinese_review.py` 及本说明。

翻译前网页源码在 `versions/before-chinese-review`，完整旧版本同时保留于 Git 提交 d3c91d49dae8baf1367121d9ac605cf17fbb9526。翻译输入、输出、英文翻译 Prompt、事件与调用记录在 `translations_20261205`；原始模型文字未回写。人工标注目录不在发布范围。

## 翻译与检查记录

本轮得到 5,293 条机器翻译和 61 份长文概述，并补充本地界面术语标签。机器翻译仅辅助阅读，不能等同人工校对；未进行全量人工翻译验收。抽查了 Hint、不确定性、因果限制和模型评分性质等段落，显式 E 系列证据编号和学生运行编号检查未发现遗漏。

实际后端：gpt-6.1-terra / low；59 次翻译请求，输入 534,391 Token，其中缓存输入 202,368，输出 185,214 Token。缓存输入包含在输入总数中，不重复相加。翻译墙钟约 21.7 分钟，并行请求累计耗时约 65.0 分钟。这些属于网页翻译消耗，与研究实验成本分开记录。实际事件仅包含文字回答，没有工具执行。

已有网页回归 10 项通过；新增中文网页检查 7 项通过，没有 JavaScript 错误。核对了配对信息展开、旧标注兼容、新意见及修正保存、刷新恢复、JSON/CSV 导出、手机宽度，以及初始教师 Hint 和长文概述。工程测试仅写入 `/tmp/scene-review-zh-test-annotations`，没有写入正式人工标注目录。

详细记录：`translation_audit.json`、`chinese_web_acceptance.json`、`web_acceptance.json`。截图：`preview-chinese.png`。

刷新现有 8766 端口网页即可使用；“我的看法”和“我建议改成／需要补充的内容”均由使用者自行填写。保存不会启动训练、改动历史结果或自动把意见发给模型。
