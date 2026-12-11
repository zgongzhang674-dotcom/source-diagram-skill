"""Shared I/O, source evidence, SVG validation and export utilities.

Core operations use the Python standard library. Renderers are discovered at run
time; an unavailable capability is reported rather than fabricated.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import io
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
INK = "http://www.inkscape.org/namespaces/inkscape"
XLINK = "http://www.w3.org/1999/xlink"
ET.register_namespace("", SVG)
ET.register_namespace("inkscape", INK)
ET.register_namespace("xlink", XLINK)


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def save_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def run(args, timeout=60):
    process = subprocess.run([str(a) for a in args], capture_output=True,
                             text=True, timeout=timeout)
    if process.returncode:
        raise RuntimeError((process.stderr or process.stdout or "command failed")[-3000:])
    return process.stdout


def available_module(name):
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def probe():
    return {
        "python_modules": {name: available_module(name) for name in
                           ("cairosvg", "pymupdf", "fitz", "PIL", "jsonschema", "lxml")},
        "commands": {name: shutil.which(name) for name in
                     ("inkscape", "rsvg-convert", "pdftotext", "pdftoppm",
                      "pdffonts", "pdfinfo", "fc-match", "gs", "tesseract")},
        "core": "Python 3.10+ standard library; external renderers are optional capabilities",
    }


def pdf_module():
    try:
        import pymupdf
        return pymupdf
    except ImportError:
        import fitz
        return fitz


def source_text(path):
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        try:
            module = pdf_module()
            with module.open(path) as doc:
                return [page.get_text() for page in doc]
        except ImportError:
            if not shutil.which("pdftotext"):
                raise RuntimeError("PDF text extraction unavailable; inspect a rendered PDF/OCR before citing it")
            pages = run(["pdftotext", "-layout", path, "-"]).split("\f")
            return pages[:-1] if pages and not pages[-1].strip() else pages
    return [path.read_text(encoding="utf-8-sig")]


def read_table(path, delimiter=None):
    path = Path(path)
    delimiter = delimiter or ("\t" if path.suffix.lower() == ".tsv" else ",")
    reader = csv.DictReader(io.StringIO(path.read_text(encoding="utf-8-sig")), delimiter=delimiter)
    if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
        raise ValueError("Table needs unique column names")
    rows = list(reader)
    if any(None in row or any(v is None for v in row.values()) for row in rows):
        raise ValueError("Ragged table rows; do not guess missing columns")
    return reader.fieldnames, rows


def normalized(text):
    return " ".join(str(text).split())


def check_evidence(spec, base):
    """Check file versions and location/excerpt consistency, not scientific entailment."""
    errors, warnings, source_records, evidence_records = [], [], [], []
    sources, evidence = {}, {}
    base = Path(base)
    for item in spec.get("sources", []):
        sid = item.get("id")
        if not sid or sid in sources:
            errors.append(f"Missing/duplicate source id: {sid!r}")
            continue
        source = dict(item)
        source["resolved_path"] = str((base / str(item.get("path", ""))).resolve())
        sources[sid] = source
        path = Path(source["resolved_path"])
        if not path.is_file():
            errors.append(f"Source {sid}: file is missing")
            continue
        observed = digest(path)
        if item.get("sha256") and item["sha256"].lower() != observed:
            errors.append(f"Source {sid}: SHA256 differs from the pinned input")
        if not item.get("sha256"):
            warnings.append(f"Source {sid}: no expected hash; current hash recorded, prior version unverified")
        source["observed_sha256"] = observed
        source["bytes"] = path.stat().st_size
        source_records.append(source)
    for item in spec.get("evidence", []):
        eid, sid = item.get("id"), item.get("source")
        if not eid or eid in evidence:
            errors.append(f"Missing/duplicate evidence id: {eid!r}")
            continue
        evidence[eid] = item
        record = dict(item, locator_check="not_checked", scientific_entailment="requires_agent_review")
        evidence_records.append(record)
        if sid not in sources or "observed_sha256" not in sources[sid]:
            errors.append(f"Evidence {eid}: unknown/unreadable source {sid!r}")
            continue
        path = Path(sources[sid]["resolved_path"])
        locator = item.get("locator", {})
        kind = locator.get("kind")
        try:
            if kind == "lines":
                pages = source_text(path)
                if path.suffix.lower() == ".pdf":
                    raise ValueError("PDF evidence needs a page locator, not unqualified lines")
                lines = pages[0].splitlines()
                start, end = int(locator["start"]), int(locator.get("end", locator["start"]))
                if not 1 <= start <= end <= len(lines):
                    raise ValueError("line range outside source")
                passage = "\n".join(lines[start - 1:end])
            elif kind == "page":
                pages = source_text(path)
                page = int(locator["page"])
                if path.suffix.lower() != ".pdf" or not 1 <= page <= len(pages):
                    raise ValueError("PDF page outside source")
                passage = pages[page - 1]
            elif kind == "table":
                columns, rows = read_table(path, locator.get("delimiter"))
                row_number, column = int(locator["row"]), locator["column"]
                if not 1 <= row_number <= len(rows) or column not in columns:
                    raise ValueError("table locator outside source (row 1 is first data row)")
                passage = rows[row_number - 1][column]
            elif kind == "svg_id":
                tree = parse_svg(path)
                matches = [e for e in tree.iter() if e.get("id") == locator.get("id")]
                if len(matches) != 1:
                    raise ValueError("SVG locator does not identify exactly one element")
                passage = " ".join(matches[0].itertext())
                if not passage.strip() and not item.get("excerpt"):
                    record["locator_check"] = "element_exists_visual_review_required"
                    warnings.append(f"Evidence {eid}: SVG geometry requires visual review")
                    continue
            elif kind == "visual":
                if not locator.get("region") or not item.get("observation"):
                    raise ValueError("visual evidence needs a region and an observed description")
                record["locator_check"] = "file_exists_visual_review_required"
                warnings.append(f"Evidence {eid}: visual observation is not machine-verified")
                continue
            else:
                raise ValueError("use lines, page, table, svg_id or visual locator")
            excerpt = item.get("excerpt")
            if not isinstance(excerpt, str) or not excerpt.strip():
                raise ValueError("text evidence needs a short non-empty excerpt")
            if normalized(excerpt) not in normalized(passage):
                raise ValueError("excerpt not found at the stated locator")
            record["locator_check"] = "matched"
        except (OSError, ValueError, KeyError, UnicodeError, RuntimeError, ImportError) as exc:
            errors.append(f"Evidence {eid}: {exc}")
    return {"errors": errors, "warnings": warnings, "sources": source_records,
            "evidence": evidence_records}, sources, evidence


def parse_svg(path):
    data = Path(path).read_bytes()
    if re.search(br"<!\s*(DOCTYPE|ENTITY)", data, re.I):
        raise ValueError("SVG DTD/entities are unsupported")
    for _, (prefix, uri) in ET.iterparse(io.BytesIO(data), events=("start-ns",)):
        if prefix not in ("xml", "xmlns") and not re.fullmatch(r"ns\d+", prefix):
            ET.register_namespace(prefix, uri)
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True, insert_pis=True))
    tree = ET.ElementTree(ET.fromstring(data, parser=parser))
    root = tree.getroot()
    if root.tag != f"{{{SVG}}}svg":
        raise ValueError("Input is not an SVG document")
    for element in root.iter():
        if not isinstance(element.tag, str):
            continue
        if element.tag.split("}")[-1] in ("script", "foreignObject"):
            raise ValueError("Active SVG content is unsupported")
        for key, value in element.attrib.items():
            if key.lower().split("}")[-1].startswith("on"):
                raise ValueError("SVG event handlers are unsupported")
            if key.split("}")[-1] == "href" and value and not value.startswith(("#", "data:image/")):
                raise ValueError("External SVG references must be localized before rendering")
        style = element.get("style", "")
        if element.tag.split("}")[-1] == "style":
            style += " ".join(element.itertext())
        if re.search(r"(?:@import|url\(\s*['\"]?(?:https?:|file:|//))", style, re.I):
            raise ValueError("External SVG styles are unsupported")
    return tree


def svg_ids(root):
    ids = {}
    for element in root.iter():
        ident = element.get("id")
        if ident:
            if ident in ids:
                raise ValueError(f"Duplicate SVG id: {ident}")
            ids[ident] = element
    return ids


def semantic_hash(element):
    def value(e):
        tag = "#comment" if e.tag is ET.Comment else "#pi" if e.tag is ET.ProcessingInstruction else str(e.tag)
        return [tag, sorted(e.attrib.items()), e.text or "", e.tail or "",
                [value(c) for c in e]]
    return hashlib.sha256(json.dumps(value(element), ensure_ascii=False,
                                    separators=(",", ":")).encode()).hexdigest()


def svg_locations(root):
    """Stable, namespace-aware selectors for elements with or without ids."""
    locations = {root: "."}
    def walk(parent):
        counts = {}
        for child in parent:
            if not isinstance(child.tag, str):
                continue
            counts[child.tag] = counts.get(child.tag, 0) + 1
            locations[child] = locations[parent] + "/" + child.tag + f"[{counts[child.tag]}]"
            walk(child)
    walk(root)
    return locations


def svg_size_mm(root):
    def length(value):
        match = re.fullmatch(r"\s*([0-9]+(?:\.[0-9]*)?|\.[0-9]+)\s*(mm|cm|in|pt|pc|px)?\s*", value or "")
        if not match:
            return None
        factors = {"mm": 1, "cm": 10, "in": 25.4, "pt": 25.4 / 72,
                   "pc": 25.4 / 6, "px": 25.4 / 96, None: 25.4 / 96}
        return float(match[1]) * factors[match[2]]
    width, height = length(root.get("width")), length(root.get("height"))
    provenance = "declared SVG lengths; unitless/px lengths use 96 CSS pixels per inch"
    if width is None or height is None:
        values = [float(v) for v in re.split(r"[,\s]+", root.get("viewBox", "").strip()) if v]
        if len(values) != 4 or values[2] <= 0 or values[3] <= 0:
            raise ValueError("SVG needs explicit dimensions or a positive viewBox")
        if width is not None:
            height = width * values[3] / values[2]
        elif height is not None:
            width = height * values[2] / values[3]
        else:
            width, height = values[2] * 25.4 / 96, values[3] * 25.4 / 96
        provenance = "inferred from viewBox/aspect ratio; confirm physical size against the task"
    if width <= 0 or height <= 0:
        raise ValueError("SVG physical dimensions must be positive")
    return width, height, provenance


def export_svg(svg_path, out_dir, dpi=300, formats=("pdf", "png")):
    """Export through installed backends; preserve successful outputs and diagnostics."""
    svg_path, out_dir = Path(svg_path), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    source_hash = digest(svg_path)
    source_path = svg_path.resolve()
    source_ref = str(source_path.relative_to(out_dir.resolve())) if source_path.is_relative_to(out_dir.resolve()) else str(source_path)
    svg_root = parse_svg(svg_path).getroot()
    width_mm, height_mm, size_provenance = svg_size_mm(svg_root)
    expected_px = [round(width_mm / 25.4 * dpi), round(height_mm / 25.4 * dpi)]
    if min(expected_px) < 1 or expected_px[0] * expected_px[1] > 100_000_000:
        raise ValueError("Requested raster dimensions are empty or exceed 100 megapixels; choose a suitable target")
    if not 36 <= dpi <= 2400:
        raise ValueError("DPI must be between 36 and 2400")
    result = {"requested_dpi": dpi, "requested_formats": list(formats),
              "source": {"path": source_ref, "sha256": source_hash}, "exports": {}, "checks": {},
              "expected_size_mm": [width_mm, height_mm], "expected_size_px": expected_px,
              "size_basis": size_provenance, "limitations": [], "visual_review": "pending"}
    families = sorted({e.get("font-family") for e in svg_root.iter() if e.get("font-family")})
    result["checks"]["font_discovery"] = {"requested_attributes": families,
                                         "scope": "SVG attributes only; inspect CSS, spans and rendered glyphs separately"}
    if shutil.which("fc-match"):
        result["checks"]["font_discovery"]["resolved"] = {
            family: run(["fc-match", "--format=%{family}\n", family], timeout=10).strip()
            for family in families[:20]}
    else:
        result["limitations"].append("fontconfig unavailable: font substitutions not inspected")
    cairo = None
    if available_module("cairosvg"):
        import cairosvg as cairo
    svg_text = svg_path.read_text(encoding="utf-8-sig")
    rich_text = ("baseline-shift" in svg_text or "textPath" in svg_text or
                 any(e.tag == f"{{{SVG}}}tspan" and e.get("x") is None for e in svg_root.iter()))
    result["checks"]["renderer_selection"] = {"complex_text_detected": rich_text,
        "preference": "Inkscape, librsvg, CairoSVG" if rich_text else "CairoSVG, Inkscape, librsvg",
        "reason": "CairoSVG does not fully support baseline-shift/complex text layout" if rich_text else "Simple explicit-position text"}
    needed = set(formats)
    if needed & {"tiff", "eps"}:
        needed.update({"png" if "tiff" in needed else "pdf"})
    # EPS is produced from the PDF; TIFF from the same raster as PNG.
    if "eps" in needed:
        needed.add("pdf")
    for extension in ("pdf", "png", "tiff", "eps"):
        if extension not in needed:
            continue
        target = out_dir / (svg_path.stem + "." + extension)
        errors, backend = [], None
        if extension in ("pdf", "png"):
            candidates = []
            if cairo:
                candidates.append(("CairoSVG", lambda e=extension, t=target:
                                   getattr(cairo, "svg2" + e)(
                                       url=str(svg_path), write_to=str(t), dpi=96,
                                       **({"output_width": expected_px[0], "output_height": expected_px[1]}
                                          if e == "png" else {}))))
            if shutil.which("inkscape"):
                candidates.append(("Inkscape", lambda e=extension, t=target:
                                   run(["inkscape", svg_path, "--export-type=" + e,
                                        "--export-filename=" + str(t), "--export-dpi=" + str(dpi)])))
            if shutil.which("rsvg-convert"):
                candidates.append(("librsvg", lambda e=extension, t=target:
                                   run(["rsvg-convert", "--format", e, "--dpi-x", 96,
                                        "--dpi-y", 96, "--output", t,
                                        *(["--width", expected_px[0], "--height", expected_px[1]] if e == "png" else []),
                                        svg_path])))
            if rich_text:
                order = {"Inkscape": 0, "librsvg": 1, "CairoSVG": 2}
                candidates.sort(key=lambda pair: order[pair[0]])
            for name, action in candidates:
                try:
                    action()
                    if target.is_file() and target.stat().st_size:
                        backend = name
                        break
                except Exception as exc:
                    errors.append(f"{name}: {exc}")
        else:
            try:
                if extension == "tiff":
                    if result["exports"].get("png", {}).get("status") != "ok":
                        raise RuntimeError("Current PNG export failed; refusing to reuse an older raster")
                    from PIL import Image
                    with Image.open(out_dir / (svg_path.stem + ".png")) as image:
                        image.convert("RGB").save(target, compression="tiff_lzw", dpi=(dpi, dpi))
                    backend = "Pillow"
                elif shutil.which("gs"):
                    if result["exports"].get("pdf", {}).get("status") != "ok":
                        raise RuntimeError("Current PDF export failed; refusing to reuse an older PDF")
                    run(["gs", "-q", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=eps2write",
                         "-sOutputFile=" + str(target), out_dir / (svg_path.stem + ".pdf")])
                    backend = "Ghostscript"
            except Exception as exc:
                errors.append(str(exc))
        entry = {"status": "ok" if backend else "failed", "backend": backend, "errors": errors}
        if backend:
            entry.update(path=target.name, bytes=target.stat().st_size, sha256=digest(target))
            if rich_text and backend == "CairoSVG":
                result["limitations"].append(f"{extension}: complex text rendered with CairoSVG fallback; inspect baselines/anchors or use Inkscape/librsvg")
        else:
            entry["reason"] = "No working installed exporter"
        result["exports"][extension] = entry
        if backend and extension == "tiff":
            from PIL import Image
            with Image.open(target) as image:
                image.load()
                result["checks"]["tiff"] = {"readable": True, "size_px": list(image.size),
                    "mode": image.mode, "dpi": [float(v) for v in image.info.get("dpi", [])],
                    "matches_expected_dimensions": list(image.size) == expected_px}
        if backend and extension == "eps":
            head = target.read_text(encoding="latin-1")[:8000]
            box = re.search(r"^%%BoundingBox:\s+([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)", head, re.M)
            result["checks"]["eps"] = {"postscript_header": head.startswith("%!PS-Adobe"),
                "bounding_box_points": [float(n) for n in box.groups()] if box else None,
                "note": "EPS may outline or flatten elements; the SVG remains the editable master"}
    png = out_dir / (svg_path.stem + ".png")
    if result["exports"].get("png", {}).get("status") == "ok":
        try:
            from PIL import Image
            with Image.open(png) as image:
                image.load()
                # Save physical DPI metadata; flatten transparency only for RGB TIFF.
                image.save(png, dpi=(dpi, dpi))
                result["checks"]["png"] = {"readable": True, "size_px": list(image.size),
                                          "mode": image.mode, "dpi_metadata": dpi,
                                          "matches_expected_dimensions": list(image.size) == expected_px}
            result["exports"]["png"].update(bytes=png.stat().st_size, sha256=digest(png))
        except ImportError:
            result["limitations"].append("Pillow absent: PNG dimensions/DPI metadata not verified")
    pdf = out_dir / (svg_path.stem + ".pdf")
    if result["exports"].get("pdf", {}).get("status") == "ok":
        try:
            module = pdf_module()
            with module.open(pdf) as doc:
                extracted = "\n".join(page.get_text() for page in doc)
                sizes = [[round(p.rect.width * 25.4 / 72, 4),
                          round(p.rect.height * 25.4 / 72, 4)] for p in doc]
                for index, page in enumerate(doc):
                    page.get_pixmap(matrix=module.Matrix(2, 2)).save(
                        out_dir / f"{svg_path.stem}-pdf-preview-{index + 1}.png")
            (out_dir / f"{svg_path.stem}-pdf-text.txt").write_text(extracted, encoding="utf-8")
            result["checks"]["pdf"] = {"readable": True, "pages": len(sizes),
                                      "page_sizes_mm": sizes, "text_extractable": bool(extracted.strip()),
                                      "matches_expected_dimensions": len(sizes) == 1 and
                                      abs(sizes[0][0] - width_mm) < .15 and abs(sizes[0][1] - height_mm) < .15}
        except ImportError:
            if shutil.which("pdftoppm"):
                try:
                    run(["pdftoppm", "-r", "144", "-png", pdf,
                         out_dir / (svg_path.stem + "-pdf-preview")])
                    result["checks"]["pdf_preview"] = "rendered_with_poppler"
                except Exception as exc:
                    result["limitations"].append("PDF preview failed: " + str(exc))
            else:
                result["limitations"].append("No PDF renderer: preview not verified")
        except Exception as exc:
            result["limitations"].append("PDF inspection failed: " + str(exc))
        if shutil.which("pdffonts"):
            try:
                report = run(["pdffonts", pdf])
                (out_dir / f"{svg_path.stem}-pdffonts.txt").write_text(report, encoding="utf-8")
                font_rows = [line.split() for line in report.splitlines()[2:] if line.strip()]
                result["checks"]["fonts"] = {
                    "count": len(font_rows),
                    "all_embedded": all(len(row) >= 5 and row[-5] == "yes" for row in font_rows)
                                    if font_rows else None,
                    "note": "No font rows can mean outlined text; that is not proof of editable text",
                }
            except Exception as exc:
                result["limitations"].append("Font inspection failed: " + str(exc))
        else:
            result["limitations"].append("pdffonts absent: font embedding not verified")
    result["checks"]["color"] = {
        "mode": "SVG/RGB workflow",
        "icc_profile_verified": False,
        "note": "No CMYK/ICC or journal-specific compliance is claimed without a separate target-specific check",
    }
    failures = [name for name, check in result["checks"].items()
                if isinstance(check, dict) and check.get("matches_expected_dimensions") is False]
    if failures:
        result["limitations"].append("Actual export size mismatch: " + ", ".join(failures))
    result["status"] = "ok" if not failures and all(result["exports"].get(f, {}).get("status") == "ok"
                                                   for f in formats) else "partial"
    if digest(svg_path) != source_hash:
        result["status"] = "partial"
        result["limitations"].append("SVG changed during export; regenerate all outputs from the final source")
    return result
