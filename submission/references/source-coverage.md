# 图稿覆盖清单

来源关系绑定只检查已画出的边时，漏画整条关系仍可能通过。先从任务与原始材料独立建立
覆盖清单，再设计图稿。不要根据最终 SVG 倒填“应该包含什么”。

每个 required 实体、关系、条件、数据值、图例和编辑要求记录：
`requirement_id / source_location / expected / svg_ids / status / omission_reason`。
任务明确要求而未实现的项目标为 missing/partial；范围外内容可明确说明省略。
来源矛盾标为 unresolved，保留差异及所依条件，不能为了凑完整而选择一个版本。

`Scene.save` 的 source_manifest 可包含：

```json
{
  "entities": [{"id": "complex", "evidence": ["e1"]}],
  "claims": [{"id": "c1", "subject": "complex", "predicate": "inhibition", "object": "transcription", "evidence": ["e1"]}],
  "omitted_claims": {}
}
```

这部分与原有 sources/evidence 同时提供。实体 ID 必须对应实际 SVG 对象；所有声明都
必须对应已画连线，或在 omitted_claims 中有明确原因。省略理由只是公开缺口，不使
任务自动达标。分组包含关系、数据图例和特定期刊规则仍需按实际对象及原要求复核。

包含关系用真实嵌套对象表达：`inner = s.group("nucleus", parent=cell_group)`，再用
`s.contains("cell-contains-nucleus", "cell", "nucleus", claim="c1")` 绑定独立的 contains 声明。
检查的是 SVG 结构归属；祖先变换仍可能把对象移到边界外，所以还需实际查看空间包含。

复杂图上的表格数值使用 `s.table_text`，避免绕过原有的数据绑定：

```python
s.table_text("dose-label", source="table", source_path="/input/doses.csv",
             key_column="id", key="treated", value_column="value", unit_column="unit",
             x=420, y=260, prefix="Dose: ")
```

它要求唯一行键，保留数值的小数位与原单位；保存时核对所声明来源、当前哈希和标签文本。
表格变化后重新构图，不能只手改标签。空值会报错；不要将缺测解释为零或自动填补。
此接口不进行统计推断或单位换算。

复杂图的分类符号和图例共享一个表格映射：

```python
from table_encoding import TableEncoding
enc = TableEncoding(s, "table", "/input/doses.csv", "id", "category", [
    {"id":"reference", "label":"Reference", "color":"#237F86", "shape":"circle"},
    {"id":"perturbed", "label":"Perturbed", "color":"#C98145", "shape":"square"}])
enc.symbol("category-treated", "treated", x=400, y=254)
# 完成所有 symbol 之后再生成图例；只包含实际已绘制的类别。
enc.legend("legend", x=30, y=330, columns=2)
```

图例颜色与形状来自明确核对过的类别定义，不由数值大小推断。未知类别、过期表格、
重复键、缺少类别图例或手改符号/标签会失败。表格、类别定义变化后重建并复核所有
受影响对象；数值字符串及单位仍由 `table_text` 读取。可运行的合成例子：
`python -B "$SKILL_DIR/examples/build_table_example.py" --out /app/work/table-example`。

条件和证据强度也属于科学内容。例如独立 claim 中写：

```json
{"id":"c1", "subject":"a", "predicate":"inhibition", "object":"b",
 "certainty":"uncertain", "conditions":["under condition C"], "evidence":["e1"]}
```

实际绘制 `s.text("condition", "under condition C", ...)`，随后：

```python
s.arrow("edge", "M 130 85 H 345", source="a", target="b", claim="c1",
        relation="inhibition", certainty="uncertain", condition_labels=["condition"])
```

`supported/inferred/uncertain/conflicted` 中后三者使用虚线；图例要写清其含义。
冲突未解时用 `unknown` 无方向关系，不选择任一冲突版本作确定事实。`Scene.save`
核对 claim、真实线端图形以及标签中的条件文本；不负责判定证据是否足够或标签是否
被其他对象遮盖。先完成布局再创建连接；绑定后手改路径/marker 会失败，应重新建立
正确关系并复核。原图最小修改则使用 `edit_svg.py` 的独立变更轨迹。

来源是 PDF/原图时，保留原文件定位。对外部论文的人工整理，只能标为 curator notes，
同时提供 DOI、章节、原图编号与核查记录；整理笔记中的文字匹配不能冒充原文语义验证。

绘制之后用清单逐项回查：科学对象与语义是否正确、必需内容是否全部出现、相对大小
是否误导、局部编辑是否改变了不相关对象。最后再进行视觉审阅与导出检查。
