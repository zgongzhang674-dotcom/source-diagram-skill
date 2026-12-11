#!/usr/bin/env python3
"""Check actual final artifacts and the case's declared output contract."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

from common import digest, load_json, parse_svg, save_json, svg_ids


def check_result(case, result, root, require_review=True):
    errors, warnings = [], []
    expected = case.get("case_id")
    if not result.get("case_id"):
        errors.append("result.json must retain case_id")
    elif expected is not None and result["case_id"] != expected:
        errors.append("case_id differs from the original input")
    if expected is None:
        warnings.append("Input JSON has no case_id; verify the identifier against task.md")
    if not result.get("status"):
        errors.append("result.json must state an honest run status")
    contract = case.get("output_contract")
    contract_check = "not_machine_interpreted"
    if isinstance(contract, dict) and any(k in contract for k in ("$schema", "properties", "required", "type")):
        try:
            import jsonschema
            validator = jsonschema.validators.validator_for(contract)
            validator.check_schema(contract)
            for error in validator(contract).iter_errors(result):
                errors.append("Output contract: " + "/".join(str(p) for p in error.path) + ": " + error.message)
            contract_check = "json_schema_checked"
        except ImportError:
            warnings.append("jsonschema unavailable; validate the full declared contract manually")
        except Exception as exc:
            warnings.append("Contract could not be interpreted as JSON Schema: " + str(exc))
    elif isinstance(contract, list) and all(isinstance(k, str) for k in contract):
        for key in contract:
            if key not in result:
                errors.append("Missing original output field: " + key)
        contract_check = "field_list_checked"
    else:
        warnings.append("Read output_contract/task.md and retain all specified fields; no contract shape was guessed")
    artifacts = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.is_symlink() or path.name == "delivery-audit.json":
            continue
        record = {"path": str(path.relative_to(root)), "bytes": path.stat().st_size, "sha256": digest(path)}
        if not path.stat().st_size:
            errors.append("Empty artifact: " + record["path"])
        if path.suffix.lower() == ".svg":
            try:
                svg = parse_svg(path)
                ids = svg_ids(svg.getroot())
                texts = [e for e in svg.getroot().iter() if isinstance(e.tag, str)
                         and e.tag.split("}")[-1] in {"text", "tspan"}]
                record["svg"] = {"ids": len(ids), "text_elements": len(texts)}
                if not texts:
                    warnings.append(record["path"] + ": no editable text elements; explain outlined labels")
            except Exception as exc:
                errors.append(record["path"] + ": invalid SVG: " + str(exc))
        artifacts.append(record)
    # Only inspect declared artifact entries, not scientific source paths in /input.
    declared = result.get("artifacts", [])
    if isinstance(declared, dict):
        declared = list(declared.values())
    if isinstance(declared, list):
        for item in declared:
            path_value = item if isinstance(item, str) else item.get("path") if isinstance(item, dict) else None
            if path_value:
                path = Path(path_value)
                path = path if path.is_absolute() else root / path
                if not path.is_file():
                    errors.append("Declared artifact is missing: " + str(path_value))
    # Existing files can be stale even when the exports originally succeeded.
    export_records = []
    for checks_path in sorted(root.rglob("*checks.json")):
        try:
            checks = load_json(checks_path)
        except (ValueError, OSError):
            continue
        if not isinstance(checks, dict) or not isinstance(checks.get("exports"), dict):
            continue
        name = str(checks_path.relative_to(root))
        source = checks.get("source")
        if not source:
            warnings.append(name + ": source fingerprint absent; export freshness is unverified")
        elif not isinstance(source, dict) or not isinstance(source.get("path"), str) or not source.get("sha256"):
            errors.append(name + ": invalid editable source fingerprint")
        else:
            path = checks_path.parent / source["path"]
            if not path.is_file() or digest(path) != source.get("sha256"):
                errors.append(name + ": editable source changed after export; regenerate outputs")
        for kind, entry in checks["exports"].items():
            if not isinstance(entry, dict):
                errors.append(name + ": invalid " + kind + " export record")
                continue
            if entry.get("status") != "ok":
                if str(result.get("status", "")).lower() in {"complete", "completed", "success", "ok"}:
                    errors.append(name + ": completion claimed with unsuccessful " + kind + " export")
                continue
            path = checks_path.parent / str(entry.get("path", ""))
            if not path.is_file() or digest(path) != entry.get("sha256"):
                errors.append(name + ": " + kind + " is missing or differs from the verified export")
        export_records.append(name)
    if require_review:
        review_path = root / "review.json"
        if not review_path.is_file():
            errors.append("review.json missing: record source/relationship and actual rendered-preview inspection")
        else:
            review = load_json(review_path)
            if review.get("reviewer_type") not in {"agent", "human"}:
                errors.append("Review must identify agent or human; do not invent human approval")
            for key in ("source_relationship_review", "rendered_preview_review"):
                if review.get(key) not in {"passed", "partial", "failed", "unavailable"}:
                    errors.append(f"Review needs a concrete {key} status")
            if not isinstance(review.get("findings"), list) or not review["findings"]:
                errors.append("Review needs concise observed findings, not an empty approval")
            for preview in review.get("preview_files", []):
                if not (root / preview).is_file():
                    errors.append("Reviewed preview is missing: " + preview)
            if review.get("rendered_preview_review") == "passed" and not review.get("preview_files"):
                errors.append("A passed visual review must identify actual preview files")
            if str(result.get("status", "")).lower() in {"complete", "completed", "success", "ok"}:
                if review.get("source_relationship_review") != "passed" or review.get("rendered_preview_review") != "passed":
                    errors.append("Completion claimed while source or visual review is incomplete")
    return {"status": "passed" if not errors else "failed", "errors": errors, "warnings": warnings,
            "output_contract_check": contract_check, "export_records_checked": export_records, "artifacts": artifacts,
            "scope": "Mechanical delivery checks; recorded agent/human review is not independent benchmark evidence"}


def check_package(root):
    files, errors = [], []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            errors.append("Symlink is not allowed: " + str(path.relative_to(root)))
        elif path.is_file():
            size = path.stat().st_size
            files.append({"path": str(path.relative_to(root)), "bytes": size})
            try:
                path.read_text(encoding="utf-8")
            except UnicodeError:
                errors.append("Not UTF-8 text: " + str(path.relative_to(root)))
            if size > 500000:
                errors.append("File exceeds 500 KB: " + str(path.relative_to(root)))
    if len(files) > 50:
        errors.append("More than 50 text files")
    if sum(item["bytes"] for item in files) > 2000000:
        errors.append("Package exceeds 2 MB")
    skill = root / "SKILL.md"
    if not skill.is_file():
        errors.append("SKILL.md missing")
    else:
        text = skill.read_text(encoding="utf-8")
        if not text.startswith("---\n"):
            errors.append("SKILL.md must start with YAML frontmatter")
        front = text.split("---", 2)[1] if text.count("---") >= 2 else ""
        if not re.search(r"^name:\s*[a-z0-9-]+\s*$", front, re.M) or not re.search(r"^description:\s*\S", front, re.M):
            errors.append("Valid name and description frontmatter required")
    return {"status": "passed" if not errors else "failed", "errors": errors,
            "file_count": len(files), "total_bytes": sum(item["bytes"] for item in files), "files": files}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", help="Check the 50-file/500KB/2MB submission limits")
    parser.add_argument("--case")
    parser.add_argument("--result")
    parser.add_argument("--out")
    args = parser.parse_args()
    try:
        if args.package:
            result = check_package(Path(args.package))
        else:
            if not args.case or not args.result:
                parser.error("--case and --result are required for delivery checking")
            path = Path(args.result).resolve()
            result = check_result(load_json(args.case), load_json(path), path.parent)
        if args.out:
            save_json(args.out, result)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["status"] == "passed" else 2
    except Exception as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    sys.exit(main())
