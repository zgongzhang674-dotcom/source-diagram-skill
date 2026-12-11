#!/usr/bin/env python3
"""Apply evidence-linked edits by stable SVG id and verify untouched subtrees."""
from __future__ import annotations

import argparse
import copy
import json
import math
from pathlib import Path
import re
import shutil
import sys
import xml.etree.ElementTree as ET

from common import (SVG, XLINK, check_evidence, digest, export_svg, load_json,
                    parse_svg, save_json, semantic_hash, svg_ids, svg_locations)


def apply_patch(source, patch, patch_base, out, dpi=300):
    source, out = Path(source).resolve(), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    if source in {(out / "figure.svg").resolve(), (out / "original.svg").resolve()}:
        raise ValueError("Output directory must differ from the original SVG location")
    before_hash = digest(source)
    if not patch.get("expected_sha256") or patch["expected_sha256"].lower() != before_hash:
        raise ValueError("expected_sha256 must match the original SVG; inspect the source before editing")
    validation, _, evidence = check_evidence(patch, patch_base)
    if validation["errors"]:
        save_json(out / "validation.json", validation)
        raise ValueError("; ".join(validation["errors"]))
    if not patch.get("operations"):
        raise ValueError("Patch must contain explicit operations")
    tree = parse_svg(source)
    root = tree.getroot()
    before_ids = svg_ids(root)
    locations = svg_locations(root)
    before_nodes = list(root.iter())
    hashes = {node: semantic_hash(node) for node in before_nodes}
    labels = {node: node.get("id") or locations.get(node, "comment-or-pi-" + str(i))
              for i, node in enumerate(before_nodes)}
    allowed_objects, changes = set(), []
    for index, operation in enumerate(patch["operations"]):
        ids = svg_ids(root)
        target_id = operation.get("target")
        selector = operation.get("selector")
        if bool(target_id) == bool(selector):
            raise ValueError("Supply exactly one stable target id or a unique scoped XML selector")
        if selector:
            selected = root.findall(selector, {"svg": SVG})
            if len(selected) != 1:
                raise ValueError(f"Operation {index + 1}: selector matched {len(selected)} elements; exactly one required")
            target = selected[0]
            target_id = labels.get(target, selector)
        elif target_id in ids:
            target = ids[target_id]
        else:
            raise ValueError(f"Operation {index + 1}: target must identify one existing SVG element")
        refs = operation.get("evidence", [])
        if not refs or any(ref not in evidence for ref in refs):
            raise ValueError(f"Operation {index + 1}: valid evidence ids are required")
        if not operation.get("reason"):
            raise ValueError(f"Operation {index + 1}: explain the requested change")
        parents = {child: parent for parent in root.iter() for child in parent}
        allowed_objects.add(target)
        parent = parents.get(target)
        while parent is not None:
            allowed_objects.add(parent)
            parent = parents.get(parent)
        before = semantic_hash(target)
        action = operation.get("op")
        if action == "set_text":
            if list(target):
                raise ValueError("set_text cannot flatten child spans; target a leaf tspan or use replace_text")
            if "expected" in operation and (target.text or "") != operation["expected"]:
                raise ValueError("Existing text differs from expected; patch is stale")
            if not isinstance(operation.get("text"), str):
                raise ValueError("set_text requires a string")
            target.text = operation["text"]
        elif action in {"replace_text", "replace_text_map"}:
            if action == "replace_text":
                replacements = {operation.get("old", ""): operation.get("new")}
                expected = {operation.get("old", ""): operation.get("expected_count", 1)}
            else:
                replacements = operation.get("replacements", {})
                expected = operation.get("expected_counts", {})
            if (not isinstance(replacements, dict) or not replacements or
                any(not isinstance(k, str) or not k or not isinstance(v, str) for k, v in replacements.items())):
                raise ValueError("Text replacements require non-empty old strings and string values")
            if set(expected) != set(replacements):
                raise ValueError("Provide expected_counts for every replacement")
            slots = [(node, attr) for node in target.iter() for attr in ("text", "tail")
                     if attr != "tail" or node is not target]
            pattern = re.compile("|".join(re.escape(k) for k in sorted(replacements, key=len, reverse=True)))
            counts = {key: 0 for key in replacements}
            for node, attr in slots:
                for match in pattern.finditer(getattr(node, attr) or ""):
                    counts[match[0]] += 1
            if counts != expected:
                raise ValueError(f"Text replacement counts {counts} differ from expected {expected}")
            for node, attr in slots:
                value = getattr(node, attr)
                if value and pattern.search(value):
                    # One pass over original slots: safe for label swaps such as A <-> B.
                    setattr(node, attr, pattern.sub(lambda match: replacements[match[0]], value))
                    allowed_objects.add(node)
                    ancestor = parents.get(node)
                    while ancestor is not None:
                        allowed_objects.add(ancestor)
                        ancestor = parents.get(ancestor)
        elif action == "set_attribute":
            name = operation.get("name")
            if not isinstance(name, str) or not name or name == "id":
                raise ValueError("set_attribute requires a name; stable ids cannot be renamed")
            if name.startswith("xlink:"):
                name = f"{{{XLINK}}}" + name.split(":", 1)[1]
            if "expected" in operation and target.get(name) != operation["expected"]:
                raise ValueError("Existing attribute differs from expected; patch is stale")
            if operation.get("value") is None:
                target.attrib.pop(name, None)
            else:
                target.set(name, str(operation["value"]))
        elif action == "translate":
            dx, dy = operation.get("dx"), operation.get("dy")
            if any(not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) for v in (dx, dy)):
                raise ValueError("translate requires finite dx and dy in the original SVG user units")
            transform = target.get("transform", "")
            target.set("transform", f"translate({dx} {dy})" + (" " + transform if transform else ""))
        elif action == "remove":
            if target is root:
                raise ValueError("Cannot remove the SVG root")
            allowed_objects.update(target.iter())
            parents[target].remove(target)
        elif action == "append_svg":
            fragment = operation.get("svg", "")
            if not isinstance(fragment, str) or "<!" in fragment:
                raise ValueError("append_svg requires an SVG fragment without DTDs/declarations")
            wrapper = ET.fromstring(f'<svg xmlns="{SVG}">{fragment}</svg>')
            for child in wrapper:
                target.append(copy.deepcopy(child))
        else:
            raise ValueError(f"Unsupported edit operation: {action}")
        changes.append({"operation": index + 1, "op": action, "target": target_id,
                        "reason": operation["reason"], "evidence": refs,
                        "before_semantic_sha256": before,
                        "after_semantic_sha256": None if action == "remove" else semantic_hash(target)})
    after_ids = svg_ids(root)
    unexpected, unchanged, changed = [], [], []
    remaining = set(root.iter())
    for node in before_nodes:
        ident = labels[node]
        same = node in remaining and hashes[node] == semantic_hash(node)
        if same:
            unchanged.append(ident)
        else:
            changed.append(ident)
            if node not in allowed_objects:
                unexpected.append(ident)
    if unexpected:
        raise ValueError("Unexpected changes outside declared targets: " + ", ".join(unexpected))
    target = out / "figure.svg"
    temporary = out / "figure.validating.svg"
    tree.write(temporary, encoding="utf-8", xml_declaration=True)
    # Validate active/external content after edits too, before making it a final artifact.
    parse_svg(temporary)
    temporary.replace(target)
    original = out / "original.svg"
    shutil.copyfile(source, original)
    if digest(source) != before_hash:
        raise RuntimeError("Original SVG changed during editing")
    patch_copy = copy.deepcopy(patch)
    for item in patch_copy.get("sources", []):
        item["path"] = str((Path(patch_base) / item["path"]).resolve())
    save_json(out / "applied-patch.json", patch_copy)
    save_json(out / "changes.json", {
        "case_id": patch.get("case_id"), "source_sha256": before_hash,
        "source_preserved_byte_for_byte": digest(original) == before_hash,
        "output_sha256": digest(target), "operations": changes,
        "unchanged_subtree_ids": unchanged, "changed_subtree_ids": changed,
        "added_element_ids": sorted(set(after_ids) - set(before_ids)),
        "removed_element_ids": sorted(set(before_ids) - set(after_ids)),
        "unexpected_changes": unexpected,
        "preservation_scope": "All original element subtrees, including elements without ids, comments and processing instructions; attributes, text, children and tails. XML formatting may differ. Ancestor transforms and CSS can alter appearance without changing a descendant hash; compare real previews too",
        "scientific_review": "pending; hashes do not establish scientific correctness",
    })
    save_json(out / "provenance.json", validation)
    exports = export_svg(target, out, dpi, ("pdf", "png"))
    save_json(out / "export-checks.json", exports)
    # A real before preview helps spot unintended visual changes.
    before_exports = export_svg(original, out, dpi, ("png",))
    save_json(out / "original-preview-checks.json", before_exports)
    return {"status": exports["status"], "unchanged_elements": len(unchanged),
            "changed_elements": changed, "scientific_review": "pending", "visual_review": "pending"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--patch", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--dpi", type=int, default=300)
    args = parser.parse_args()
    try:
        patch_path = Path(args.patch).resolve()
        result = apply_patch(args.source, load_json(patch_path), patch_path.parent, args.out, args.dpi)
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result["status"] == "ok" else 3
    except Exception as exc:
        save_json(Path(args.out) / "failure.json", {
            "status": "failed", "error": str(exc),
            "note": "Do not use a partial edit as a completed result",
        })
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    sys.exit(main())
