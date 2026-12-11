#!/usr/bin/env python3
"""Inventory or inspect actual input files; extracted text is not a scientific answer."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys

from common import (digest, export_svg, parse_svg, pdf_module, probe, read_table,
                    run, save_json, source_text, svg_ids, svg_locations)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?")
    parser.add_argument("--out", default="source-inspection")
    parser.add_argument("--probe", action="store_true")
    parser.add_argument("--pages", default="1", help="Comma-separated 1-based PDF pages to render")
    parser.add_argument("--ocr", action="store_true", help="Request available Tesseract OCR on a raster; verify visually")
    args = parser.parse_args()
    if args.probe:
        print(json.dumps(probe(), indent=2))
        return 0
    if not args.source:
        parser.error("source or --probe is required")
    source = Path(args.source).resolve()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    record = {"source": str(source), "status": "partial", "limitations": []}
    try:
        if source.is_dir():
            files = [{"path": str(p.relative_to(source)), "bytes": p.stat().st_size,
                      "sha256": digest(p)} for p in sorted(source.rglob("*")) if p.is_file() and not p.is_symlink()]
            save_json(out / "inventory.json", {"root": str(source), "files": files,
                                              "note": "Inventory only; read the files before drawing"})
            print(json.dumps({"status": "ok", "files": len(files), "inventory": str(out / "inventory.json")}))
            return 0
        record.update(sha256=digest(source), bytes=source.stat().st_size)
        suffix = source.suffix.lower()
        if suffix == ".pdf":
            pages = source_text(source)
            record["page_count"] = len(pages)
            record["text_chars_by_page"] = [len(page.strip()) for page in pages]
            text = "\n\n".join(f"=== PAGE {i + 1} ===\n{page}" for i, page in enumerate(pages))
            (out / "source-text.txt").write_text(text, encoding="utf-8")
            selected = [int(s) for s in args.pages.split(",")]
            if any(p < 1 or p > len(pages) for p in selected):
                raise ValueError("Requested PDF page outside document")
            try:
                module = pdf_module()
                with module.open(source) as doc:
                    for index in selected:
                        doc[index - 1].get_pixmap(matrix=module.Matrix(1.5, 1.5)).save(out / f"page-{index}.png")
            except ImportError:
                if not shutil.which("pdftoppm"):
                    raise RuntimeError("PDF image rendering unavailable")
                for index in selected:
                    run(["pdftoppm", "-f", index, "-l", index, "-singlefile", "-r", 108,
                         "-png", source, out / f"page-{index}"])
            record["rendered_pages"] = selected
            if any(count < 20 for count in record["text_chars_by_page"]):
                record["limitations"].append("Some pages have little extractable text; inspect images and use OCR if needed")
        elif suffix == ".svg":
            tree = parse_svg(source)
            record["element_ids"] = list(svg_ids(tree.getroot()))
            record["elements"] = [{"selector": selector, "id": element.get("id"),
                                   "tag": element.tag, "text": (element.text or "")[:200]}
                                  for element, selector in svg_locations(tree.getroot()).items()]
            record["text"] = list(tree.getroot().itertext())
            record["preview"] = export_svg(source, out, 144, ("png",))
        elif suffix in (".csv", ".tsv"):
            columns, rows = read_table(source)
            record.update(columns=columns, data_rows=len(rows))
            save_json(out / "table-rows.json", [{"data_row": i + 1, "cells": row} for i, row in enumerate(rows)])
        elif suffix in (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp"):
            from PIL import Image
            with Image.open(source) as image:
                record.update(size_px=list(image.size), mode=image.mode, dpi=image.info.get("dpi"))
                image.convert("RGB").save(out / "source-preview.png")
            if args.ocr:
                if not shutil.which("tesseract"):
                    raise RuntimeError("Requested OCR is unavailable")
                record["ocr_text"] = run(["tesseract", source, "stdout"], timeout=120)
                record["limitations"].append("OCR text is uncertain; confirm names, digits, signs and units against the image")
        else:
            pages = source_text(source)
            numbered = "\n".join(f"{i + 1}: {line}" for i, line in enumerate(pages[0].splitlines()))
            (out / "source-lines.txt").write_text(numbered + "\n", encoding="utf-8")
        record["status"] = "inspected"
    except Exception as exc:
        record["error"] = str(exc)
        record["limitations"].append("Use other available native tools; do not invent the unread content")
    save_json(out / "source-index.json", record)
    print(json.dumps({"status": record["status"], "index": str(out / "source-index.json"),
                      "limitations": record["limitations"], "error": record.get("error")}, ensure_ascii=False))
    return 0 if record["status"] == "inspected" else 3


if __name__ == "__main__":
    sys.exit(main())
