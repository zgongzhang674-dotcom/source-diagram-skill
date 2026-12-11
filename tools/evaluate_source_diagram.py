#!/usr/bin/env python3
"""Local synthetic checks and controlled component comparison, NOT a platform benchmark."""
from __future__ import annotations
import copy
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time
import traceback
from unittest.mock import patch
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "submission"
OUT = ROOT / ".setup" / "evaluation"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(PACKAGE / "scripts"))
import common
import figure
import edit_svg
import audit
from PIL import Image, ImageChops, ImageDraw

results, comparison = [], []


def test(name, action):
    started = time.perf_counter()
    try:
        detail = action()
        results.append({"name": name, "status": "passed", "seconds": round(time.perf_counter() - started, 4), "detail": detail})
        print("PASS " + name, flush=True)
    except Exception as exc:
        results.append({"name": name, "status": "failed", "seconds": round(time.perf_counter() - started, 4), "error": str(exc), "traceback": traceback.format_exc()})
        print("FAIL " + name + ": " + str(exc), flush=True)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def rejects(action, text=None):
    try:
        action()
    except (ValueError, RuntimeError) as exc:
        require(text is None or text in str(exc), "Unexpected rejection: " + str(exc))
        return str(exc)
    raise AssertionError("Invalid input was accepted")


def example():
    value = common.load_json(PACKAGE / "examples/diagram.json")
    for source in value["sources"]:
        source["path"] = str(PACKAGE / "examples" / source["path"])
        source["sha256"] = common.digest(source["path"])
    return value


def checked(value):
    return figure.validate(value, OUT)


def expect_error(value, phrase):
    _, report = checked(value)
    require(any(phrase in error for error in report["errors"]), str(report["errors"]))
    return report["errors"]


def build_to(value, directory, formats=("pdf", "png")):
    directory.mkdir(parents=True, exist_ok=True)
    resolved, report = checked(value)
    require(not report["errors"], str(report["errors"]))
    figure.write_svg(resolved, report, directory / "figure.svg")
    common.save_json(directory / "validation.json", report)
    common.save_json(directory / "diagram.json", value)
    exports = common.export_svg(directory / "figure.svg", directory, value["canvas"]["dpi"], formats)
    common.save_json(directory / "export-checks.json", exports)
    require(exports["status"] == "ok", str(exports))
    return resolved, exports


def source_checks():
    value = example()
    _, report = checked(value)
    require(not report["errors"], str(report["errors"]))
    require(not report["warnings"], str(report["warnings"]))
    require(report["scientific_review"].startswith("pending"), "Mechanical checks must not certify scientific entailment")
    value["sources"][0]["sha256"] = "0" * 64
    expect_error(value, "pinned input")
    value = example()
    value["sources"][0]["path"] = str(OUT / "missing-source.txt")
    expect_error(value, "missing")
    value = example()
    value["evidence"][0]["excerpt"] = "invented molecule not in source"
    expect_error(value, "excerpt not found")
    return "Valid source accepted; missing source, stale version and nonexistent excerpt rejected"


def claims_checks():
    value = example()
    value["edges"][0]["source"] = "entity-b"
    expect_error(value, "source disagrees")
    value = example()
    value["edges"][1]["relation"] = "activation"
    expect_error(value, "relation disagrees")
    value = example()
    value["nodes"][0]["group"] = "compartment-ii"
    expect_error(value, "source containment claim")
    value = example()
    value["claims"][3]["predicate"] = "inhibition"
    _, report = checked(value)
    require(not report["errors"], "Control condition should remain mechanically well formed")
    require(report["scientific_review"].startswith("pending"), "False scientific-certification claim")
    return {"caught": ["edge reversal", "inhibition changed to activation", "containment drift"],
            "explicit_blind_spot": "A scientifically wrong source claim can still pass mechanical checks; source review is mandatory"}


def data_refresh():
    value = example()
    table = OUT / "updated-data.csv"
    table.write_text("id,category,value,unit\ncontrol,control,12,µM\ntreated,treated,30.50,µM\n", encoding="utf-8")
    value["sources"][1]["path"] = str(table)
    expect_error(value, "pinned input")
    value["sources"][1]["sha256"] = common.digest(table)
    expect_error(value, "excerpt not found")
    value["evidence"][4]["excerpt"] = "30.50"
    resolved, exports = build_to(value, OUT / "updated-data")
    label = next(n["display_label"] for n in resolved["nodes"] if n["id"] == "treated")
    require(label.endswith("30.50 µM"), label)
    text = " ".join(common.parse_svg(OUT / "updated-data/figure.svg").getroot().itertext())
    require("30.50 µM" in text and "24 µM" not in text, "Display did not track the current table")
    value["categories"][0]["id"] = "unexpected"
    expect_error(value, "category absent from legend")
    return {"new_value": label, "precision_and_unit_preserved": True, "dimensions_mm": exports["expected_size_mm"]}


def geometry_ablation():
    cases = {}
    value = example()
    value["edges"][0].update(label="edge label", label_x=28, label_y=31)
    cases["edge_label_over_node"] = value
    value = example()
    value["edges"][0].update(label="Clipped edge label", label_x=1, label_y=22)
    cases["edge_label_outside_canvas"] = value
    value = example()
    value["edges"][1]["via"] = [[95, 32], [95, 32]]
    cases["duplicate_route_waypoint"] = value
    value = example()
    value.update(title="Synthetic crossing geometry", groups=[], categories=[], notes=[])
    value["nodes"] = [
        {"id": "a", "label": "A", "x": 15, "y": 22, "w": 30, "h": 14, "evidence": ["relations"]},
        {"id": "b", "label": "B", "x": 125, "y": 22, "w": 30, "h": 14, "evidence": ["relations"]},
        {"id": "c", "label": "C", "x": 15, "y": 62, "w": 30, "h": 14, "evidence": ["relations"]},
        {"id": "d", "label": "D", "x": 125, "y": 62, "w": 30, "h": 14, "evidence": ["relations"]}]
    # Geometry-only fixture; names/links are not biological claims.
    value["claims"] = [
        {"id": "c1", "subject": "a", "predicate": "flow", "object": "d", "evidence": ["relations"]},
        {"id": "c2", "subject": "c", "predicate": "flow", "object": "b", "evidence": ["relations"]}]
    value["edges"] = [{"id": "cross1", "claim": "c1"}, {"id": "cross2", "claim": "c2"}]
    cases["ambiguous_same_color_crossing"] = value
    for name, value in cases.items():
        timing, decisions = {}, {}
        for condition in ("without_reused_geometry", "with_reused_geometry"):
            elapsed, decisions[condition] = [], []
            for _ in range(3):
                start = time.perf_counter()
                if condition == "without_reused_geometry":
                    with patch.object(figure, "geometry_review", return_value={"errors": [], "warnings": []}):
                        _, report = checked(value)
                else:
                    _, report = checked(value)
                elapsed.append(time.perf_counter() - start)
                decisions[condition].append(bool(report["errors"]))
            timing[condition] = statistics.median(elapsed)
        require(not any(decisions["without_reused_geometry"]), name + " was already blocked before the component")
        require(all(decisions["with_reused_geometry"]), name + " not consistently detected")
        comparison.append({"fixture": name, "repeats": 3, "rejected": decisions, "median_seconds": timing})
    return {"fixtures": len(cases), "scope": "Controlled deterministic-component ablation, not full PaperViz/AutoIllustrate/Agent comparison"}


def multilingual_and_physical_units():
    output = OUT / "multilingual"
    output.mkdir(exist_ok=True)
    svg = output / "figure.svg"
    svg.write_text('''<svg xmlns="http://www.w3.org/2000/svg" width="400" height="240" viewBox="0 0 400 240" font-family="Noto Sans CJK SC">
<defs><marker id="arrow" markerWidth="10" markerHeight="8" refX="10" refY="4" orient="auto"><path d="M0 0 L10 4 L0 8 Z" fill="#385568"/></marker></defs>
<rect width="400" height="240" fill="white"/>
<g id="title"><text x="20" y="30" font-size="18">中文示例 · α / β</text></g>
<g id="entities"><rect x="20" y="65" width="140" height="75" rx="8" fill="#E6F0F4"/><rect x="240" y="65" width="140" height="75" rx="8" fill="#BFDFD4"/>
<text x="90" y="110" text-anchor="middle" font-size="18">输入 A<tspan font-size="12" baseline-shift="sub">2</tspan></text>
<text x="310" y="110" text-anchor="middle" font-size="18">输出 B</text></g>
<path d="M160 102.5 L240 102.5" marker-end="url(#arrow)" fill="none" stroke="#385568" stroke-width="2"/>
<text x="20" y="200" font-size="15">Synthetic only · 12 µM · −5 °C</text>
</svg>''', encoding="utf-8")
    result = common.export_svg(svg, output, 300, ("pdf", "png"))
    common.save_json(output / "export-checks.json", result)
    require(result["status"] == "ok", str(result))
    require(result["expected_size_px"] == [1250, 750], str(result["expected_size_px"]))
    require(result["checks"]["pdf"]["matches_expected_dimensions"], str(result))
    text = (output / "figure-pdf-text.txt").read_text(encoding="utf-8")
    require("中文示例" in text and "输入" in text and "12" in text, text)
    return {"pdf_mm": result["checks"]["pdf"]["page_sizes_mm"], "png_px": result["expected_size_px"], "fonts": result["checks"].get("fonts")}


def original_svg():
    source = OUT / "original-edit-input.svg"
    source.write_text('''<?xml version="1.0" encoding="utf-8"?>
<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="100mm" height="60mm" viewBox="0 0 400 240" font-family="DejaVu Sans">
<!-- A preserved scientific source fixture -->
<defs><clipPath id="clip"><rect x="20" y="55" width="360" height="170"/></clipPath><circle id="dot" r="8" fill="#D5A55B"/></defs>
<rect width="400" height="240" fill="white"/>
<text id="title" x="20" y="30" font-size="18">Original panel</text>
<g id="panel" clip-path="url(#clip)"><rect x="20" y="65" width="140" height="85" fill="#E6F0F4"/><rect x="240" y="65" width="140" height="85" fill="#BFDFD4"/>
<g id="labels" font-size="18"><text id="s1" x="75" y="112">S1</text><text id="s2" x="295" y="112">S2</text></g>
<path id="relation" d="M160 105 H237 M237 95 V115" stroke="#385568" stroke-width="2" fill="none"/>
<text x="30" y="192" font-size="18">D<tspan font-size="12" baseline-shift="sub">2</tspan><tspan> + E</tspan></text>
<g id="ornament" transform="translate(300 190)"><use xlink:href="#dot" x="0" y="0"/><use xlink:href="#dot" x="25" y="0"/></g>
</g></svg>''', encoding="utf-8")
    request = OUT / "edit-request.txt"
    request.write_text("Synthetic editing request only. Rename Original panel to Updated panel. Swap S1 and S2 labels. Preserve all other objects.\n", encoding="utf-8")
    patch_spec = {"case_id": "synthetic-edit-evaluation", "expected_sha256": common.digest(source),
        "sources": [{"id": "request", "path": str(request), "sha256": common.digest(request)}],
        "evidence": [{"id": "instruction", "source": "request", "locator": {"kind": "lines", "start": 1}, "excerpt": "Rename Original panel to Updated panel. Swap S1 and S2 labels."}],
        "operations": [
            {"op": "set_text", "target": "title", "expected": "Original panel", "text": "Updated panel", "reason": "Requested title correction", "evidence": ["instruction"]},
            {"op": "replace_text_map", "target": "labels", "replacements": {"S1": "S2", "S2": "S1"},
             "expected_counts": {"S1": 1, "S2": 1}, "reason": "Requested label swap without sequential replacement corruption", "evidence": ["instruction"]}]}
    return source, patch_spec


def original_preserving_edit():
    source, spec = original_svg()
    before = common.digest(source)
    output = OUT / "edited-original"
    result = edit_svg.apply_patch(source, spec, OUT, output, dpi=150)
    common.save_json(output / "patch.json", spec)
    require(result["status"] == "ok", str(result))
    require(common.digest(source) == before == common.digest(output / "original.svg"), "Original bytes changed")
    ids = common.svg_ids(common.parse_svg(output / "figure.svg").getroot())
    require(ids["s1"].text == "S2" and ids["s2"].text == "S1", "Swap was corrupted")
    original_root = common.parse_svg(source).getroot()
    revised_root = common.parse_svg(output / "figure.svg").getroot()
    before_sub = original_root.find(".//{*}text[@x='30']")
    after_sub = revised_root.find(".//{*}text[@x='30']")
    require(common.semantic_hash(before_sub) == common.semantic_hash(after_sub), "Idless subscript spans were changed")
    with Image.open(output / "original.png") as a, Image.open(output / "figure.png") as b:
        delta = ImageChops.difference(a.convert("RGB"), b.convert("RGB"))
        mask = Image.new("L", a.size, 255)
        draw = ImageDraw.Draw(mask)
        for x0, y0, x1, y1 in [(10, 5, 300, 38), (70, 90, 110, 120), (290, 90, 330, 120)]:
            draw.rectangle((x0 / 400 * a.width, y0 / 240 * a.height, x1 / 400 * a.width, y1 / 240 * a.height), fill=0)
        unchanged_delta = Image.composite(delta, Image.new("RGB", a.size), mask)
        require(unchanged_delta.getbbox() is None, "Pixels outside the requested title/labels changed")
        require(delta.getbbox() is not None, "Requested edits had no visible effect")
        unchanged_delta.save(output / "outside-edit-difference.png")
    return {"byte_preserved": True, "label_swap_correct": True, "idless_subscripts_preserved": True, "pixels_outside_requested_regions_unchanged": True}


def edit_rejections_and_selector():
    source, spec = original_svg()
    original_hash = common.digest(source)
    stale = copy.deepcopy(spec)
    stale["expected_sha256"] = "0" * 64
    rejects(lambda: edit_svg.apply_patch(source, stale, OUT, OUT / "reject-stale"), "expected_sha256")
    ambiguous = copy.deepcopy(spec)
    ambiguous["operations"] = [{"op": "set_text", "selector": ".//svg:text", "text": "Bad", "reason": "Synthetic negative check", "evidence": ["instruction"]}]
    rejects(lambda: edit_svg.apply_patch(source, ambiguous, OUT, OUT / "reject-ambiguous"), "exactly one")
    nested = copy.deepcopy(spec)
    nested["operations"] = [{"op": "set_text", "selector": ".//svg:text[@x='30']", "text": "Bad", "reason": "Synthetic negative check", "evidence": ["instruction"]}]
    rejects(lambda: edit_svg.apply_patch(source, nested, OUT, OUT / "reject-flatten"), "flatten")
    idless = copy.deepcopy(spec)
    idless["operations"] = [{"op": "set_attribute", "selector": ".//svg:text[@x='30']/svg:tspan[1]", "name": "fill", "value": "#385568", "reason": "Synthetic selector test", "evidence": ["instruction"]}]
    result = edit_svg.apply_patch(source, idless, OUT, OUT / "idless-selector", dpi=72)
    require(result["status"] == "ok", str(result))
    require(common.digest(source) == original_hash, "A failed edit changed its source")
    # Input/output collision check uses the same filenames as the CLI.
    collision_dir = OUT / "self-overwrite"
    collision_dir.mkdir(exist_ok=True)
    colliding = collision_dir / "figure.svg"
    colliding.write_bytes(source.read_bytes())
    rejects(lambda: edit_svg.apply_patch(colliding, spec, OUT, collision_dir), "must differ")
    require(common.digest(colliding) == original_hash, "Self-overwrite protection ran too late")
    return "Stale, ambiguous and span-flattening edits rejected; unique idless selector works; originals remain intact"


def unavailable_exports():
    output = OUT / "missing-backends"
    output.mkdir(exist_ok=True)
    svg = OUT / "multilingual/figure.svg"
    (output / "figure.png").write_bytes(b"stale fake png")
    (output / "figure.pdf").write_bytes(b"stale fake pdf")
    with patch.object(common, "available_module", return_value=False), patch.object(common.shutil, "which", return_value=None):
        result = common.export_svg(svg, output, 300, ("pdf", "png", "tiff", "eps"))
    require(result["status"] == "partial", str(result))
    require(all(r["status"] == "failed" for r in result["exports"].values()), str(result))
    common.save_json(output / "export-checks.json", result)
    return "Unavailable backends reported partial; older PNG/PDF not reused for TIFF/EPS"


def schema_and_honest_completion():
    output = OUT / "contract"
    output.mkdir(exist_ok=True)
    case = {"case_id": "contract-test", "output_contract": {"type": "object", "required": ["case_id", "status", "original_field"], "properties": {"original_field": {"type": "string"}}}}
    result = {"case_id": "contract-test", "status": "partial"}
    report = audit.check_result(case, result, output, require_review=False)
    require(any("original_field" in e for e in report["errors"]), str(report))
    result["original_field"] = "actual partial result"
    report = audit.check_result(case, result, output, require_review=False)
    require(not report["errors"], str(report))
    common.save_json(output / "review.json", {"reviewer_type": "agent", "source_relationship_review": "unavailable",
        "rendered_preview_review": "unavailable", "preview_files": [], "findings": ["Synthetic negative test: reviews have not been performed."]})
    result["status"] = "completed"
    report = audit.check_result(case, result, output)
    require(any("Completion claimed" in e for e in report["errors"]), str(report))
    return "Original contract fields enforced; completion rejected when actual review unavailable"


def package_and_upstream():
    report = audit.check_package(PACKAGE)
    require(report["status"] == "passed", str(report))
    original_hash = "d6ef28fd60e1e28e0769e105598537ba181984cce8b7f15d8be065608b875916"
    require(common.digest(PACKAGE / "scripts/vendor/panel_geometry.py") == original_hash, "Vendored code differs from pinned upstream")
    return {"files": report["file_count"], "bytes": report["total_bytes"], "unmodified_upstream_hash": original_hash}


def repeated_builds():
    digests, elapsed = [], []
    value = example()
    for repeat in range(3):
        start = time.perf_counter()
        _, exports = build_to(value, OUT / f"repeat-{repeat+1}", ("pdf", "png", "tiff", "eps"))
        elapsed.append(time.perf_counter() - start)
        digests.append(common.digest(OUT / f"repeat-{repeat+1}/figure.svg"))
        require(exports["checks"]["fonts"]["all_embedded"], "Fonts were not embedded")
    require(len(set(digests)) == 1, "Identical inputs produced different editable SVGs")
    return {"repeats": 3, "svg_identical": True, "seconds": elapsed,
            "median_seconds": statistics.median(elapsed), "formats": ["SVG", "PDF", "PNG", "TIFF", "EPS"]}


def af_glyphs_and_eps_preview():
    value = example()
    types = ("positive_influence", "negative_influence", "unknown_influence", "necessary_stimulation")
    text = "Synthetic symbol exercise only.\n" + "\n".join(f"A{i+1} has {kind} on B{i+1}." for i, kind in enumerate(types)) + "\n"
    source = OUT / "af-source.txt"
    source.write_text(text, encoding="utf-8")
    value.update(case_id="synthetic-af-glyphs", title="Synthetic influence symbols", groups=[], categories=[], notes=[])
    value["canvas"]["height_mm"] = 145
    value["legend"] = {"x": 8, "y": 121}
    value["sources"] = [{"id": "text", "path": str(source), "sha256": common.digest(source)}]
    value["nodes"], value["edges"], value["claims"], value["evidence"] = [], [], [], []
    for i, kind in enumerate(types):
        evidence_id = "e" + str(i)
        value["evidence"].append({"id": evidence_id, "source": "text", "locator": {"kind": "lines", "start": i+2}, "excerpt": f"A{i+1} has {kind} on B{i+1}."})
        for prefix, x in (("a", 20), ("b", 125)):
            value["nodes"].append({"id": prefix + str(i), "label": prefix.upper() + str(i+1), "x": x, "y": 18+i*24, "w": 35, "h": 16, "evidence": [evidence_id]})
        value["claims"].append({"id": "c" + str(i), "subject": "a" + str(i), "predicate": kind, "object": "b" + str(i), "evidence": [evidence_id]})
        value["edges"].append({"id": "edge" + str(i), "claim": "c" + str(i)})
    _, report = build_to(value, OUT / "af-glyphs", ("pdf", "png", "eps"))
    ids = common.svg_ids(common.parse_svg(OUT / "af-glyphs/figure.svg").getroot())
    for i, kind in enumerate(types):
        marker = "inhibition" if kind == "negative_influence" else kind
        require(ids["edge" + str(i)].get("marker-end") == f"url(#sdg-{marker})", kind)
    common.run(["gs", "-q", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-dEPSCrop", "-sDEVICE=pngalpha", "-r144",
                "-sOutputFile=" + str(OUT / "af-glyphs/eps-preview.png"), OUT / "af-glyphs/figure.eps"])
    require((OUT / "af-glyphs/eps-preview.png").stat().st_size > 0, "EPS not rendered")
    return {"types": list(types), "eps_actually_rendered": True, "full_sbgn_conformance": "not_claimed"}


for name, action in [
    ("source_versions_and_evidence", source_checks),
    ("scientific_claim_binding_and_boundary", claims_checks),
    ("exact_table_refresh_and_legend", data_refresh),
    ("controlled_geometry_component_comparison", geometry_ablation),
    ("chinese_greek_units_and_css_pixel_size", multilingual_and_physical_units),
    ("original_preservation_and_simultaneous_label_swap", original_preserving_edit),
    ("unsafe_edits_rejected_and_idless_selector", edit_rejections_and_selector),
    ("honest_missing_backend_fallback", unavailable_exports),
    ("original_contract_and_review_gate", schema_and_honest_completion),
    ("text_package_limits_and_upstream_integrity", package_and_upstream),
    ("three_repeated_actual_exports", repeated_builds),
    ("four_af_arc_glyphs_and_real_eps_render", af_glyphs_and_eps_preview),
]:
    test(name, action)

report = {"scope": "Synthetic local evaluation; no official cases, no external-model run, no claimed platform score",
    "results": results, "component_comparison": comparison,
    "passed": sum(r["status"] == "passed" for r in results), "failed": sum(r["status"] == "failed" for r in results),
    "visual_review": "pending actual image inspection; not automatically passed by this script"}
common.save_json(OUT / "evaluation.json", report)
print(json.dumps({k: report[k] for k in ("passed", "failed", "visual_review")}))
sys.exit(1 if report["failed"] else 0)
