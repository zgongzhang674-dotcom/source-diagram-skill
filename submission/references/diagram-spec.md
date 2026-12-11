# 可编辑图稿接口 source-diagram/1

`examples/diagram.json` 是完整可运行的合成示例。数据结构全部使用 UTF-8 JSON。
路径相对该 JSON 文件，或绝对路径；尺寸统一为 **毫米**，字号为 pt，DPI 只作用于栅格导出。

## 来源与证据

```json
{
  "sources": [{"id": "paper", "path": "/input/paper.pdf", "version": "input version", "sha256": "actual SHA-256"}],
  "evidence": [{"id": "e1", "source": "paper", "locator": {"kind": "page", "page": 3}, "excerpt": "short exact source text"}]
}
```

先计算实际 SHA-256；示例中的说明文字不能直接填作哈希。缺少预期哈希会记录警告，
不一致会失败。更新过数据后应核对受影响内容，再更新哈希，不能自动跳过版本差异。

locator 支持：

- `lines`：`start` 和可选 `end`，从 1 开始。
- `page`：实际 PDF 的 `page`，从 1 开始；短 excerpt 对应本页可提取文字。
- `table`：`row` 是去掉表头后的第几条记录（从 1 开始），`column` 是列名。
- `svg_id`：`id` 对应原 SVG 内唯一对象；文字可用 excerpt 核对。
- `visual`：`region` 写页码和具体区域，证据项另写 `observation`，必须实际看图；
  程序只能检查文件存在，无法自动证明视觉观察正确。

## 实体与关系

`case_id` 保留原任务标识。`canvas` 指定 width_mm、height_mm、font_pt、font_family、dpi。
`nodes` 和 `groups` 每项提供 id、label、x/y/w/h、evidence 列表。
节点可设置 shape（rect/ellipse/diamond）、color（#RRGGBB）、font_pt、group。
组可以 parent 嵌套；边界需容纳子对象并留出组标题。

来源关系先核对，放入 `claims`：

```json
{
  "claims": [
    {"id": "c1", "subject": "a", "predicate": "activation", "object": "b", "evidence": ["e1"]},
    {"id": "c2", "subject": "zone", "predicate": "contains", "object": "a", "evidence": ["e2"]}
  ],
  "edges": [{"id": "a-to-b", "claim": "c1"}]
}
```

边的 source/target/relation 从 claim 派生；如果同时指定这三个字段，必须一致。
包含关系必须与节点 group 或分组 parent 一致。将确认过的 claim 单独存为
`source-facts.json` 后再复制/载入 spec，可减少布局时的语义漂移；不要为了通过检查篡改 claim。

关系枚举：activation、inhibition、flow、sequence、transport、conversion、association、
binding、bidirectional、unknown；另有 AF 弧 positive_influence、negative_influence、
unknown_influence、necessary_stimulation。语义选择见 scientific-review.md。
`via: [[x,y], ...]` 给出折线路由点；`label`、`label_x`、`label_y` 设置关系文字。
非支持状态可以设置 certainty 为 inferred/uncertain/conflicted；不确定边为虚线。
边的 certainty 从独立 claim 派生；显式写成不同强度会报错，避免把来源的不确定关系
画成确定实线。所有 claim 都须绘出；范围外内容用 `omitted_claims: {"claim-id":"原因"}`
披露，不能同时声明已画和省略。明确省略仍需符合用户任务范围，不代表完整交付。

有条件的 claim 写 `conditions: ["under condition C"]`。把条件放进对应边的 `label`，
或添加有证据的注释，例如：
`{"x":8,"y":92,"text":"under condition C","claims":["claim-id"],"evidence":["e1"]}`。
含条件的注释不能标为 `presentation_only`。复杂条件对照优先用 `Scene` 并列状态图，
避免把冗长条件挤进简单关系图。
冲突边必须为 unknown，或回到来源消解冲突，不能确定地画出某一方。

## 表格驱动显示

```json
{
  "id": "sample-a", "label": "Sample A", "x": 15, "y": 30, "w": 35, "h": 18,
  "evidence": ["sample-value"],
  "data": {"source": "table", "key_column": "id", "key": "a", "value_column": "value", "unit_column": "unit", "category_column": "category"}
}
```

表格必须有唯一列名，key 必须唯一匹配一行。值和单位保留原字符串，不计算均值、置信区间或统计检验。
类别来自表格，`categories` 给出每类 id/label/color/shape；图例类别集合必须与可见节点集合相同。
显示的是绑定列，不是预先手抄的 display_label；重建时重新读取表格。
若来源缺少单位，不补猜。要求换算时另存明确的公式、输入、单位和计算结果再绘制。

## 图面与输出

`legend` 设置 x/y；`notes` 每项有 x/y/text/font_pt，科学注释需要 evidence。
纯编辑说明可设 presentation_only=true，但不能用来绕过科学主张的来源要求。

```bash
python -B scripts/figure.py build --spec diagram.json --out figure-output --formats pdf,png,tiff,eps
```

核心输出：figure.svg（独立文字/图层/对象）、figure.source.json、provenance.json、
validation.json、export-checks.json、实际导出文件和 PDF 渲染预览。
CLI 退出码 0 表示请求的机械步骤完成；2 为无效输入/检查失败；3 为导出 partial。
输出中的 scientific_review / visual_review 仍需 Agent 真实完成。

几何检查复用未修改的 AutoIllustrate 库，适配参数在 validation.json 中记录：
间隔 0.5 mm、最短路径段 2 mm、矩形端点容差 0.3 mm。
抑制横杠刻意离目标边界 1.2 mm，以免与边框混淆；该端点检查相应放宽至 1.5 mm。
文字包围盒是估算，弯曲节点端点不使用矩形容差检查，最终以实际渲染为准。
多个面板可以分别建图再在矢量主文件中组合；不要压缩字号以勉强塞下复杂机制。
