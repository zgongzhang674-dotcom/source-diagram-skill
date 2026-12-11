# 调研、复用与改造记录

调研日期：2026-12-11。以下区分实际复用代码与方法借鉴，不声称复现作者模型或论文成绩。

| 原工作与核查位置 | 本包采用的内容 | 本题适配与边界 |
|---|---|---|
| [Google Research PaperVizAgent](https://github.com/google-research/papervizagent/tree/e088a8fff74cc363b6897c0843631fff76484908)，Apache-2.0；读 retriever/planner/critic 和 processor | 方法借鉴：按材料选择参考、先规划、针对事实和可读性评审、有限迭代 | 以来源关系清单替代仅图像提示；科学审阅与版面审阅分开。没有复制其代理代码、数据集或调用其 API；不依赖五个独立子代理。 |
| [SakanaAI AutoIllustrate](https://github.com/SakanaAI/AutoIllustrate/tree/af1c9a43b8cbcf430089882b8f2b0f05ba25b217)，Apache-2.0；读 pipeline、python_layout、panel_geometry | **直接复用**原版 `assets/panel_geometry.py`，加上结构化参数、确定性渲染、检查后再改的流程 | 转为 mm 单位的适配层；纳入区室标题、箭头标签和图例；保留检查与警告。输出分层 SVG 而非运行其完整 draw.io/图像增强链。见 NOTICE。 |
| [ResearAI AutoFigure-Edit](https://github.com/ResearAI/AutoFigure-Edit/tree/9382aad466eb367aea6dc1c7108ece8c1920cf53)，MIT；读 README 与 autofigure2.py | 方法借鉴：将整体布局、文本与图像资产分开处理，交付能继续修改的 SVG | 本题优先利用已有 SVG 原对象或从科学关系直接构造矢量，不默认经过栅格草稿和 SAM 分割；嵌入位图时明确该部分不能拆成矢量。未复制其代码或模型。 |
| [SciDiagramEdit](https://arxiv.org/abs/2607.15272)，阅读论文 §4 与编辑案例 | 方法借鉴：原生 SVG 修改、受限替换、复杂文字跨度与重新渲染检查 | 支持唯一 selector、tspan 保留、一次性 A/B 标签交换、全部原元素的保留检查和原图副本。未复现训练、benchmark 或学习到的 Skill 库。 |
| [SBGN AF 1.3](https://sbgn.github.io/downloads/specifications/af_level1_version1_3.pdf)，§2.6 | 语义参考：正向、负向、未知影响与必要刺激使用不同端点 | 提供四种 AF influence 端点；通用 flow/association 仍单独建模。没有完整 SBGN 节点语法、SBGN-ML 或合规校验器，不能宣称整图符合 SBGN。 |

补充调研：[Paper2Any](https://github.com/OpenDCAI/Paper2Any) 的原生可编辑输出路线；
[Graphviz](https://graphviz.org/docs/outputs/svg/) 的成熟图布局与 SVG 导出；
[W3C PROV-DM](https://www.w3.org/TR/prov-dm/) 的来源与派生关系。
这些未作为本版本的直接代码依赖，也不据此声称实现完整 PROV 标准。

## 本题中增加的能力

- 来源位置与版本哈希绑定；先核对 claim，再检查图中方向、关系和包含层级是否漂移。
- CSV/TSV 原字符串与类别驱动图面，图例与可见类别一致，更新后重建。
- 保留原 SVG 的字节副本与所有原元素子树摘要；报告间接视觉变化仍需检查。
- 实际导出后检查物理尺寸、像素尺寸、DPI、可提取文字、字体嵌入与颜色限制。

这些是针对题目的组合与工程改造，不是“首次发明”证据追溯、矢量编辑或几何检查。
本地合成测试不能推出优于上述完整系统；平台正式增益只认其实际对照运行。
