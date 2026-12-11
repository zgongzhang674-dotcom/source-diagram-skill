# 依赖、物理尺寸与真实导出

版本：Source Diagram 0.3.0，2026-12-12。标准库代码要求 Python 3.10+。
本地验证环境是 Ubuntu 24.04 / Python 3.12.3；这些版本不是对平台环境的假设。

先用 `inspect_source.py --probe` 发现真实能力，再选择已经可用的导出工具。
平台提供的 PDF/OCR/字体/渲染接口也可以直接使用，无须安装重复工具。

## 最小依赖与替代路线

| 需要的能力 | 优先实现 | 可用替代/失败处理 |
|---|---|---|
| SVG 源文件、哈希、表格与几何检查 | Python 标准库 + 随包的 Apache-2.0 geometry | 不依赖网络或模型 API |
| SVG → PDF/PNG | CairoSVG（本地测 2.9.1）+ 系统 Cairo | Inkscape 或 rsvg-convert；都没有则保留 SVG 并报告部分完成 |
| PDF 提取与渲染复核 | PyMuPDF（本地测 2.2.0，兼容 pymupdf/fitz 导入） | Poppler 的 pdftotext/pdftoppm；扫描内容需 OCR 后对照原页 |
| PNG 元数据与 TIFF | Pillow（本地测 13.0.0） | 可用平台图像工具；只标记真实检查过的项目 |
| EPS | Ghostscript（本地测 10.02.1）从实际 PDF 转换 | 缺失时只保留已成功导出的格式 |
| 字体与嵌入检查 | fontconfig fc-match、Poppler pdffonts | 记录替代字体/无法验证，检查实际字符 |
| JSON Schema output_contract | jsonschema（本地测 4.26.0） | 无库则按原约定人工逐字段检查，明确非机器校验 |

遇到 baseline-shift、textPath 或没有独立 x 坐标的连续 tspan，导出器优先选择
Inkscape / librsvg，再回退 CairoSVG 并报告限制。其原因是
[CairoSVG 的 SVG 支持说明](https://cairosvg.org/svg_support/) 明确列出了文字排版限制；
本地真实预览也发现上下标与混排偏移。切换后端后仍应看图，不能仅依赖属性存在。

普通 Linux 环境需要安装时，可在工作目录创建 venv；无安装权限时用已有平台能力，不运行 sudo 循环：

```bash
python -m venv /app/work/figure-venv
/app/work/figure-venv/bin/pip install -r "$SKILL_DIR/requirements.txt"
# 系统缺失库由环境管理者安装：libcairo2、poppler-utils、fontconfig。
# 可选：ghostscript、fonts-dejavu-core、fonts-noto-cjk、inkscape 或 librsvg2-bin。
```

`requirements.txt` 是用于复现的直接依赖版本，不包含二进制包/字体/模型。
已有功能正常的环境无需为了版本号升级。不同版本重新检查产物，不能把本地结论搬到运行时。

## 原生 SVG 的导出

```bash
python -B "$SKILL_DIR/scripts/export_figure.py" --source /app/output/figure.svg --out /app/output --dpi 300 --formats pdf,png,tiff,eps
```

脚本在实际导出后记录后端、文件大小/哈希、PNG/TIFF 像素尺寸与 DPI、PDF 页面尺寸、
可提取文字、PDF 字体嵌入和渲染预览。EPS 记录头与 BoundingBox；复杂透明度在 EPS
可能展平，SVG 始终保留为可编辑主文件。要求 EPS 时还应通过实际阅读器/Ghostscript 看预览。

SVG 内 mm/cm/in/pt/px 与 DPI 必须区分：未指定单位的 SVG 长度是 96 CSS px/in，
不是栅格 DPI。PNG 像素尺寸约为 mm / 25.4 × DPI。提高 PNG DPI 不能改变 PDF 物理尺寸。
纯 viewBox 输入会推定尺寸并记录，按任务校准后再最终导出。

## 不能自动宣称的合规性

默认是 RGB 工作流，**不宣称完成 CMYK/ICC 或某期刊的全部规范**。
任务有明确要求时使用实际颜色管理工具与给定 ICC，记录配置、转换和检查结果。
字体属性检查不覆盖全部 CSS 字形回退；嵌入字体也不证明每个希腊字母/汉字正确。
字体可替换但必须说明，使用 Noto CJK 等实际存在且允许使用的字体后检查渲染。
SVG 的 stroke-width 在画布 mm 坐标下也按 mm；按目标尺寸核对线宽、字号与比例。

仅检查文件存在无法证明可打开。`export-checks.json` 中 status=ok 指请求的导出完成，
不代表科学/视觉审阅完成；result.json 的状态还需满足实际原始任务。
该记录保存导出时的源文件路径/哈希和各导出件哈希；后续修改源 SVG 或换掉导出文件，
交付检查会报错。重新导出以更新真实记录，不手改检查报告让它通过。旧版本没有源文件
指纹的记录只能视作 freshness 未验证，需重新导出。
