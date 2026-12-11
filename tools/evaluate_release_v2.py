"""Source-bound scene regression and a same-content v0.1 renderer comparison."""
import copy
import io
import json
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"submission/scripts"))
from scene import Scene,PALETTE as P
from common import digest,save_json,export_svg,parse_svg,svg_ids
import figure

OUT=ROOT/".setup/release-v2"
OUT.mkdir(parents=True,exist_ok=True)
records=[]


def reject(name,call):
    try:call()
    except ValueError as exc:records.append({"name":name,"status":"passed","rejection":str(exc)})
    else:raise AssertionError("Expected rejection: "+name)


def build_fixture(folder,value):
    folder.mkdir(parents=True,exist_ok=True)
    brief=folder/"source.txt"
    brief.write_text("Synthetic fixture; no experimental findings.\nReference contains object A. Perturbed contains object B.\n",encoding="utf-8")
    table=folder/"data.csv"
    table.write_text("id,value,unit\nreference,12.00,µM\nperturbed,"+value+",µM\n",encoding="utf-8")
    facts={"sources":[{"id":"brief","path":"source.txt","sha256":digest(brief)},
                      {"id":"table","path":"data.csv","sha256":digest(table)}],
           "evidence":[{"id":"containment","source":"brief","locator":{"kind":"lines","start":2},"excerpt":"Reference contains object A. Perturbed contains object B."}],
           "entities":[{"id":x,"evidence":["containment"]} for x in ("reference","perturbed","object-a","object-b")],
           "claims":[{"id":"c-"+a,"subject":a,"predicate":"contains","object":b,"evidence":["containment"]} for a,b in (("reference","object-a"),("perturbed","object-b"))]}
    s=Scene(800,330,120,title="Source-bound scene fixture")
    s.text("title","Synthetic exposure groups",30,33,size=20,weight="bold")
    for x,groupid,obj,label in ((30,"reference","object-a","Reference"),(420,"perturbed","object-b","Perturbed")):
        g=s.group(groupid)
        s.rect(groupid+"-box",x,60,350,200,fill="#F5F8FA",stroke="#B9C9D2",radius=8,stroke_width=1,parent=g)
        s.text(groupid+"-label",label,x+175,88,size=18,weight="bold",anchor="middle")
        s.asset("organoid",obj,x+126,107,98,98,parent=g)
        s.contains("binding-"+groupid,groupid,obj,"c-"+groupid)
        s.table_text("dose-"+groupid,"table",table,"id",groupid,"value",x+175,239,unit_column="unit",prefix="Dose: ",anchor="middle")
    s.text("note","Synthetic values · editable objects · exact source units",30,304,size=16,color=P["muted"])
    return s,facts,table


old,facts,table=build_fixture(OUT/"data-before","24.00")
svg=old.save(OUT/"data-before/figure.svg",facts)
old.save(svg,facts)  # Scene can be saved again without duplicate metadata.
save_json(svg.parent/"export-checks.json",export_svg(svg,svg.parent,300,("pdf","png")))
assert svg_ids(parse_svg(svg).getroot())["dose-perturbed"].text=="Dose: 24.00 µM"
new,newfacts,newtable=build_fixture(OUT/"data-after","30.50")
newsvg=new.save(OUT/"data-after/figure.svg",newfacts)
save_json(newsvg.parent/"export-checks.json",export_svg(newsvg,newsvg.parent,300,("pdf","png")))
assert svg_ids(parse_svg(newsvg).getroot())["dose-perturbed"].text=="Dose: 30.50 µM"
assert new.data_bindings[1]["value"]=="30.50"
records.append({"name":"complex_scene_table_refresh_and_containment","status":"passed","before":"24.00 µM","after":"30.50 µM","precision_retained":True,"containments":2,"repeat_save":True})

newtable.write_text(newtable.read_text(encoding="utf-8").replace("30.50","31.50"),encoding="utf-8")
freshfacts=copy.deepcopy(newfacts)
freshfacts["sources"][1]["sha256"]=digest(newtable)
reject("table_changed_after_layout",lambda:new.save(OUT/"data-after/invalid.svg",freshfacts))
# Restore the actual input so the saved successful figure remains reproducible.
newtable.write_text(newtable.read_text(encoding="utf-8").replace("31.50","30.50"),encoding="utf-8")
label=svg_ids(new.root)["dose-perturbed"]
label.text="Dose: 30.5 mM"
reject("manual_value_or_unit_change",lambda:new.save(OUT/"data-after/invalid.svg",newfacts))
label.text="Dose: 30.50 µM"
new.containments[0]["target"]="object-b"
reject("parallel_objects_cannot_claim_containment",lambda:new.save(OUT/"data-after/invalid.svg",newfacts))
new.containments[0]["target"]="object-a"
ambiguous=OUT/"ambiguous.csv"
ambiguous.write_text("id,value,unit\na,1,µM\na,2,µM\n",encoding="utf-8")
reject("ambiguous_table_key",lambda:Scene(100,100).table_text("x","t",ambiguous,"id","a","value",1,1,unit_column="unit"))
badfacts=copy.deepcopy(newfacts)
badfacts["omitted_claims"]={"c-reference":"declared omitted but drawn"}
reject("contradictory_omission_record",lambda:new.save(OUT/"data-after/invalid.svg",badfacts))

# Compare actual v0.1 code against the same selected paper content and canvas.
# This is a rendering-method comparison, NOT a baseline-Agent benchmark.
baseline=OUT/"v1-paper-baseline"
baseline.mkdir(exist_ok=True)
paperfacts=json.loads((ROOT/"drafts/paper-redraw/source-facts.json").read_text(encoding="utf-8"))
paperfacts["sources"][0]["path"]=str(ROOT/"drafts/paper-redraw/source-notes.txt")
nodes=[{"id":"complex","label":"dCas9–KRAB / sgRNA","x":17,"y":20,"w":49,"h":12,"group":"mechanism","evidence":["e3"]},
       {"id":"transcription","label":"Transcription","x":103,"y":20,"w":49,"h":12,"group":"mechanism","evidence":["e3"]}]
workflow=[("library","Guide library","e4"),("delivery","Lentiviral delivery","e4"),("phenotyping","Phenotype assay","e4"),
          ("sequencing","Guide sequencing","e5"),("analysis","Abundance analysis","e5"),("validation","Guide validation","e5")]
for i,(ident,label,evidence) in enumerate(workflow):
    nodes.append({"id":ident,"label":label,"x":6+i*28.8,"y":55,"w":24.4,"h":15,"group":"workflow","evidence":[evidence]})
for i,(ident,label) in enumerate([("growth","Growth selection"),("protein-sort","Antibody-based sorting"),("rna-sort","FlowFISH sorting")]):
    nodes.append({"id":ident,"label":label,"x":10+i*56,"y":91,"w":48,"h":13,"group":"phenotypes","evidence":["e6"]})
# v0.1 groups represent scientific compartments, not editorial panels.
for node in nodes:
    node.pop("group",None)
spec={"schema_version":"source-diagram/1","case_id":"local-same-paper-comparison","title":"Same-paper renderer comparison: selected CRISPRi workflow",
      "canvas":{"width_mm":180,"height_mm":120.6,"font_pt":7.5,"font_family":"DejaVu Sans","dpi":300},
      "sources":paperfacts["sources"],"evidence":paperfacts["evidence"],"claims":paperfacts["claims"],
      "nodes":nodes,"edges":[{"id":"edge-"+c["id"],"claim":c["id"]} for c in paperfacts["claims"]],
      "groups":[],
      "notes":[{"x":4,"y":12,"text":"a  CRISPRi mechanism","font_pt":9,"evidence":["e3"]},
               {"x":4,"y":46,"text":"b  Pooled-screen sequence","font_pt":9,"evidence":["e4","e5"]},
               {"x":4,"y":83,"text":"c  Alternative phenotypes","font_pt":9,"evidence":["e6"]},
               {"x":4,"y":118,"text":"Recomposed subset of Yao et al. (2024), Fig. 1a; no experimental results.","font_pt":6.5,"presentation_only":True}]}
save_json(baseline/"diagram.json",spec)
old_commit="cd604afbf77f08ddc1f09568c91aec6b5d12e8cd"
repo=ROOT/".publication/source-diagram-skill" if (ROOT/".publication/source-diagram-skill/.git").exists() else ROOT
archive=subprocess.check_output(["git","-C",str(repo),"archive","--format=zip",old_commit,"submission"])
frozen=OUT/"baseline-v01"
frozen.mkdir(exist_ok=True)
with zipfile.ZipFile(io.BytesIO(archive)) as z:
    for member in z.infolist():
        target=(frozen/member.filename).resolve()
        if not target.is_relative_to(frozen.resolve()):
            raise ValueError("Unsafe archived path")
    z.extractall(frozen)
old_script=frozen/"submission/scripts/figure.py"
build=subprocess.run([sys.executable,"-B",str(old_script),"build","--spec",str(baseline/"diagram.json"),"--out",str(baseline),"--formats","pdf,png"],capture_output=True,text=True)
if build.returncode:
    raise RuntimeError("Baseline build failed: "+build.stdout+build.stderr)
records.append({"name":"same_content_v01_renderer_comparison","status":"generated_for_visual_review","nodes":len(nodes),"claims":len(paperfacts["claims"]),
                "canvas_mm":[180,120.6],"v01_commit":old_commit,"v01_script_sha256":digest(old_script),"source_sha256":digest(ROOT/"drafts/paper-redraw/source-notes.txt"),
                "limitation":"Same selected content; diagram primitives differ. This is not a base-Agent vs Skill-Agent test."})
repaired=OUT/"v2-simple-labels"
repaired.mkdir(exist_ok=True)
resolved,report=figure.validate(copy.deepcopy(spec),baseline)
assert not report["errors"],report["errors"]
figure.write_svg(resolved,report,repaired/"figure.svg")
save_json(repaired/"export-checks.json",export_svg(repaired/"figure.svg",repaired,300,("pdf","png")))
labels={node["id"]:node["_lines"] for node in resolved["nodes"]}
assert labels["delivery"]==["Lentiviral","delivery"]
assert labels["sequencing"]==["Guide","sequencing"]
oversized=copy.deepcopy(spec)
oversized["nodes"][0]["label"]="AnUnbreakableScientificIdentifierThatCannotFit"
_,bad=figure.validate(oversized,baseline)
assert any("unbroken label token exceeds" in err for err in bad["errors"])
records.append({"name":"word_preserving_layout_regression","status":"passed","delivery_lines":labels["delivery"],"sequencing_lines":labels["sequencing"],"overlong_identifier":"rejected; not silently split"})
save_json(OUT/"evaluation.json",{"checks":records,"official_benchmark":False})
print(json.dumps({"checks":records},ensure_ascii=False,indent=2))
