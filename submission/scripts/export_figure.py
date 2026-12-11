#!/usr/bin/env python3
"""Export and inspect an existing editable SVG without redrawing it."""
import argparse
import json
from pathlib import Path
import sys
from common import export_svg, save_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--dpi", type=int, default=300)
    parser.add_argument("--formats", default="pdf,png")
    args = parser.parse_args()
    try:
        formats = tuple(args.formats.split(","))
        if not formats or any(f not in {"pdf", "png", "tiff", "eps"} for f in formats):
            raise ValueError("Supported exports: pdf,png,tiff,eps")
        result = export_svg(args.source, args.out, args.dpi, formats)
        save_json(Path(args.out) / "export-checks.json", result)
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result["status"] == "ok" else 3
    except Exception as exc:
        save_json(Path(args.out) / "export-checks.json", {"status": "failed", "error": str(exc)})
        print(json.dumps({"status": "failed", "error": str(exc)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
