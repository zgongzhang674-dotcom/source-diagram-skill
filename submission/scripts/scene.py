"""Editable SVG composition primitives; coordinates are scene units, not pixels.

Use to compose domain objects, aligned panels, short connectors and native text.
This library does not infer scientific facts or certify visual quality.
"""
from __future__ import annotations
from copy import deepcopy
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from common import SVG, INK, XLINK, parse_svg, svg_ids, save_json, digest, check_evidence, read_table, semantic_hash, normalized

ASSETS = Path(__file__).resolve().parents[1] / "assets/bioicons"
PALETTE = {"ink": "#24343F", "muted": "#617481", "line": "#8B9BA5",
           "teal": "#237F86", "teal_light": "#E7F3F1", "blue": "#487DA4",
           "blue_light": "#EAF1F7", "orange": "#C98145", "orange_light": "#FAF0E5",
           "violet": "#8876A5", "violet_light": "#F0ECF6"}


class Scene:
    def __init__(self, width, height, width_mm=180, title="", description=""):
        if min(width, height, width_mm) <= 0:
            raise ValueError("Positive canvas and physical dimensions required")
        self.width, self.height, self.width_mm = width, height, width_mm
        self.ids, self.assets, self.links, self.label_records = set(), [], [], []
        self.containments, self.data_bindings = [], []
        self.category_encodings = []
        self.root = ET.Element(f"{{{SVG}}}svg", {"version": "1.1", "width": f"{width_mm}mm",
            "height": f"{width_mm * height / width:g}mm", "viewBox": f"0 0 {width} {height}"})
        ET.SubElement(self.root, f"{{{SVG}}}title").text = title
        ET.SubElement(self.root, f"{{{SVG}}}desc").text = description
        self.defs = self.element("defs", "definitions", self.root)
        self.layers = {}
        for layer in ("background", "artwork", "connectors", "labels"):
            g = self.element("g", "layer-" + layer, self.root)
            g.set(f"{{{INK}}}groupmode", "layer")
            g.set(f"{{{INK}}}label", layer)
            self.layers[layer] = g
        self.rect("paper", 0, 0, width, height, fill="#FFFFFF", stroke="none", parent=self.layers["background"])

    def element(self, tag, ident, parent=None, **attrs):
        if not ident or ident in self.ids:
            raise ValueError(f"Missing/duplicate scene id: {ident}")
        self.ids.add(ident)
        attrs = {k.replace("_", "-"): str(v) for k, v in attrs.items() if v is not None}
        attrs["id"] = ident
        return ET.SubElement(self.layers["artwork"] if parent is None else parent, f"{{{SVG}}}{tag}", attrs)

    def group(self, ident, parent=None, **attrs):
        return self.element("g", ident, parent, **attrs)

    def rect(self, ident, x, y, w, h, fill="none", stroke="none", radius=0, parent=None, **attrs):
        return self.element("rect", ident, parent, x=x, y=y, width=w, height=h,
                            rx=radius, fill=fill, stroke=stroke, **attrs)

    def ellipse(self, ident, cx, cy, rx, ry, fill="none", stroke="none", parent=None, **attrs):
        return self.element("ellipse", ident, parent, cx=cx, cy=cy, rx=rx, ry=ry, fill=fill, stroke=stroke, **attrs)

    def path(self, ident, d, stroke=PALETTE["ink"], fill="none", sw=1.8, parent=None, **attrs):
        return self.element("path", ident, parent, d=d, stroke=stroke, fill=fill,
                            stroke_width=sw, stroke_linejoin="round", stroke_linecap="round", **attrs)

    def text(self, ident, text, x, y, size=17, color=PALETTE["ink"], weight="normal", anchor="start", parent=None, **attrs):
        parent = self.layers["labels"] if parent is None else parent
        e = self.element("text", ident, parent, x=x, y=y, font_family="DejaVu Sans, Noto Sans CJK SC, sans-serif",
                         font_size=size, fill=color, font_weight=weight, text_anchor=anchor, **attrs)
        lines = text.split("\n")
        if len(lines) == 1:
            e.text = text
        else:
            for i, line in enumerate(lines):
                ET.SubElement(e, f"{{{SVG}}}tspan", {"x": str(x), "y": str(y + i * size * 1.3)}).text = line
        self.label_records.append({"id": ident, "text": text, "size_scene_units": size,
                                   "size_pt": round(size * self.width_mm / self.width * 72 / 25.4, 2)})
        return e

    def panel(self, ident, letter, title, x, y, w, h, tint=None):
        if tint:
            self.rect(ident + "-background", x, y, w, h, fill=tint, radius=10, parent=self.layers["background"])
        self.text(ident + "-letter", letter, x, y + 22, size=25, weight="bold")
        self.text(ident + "-title", title, x + 30, y + 21, size=19, weight="bold")

    def table_text(self, ident, source, source_path, key_column, key, value_column,
                   x, y, unit_column=None, prefix="", suffix="", **style):
        """Read a unique row verbatim; retain precision and the actual unit string."""
        source_path = Path(source_path).resolve()
        columns, rows = read_table(source_path)
        needed = [key_column, value_column] + ([unit_column] if unit_column else [])
        if any(column not in columns for column in needed):
            raise ValueError("Table binding refers to a missing column")
        matches = [(i, row) for i, row in enumerate(rows, 1) if row[key_column] == str(key)]
        if len(matches) != 1:
            raise ValueError("Table binding key must identify exactly one row")
        row_number, row = matches[0]
        value, unit = row[value_column], row[unit_column] if unit_column else ""
        if not value.strip():
            raise ValueError("Table binding has an empty value; do not invent a missing measurement")
        displayed = prefix + value + (" " + unit if unit else "") + suffix
        element = self.text(ident, displayed, x, y, **style)
        self.data_bindings.append({"id": ident, "source": source, "resolved_path": str(source_path),
            "sha256": digest(source_path), "row": row_number, "key_column": key_column, "key": str(key),
            "value_column": value_column, "unit_column": unit_column, "value": value, "unit": unit,
            "displayed_text": displayed})
        return element

    def contains(self, ident, parent, child, claim):
        """Bind an independent contains claim to actual nested SVG groups.

        This checks structural ownership, not spatial enclosure after transforms.
        """
        if any(c["id"] == ident for c in self.containments):
            raise ValueError("Duplicate containment binding id: " + ident)
        self.containments.append({"id": ident, "source": parent, "target": child,
                                  "relation": "contains", "claim": claim})

    def arrow(self, ident, d, color=PALETTE["ink"], sw=2, relation="flow", source=None, target=None, claim=None,
              certainty="supported", condition_labels=()):
        if relation not in {"flow", "sequence", "transport", "activation", "inhibition", "association", "binding", "unknown", "callout"}:
            raise ValueError("Choose a supported arrow relation or draw an explicit reviewed glyph")
        if certainty not in {"supported", "inferred", "uncertain", "conflicted"}:
            raise ValueError("Unsupported claim certainty")
        if certainty == "conflicted" and relation != "unknown":
            raise ValueError("Conflicted evidence requires an unknown relation or source resolution")
        marker_id = "arrow-" + color.lstrip("#") + ("-bar" if relation == "inhibition" else "-head")
        end = None
        if relation not in {"association", "binding", "unknown", "callout"}:
            if marker_id not in self.ids:
                marker = self.element("marker", marker_id, self.defs, markerWidth=7, markerHeight=7,
                    refX=6, refY=3.5, orient="auto", markerUnits="userSpaceOnUse", viewBox="0 0 7 7")
                if relation == "inhibition":
                    self.path(marker_id + "-shape", "M 6 0 L 6 7", stroke=color, sw=1.8, parent=marker)
                else:
                    self.path(marker_id + "-shape", "M 0 0 L 7 3.5 L 0 7 Z", stroke="none", fill=color, parent=marker)
            end = f"url(#{marker_id})"
        path = self.path(ident, d, color, sw=sw, parent=self.layers["connectors"], marker_end=end,
                         stroke_dasharray="5 5" if relation in {"callout", "unknown"} or certainty != "supported" else None,
                         data_source=source, data_target=target, data_claim=claim, data_relation=relation)
        self.links.append({"id": ident, "source": source, "target": target, "relation": relation, "claim": claim,
                           "certainty": certainty, "condition_labels": list(condition_labels),
                           "path_sha256": semantic_hash(path), "marker_id": marker_id if end else None,
                           "marker_sha256": semantic_hash(svg_ids(self.defs)[marker_id]) if end else None})
        return path

    def asset(self, name, ident, x, y, w, h, parent=None):
        records = json.loads((ASSETS / "SOURCES.json").read_text(encoding="utf-8"))
        record = next((r for r in records if r["id"] == name), None)
        if record is None:
            raise ValueError(f"Unknown asset: {name}")
        file = ASSETS / record["file"]
        if digest(file) != record["distributed_sha256"]:
            raise ValueError(f"Asset has changed; update attribution and review: {name}")
        original = parse_svg(file).getroot()
        if original.find(f".//{{{SVG}}}style") is not None:
            raise ValueError("Inline CSS selectors before combining assets to prevent style leakage")
        node = deepcopy(original)
        old_ids = svg_ids(node)
        id_map = {key: ident + "--" + key for key in old_ids}
        for e in node.iter():
            if e.get("id"):
                e.set("id", id_map[e.get("id")])
            for key, val in list(e.attrib.items()):
                val = re.sub(r"url\(\s*['\"]?#([^)'\"\s]+)['\"]?\s*\)", lambda m: f"url(#{id_map.get(m[1], m[1])})", val)
                if key in {"href", f"{{{XLINK}}}href"} and val.startswith("#"):
                    val = "#" + id_map.get(val[1:], val[1:])
                e.set(key, val)
        group = self.group(ident, parent, data_asset=name)
        node.attrib.update({"x": str(x), "y": str(y), "width": str(w), "height": str(h),
                            "preserveAspectRatio": "xMidYMid meet"})
        group.append(node)
        self.assets.append(dict(record, instance_id=ident, box=[x, y, w, h]))
        return group

    def feature_stack(self, ident, x, y, w, h, depth=4, color=PALETTE["blue"], light=PALETTE["blue_light"]):
        g = self.group(ident)
        for i in reversed(range(depth)):
            self.rect(f"{ident}-slice-{i}", x + i * 5, y - i * 5, w, h,
                      fill=light, stroke=color, stroke_width=1.5, parent=g)
        # A faint grid distinguishes a feature tensor from a generic process box.
        for i in range(1, 4):
            self.path(f"{ident}-grid-v{i}", f"M {x+w*i/4} {y} V {y+h}", color, sw=.55, opacity=.4, parent=g)
            self.path(f"{ident}-grid-h{i}", f"M {x} {y+h*i/4} H {x+w}", color, sw=.55, opacity=.4, parent=g)
        return g

    def save(self, path, source_manifest=None):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        ids = svg_ids(self.root)
        bindings = self.links + self.containments
        for link in bindings:
            for endpoint in (link["source"], link["target"]):
                if endpoint is not None and endpoint not in ids:
                    raise ValueError(f"Unknown connector endpoint {endpoint}")
        for item in self.containments:
            parent, child = ids[item["source"]], ids[item["target"]]
            if parent is child or child not in list(parent.iter())[1:]:
                raise ValueError("Containment disagrees with SVG grouping: " + item["id"])
        for link in self.links:
            if link["id"] not in ids or semantic_hash(ids[link["id"]]) != link["path_sha256"]:
                raise ValueError("Connector changed after semantic binding: " + link["id"])
            marker_id = link["marker_id"]
            if marker_id and (marker_id not in ids or semantic_hash(ids[marker_id]) != link["marker_sha256"]):
                raise ValueError("Relationship marker changed after semantic binding: " + link["id"])
        if (any(link["relation"] != "callout" for link in self.links) or self.containments or self.data_bindings or self.category_encodings) and not source_manifest:
            raise ValueError("Scientific links/table/containment bindings need an independent source manifest")
        if source_manifest:
            checked, sources, evidence=check_evidence(source_manifest,path.parent)
            if checked["errors"]:
                raise ValueError("Source evidence failed: " + "; ".join(checked["errors"]))
            claims = {c["id"]: c for c in source_manifest.get("claims", [])}
            if len(claims) != len(source_manifest.get("claims", [])):
                raise ValueError("Duplicate source claim ids")
            entity_ids = [entity["id"] for entity in source_manifest.get("entities", [])]
            if len(entity_ids) != len(set(entity_ids)):
                raise ValueError("Duplicate source entity ids")
            for entity in source_manifest.get("entities", []):
                if entity["id"] not in ids:
                    raise ValueError("Source entity was not drawn: " + entity["id"])
                if not entity.get("evidence") or any(ref not in evidence for ref in entity["evidence"]):
                    raise ValueError("Entity has missing evidence: " + entity["id"])
            omitted=source_manifest.get("omitted_claims", {})
            if not isinstance(omitted, dict):
                raise ValueError("omitted_claims must map ids to reasons")
            if any(key not in claims or not isinstance(reason,str) or not reason.strip() for key,reason in omitted.items()):
                raise ValueError("Every omitted claim needs a known id and explicit reason")
            rendered={a["claim"] for a in bindings if a["relation"]!="callout"}
            if rendered & set(omitted):
                raise ValueError("A claim cannot be both drawn and omitted")
            missing=set(claims)-rendered-set(omitted)
            if missing:
                raise ValueError("Source claims were not drawn: " + ", ".join(sorted(missing)))
            for link in bindings:
                if link["relation"] == "callout":
                    continue
                if link["claim"] not in claims:
                    raise ValueError(f"Connector lacks a source claim: {link['id']}")
                claim = claims[link["claim"]]
                if not claim.get("evidence") or any(ref not in evidence for ref in claim["evidence"]):
                    raise ValueError(f"Claim has missing evidence: {link['claim']}")
                if (claim["subject"], claim["object"], claim["predicate"]) != (link["source"], link["target"], link["relation"]):
                    raise ValueError(f"Claim disagrees with connector: {link['id']}")
                if link["relation"] != "contains":
                    if claim.get("certainty", "supported") != link["certainty"]:
                        raise ValueError("Claim certainty differs from the visible connector: " + link["id"])
                    conditions = claim.get("conditions", [])
                    if not isinstance(conditions, list) or any(not isinstance(c,str) or not c.strip() for c in conditions):
                        raise ValueError("Claim conditions must be a list of non-empty source strings")
                    labels = link["condition_labels"]
                    if any(ident not in ids for ident in labels):
                        raise ValueError("Unknown condition label: " + link["id"])
                    text = normalized(" ".join("".join(ids[ident].itertext()) for ident in labels))
                    if any(normalized(condition) not in text for condition in conditions):
                        raise ValueError("Source condition missing from visible labels: " + link["id"])
                    if labels and not conditions:
                        raise ValueError("Condition labels have no independent source condition: " + link["id"])
            for item in self.data_bindings:
                source = sources.get(item["source"])
                if source is None or Path(source["resolved_path"]).resolve() != Path(item["resolved_path"]):
                    raise ValueError("Table binding differs from the declared source: " + item["id"])
                if digest(item["resolved_path"]) != item["sha256"]:
                    raise ValueError("Table changed after label construction: " + item["id"])
                if "".join(ids[item["id"]].itertext()) != item["displayed_text"]:
                    raise ValueError("Bound text was manually changed: " + item["id"])
            for encoding in self.category_encodings:
                encoding.validate(sources,ids)
        metadata = ids.get("source-diagram-metadata")
        if metadata is None:
            metadata = self.element("metadata", "source-diagram-metadata", self.root)
        manifest = {"assets": self.assets, "connectors": self.links, "containments": self.containments,
                    "data_bindings": self.data_bindings, "category_encodings": [e.provenance() for e in self.category_encodings], "labels": self.label_records,
                    "source_manifest": source_manifest, "scientific_review": "pending", "visual_review": "pending"}
        metadata.text = json.dumps(manifest, ensure_ascii=False)
        ET.ElementTree(self.root).write(path, encoding="utf-8", xml_declaration=True)
        parse_svg(path)
        save_json(path.with_suffix(".provenance.json"), manifest)
        return path
