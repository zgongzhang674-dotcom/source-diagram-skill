# 构图示例与最小回归示例

`build_visual_examples.py` 生成两种更完整的可编辑构图：生物实验/成像流程、
网络总览/融合细节。事实来自 `visual-source.txt` 的合成描述，不是科研结果。
图稿含 Bioicons CC0 路径、原生文字、独立连线、分层对象和来源映射。

```bash
python -B /skills/weekly-skill/examples/build_visual_examples.py --out /app/work/visual-examples
```

实际执行后仍需查看 PNG 和 PDF，不能以成功生成文件代替视觉检查。
`run_example.py` 是下面的最小关系/编辑回归例，不代表论文图的视觉目标。

`build_table_example.py` 展示复杂 SVG 中的数值、分类符号及图例同步：

```bash
python -B /skills/weekly-skill/examples/build_table_example.py --out /app/work/table-before
python -B /skills/weekly-skill/examples/build_table_example.py --out /app/work/table-after --updated
```

更新版 Condition C 从 18.00 µM / Perturbed 改成 30.50 µM / Rescue，方形变成菱形，
图例同步新增 Rescue。全部为合成接口数据，三组图元外观相同，不暗示处理效果。
每个输出目录保留输入 CSV、来源清单、SVG 及 PDF/PNG 导出检查。

## 最小示例：仅为合成数据

本例包含不存在于真实生物学中的 A/B/C 实体和 12/24 µM 示例值。
它展示完整接口，**不是组织方三个固定案例，不是正式测试答案**。

输入：`source.txt`、`data.csv`、`diagram.json`。文本写明 A 激活 B、B 抑制 C、
各自区室以及两组样本仅存在无方向关联。示例脚本先记录来源哈希并构建图，
再按文本第 6 行只修改可见标题，原图另存并保持不变。

```bash
python -B /path/to/source-diagram/examples/run_example.py --out /tmp/source-diagram-example
```

需要 PDF/PNG/TIFF/EPS 的后端，见 `../references/runtime.md`。可以只运行默认两种格式：

```bash
python -B /path/to/source-diagram/scripts/figure.py build --spec /path/to/source-diagram/examples/diagram.json --out /tmp/figure-example --formats pdf,png
```

预期的示意输出结构：

```text
source-diagram-example/
  source-facts.json      # 已从合成输入读取的关系，不是正式科研结论
  diagram.json          # 记录当前输入 SHA-256
  generated/
    figure.svg          # 文字、节点、箭头、区室、图例可独立编辑
    figure.source.json
    figure.pdf / figure.png / figure.tiff / figure.eps
    figure-pdf-preview-1.png
    validation.json / provenance.json / export-checks.json
  patch.json
  edited/
    original.svg / original.png
    figure.svg / figure.pdf / figure.png
    applied-patch.json / changes.json / export-checks.json
```

示意图应显示 A → B、B ⊣ C，A/B 在 Compartment I，C 在 Compartment II；
Control 显示 12 µM，Treated 显示 24 µM，组间连线没有箭头，图例颜色对应两组。
编辑版只有可见标题变为 Edited synthetic example。实际文件须由命令生成，
示意目录不能充当生成成功的证据。查看前后 PNG 和 PDF 渲染，再记录真实审阅。

无专门 output_contract 时，可以按如下结构组织结果；只填真实信息：

```json
{
  "case_id": "synthetic-example-only",
  "status": "partial",
  "main_result": "Editable figure exported; visual review pending",
  "artifacts": ["figure.svg", "figure.source.json", "figure.pdf", "figure.png"],
  "sources": ["provenance.json"],
  "uncertainty": ["Synthetic material only; no biological claim"],
  "changes": [],
  "checks": {"export_report": "export-checks.json", "human_confirmation": "not_performed"}
}
```

真实案例已有 output_contract 时优先按其字段与类型，不能照搬此示例。
维护与许可信息见 `../NOTICE.md`；直接修改 SVG 或 JSON 后需重新渲染并审阅。
