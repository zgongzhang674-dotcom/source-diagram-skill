#!/usr/bin/env python3
"""Build a source-linked, layered SVG from an agent-authored JSON specification."""
from __future__ import annotations

import argparse
import copy
import json
import math
from pathlib import Path
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET

from common import (INK, SVG, check_evidence, digest, export_svg, load_json, normalized,
                    read_table, save_json)
from vendor import panel_geometry as geometry

RELATIONS = {"activation", "inhibition", "flow", "sequence", "transport",
             "conversion", "association", "binding", "bidirectional", "unknown",
             "positive_influence", "negative_influence", "unknown_influence", "necessary_stimulation"}
SHAPES = {"rect", "ellipse", "diamond"}
COLORS = re.compile(r"^#[0-9A-Fa-f]{6}$")


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def text_width(text, pt):
    # Conservative layout estimate. The real PDF/PNG must still be inspected.
    units = sum(1.0 if unicodedata.east_asian_width(c) in "WF" else
                0.35 if c in " il.,:;!'|" else 0.67 for c in str(text))
    return units * pt * 25.4 / 72


def wrap_text(text, width, pt):
    lines = []
    for paragraph in str(text).split("\n"):
        line = ""
        # Keep Latin/scientific words intact; CJK permits character boundaries.
        # An overlong token remains intact and is rejected by layout validation.
        tokens = re.findall(r"[\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af]|[^\s\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af]+|[^\S\n]+", paragraph)
        for token in tokens:
            if token.isspace():
                line += token if line else ""
                continue
            if line.strip() and text_width(line + token, pt) > width:
                lines.append(line.rstrip())
                line = token
            else:
                line += token
        lines.append(line.rstrip())
    return lines or [""]


def intersects(a, b, pad=0):
    return (a["x"] < b["x"] + b["w"] + pad and a["x"] + a["w"] + pad > b["x"]
            and a["y"] < b["y"] + b["h"] + pad and a["y"] + a["h"] + pad > b["y"])


def segment_hits_box(p, q, box, margin=0.6):
    # Liang-Barsky line clipping against a slightly expanded node rectangle.
    xmin, xmax = box["x"] - margin, box["x"] + box["w"] + margin
    ymin, ymax = box["y"] - margin, box["y"] + box["h"] + margin
    dx, dy, lo, hi = q[0] - p[0], q[1] - p[1], 0.0, 1.0
    for denominator, numerator in ((-dx, p[0] - xmin), (dx, xmax - p[0]),
                                   (-dy, p[1] - ymin), (dy, ymax - p[1])):
        if abs(denominator) < 1e-10:
            if numerator < 0:
                return False
        else:
            ratio = numerator / denominator
            if denominator < 0:
                lo = max(lo, ratio)
            else:
                hi = min(hi, ratio)
            if lo > hi:
                return False
    return True


def center(node):
    return (node["x"] + node["w"] / 2, node["y"] + node["h"] / 2)


def port(node, toward, gap=0):
    cx, cy = center(node)
    dx, dy = toward[0] - cx, toward[1] - cy
    if abs(dx) + abs(dy) < 1e-10:
        raise ValueError("Coincident edge endpoints need different node positions")
    rx, ry = node["w"] / 2, node["h"] / 2
    if node.get("shape") == "ellipse":
        factor = 1 / math.sqrt((dx / rx) ** 2 + (dy / ry) ** 2)
    elif node.get("shape") == "diamond":
        factor = 1 / (abs(dx / rx) + abs(dy / ry))
    else:
        factor = min(rx / abs(dx) if dx else float("inf"),
                     ry / abs(dy) if dy else float("inf"))
    length = math.hypot(dx, dy)
    return [cx + factor * dx + dx / length * gap, cy + factor * dy + dy / length * gap]


def route(edge, nodes):
    source, target = nodes[edge["source"]], nodes[edge["target"]]
    # A T-bar placed exactly on the target border is visually indistinguishable
    # from that border. Keep a deliberate physical gap for inhibitory endpoints.
    gap = 1.2 if edge["relation"] in {"inhibition", "negative_influence"} else 0
    if edge.get("via"):
        points = [list(p) for p in edge["via"]]
        return [port(source, points[0]), *points, port(target, points[-1], gap)]
    return [port(source, center(target)), port(target, center(source), gap)]


def edge_caption(edge):
    caption = edge.get("label", edge["relation"] if edge["relation"] in {"binding", "unknown"} else "")
    points = edge["_route"]
    mid = points[len(points) // 2] if len(points) > 2 else [
        (points[0][0] + points[1][0]) / 2, (points[0][1] + points[1][1]) / 2]
    return caption, edge.get("label_x", mid[0]), edge.get("label_y", mid[1] - 2)


def geometry_review(spec, nodes, legend_boxes):
    """Adapt the unmodified AutoIllustrate library to this mm-based scene.

    Upstream's draw.io px thresholds are not silently applied to scientific mm.
    Explicit physical thresholds: 0.5 mm separation, 2 mm route segments,
    0.3 mm endpoint tolerance, plus the deliberate 1.2 mm inhibition bar gap.
    All crossings and approximations are reported.
    """
    g = geometry
    canvas, pt = spec["canvas"], spec["canvas"]["font_pt"]
    elements = [g.Rect(n["id"], n["x"], n["y"], n["w"], n["h"]) for n in nodes.values()]
    # Containers intentionally enclose children; only their headings are leaf rectangles.
    for item in spec.get("groups", []):
        h = (pt - .5) * 25.4 / 72
        elements.append(g.Rect(item["id"] + "-heading", item["x"] + 2, item["y"] + 4 - h,
                               text_width(item.get("label", item["id"]), pt - .5), h))
    paths = [g.EdgePath(e["id"], "#385568", [tuple(p) for p in e["_route"]])
             for e in spec.get("edges", []) if "_route" in e]
    for e in spec.get("edges", []):
        if "_route" not in e:
            continue
        label, x, y = edge_caption(e)
        if label:
            width, height = text_width(label, pt - 1), (pt - 1) * 25.4 / 72
            elements.append(g.Rect(e["id"] + "-label", x - width / 2, y - height, width, height * 1.2))
    elements += [g.Rect("legend-" + str(i), b["x"], b["y"], b["w"], b["h"])
                 for i, b in enumerate(legend_boxes)]
    for i, note in enumerate(spec.get("notes", [])):
        height = note.get("font_pt", pt - 1) * 25.4 / 72
        elements.append(g.Rect("note-" + str(i), note["x"], note["y"] - height,
                               text_width(note["text"], note.get("font_pt", pt - 1)), height * 1.2))
    if spec.get("title"):
        height = (pt + 1) * 25.4 / 72
        elements.append(g.Rect("visible-title", 6, 6 - height, text_width(spec["title"], pt + 1), height * 1.2))
    errors = g.check_collisions(elements, .5, canvas["width_mm"], canvas["height_mm"])
    # Consecutive duplicate points and needless collinear bends remain errors.
    orthogonal_errors, warnings = g.check_orthogonal_waypoints(paths)
    errors += orthogonal_errors + g.check_short_segments(paths, 2)
    errors += g.check_path_crossings(paths)
    rectangular_nodes = [n for n in nodes.values() if n.get("shape") == "rect"]
    boxes = [g.Rect(n["id"], n["x"], n["y"], n["w"], n["h"]) for n in rectangular_nodes]
    rect_ids = {n["id"] for n in rectangular_nodes}
    rect_paths = [p for p in paths if any(e["id"] == p.name and e["source"] in rect_ids
                                        and e["target"] in rect_ids for e in spec.get("edges", []))]
    for path in rect_paths:
        inhibitory = any(e["id"] == path.name and e["relation"] in {"inhibition", "negative_influence"}
                         for e in spec.get("edges", []))
        warnings += g.check_edge_endpoints_on_elements([path], boxes, 1.5 if inhibitory else .3)
    warnings += g.check_endpoint_grazes_element(rect_paths, boxes, .3)
    warnings += g.check_page_fill(elements, paths, canvas["width_mm"], canvas["height_mm"])
    warnings += g.check_corner_deadzones(elements, paths, canvas["width_mm"], canvas["height_mm"])
    return {"engine": "AutoIllustrate/panel_geometry.py", "upstream_commit": "af1c9a43b8cbcf430089882b8f2b0f05ba25b217",
            "units": "mm", "thresholds": {"margin": .5, "min_segment": 2, "endpoint_tolerance": .3},
            "inhibition_bar_gap_mm": 1.2,
            "errors": errors, "warnings": warnings, "path_crossings": g.find_path_crossings(paths),
            "scope": "AABB text estimates and polyline geometry; requires actual rendered inspection. Curved-node endpoint AABB check skipped."}


def validate(spec, base):
    spec = copy.deepcopy(spec)
    report, sources, evidence = check_evidence(spec, base)
    errors, warnings = report["errors"], report["warnings"]
    # The agent first checks source facts, then binds the drawing to that ledger.
    # This detects transcription/direction drift, not mistakes in the ledger itself.
    claims = {}
    for claim in spec.get("claims", []):
        ident = claim.get("id")
        if not ident or ident in claims:
            errors.append("Source claim ids must be present and unique")
            continue
        claims[ident] = claim
        if claim.get("predicate") not in RELATIONS | {"contains"} or not claim.get("subject") or not claim.get("object"):
            errors.append(f"Claim {ident}: subject, typed predicate and object are required")
        refs = claim.get("evidence", [])
        if not refs or any(ref not in evidence for ref in refs):
            errors.append(f"Claim {ident}: valid source evidence is required")
        if claim.get("certainty", "supported") not in {"supported", "inferred", "uncertain", "conflicted"}:
            errors.append(f"Claim {ident}: unrecognized certainty")
        conditions = claim.get("conditions", [])
        if not isinstance(conditions, list) or any(not isinstance(c, str) or not c.strip() for c in conditions):
            errors.append(f"Claim {ident}: conditions must be non-empty source strings")
    for edge in spec.get("edges", []):
        claim = claims.get(edge.get("claim"))
        if not claim or claim.get("predicate") == "contains":
            errors.append(f"Edge {edge.get('id')}: bind to a checked relation claim")
            continue
        for field, key in (("source", "subject"), ("target", "object"), ("relation", "predicate")):
            if field in edge and edge[field] != claim[key]:
                errors.append(f"Edge {edge.get('id')}: {field} disagrees with source claim {claim['id']}")
            edge[field] = claim[key]
        edge.setdefault("evidence", list(claim.get("evidence", [])))
        certainty = claim.get("certainty", "supported")
        if "certainty" in edge and edge["certainty"] != certainty:
            errors.append(f"Edge {edge.get('id')}: certainty disagrees with source claim {claim['id']}")
        edge["certainty"] = certainty
    report["claims"] = list(claims.values())
    if not spec.get("case_id"):
        errors.append("case_id is required")
    canvas = spec.setdefault("canvas", {})
    for key, default in (("width_mm", 180), ("height_mm", 100), ("font_pt", 9), ("dpi", 300)):
        canvas.setdefault(key, default)
        if not number(canvas[key]) or canvas[key] <= 0:
            errors.append(f"canvas.{key} must be positive and finite")
    canvas.setdefault("font_family", "DejaVu Sans")
    if errors:
        return spec, report
    if canvas["font_pt"] < 6:
        warnings.append("Body text below 6 pt: verify target-size readability")
    if not 36 <= canvas["dpi"] <= 2400:
        errors.append("DPI must be between 36 and 2400")
    objects = [*spec.get("nodes", []), *spec.get("groups", []), *spec.get("edges", [])]
    all_ids = set()
    for item in objects:
        ident = item.get("id", "")
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]*", str(ident)) or ident.startswith("sdg-"):
            errors.append(f"Invalid/reserved element id: {ident!r}")
        if ident in all_ids:
            errors.append(f"Duplicate element id: {ident}")
        all_ids.add(ident)
        refs = item.get("evidence", [])
        if not isinstance(refs, list) or not refs:
            errors.append(f"{ident}: provide evidence ids for the scientific element")
        elif any(ref not in evidence for ref in refs):
            errors.append(f"{ident}: unknown evidence reference")
        certainty = item.get("certainty", "supported")
        if certainty not in {"supported", "inferred", "uncertain", "conflicted"}:
            errors.append(f"{ident}: unrecognized certainty")
        if certainty != "supported":
            warnings.append(f"{ident}: {certainty}; display and report this uncertainty")
        if certainty == "conflicted" and item in spec.get("edges", []) and item.get("relation") != "unknown":
            errors.append(f"{ident}: resolve conflicting evidence or use an explicitly unknown relationship")
    nodes = {n["id"]: n for n in spec.get("nodes", []) if n.get("id")}
    groups = {g["id"]: g for g in spec.get("groups", []) if g.get("id")}
    if not nodes:
        errors.append("At least one node is required")
    categories = {c["id"]: c for c in spec.get("categories", []) if c.get("id")}
    if len(categories) != len(spec.get("categories", [])):
        errors.append("Category ids must be present and unique")
    for cid, category in categories.items():
        if not category.get("label") or not COLORS.fullmatch(category.get("color", "")):
            errors.append(f"Category {cid}: label and #RRGGBB color required")
        if category.get("shape", "rect") not in SHAPES:
            errors.append(f"Category {cid}: unsupported shape")
    mappings = []
    for ident, node in nodes.items():
        if not node.get("label"):
            errors.append(f"{ident}: non-empty label required")
        if not all(number(node.get(k)) for k in ("x", "y", "w", "h")):
            errors.append(f"{ident}: explicit finite x/y/w/h in millimeters required")
            continue
        if node["w"] <= 0 or node["h"] <= 0:
            errors.append(f"{ident}: dimensions must be positive")
        node.setdefault("shape", "rect")
        if node.get("group") and node["group"] not in groups:
            errors.append(f"{ident}: unknown group")
        if node["shape"] not in SHAPES:
            errors.append(f"{ident}: shape must be rect, ellipse or diamond")
        binding = node.get("data")
        if binding:
            try:
                sid = binding["source"]
                source = sources[sid]
                columns, rows = read_table(source["resolved_path"], binding.get("delimiter"))
                key_col = binding["key_column"]
                if key_col not in columns:
                    raise ValueError("unknown key column")
                selected = [(i + 1, row) for i, row in enumerate(rows)
                            if row[key_col] == str(binding["key"])]
                if len(selected) != 1:
                    raise ValueError("data key must match exactly one row")
                row_number, row = selected[0]
                value_col, unit_col = binding["value_column"], binding.get("unit_column")
                value = row[value_col]
                unit = row[unit_col] if unit_col else binding.get("unit", "")
                if not value.strip():
                    raise ValueError("empty source value")
                if binding.get("category_column"):
                    node["category"] = row[binding["category_column"]]
                # Keep the source string exactly; no statistical or numeric transformation.
                node["display_label"] = node["label"] + "\n" + value + (" " + unit if unit else "")
                mappings.append({"element": ident, "source": sid, "row": row_number,
                                 "key_column": key_col, "key": str(binding["key"]),
                                 "value_column": value_col, "source_value": value,
                                 "display_value": value, "unit": unit,
                                 "category": node.get("category"),
                                 "source_sha256": source.get("observed_sha256")})
            except (KeyError, ValueError, OSError) as exc:
                errors.append(f"{ident}: invalid data binding: {exc}")
        if node.get("category"):
            if node["category"] not in categories:
                errors.append(f"{ident}: category absent from legend")
            else:
                category = categories[node["category"]]
                if node.get("color") and node["color"].lower() != category["color"].lower():
                    errors.append(f"{ident}: color conflicts with its category legend")
                node["color"] = category["color"]
                node["shape"] = category.get("shape", node["shape"])
        node.setdefault("color", "#E6F0F4")
        if not COLORS.fullmatch(node["color"]):
            errors.append(f"{ident}: color must use #RRGGBB")
        if not (0 <= node["x"] and 0 <= node["y"] and
                node["x"] + node["w"] <= canvas["width_mm"] and
                node["y"] + node["h"] <= canvas["height_mm"]):
            errors.append(f"{ident}: node extends outside the canvas")
        font_pt = node.get("font_pt", canvas["font_pt"])
        if not number(font_pt) or font_pt <= 0:
            errors.append(f"{ident}: invalid font size")
            continue
        lines = wrap_text(node.get("display_label", node["label"]), max(1, node["w"] - 4), font_pt)
        if any(text_width(line, font_pt) > max(1, node["w"] - 4) for line in lines):
            errors.append(f"{ident}: unbroken label token exceeds node width; enlarge the node or use an approved shorter label")
        if len(lines) * font_pt * 25.4 / 72 * 1.2 > node["h"] - 3:
            errors.append(f"{ident}: text likely overflows; increase node dimensions or shorten/wrap labels")
        node["_lines"] = lines
    used_categories = {n["category"] for n in nodes.values() if n.get("category")}
    if used_categories != set(categories):
        errors.append(f"Legend categories differ from visible nodes: unused={sorted(set(categories)-used_categories)}")
    for ident, group in groups.items():
        if group.get("parent") and group["parent"] not in groups:
            errors.append(f"{ident}: unknown parent group")
        chain, parent = {ident}, group.get("parent")
        while parent in groups:
            if parent in chain:
                errors.append(f"{ident}: group containment cycle")
                break
            chain.add(parent)
            parent = groups[parent].get("parent")
        if not all(number(group.get(k)) for k in ("x", "y", "w", "h")):
            errors.append(f"{ident}: explicit finite x/y/w/h required for a compartment")
        elif group["w"] <= 0 or group["h"] <= 0:
            errors.append(f"{ident}: invalid compartment dimensions")
        elif not (0 <= group["x"] and 0 <= group["y"] and
                  group["x"] + group["w"] <= canvas["width_mm"] and
                  group["y"] + group["h"] <= canvas["height_mm"]):
            errors.append(f"{ident}: compartment extends outside canvas")
    for index, note in enumerate(spec.get("notes", [])):
        note_claims = note.get("claims", [])
        if not isinstance(note_claims, list) or any(c not in claims for c in note_claims):
            errors.append(f"Note {index+1}: claims must reference known source claim ids")
        if note_claims and note.get("presentation_only"):
            errors.append(f"Note {index+1}: a claim condition is scientific, not presentation-only")
        if not note.get("presentation_only"):
            refs = note.get("evidence", [])
            if not refs or any(ref not in evidence for ref in refs):
                errors.append(f"Note {index+1}: scientific annotations need evidence; only editorial notes may set presentation_only")
        if not all(number(note.get(k)) for k in ("x", "y")) or not isinstance(note.get("text"), str):
            errors.append(f"Note {index+1}: text and finite x/y required")
        else:
            pt = note.get("font_pt", canvas["font_pt"] - 1)
            if not number(pt) or pt <= 0:
                errors.append(f"Note {index+1}: invalid font size")
            elif (note["x"] < 0 or note["y"] < pt * 25.4 / 72 or
                  note["x"] + text_width(note["text"], pt) > canvas["width_mm"] or note["y"] > canvas["height_mm"]):
                errors.append(f"Note {index+1}: annotation may exceed canvas")
    if spec.get("title") and text_width(spec["title"], canvas["font_pt"] + 1) > canvas["width_mm"] - 12:
        errors.append("Title may overflow; shorten it or increase canvas width")
    if errors:
        report["data_mappings"] = mappings
        return spec, report
    for item in [*nodes.values(), *groups.values()]:
        parent = groups.get(item.get("group") or item.get("parent"))
        if parent and not any(c.get("predicate") == "contains" and c.get("subject") == parent["id"]
                              and c.get("object") == item["id"] for c in claims.values()):
            errors.append(f"{item['id']}: parent assignment needs a source containment claim")
        if parent and not (item["x"] >= parent["x"] + 1 and item["y"] >= parent["y"] + 5 and
                           item["x"] + item["w"] <= parent["x"] + parent["w"] - 1 and
                           item["y"] + item["h"] <= parent["y"] + parent["h"] - 1):
            errors.append(f"{item['id']}: outside parent bounds or overlapping its heading")
    omitted = spec.get("omitted_claims", {})
    if not isinstance(omitted, dict):
        errors.append("omitted_claims must map source claim ids to explicit reasons")
        omitted = {}
    if any(c not in claims or not isinstance(reason, str) or not reason.strip() for c, reason in omitted.items()):
        errors.append("Omitted claims require known ids and non-empty reasons")
    rendered = {edge.get("claim") for edge in spec.get("edges", [])}
    for claim in claims.values():
        if claim.get("predicate") == "contains":
            child = nodes.get(claim["object"], groups.get(claim["object"], {}))
            if claim["subject"] not in groups or (child.get("group") or child.get("parent")) != claim["subject"]:
                if claim['id'] not in omitted:
                    errors.append(f"Claim {claim['id']}: containment differs from the scene hierarchy")
            else:
                rendered.add(claim['id'])
        if claim['id'] not in omitted:
            visible = [edge.get('label', '') for edge in spec.get('edges', []) if edge.get('claim') == claim['id']]
            visible += [note['text'] for note in spec.get('notes', []) if claim['id'] in note.get('claims', [])]
            text = normalized(' '.join(visible))
            if any(normalized(c) not in text for c in claim.get('conditions', [])):
                errors.append(f"Claim {claim['id']}: source condition missing from its visible label/notes")
    if rendered & set(omitted):
        errors.append("A source claim cannot be both rendered and omitted")
    missing = set(claims) - rendered - set(omitted)
    if missing:
        errors.append("Source claims were not drawn: " + ", ".join(sorted(missing)))
    report['omitted_claims'] = omitted
    group_values = list(groups.values())
    for i, group in enumerate(group_values):
        for other in group_values[i+1:]:
            if group.get("parent") == other.get("parent") and intersects(group, other):
                errors.append(f"Sibling compartments overlap: {group['id']} / {other['id']}")
    ordered_nodes = list(nodes.values())
    for i, node in enumerate(ordered_nodes):
        for other in ordered_nodes[i + 1:]:
            if intersects(node, other):
                errors.append(f"Nodes overlap: {node['id']} / {other['id']}")
    for edge in spec.get("edges", []):
        if edge.get("relation") not in RELATIONS:
            errors.append(f"{edge['id']}: unsupported relation; choose an explicit semantic type")
        if edge.get("source") not in nodes or edge.get("target") not in nodes:
            errors.append(f"{edge['id']}: unknown endpoint")
            continue
        if edge["source"] == edge["target"] and not edge.get("via"):
            errors.append(f"{edge['id']}: self-loop needs at least two explicit via points")
            continue
        if edge.get("via") and (len(edge["via"]) < 1 or any(
                not isinstance(p, (list, tuple)) or len(p) != 2 or not all(number(v) for v in p)
                for p in edge["via"])):
            errors.append(f"{edge['id']}: invalid via points")
            continue
        try:
            points = route(edge, nodes)
            edge["_route"] = points
            if any(not 0 <= p[0] <= canvas["width_mm"] or
                   not 0 <= p[1] <= canvas["height_mm"] for p in points):
                errors.append(f"{edge['id']}: route outside canvas")
            for node in nodes.values():
                if node["id"] in (edge["source"], edge["target"]):
                    continue
                if any(segment_hits_box(p, q, node) for p, q in zip(points, points[1:])):
                    errors.append(f"{edge['id']}: line crosses node {node['id']}; add routing via points")
        except ValueError as exc:
            errors.append(f"{edge['id']}: {exc}")
    # Approximate the same legend rows drawn below; catch overlaps before export.
    legend = spec.get("legend", {})
    x, y = legend.get("x", 7), legend.get("y", canvas["height_mm"] - 9)
    start_x = x
    legend_boxes = []
    for category in spec.get("categories", []):
        item_width = 8 + text_width(category["label"], canvas["font_pt"] - 1)
        if x + item_width > canvas["width_mm"] - 5:
            x, y = start_x, y + 6
        legend_boxes.append({"x": x, "y": y - 3, "w": item_width, "h": 5})
        x += item_width + 5
    if spec.get("categories"):
        y += 6
    x = start_x
    for relation in sorted({e.get("relation", "") for e in spec.get("edges", [])}):
        item_width = 12 + text_width(relation.replace("_", " "), canvas["font_pt"] - 2)
        if x + item_width > canvas["width_mm"] - 5:
            x, y = start_x, y + 6
        legend_boxes.append({"x": x, "y": y - 3, "w": item_width, "h": 5})
        x += item_width + 4
    for box in legend_boxes:
        if box["x"] < 0 or box["y"] < 0 or box["x"] + box["w"] > canvas["width_mm"] or box["y"] + box["h"] > canvas["height_mm"]:
            errors.append("Legend exceeds canvas")
        for node in nodes.values():
            if intersects(box, node):
                errors.append(f"Legend overlaps node {node['id']}")
    if not errors:
        checked = geometry_review(spec, nodes, legend_boxes)
        report["geometry"] = checked
        errors.extend("Geometry: " + message for message in checked["errors"])
        warnings.extend("Geometry: " + message for message in checked["warnings"])
    report["data_mappings"] = mappings
    report["scientific_review"] = "pending: source matching does not establish scientific entailment"
    return spec, report


def element(parent, tag, attrs=None, text=None):
    e = ET.SubElement(parent, f"{{{SVG}}}{tag}", {k: str(v) for k, v in (attrs or {}).items()})
    e.text = text
    return e


def text_element(parent, ident, x, y, text, pt, anchor="start", color="#172C3E"):
    return element(parent, "text", {"id": ident, "x": x, "y": y, "font-size": pt * 25.4 / 72,
                                   "text-anchor": anchor, "fill": color}, text)


def shape(parent, item, ident=None):
    x, y, w, h = (item[k] for k in ("x", "y", "w", "h"))
    attrs = {"id": ident or item["id"] + "-shape", "fill": item.get("color", "#E6F0F4"),
             "stroke": "#385568", "stroke-width": 0.35}
    if item.get("shape") == "ellipse":
        return element(parent, "ellipse", dict(attrs, cx=x + w / 2, cy=y + h / 2, rx=w / 2, ry=h / 2))
    if item.get("shape") == "diamond":
        return element(parent, "polygon", dict(attrs, points=f"{x+w/2},{y} {x+w},{y+h/2} {x+w/2},{y+h} {x},{y+h/2}"))
    return element(parent, "rect", dict(attrs, x=x, y=y, width=w, height=h, rx=1.4))


def write_svg(spec, report, target):
    canvas = spec["canvas"]
    width, height, font_pt = canvas["width_mm"], canvas["height_mm"], canvas["font_pt"]
    root = ET.Element(f"{{{SVG}}}svg", {
        "width": f"{width}mm", "height": f"{height}mm", "viewBox": f"0 0 {width} {height}",
        "version": "1.1", "font-family": canvas["font_family"], "role": "img",
    })
    element(root, "title", {"id": "sdg-title"}, spec.get("title", spec["case_id"]))
    element(root, "desc", text="Editable source-linked scientific diagram; see provenance.json for evidence and limitations.")
    element(root, "metadata", text=json.dumps({
        "case_id": spec["case_id"], "schema_version": "source-diagram/1",
        "scientific_review": report["scientific_review"],
    }, ensure_ascii=False))
    defs = element(root, "defs")
    for name, reverse in (("arrow", False), ("arrow-start", True)):
        marker = element(defs, "marker", {
            "id": "sdg-" + name, "markerWidth": 3.2, "markerHeight": 2.6,
            "refX": 0 if reverse else 3.2, "refY": 0, "orient": "auto",
            "markerUnits": "userSpaceOnUse", "viewBox": "0 -1.3 3.2 2.6",
        })
        element(marker, "path", {"d": "M3.2,-1.3 L0,0 L3.2,1.3 Z" if reverse else "M0,-1.3 L3.2,0 L0,1.3 Z",
                                 "fill": "#385568"})
    block = element(defs, "marker", {
        "id": "sdg-inhibition", "markerWidth": 1.2, "markerHeight": 4,
        "refX": 0, "refY": 0, "orient": "auto", "markerUnits": "userSpaceOnUse",
        "viewBox": "-0.6 -2 1.2 4",
    })
    element(block, "path", {"d": "M0,-1.8 V1.8", "stroke": "#385568", "stroke-width": 0.65, "fill": "none"})
    # Arc glyphs follow SBGN AF 1.3, section 2.6; this renderer is not a full SBGN validator.
    for name, path in (("positive_influence", "M0,-1.5 L3,0 L0,1.5 Z"),
                       ("unknown_influence", "M0,0 L1.5,-1.5 L3,0 L1.5,1.5 Z"),
                       ("necessary_stimulation", "M0,-1.7 V1.7 M1,-1.5 L4,0 L1,1.5 Z")):
        tip = 4 if name == "necessary_stimulation" else 3
        marker = element(defs, "marker", {"id": "sdg-" + name, "markerWidth": tip + .8,
            "markerHeight": 4, "refX": tip, "refY": 0, "orient": "auto",
            "markerUnits": "userSpaceOnUse", "viewBox": f"-0.4 -2 {tip + .8} 4"})
        element(marker, "path", {"d": path, "fill": "#FFFFFF", "stroke": "#385568", "stroke-width": .4})
    def layer(ident, label):
        return element(root, "g", {"id": ident, f"{{{INK}}}groupmode": "layer", f"{{{INK}}}label": label})
    background = layer("sdg-background", "Background")
    element(background, "rect", {"width": width, "height": height, "fill": "#FFFFFF"})
    groups_layer = layer("sdg-compartments", "Scientific compartments")
    groups = {g["id"]: g for g in spec.get("groups", [])}
    def depth(g):
        n, parent = 0, g.get("parent")
        while parent:
            n, parent = n + 1, groups[parent].get("parent")
        return n
    for group in sorted(groups.values(), key=depth):
        g = element(groups_layer, "g", {"id": group["id"], "data-evidence": " ".join(group["evidence"]),
                                        "data-parent": group.get("parent", "")})
        element(g, "rect", {"x": group["x"], "y": group["y"], "width": group["w"], "height": group["h"],
                            "rx": 1.8, "fill": group.get("color", "#F5F7FA"), "stroke": "#B4C2CC",
                            "stroke-width": 0.3})
        text_element(g, group["id"] + "-label", group["x"] + 2, group["y"] + 4,
                     group.get("label", group["id"]), font_pt - 0.5)
    edge_layer = layer("sdg-relations", "Typed scientific relationships")
    label_layer = layer("sdg-edge-labels", "Relationship labels")
    for edge in spec.get("edges", []):
        points = edge["_route"]
        d = "M" + " L".join(f"{p[0]:.5f},{p[1]:.5f}" for p in points)
        attrs = {"id": edge["id"], "d": d, "fill": "none", "stroke": "#385568",
                 "stroke-width": 0.45, "stroke-linejoin": "round",
                 "data-source": edge["source"], "data-target": edge["target"],
                 "data-relation": edge["relation"], "data-evidence": " ".join(edge["evidence"]),
                 "data-certainty": edge.get("certainty", "supported")}
        relation = edge["relation"]
        if relation in {"inhibition", "negative_influence"}:
            attrs["marker-end"] = "url(#sdg-inhibition)"
        elif relation in {"positive_influence", "unknown_influence", "necessary_stimulation"}:
            attrs["marker-end"] = "url(#sdg-" + relation + ")"
        elif relation not in {"association", "binding", "unknown"}:
            attrs["marker-end"] = "url(#sdg-arrow)"
            if relation == "bidirectional":
                attrs["marker-start"] = "url(#sdg-arrow-start)"
        if relation == "unknown" or edge.get("certainty", "supported") != "supported":
            attrs["stroke-dasharray"] = "1.5 1"
        element(edge_layer, "path", attrs)
        caption, x, y = edge_caption(edge)
        if caption:
            text_element(label_layer, edge["id"] + "-label", x, y, caption, font_pt - 1, "middle")
    nodes_layer = layer("sdg-nodes", "Scientific entities and editable text")
    for node in spec["nodes"]:
        g = element(nodes_layer, "g", {"id": node["id"], "data-evidence": " ".join(node["evidence"]),
                                      "data-group": node.get("group", ""),
                                      "data-category": node.get("category", "")})
        shape(g, node)
        color = node["color"].lstrip("#")
        luminance = sum(int(color[i:i+2], 16) * weight for i, weight in ((0, .2126), (2, .7152), (4, .0722)))
        fg = "#FFFFFF" if luminance < 125 else "#172C3E"
        pt = node.get("font_pt", font_pt)
        step = pt * 25.4 / 72 * 1.2
        y = node["y"] + node["h"] / 2 - (len(node["_lines"]) - 1) * step / 2 + pt * 25.4 / 72 * 0.34
        text = text_element(g, node["id"] + "-label", node["x"] + node["w"] / 2, y, None, pt, "middle", fg)
        for i, line in enumerate(node["_lines"]):
            element(text, "tspan", {"id": node["id"] + f"-text-{i + 1}", "x": node["x"] + node["w"] / 2,
                                    "y": y + i * step}, line)
    legend_layer = layer("sdg-legend", "Category and relationship legend")
    legend = spec.get("legend", {})
    x, y = legend.get("x", 7), legend.get("y", height - 9)
    start_x = x
    for category in spec.get("categories", []):
        label = category["label"]
        item_width = 8 + text_width(label, font_pt - 1)
        if x + item_width > width - 5:
            x, y = start_x, y + 6
        shape(legend_layer, dict(id="sdg-category-" + category["id"], x=x, y=y - 2.2, w=4, h=3,
                                 color=category["color"], shape=category.get("shape", "rect")))
        text_element(legend_layer, "sdg-category-text-" + category["id"], x + 5.5, y + .4, label, font_pt - 1)
        x += item_width + 5
    if spec.get("categories"):
        y += 6
    x = start_x
    for relation in sorted({e["relation"] for e in spec.get("edges", [])}):
        label = relation.replace("_", " ")
        item_width = 12 + text_width(label, font_pt - 2)
        if x + item_width > width - 5:
            x, y = start_x, y + 6
        attrs = {"id": "sdg-legend-" + relation, "d": f"M{x},{y-1} h7", "stroke": "#385568",
                 "stroke-width": .4, "fill": "none"}
        if relation in {"inhibition", "negative_influence"}:
            attrs["marker-end"] = "url(#sdg-inhibition)"
        elif relation in {"positive_influence", "unknown_influence", "necessary_stimulation"}:
            attrs["marker-end"] = "url(#sdg-" + relation + ")"
        elif relation not in {"association", "binding", "unknown"}:
            attrs["marker-end"] = "url(#sdg-arrow)"
            if relation == "bidirectional":
                attrs["marker-start"] = "url(#sdg-arrow-start)"
        if relation == "unknown":
            attrs["stroke-dasharray"] = "1.5 1"
        element(legend_layer, "path", attrs)
        text_element(legend_layer, "sdg-legend-label-" + relation, x + 9, y, label, font_pt - 2)
        x += item_width + 4
    if y > height - 2:
        raise ValueError("Legend extends beyond canvas; move it upward or enlarge the canvas")
    annotations = layer("sdg-annotations", "Title and annotations")
    if spec.get("title"):
        text_element(annotations, "sdg-visible-title", 6, 6, spec["title"], font_pt + 1)
    for i, note in enumerate(spec.get("notes", [])):
        text_element(annotations, f"sdg-note-{i+1}", note["x"], note["y"], note["text"],
                     note.get("font_pt", font_pt - 1))
    tree = ET.ElementTree(root)
    tree.write(target, encoding="utf-8", xml_declaration=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("validate", "build"))
    parser.add_argument("--spec", required=True)
    parser.add_argument("--out", required=True, help="Run output directory")
    parser.add_argument("--formats", default="pdf,png", help="Comma-separated pdf,png,tiff,eps")
    args = parser.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    report_path = out / "validation.json"
    try:
        spec_path = Path(args.spec).resolve()
        spec, report = validate(load_json(spec_path), spec_path.parent)
        report["status"] = "failed" if report["errors"] else "mechanical_checks_passed"
        save_json(report_path, report)
        if report["errors"]:
            print(json.dumps({"status": "failed", "errors": report["errors"], "report": str(report_path)}, ensure_ascii=False))
            return 2
        if args.command == "validate":
            print(json.dumps({"status": report["status"], "warnings": report["warnings"]}, ensure_ascii=False))
            return 0
        svg_path = out / "figure.svg"
        write_svg(spec, report, svg_path)
        editable = copy.deepcopy(spec)
        for item in [*editable.get("nodes", []), *editable.get("edges", [])]:
            for key in list(item):
                if key.startswith("_"):
                    del item[key]
        # Relocate source paths so the saved spec remains rebuildable from this directory.
        for source in editable.get("sources", []):
            source["path"] = str((spec_path.parent / source["path"]).resolve())
        save_json(out / "figure.source.json", editable)
        save_json(out / "provenance.json", {
            "case_id": spec["case_id"], "input_spec_sha256": digest(spec_path),
            "sources": report["sources"], "evidence": report["evidence"],
            "claims": report["claims"],
            "elements": [{"id": o["id"], "evidence": o.get("evidence", []),
                          "certainty": o.get("certainty", "supported")}
                         for o in [*spec.get("groups", []), *spec.get("nodes", []), *spec.get("edges", [])]],
            "data_mappings": report["data_mappings"], "warnings": report["warnings"],
            "scientific_review": report["scientific_review"],
        })
        formats = tuple(f for f in args.formats.split(",") if f)
        if not formats or any(f not in {"pdf", "png", "tiff", "eps"} for f in formats):
            raise ValueError("Supported exports: pdf,png,tiff,eps")
        exports = export_svg(svg_path, out, spec["canvas"]["dpi"], formats)
        save_json(out / "export-checks.json", exports)
        print(json.dumps({"status": exports["status"], "editable_svg": str(svg_path),
                          "warnings": report["warnings"], "scientific_review": "pending",
                          "visual_review": "pending"}, ensure_ascii=False))
        return 0 if exports["status"] == "ok" else 3
    except Exception as exc:
        save_json(out / "failure.json", {"status": "failed", "error": str(exc),
                                        "note": "Existing partial artifacts are retained; do not report completion"})
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    sys.exit(main())
