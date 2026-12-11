---
name: source-diagram
description: Generate and edit scientific mechanism, workflow and concept diagrams from actual papers, tables or sketches, preserving traceable relationships, editable SVG sources and verified exports. 科研示意图生成与原图编辑；不负责统计推断或艺术插画。
---

# Source Diagram：有来源、可编辑、能复核的科研图稿

从实际材料建立实体与关系清单，用可编辑对象表达，再渲染检查。
科学正确性、编辑保真度和导出成功分别判断；其中一项通过不能代替另外两项。

## 先判断任务与环境

- 读取实际任务、输入材料、原图和输出约定。若在 Playground 运行，读取
  `/input/case.json` 与实际 `task.md`，检查可用的 `environment/resources.yaml`
  和平台工具；Skill 位于 `/skills/weekly-skill`，工作放 `/app/work`，交付放
  `/app/output`。保留原始 `case_id` 和 **output_contract 的全部字段及类型**。
  不把本包示例当作正式输入，不根据案例名称猜材料。
- 确认物理尺寸、目标格式、DPI、字号/字体、颜色空间及必须保留的原图部分。
  缺省值可用于初稿，但要注明；不能自行宣布符合某期刊要求。
- 运行能力探测（本地使用时调整 Skill 路径）：

```bash
SKILL_DIR=/skills/weekly-skill
python -B "$SKILL_DIR/scripts/inspect_source.py" --probe
python -B "$SKILL_DIR/scripts/inspect_source.py" /input --out /app/work/inventory
```

优先使用环境已有 PDF、OCR、字体和渲染工具。需要安装或替代后端时读
[依赖与导出](references/runtime.md)。核心检查只用 Python 标准库，不需要
外部模型 API、登录或下载模型。输入缺失时保存如实的部分结果和缺失清单。

## 建立来源清单，再安排图面

1. 实际阅读正文、表格及相关图页。PDF 必须看对应页的渲染，OCR 只作辅助；
   核对上下标、希腊字母、负号、单位和箭头端点。记录文件版本与 SHA-256、
   页/行/表格单元格或图内区域。用 `inspect_source.py FILE --out DIR --pages 1,3`
   提取可核对材料；页码按实际文件选择。
2. 在布局前保存 `source-facts.json`：实体名称、包含关系，以及
   `subject → predicate → object` 三元组，每项绑定具体来源位置。
   单独审阅此清单：方向、正负作用、时序与因果是否混淆，材料是否真的支持该关系。
   否定、条件、物种/区室限制及冲突要保留。无法判定就明确标注不确定，不补造实体。
3. 参考已有作品只借鉴布局、层次和视觉组织，不移入其科学事实。
   有复杂机制时读 [科学关系与审阅](references/scientific-review.md)；方法来源见
   [调研与复用记录](references/prior-art.md)。本包无需运行时联网查图。

## 按任务选择实现

**新建流程或机制图：**读 [图稿接口](references/diagram-spec.md)，先确认关系清单，
再创建 `diagram.json`。`claims` 保存来源关系；边引用 claim，程序据此派生方向和类型。
显式提供的边若与 claim 不同会失败。表格值、单位、分类由数据绑定读取，避免手抄。
图中实体、箭头、区室、图例与文字保留为独立 SVG 对象。

```bash
python -B "$SKILL_DIR/scripts/figure.py" validate --spec /app/work/diagram.json --out /app/work/check
python -B "$SKILL_DIR/scripts/figure.py" build --spec /app/work/diagram.json --out /app/output --formats pdf,png
```

助手负责读取科学含义；脚本负责绑定一致性和重复机械工作。复杂的组织结构、示意比例、
特殊数学排版可直接编写分层 SVG，或调用实际可用的矢量工具；保留同样的来源清单与对象映射，
用 `export_figure.py` 导出并审阅。不要为了适配矩形模板改变科学内容。

**编辑已有图：**读 [保留原图的编辑](references/editing.md)。从原 SVG 的真实对象修改，
先看原图再定位，保存原始副本和哈希。按稳定 id 或唯一 XML selector 应用最小补丁，
保留原有文字跨度、分组、引用、样式和未改区域，不将整图重绘当作局部编辑。

```bash
python -B "$SKILL_DIR/scripts/edit_svg.py" --source /input/original.svg --patch /app/work/patch.json --out /app/output
```

**数据更新：**重新读取实际表格，更新来源版本/哈希及受影响的证据和 claim，重建图与图例。
原始数值字符串和单位直接来自表格。仅更新显示值不能证明分类、图例和源文件已同步。

## 渲染、复核、有限迭代

- 程序复用 AutoIllustrate 的几何检查库；查看 `validation.json` 的碰撞、路线、标签、
  图例和留白报告。修复错误；警告逐项结合真实预览判断，记录接受理由。不要删检查来通关。
- 打开实际 SVG/PNG 与 PDF 渲染，按目标印刷尺寸和放大局部各看一次。
  核对箭头端点、区室、文字和图例，并将图中关系逐一对回原材料。
  对编辑任务并排比较原图与新图，留意祖先变换/CSS 导致的间接变化。
- 把**科学审阅**和**版面审阅**分两次进行：先忽略美观检查事实，再看层次、间距、
  线宽和小尺寸可读性。外观评分不能覆盖科学错误。
- 先保存第一份真实可编辑草稿和部分结果，再做最多两轮针对问题的改进；
  无新增问题就停止。Playground 有 900 秒、64 次模型请求上限，建议最后 120 秒用于
  导出与结果核验；不要把预算耗在无界美化、安装重型模型或重复查看无关材料上。

## 完成交付

同时交付：可编辑源文件、实际所需导出件、来源/数据映射、修改记录、导出检查及审阅结果。
`figure.source.json` 可再次构建，原 SVG 编辑则提供 `original.svg` 与 `applied-patch.json`。
来源放在输入路径时保留路径和哈希；有权复制且需要独立复现时一并携带相关源材料。

在 `review.json` 记录实际执行过的审阅：`reviewer_type` 为 `agent` 或真实参与的 `human`，
`source_relationship_review`、`rendered_preview_review` 为 passed/partial/failed/unavailable，
`preview_files` 列出实际打开的图，`findings` 写简短可观察结论和剩余问题。
这是检查记录，不是思维过程；不能虚构人工确认。

写 `/app/output/result.json`，遵循原 output_contract；若没有约定，可使用
[示例接口](examples/README.md) 的字段。注明状态、来源、不确定性、改动和实际产物路径。
辅助审阅记录单独放文件，避免给禁止额外字段的 contract 加自定义字段。

```bash
python -B "$SKILL_DIR/scripts/audit.py" --case /input/case.json --result /app/output/result.json --out /app/output/delivery-audit.json
```

机器检查不证明科学内容正确。无法阅读材料、执行所需导出、完成视觉检查或满足颜色/字体要求时，
交付已完成部分并准确列出限制，不能把有文件等同于已完成。
首次使用可运行 [明确标为合成数据的最小示例](examples/README.md)。
