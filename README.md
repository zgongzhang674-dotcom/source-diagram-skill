# Source Diagram · 科研示意图生成与编辑

从真实材料生成或修改可编辑 SVG，保留来源、科学关系、表格映射和真实导出检查。
This is an Agent Skill for traceable, editable scientific diagrams, not an image-only illustration generator.

![Synthetic example](assets/example.png)

## 使用

Skill 入口是 [submission/SKILL.md](submission/SKILL.md)。将 `submission/` 复制为 Agent 的
`skills/source-diagram/`，或在对话中明确要求 Agent 读取该入口。需要 Python 3.10+。

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r submission/requirements.txt
python -B submission/examples/run_example.py --out /tmp/source-diagram-example
```

系统渲染依赖与字体安装见 [运行说明](submission/references/runtime.md)。在 Ubuntu 上常用
`libcairo2 poppler-utils fontconfig fonts-dejavu-core fonts-noto-cjk librsvg2-bin ghostscript`。
核心数据/几何检查使用标准库；导出器优先使用已有软件并如实报告缺失能力。

## 设计

- 先核对来源与 subject/predicate/object 关系，再布局；图中方向和关系须与 claim 一致。
- CSV/TSV 直接驱动显示值、单位和类别，支持更新后重建。
- 原 SVG 按对象编辑，保留原件、文字跨度、分组与未改对象，记录前后变化。
- 确定性 SVG 主文件加 PDF/PNG/TIFF/EPS 导出；实际验证尺寸、DPI、字体和可读性。
- 科学审阅与版面审阅分开；不能将引用匹配或文件存在视作科学正确。

## 复用与许可

直接复用 [SakanaAI/AutoIllustrate](https://github.com/SakanaAI/AutoIllustrate) 的未修改几何检查库
（Apache-2.0），并参考 PaperVizAgent、AutoFigure-Edit、SciDiagramEdit 与 SBGN AF 的相关方法。
来源、固定 commit 和改造边界见 [调研记录](submission/references/prior-art.md) 与
[NOTICE](submission/NOTICE.md)。新增代码为 [MIT](submission/LICENSE.txt)；第三方代码保留原许可。

## 本地评估

[提交前评估报告](docs/EVALUATION.md) 与 [原始测试结果](docs/evaluation.json) 记录 12 组检查、
四种几何缺陷的组件对照、三次重复导出及真实图稿审阅。

```bash
python -B tools/evaluate_source_diagram.py
```

全部图例均为自拟合成材料，不是正式比赛案例或生物学结论。未复现上述完整系统的模型评测，
不声称优于其整体效果。这里不包含官方输入材料、凭据、聊天轨迹或正式案例预制答案。
复杂科学解释需要实际原文审阅；当前 RGB 流程不自动证明期刊 CMYK/ICC 合规。

| Original-preserving edit | Result |
|---|---|
| ![Before](assets/edit-before.png) | ![After](assets/edit-after.png) |

Playground challenge: `challenge-98e5a474`。正式提交只使用 `submission/` 下的文本资源，
这里的预览与评估材料用于公开说明和复现，不作为正式案例答案提交。
