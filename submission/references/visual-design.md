# 科研图稿的视觉设计

本记录来自实际查看论文原始图面，不是只读摘要。借鉴信息组织与表达方法，
不复制论文图、不移植它的科学结论，也不把示例称为正式 benchmark。

| 已查看的原图 | 可迁移的方法 | 本 Skill 的落实 |
|---|---|---|
| [MedSAM, Nature Communications 2024, Fig. 2b](https://www.nature.com/articles/s41467-024-44824-z/figures/2) | 真实输入/输出锚定任务；编码与嵌入有不同图形；提示是独立输入支路 | 区分图像、张量、运算和控制输入，不把它们都做成同一种卡片 |
| [scGPT, Nature Methods 2024, Fig. 1a–c](https://www.nature.com/articles/s41592-024-02201-0/figures/1) | 总览与两个细节面板分离；预训练/微调和任务区有稳定位置；颜色追踪组件 | 先确定分面层次，细节引用总览的对象 ID；内容多时分面而非无限缩字 |
| [ENCODE CRISPRi analysis, Nature Methods 2024, Fig. 1a](https://www.nature.com/articles/s41592-024-02216-7/figures/1) | 具体试剂、细胞、仪器承载工作流程；方法、表型和分析对应排布 | 复用单个许可图元并重组实验叙事；不用装饰图标代替关键机制 |
| [Bioicons](https://github.com/duerrsimon/bioicons) | 可编辑、具有领域含义的 SVG 构件；逐图元作者和许可 | 内置四个 CC0 图元，固定 commit 与 SHA-256；导入时隔离 ID 和引用 |

这些是定性设计参照，不代表复现整套系统或达到对应期刊审稿标准。

## 布局前的六个决定

1. **一句话目的。** 读者看完应理解什么流程、空间关系或机制？不把图题当作目的。
2. **语义骨架。** 将已核对的实体/作用/顺序映射到图面；列出必须出现的限定词。
3. **分面。** 简单流程一条主线；复杂方法用总览 + 关键模块展开；条件比较共享尺度和对齐位置。
4. **图元。** 生物实体选匹配的可编辑图元；张量用网格/堆叠；运算可用紧凑矩形。
   图元不足时原生 SVG 补绘。不要加入材料未描述的器官、细胞结构或激活信号。
5. **视觉编码。** 通常 2–4 个角色色 + 中性色；相同颜色跨面板含义一致，图例写清。
   关键正负关系仍用箭头/抑制线表达，不能仅靠颜色。
6. **物理尺寸。** 先设实际宽度再设字号。示例为 180 mm 宽，主标签约 7–9 pt，
   辅注约 6.4–7 pt；这是起点，不是任意期刊规则。任务有更严格要求时以任务为准。

## 用 scene.py 组合

```python
from scene import Scene
s = Scene(1200, 720, width_mm=180, title="...")
s.panel("overview", "a", "Experiment overview", 28, 12, 1144, 300)
s.asset("plate-96", "assay-plate", 100, 100, 210, 130)
s.text("assay-label", "Assay plate", 205, 260, anchor="middle")
# 用自己的真实来源清单；具体路径相对 SVG 输出目录解析。
s.save("/app/output/figure.svg", source_manifest=facts)
```

- `asset`：可用 `organoid`, `plate-96`, `culture-dish`, `microscope`。它们是构件，不是完整模板。
- `feature_stack`：网格切片堆叠，表达抽象特征张量。尺寸含义在图注注明。
- `arrow`：支持 `flow/sequence/transport/activation/inhibition/association/binding/unknown/callout`；
  有源端点、目标端点和 claim。实验步骤用 sequence，不能把它们都写成生物激活。
  `callout` 是无箭头虚线，仅表示图面引用。其他关系的 claim 必须独立来自实际材料。
- `text` 保持原生 `<text>/<tspan>`；`group` 和稳定 ID 支持后续最小编辑。
- 保存时记录资产、连接和文字的来源元数据；有真实输入时不要保留示例的合成声明或假源路径。

`scene.py` 不自动完成布局优化或科学核查。特别是曲线、嵌套变换和原始矢量资产，
不能套用只考虑矩形的碰撞报告就宣布全图无碰撞。

## 对图面执行验收

先输出 PDF/PNG，然后实际打开两个尺度：整图（主阅读顺序）与局部（文字/端点/细节）。
若可以，查看接近目标印刷宽度的预览。字体点数从 PDF 或源文件核对，不用屏幕放大感受代替。

- **科学表达：** 实体是否像所指对象；机制箭头和放大引线是否混淆；示意特征是否被误当成真实结果？
- **构图：** 总览和细节有明显层级；主要对象的尺度相称；没有因堆文字而压垮的面板。
- **连线：** 不穿过文字或无关对象；箭头靠近正确端点；共享路径不会把独立关系误合并。
- **文字：** 标签不互相碰撞；条件标签与色点间有间隙；上下标、希腊字母和单位正常。
- **编辑性：** 文字、箭头、图元各自可选；资产仍是路径，不把整图嵌成单张 PNG。

在 review.json 分别记录 scientific_review、visual_review 和局限；只有实际人工参与
才写 human。自检观察可写 agent，不给自己的图编造“Nature 级 95 分”一类分数。
