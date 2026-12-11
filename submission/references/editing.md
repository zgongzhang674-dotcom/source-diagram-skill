# 保留原 SVG 的编辑

先读取原始 XML、实际渲染与任务要求，用 `inspect_source.py original.svg --out inspect`
取得实际 id/selector。不要仅根据截图重新搭一张看似相近的图。
优先使用稳定 id；无 id 时使用只匹配一个对象的 selector（支持 `svg:` 命名空间），
并核对邻近文字与父层。选择错误的一个对象同样会造成科学错误。

```json
{
  "case_id": "actual-case-id",
  "expected_sha256": "actual original SVG SHA-256",
  "sources": [{"id": "request", "path": "/input/task.md", "version": "original request"}],
  "evidence": [{"id": "edit-request", "source": "request", "locator": {"kind": "lines", "start": 12}, "excerpt": "actual requested change"}],
  "operations": [{"op": "set_text", "target": "label-a", "expected": "Old label", "text": "New label", "reason": "requested label correction", "evidence": ["edit-request"]}]
}
```

每个操作写明 reason 和 evidence。`expected_sha256` 必须与实际原图匹配；完成后原图
保持不变，输出包含逐字节副本 `original.svg`、新图、补丁、来源及 `changes.json`。
输出目录不能覆盖原图所在目标文件。

支持的操作：

| op | 参数及限制 |
|---|---|
| set_text | text；可设 expected。仅用于叶文本节点；不能展平含 tspan 的 text。 |
| replace_text | old/new/expected_count；只在目标子树中匹配，保留 span 属性与结构。 |
| replace_text_map | replacements 字典、expected_counts 字典；对原始文本一次性替换，适合 A/B 互换，避免连续替换把两者都变成 A。 |
| set_attribute | name/value；可设 expected。支持 xlink:href；value=null 删除属性，禁止改名 id。 |
| translate | dx/dy，单位为原 SVG user units；检查祖先 transform 和所有相关连接。 |
| remove | 删除目标及其子树；不能删根节点。 |
| append_svg | svg 字符串片段；添加到目标内，必须保证新 id 唯一。 |

每项在 `target` 和 `selector` 中二选一。例如 `selector: ".//svg:text[@x='24']/svg:tspan[2]"`。
`selector: "."` 可以定位根 SVG 来调整 width/height/viewBox；只能在任务允许的范围内调整。
脚本对所有原元素（含无 id 对象、注释、处理指令）记录语义子树哈希。
被修改目标及其祖先允许变化，其他对象变化会报错；序列化格式可能变化。

## 编辑后实际检查

- 先看变更目标，再并排看全图。核对未修改区域、箭头、图例、字体和嵌入图像。
- 改字号/标签后重新检查溢出；移动对象后移动所有关联的线端和标签；图幅重排后检查 viewBox。
- 子树哈希不包含祖先变换，CSS/defs 变化也可能影响许多未改对象；哈希相同不是像素相同证明。
- 原始文字已转路径时不能声称恢复了可编辑文字。若重建为文字，记录字体/内容推断和替换范围。
- 嵌入 raster 图像仍是 raster；如需科学结构矢量化，保留原图作为参考并逐对象核对，标注重建范围。

默认拒绝脚本、foreignObject、外部引用/样式、DTD/entities。遇到真实编辑器导出含这些内容时，
保留原文件并说明限制；可通过可用的矢量编辑器把**工作副本**转换为安全的自包含 SVG，
比较渲染、记录转换，再以该副本为补丁基线，交付中仍带上最初原件。
需要链接本地图片时先确认来源和相对路径，再将图片嵌入工作副本，并记录其哈希；不能静默丢失资产。

SVG 编辑不局限于该脚本。复杂编辑可用 XML/矢量工具完成，但同样需要源文件副本、
明确作用范围、变更清单和真实前后预览，不能用整图重绘来冒充保留原图。
