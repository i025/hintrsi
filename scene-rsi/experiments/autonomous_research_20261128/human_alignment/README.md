# 人类评价对齐材料

本目录只包含人类评价样本、真实 Blender 渲染与标注工具。当前没有真实人工标签、没有根据人类意见训练或修改教师，也没有宣称完成人类对齐。

## 使用页面

在本机浏览器打开 `review/index.html`。建议先完成“场景合理性与审美”任务，再查看带参考图的“重建忠实度”任务，以减少参考图对审美判断的影响。前者不显示参考图；后者比较 A、B 与参考图的接近程度。每例可填选择、强度、信心、问题所在、缺陷类别和可选理由；所有答案初始为空。

A/B 位置由固定随机种子确定，同一套页面不会在重开后改变。页面不会显示原版/扰动、条件、参数或预设优劣。不要在标注前阅读 `private_mapping.json` 和 `sources/`，以免破坏盲法。页面不依赖网络。它自动在当前浏览器保存，建议经常导出 JSON；可以从 JSON 重新导入，也可导出 CSV。数据保存在浏览器时，清理浏览器数据、换浏览器或换机器前应导出。`empty_annotations.json` 是空模板，不是人工数据。

## 样本与来源

来源为已在本项目使用的 [IDEAL-Scenes](https://huggingface.co/datasets/IDEAL-Benchmark/IDEAL-Scenes) 开发场景，项目原有 `configs/scenes.json` 记载许可为 CC BY 4.0；原始文件、作者及许可证以数据集及原项目记录为准。选择办公室、卧室作为未来人类对齐开发，厨房作为人类对齐独立评价；此处独立仅表示本批人类对齐不以该场景调整评价者，不表示它是整个项目未见过的最终留出测试。

对每个原始场景独立读取原有 GT，并保存一份基准及若干只改变选定对象位置、朝向或材质的副本；版本之间使用相同的相机、光照和 CPU 渲染设置。变体脚本用于构造评价样本，不是提供给 Student 的能力，也不设定哪个场景更美观。小幅与反向扰动可能很难分辨；“无明显差异”及“无法判断”是有效回答。

- 具体样本、源 Blender 路径、扰动参数及运行命令：`render_manifest.json`、`sources/*/*/metadata.json` 和 `sources/*/*/config.json`。
- 每个结果目录的 `scene.blend`、`render.png`、`blender.log` 是实际副本、真实渲染和日志；大文件留在本机，未覆盖原始 GT。
- `private_mapping.json` 保存样本编号及 A/B 对应版本，仅研究人员在评价后查看。
- `sample_audit.json` 的像素差只用来核对图像，不是质量评分。`saved_scene_checks.json` 记录事后重新打开及资源检查。
- `render_variant.py`、`create_samples.py`、`create_extra.py`、`build_review.py` 是可复查的样本生成与页面准备源码。为了不改变样本编号，请勿在正式标注开始后重新生成页面。

原始参考图与本批重新渲染并非逐像素一致：后者为 640×360、24 samples 和降噪，原数据的光照及渲染设置见项目既有 GT 验证记录。目标扰动仅覆盖有限对象及参数，不能代表真实重建误差的全部分布。用同一幅源图派生的样本彼此相关，不应当作相互独立场景。

## 后续接口

在收到真实人工导出后，使用 `python3 prepare_alignment.py --input /path/to/human-export.json --split development --output /path/to/development-input.json` 整理真实开发标签及匿名图片路径；`--split independent` 单独生成独立评价输入。接口只包含已经选择偏好的项目，不生成模型标签，也不会运行教师。开发阶段不得读取 independent 输出进行调整。输出仍需由后续研究代码显式授权接入。

该页面导出是本次“场景对比”的独立格式；既有 `analysis/human_teacher_alignment.py` 的 03-B 单图打分格式不同，不能直接当作兼容导入。未来须根据研究目的显式转换并核对，不能伪装为 03-B 现有标签。评价者一致性、样本量、样本偏差和新的独立任务仍需后续研究。

## 本批结果

三幅源场景各有 6 个实际保存版本，共 18 份 Blender 副本与 18 张真实渲染。每个场景形成 6 组固定 A/B，分别用于两种任务，总计 36 条独立问题：开发组各 12 条忠实度与 12 条合理性，独立组各 6 条。逐次渲染返回码均为 0；18 次已完成渲染的墙钟时间相加 1055.95 秒，不等同于总墙钟或累计 CPU 核时。`source_object_index.json` 记录扰动前真实对象及材质槽的事前查询信息。页面自动化工程检查见 `review_validation.json`、`browser_validation.json`；其中合成输入只用于测试，不是人工标签。

GitHub 副本包含盲评页面、渲染、程序与索引；完整 `.blend`、逐项原始渲染以及 `private_mapping.json` 留在服务器上述本机目录。建议标注者只打开 `review/index.html`，不要预先阅读样本索引。
