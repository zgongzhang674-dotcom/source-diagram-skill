# Source Diagram · 科研示意图生成与编辑

v0.2：从实际材料到可编辑图稿。先审阅来源关系与信息层次，再组合科学对象，
保留 SVG 文字、路径和分组，核验数据同步、原图编辑与真实导出。

![Selected paper workflow, recomposed as editable vectors](drafts/paper-redraw/figure.png)

上图依据 [Yao et al., Nature Methods (2024), Fig. 1a](https://www.nature.com/articles/s41592-024-02216-7/figures/1)
及正文，重新组织其 CRISPRi 筛选子集。它不是原图复制或完整复现；未展示其他模式及定量结果。
[可编辑 SVG](drafts/paper-redraw/figure.svg) · [PDF](drafts/paper-redraw/figure.pdf) ·
[来源笔记与范围](drafts/paper-redraw/source-notes.txt) · [生成代码](tools/build_paper_redraw.py)。

## 安装与调用

入口：[submission/SKILL.md](submission/SKILL.md)。把 `submission/` 复制为 Agent 的
`skills/source-diagram/`，或让 Agent 读取该入口。Python 3.10+，无需模型 API key。

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r submission/requirements.txt
python -B submission/examples/run_example.py --out /tmp/source-diagram-example
python -B submission/examples/build_visual_examples.py --out drafts/visual-v2
python -B tools/build_paper_redraw.py
```

系统依赖/字体详见 [运行说明](submission/references/runtime.md)。Ubuntu 常用
`libcairo2 poppler-utils fontconfig fonts-dejavu-core fonts-noto-cjk librsvg2-bin ghostscript`。
保留生成代码与 SVG，PDF/PNG/TIFF/EPS 按实际任务导出；缺失工具如实记录。

## v0.2 改进

- 根据内容选图元、主线与分面。新增 scene 组合库及四个隔离 ID 的 CC0 矢量资产。
- 来源清单独立于成品；实体和关系覆盖、箭头方向/作用、显式省略均检查。
- 复杂图数值/单位读取表格唯一行，保留精度；包含关系绑定真实嵌套 SVG 对象。
- 原图按对象最小修改，保留原始字节及未改分组；不以重绘冒充局部编辑。
- 完整单词换行，长标识越界明确报错；修复抑制端标记的 CairoSVG 导出问题。
- 科学审阅和实际图面审阅分开，机械检查不授予“论文级”评级。

## 实际成品对照与复现

[第二次提交前复评](docs/EVALUATION.md) 包含真实论文图面对照、同材料/同画布的首版渲染、
修复前后图及局限。首版采用真实 Git 历史代码，新增版本采用同一材料的核心实体/关系，
并补充图元与解释标签。这是定性渲染方式对照，不是平台基础 Agent / Skill Agent 的对照。

| v0.1 简单渲染 | v0.2 领域对象构图 |
|---|---|
| ![v0.1](assets/v1-paper-baseline.png) | ![v0.2](drafts/paper-redraw/figure.png) |

本地通过 12 组功能回归、9 组复杂图检查及 7 组新增检查。原始记录：
[功能](docs/functional-tests.json)、[复杂图](docs/visual-tests.json)、[新增绑定/排版](docs/release-tests.json)。
另外一条“对照图已生成”不计入通过数量，审美不伪造数值评分。

```bash
# 先运行上面的两个构图命令；对照测试需要包含首版 commit 的完整 Git 历史。
python -B tools/evaluate_source_diagram.py
python -B tools/evaluate_visual_revision.py
python -B tools/evaluate_release_v2.py
```

首版正式 attempt 155552 得分 73.3333/100；该分数属于 v0.1。
v0.2 的正式分数以平台随后返回为准，不推断扣分原因或宣称已获得 GitHub 附加分。
没有取得官方三案例的本地材料，合成例子不冒充正式结果。

| 合成生物流程 | 合成算法结构 |
|---|---|
| ![Biology](drafts/visual-v2/organoid-workflow/figure.png) | ![Network](drafts/visual-v2/multiscale-network/figure.png) |

## 复用和许可

直接复用 [SakanaAI/AutoIllustrate](https://github.com/SakanaAI/AutoIllustrate) 的未修改几何库
（Apache-2.0）和 [Bioicons](https://github.com/duerrsimon/bioicons) 中四个单独标为 CC0 的图元。
来源 commit、作者、哈希、修改说明见 [NOTICE](submission/NOTICE.md) 和
[SOURCES.json](submission/assets/bioicons/SOURCES.json)。新增代码 [MIT](submission/LICENSE.txt)。
吸收 PaperVizAgent、AutoFigure-Edit、SciDiagramEdit 与 SBGN 的方法，
以及 MedSAM、scGPT、ENCODE 的视觉组织；[调研与边界](submission/references/prior-art.md)、
[已查看原图记录](submission/references/visual-design.md) 区分直接复用与方法借鉴。

复杂科学解释仍需原文核查；曲线碰撞和特定期刊 CMYK/ICC 要求不能靠矩形检查自动证明。
本地审阅由 Agent 执行，没有虚构人工或领域专家批准。
本仓库不包含凭据、聊天轨迹、官方输入材料或正式案例预制答案。
比赛 `challenge-98e5a474` 只提交 `submission/` 下的文本 Skill 资源；图稿留作公开说明与复现。
