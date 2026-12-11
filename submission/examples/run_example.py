#!/usr/bin/env python3
"""Run the synthetic example and an original-preserving edit; not an official case."""
import argparse
import copy
import json
from pathlib import Path
import sys

PACKAGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE / "scripts"))
from common import digest, load_json, save_json
from figure import main as build
from edit_svg import apply_patch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, help="Output outside this text-only skill package")
    args = parser.parse_args()
    out = Path(args.out).resolve()
    if out == PACKAGE or PACKAGE in out.parents:
        parser.error("Keep generated binary examples outside the submission package")
    out.mkdir(parents=True, exist_ok=True)
    example = PACKAGE / "examples"
    spec = load_json(example / "diagram.json")
    for source in spec["sources"]:
        source["path"] = str((example / source["path"]).resolve())
        source["sha256"] = digest(source["path"])
    save_json(out / "diagram.json", spec)
    save_json(out / "source-facts.json", {k: copy.deepcopy(spec[k]) for k in ("case_id", "sources", "evidence", "claims")})
    code = build(["build", "--spec", str(out / "diagram.json"), "--out", str(out / "generated"),
                  "--formats", "pdf,png,tiff,eps"])
    if code:
        return code
    svg = out / "generated" / "figure.svg"
    patch = {"case_id": "synthetic-edit-only", "expected_sha256": digest(svg),
             "sources": [spec["sources"][0]],
             "evidence": [{"id": "edit", "source": "text", "locator": {"kind": "lines", "start": 6},
                           "excerpt": 'change the displayed title from "Synthetic example" to "Edited synthetic example"'}],
             "operations": [{"op": "set_text", "target": "sdg-visible-title", "expected": "Synthetic example",
                             "text": "Edited synthetic example", "reason": "Synthetic source line 6 requests a title-only edit",
                             "evidence": ["edit"]}]}
    save_json(out / "patch.json", patch)
    result = apply_patch(svg, patch, out, out / "edited")
    print(json.dumps({"example_only": True, "build_and_edit": result,
                      "next": "Open generated and edited previews; record real source and visual review before completion"}))
    return 0 if result["status"] == "ok" else 3


if __name__ == "__main__":
    sys.exit(main())
