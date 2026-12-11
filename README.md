# Source Diagram · 科研示意图生成与编辑

v0.3：从实际材料建立科学关系，保留条件与证据强度，生成可编辑 SVG 并验证真实导出。

![Paper-specific conditional mechanism](drafts/conditional-mechanism/figure.png)

上图是 [Kim et al. (2011), Fig.8](https://www.nature.com/articles/ncb2152/figures/8) 的选定子集重新构图。
它明确保留论文时间、mouse Ulk1 位点编号与物种限制；不表示完整的当前通路综述。
[SVG](drafts/conditional-mechanism/figure.svg) · [PDF](drafts/conditional-mechanism/figure.pdf) ·
[来源与范围](drafts/conditional-mechanism/source-notes.txt) · [生成脚本](tools/build_condition_redraw.py)

## 安装与调用

将 [submission/](submission/) 放入 Agent 的 skills/source-diagram/，读取 [SKILL.md](submission/SKILL.md)。
Python 3.10+，运行时无需模型 API key。环境能力优先探测，已有后端无需重复安装。

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r submission/requirements.txt
python -B submission/examples/run_example.py --out /tmp/source-diagram-example
python -B submission/examples/build_visual_examples.py --out drafts/visual-v2
python -B submission/examples/build_table_example.py --out /tmp/table-update --updated
python -B tools/build_paper_redraw.py
python -B tools/build_condition_redraw.py
```

系统 Cairo、Poppler、字体及可选 EPS 后端见 [运行说明](submission/references/runtime.md)。
默认 RGB，不自行宣称任意期刊 CMYK/ICC 合规。产物、输入、引用与原图版本均需保留。

## v0.3 的实质改进

- 科学连线要求独立来源，真实抑制端标记被改动会失败。
- 两条渲染路径都保留来源 certainty 和 conditions；漏掉整条关系不能静默通过。
- 复杂图的数值、单位、分类符号和图例绑定同一表格；保留精度，拒绝缺测和未知类别。
- 导出绑定源 SVG 与导出件哈希，防止改源图后提交旧 PDF/PNG。
- 对照真实论文原图/图注/正文，再检查实际成稿；修正分选端点、位点标签和状态文字避让。
- 原图局部编辑既核对未改子树，也用实际渲染验证范围；示例允许框外变化像素为 0。

[完整复评](docs/FINAL_REVIEW.md) 区分改进、测试、具体成稿对照和未知事项。
8 个旧版缺陷有同输入前后探针。没有编造审美分数、人工认可或官方逐项扣分原因。

| 同材料 v0.2 | v0.3 分选端点修正 |
|---|---|
| ![v0.2](assets/crispri-v02.png) | ![v0.3](drafts/paper-redraw/figure.png) |

该图依据 [Yao et al. (2024), Fig.1a](https://www.nature.com/articles/s41592-024-02216-7/figures/1)，
只选 CRISPRi 流程与三种表型；其余模式和定量面板不在重绘范围。

| 合成表格更新前 | 同表格接口更新后 |
|---|---|
| ![before](drafts/table-before/figure.png) | ![after](drafts/table-after/figure.png) |

表中数值是合成接口示例，图元外观相同，不表达处理效果。官方三案例未提供本地输入，
这些例子不冒充官方结果。平台前两次最终成绩分别为 73.3333、75.6667/100；
v0.3 结果以平台实际返回为准，GitHub 附加分尚无单独确认。

## 复现检查

```bash
# 先运行上面的构图命令；v0.1 比较需要保留仓库 Git 历史。
python -B tools/evaluate_source_diagram.py
python -B tools/evaluate_visual_revision.py
python -B tools/evaluate_release_v2.py
python -B tools/evaluate_final_integrity.py
python -B tools/evaluate_simple_semantics.py
python -B tools/evaluate_final_outputs.py
```

12 组原有功能、9 组复杂图、7 组 v0.2 新增检查、9 组完整性、8 组简单语义检查通过。
报告在 [docs/](docs/)。机械检查不证明科学事实正确，也不证明任意未知任务的效果。

## 来源与许可

直接复用 [AutoIllustrate](https://github.com/SakanaAI/AutoIllustrate) 的未修改几何库（Apache-2.0），
以及 [Bioicons](https://github.com/duerrsimon/bioicons) 的四个 CC0 图元。
固定 commit、作者、许可和 SHA-256 见 [NOTICE](submission/NOTICE.md) 与资产 SOURCES.json。
新代码 MIT；论文图像不在资源包中，自己的重绘保留来源与范围。
PaperVizAgent、AutoFigure-Edit、SciDiagramEdit、SBGN 及具体论文作品的借鉴边界见
[调研](submission/references/prior-art.md)、[实际原图参照](submission/references/visual-design.md)。
