"""Checks for the new scene path. These are not aesthetic grades or platform scores."""
from pathlib import Path
import copy
import json
import re
import shutil
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"submission/scripts"))
sys.path.insert(0,str(ROOT/"submission/examples"))
from common import SVG, digest, parse_svg, svg_ids, save_json, pdf_module
from build_visual_examples import biomedical, network, HERE
from edit_svg import apply_patch

OUT=ROOT/".setup/visual-tests"
OUT.mkdir(parents=True,exist_ok=True)
records=[]


def rejected(name,callback):
    try:
        callback()
    except ValueError as exc:
        records.append({"name":name,"status":"passed","observed_rejection":str(exc)})
    else:
        raise AssertionError(name+" was not rejected")


with tempfile.TemporaryDirectory(dir=OUT) as folder:
    base=Path(folder)
    shutil.copyfile(HERE/"visual-source.txt",base/"source.txt")
    s,facts=biomedical()
    root=parse_svg(s.save(base/"scene.svg",facts)).getroot()
    ids=svg_ids(root)
    refs=[]
    for e in root.iter():
        for k,v in e.attrib.items():
            refs.extend(re.findall(r"url\(#([^)]*)\)",v))
            if k.split("}")[-1]=="href" and v.startswith("#"): refs.append(v[1:])
    assert all(r in ids for r in refs)
    assert not root.findall(".//{"+SVG+"}image"), "Unexpected raster embedding"
    assert "organoid-1--clip-path" in ids and "organoid-2--clip-path" in ids
    records.append({"name":"repeated_vector_assets_are_isolated","status":"passed","unique_ids":len(ids),"resolved_internal_references":len(refs),"raster_images":0})

    s,facts=network()
    facts["claims"].append({"id":"required-extra","subject":"e1","object":"output","predicate":"flow","evidence":["line-7"]})
    rejected("omitted_required_relation_rejected",lambda:s.save(base/"incomplete.svg",facts))
    s,facts=network()
    facts["entities"]=[{"id":"required-unrendered-entity","evidence":["line-7"]}]
    rejected("omitted_required_entity_rejected",lambda:s.save(base/"missing-entity.svg",facts))

    s,facts=network()
    facts["claims"][0]["object"]="output"
    rejected("independent_claim_catches_changed_endpoint",lambda:s.save(base/"wrong.svg",facts))
    s,facts=network()
    (base/"source.txt").write_text("changed source\n",encoding="utf-8")
    rejected("stale_source_rejected",lambda:s.save(base/"stale.svg",facts))

for name,folder in [(n,ROOT/"drafts/visual-v2"/n) for n in ("organoid-workflow","multiscale-network")]+[("paper-redraw",ROOT/"drafts/paper-redraw")]:
    checks=json.loads((folder/"export-checks.json").read_text())
    assert checks["status"]=="ok", checks
    if name=="paper-redraw":
        assert all(checks["exports"][kind]["backend"]=="CairoSVG" and not checks["exports"][kind]["errors"] for kind in ("pdf","png")), "Inhibition marker must work in the primary renderer"
    with pdf_module().open(folder/"figure.pdf") as doc:
        page=doc[0]
        assert len(doc)==1
        assert not page.get_images(), "PDF should retain vector art"
        spans=[span for block in page.get_text("dict")["blocks"] if "lines" in block for line in block["lines"] for span in line["spans"] if span["text"].strip()]
        assert len(spans)>20
        for a in spans:
            r=pdf_module().Rect(a["bbox"])
            assert r.x0>=0 and r.y0>=0 and r.x1<=page.rect.width and r.y1<=page.rect.height
        collisions=[]
        for i,a in enumerate(spans):
            for b in spans[i+1:]:
                r=pdf_module().Rect(a["bbox"]) & pdf_module().Rect(b["bbox"])
                if not r.is_empty and r.width>1 and r.height>2:
                    collisions.append([a["text"],b["text"]])
        assert not collisions, collisions
        records.append({"name":name+"_pdf","status":"passed","text_spans":len(spans),
                        "min_font_pt":round(min(s["size"] for s in spans),2),"text_collisions":collisions,
                        "embedded_rasters":len(page.get_images()),"width_mm":round(page.rect.width*25.4/72,3)})

# Perform an actual scoped edit of the new, asset-rich SVG, rather than assuming
# preservation from the simpler first-version fixture.
src=ROOT/"drafts/visual-v2/organoid-workflow/figure.svg"
note=OUT/"edit-source.txt"
note.write_text('Change the Reference label to "Matched"; leave other objects unchanged.\n',encoding="utf-8")
patch={"expected_sha256":digest(src),
       "sources":[{"id":"edit","path":str(note),"sha256":digest(note),"version":"synthetic edit fixture"}],
       "evidence":[{"id":"instruction","source":"edit","locator":{"kind":"lines","start":1},"excerpt":'Change the Reference label to "Matched"'}],
       "operations":[{"op":"set_text","target":"ref-label","expected":"Reference","text":"Matched","reason":"Synthetic scoped-edit check","evidence":["instruction"]}]}
result=apply_patch(src,patch,OUT,OUT/"edited")
assert result["status"]=="ok",result
before=svg_ids(parse_svg(src).getroot())
after=svg_ids(parse_svg(OUT/"edited/figure.svg").getroot())
assert after["ref-label"].text=="Matched"
from common import semantic_hash
for ident in ("culture","plate","microscope","organoid-1","organoid-2","registered-channels"):
    assert semantic_hash(before[ident])==semantic_hash(after[ident])
assert (OUT/"edited/original.svg").read_bytes()==src.read_bytes()
records.append({"name":"scoped_edit_preserves_vector_assets","status":"passed","original_bytes_preserved":True,"asset_groups_unchanged":6})
report={"checks":records,"aesthetic_grade":None,"scope":"Technical checks only. Actual visual observations are recorded separately in reports/VISUAL_REVISION_V2.md."}
save_json(OUT/"evaluation.json",report)
print(json.dumps(report,ensure_ascii=False,indent=2))
