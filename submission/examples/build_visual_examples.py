#!/usr/bin/env python3
"""Two editable composition examples, using explicitly synthetic source facts."""
from pathlib import Path
import argparse
import math
import sys
import shutil

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
from scene import Scene, PALETTE as P
from common import digest, export_svg, save_json


CLAIMS = {
    "bio": [
        ("culture-to-plate", "culture", "plate", 2),
        ("plate-to-imager", "plate", "microscope", 3),
        ("imager-to-field", "microscope", "field", 3),
        ("image-to-mask", "field", "mask", 4),
        ("mask-to-features", "mask", "feature-table", 4),
        ("channels-to-overlay", "registered-channels", "combined", 5),
    ],
    "net": [
        ("input-e1", "input", "e1", 7), ("e1-e2", "e1", "e2", 7), ("e2-e3", "e2", "e3", 7),
        ("e1-fusion", "e1", "fusion", 8), ("e2-fusion", "e2", "fusion", 8), ("e3-fusion", "e3", "fusion", 8),
        ("fusion-head", "fusion", "head", 9), ("head-output", "head", "output", 9),
        ("align-in-0", "input-f0", "align", 10), ("align-in-1", "input-f1", "align", 10),
        ("align-in-2", "input-f2", "align", 10), ("align-stack", "align", "aligned-features", 10),
        ("stack-concat", "aligned-features", "concat", 10), ("concat-mix", "concat", "mix", 10),
        ("mix-fused", "mix", "fused", 10),
    ],
}


def manifest(kind):
    source = HERE / "visual-source.txt"
    lines = source.read_text(encoding="utf-8").splitlines()
    used = sorted({c[3] for c in CLAIMS[kind]})
    return {"sources": [{"id": "brief", "path": "source.txt", "sha256": digest(source), "version": "synthetic visual fixture v2"}],
            "fixture": "synthetic; no experimental observations or performance results",
            "evidence": [{"id": f"line-{n}", "source": "brief", "locator": {"kind": "lines", "start": n}, "excerpt": lines[n-1]} for n in used],
            "claims": [{"id": "claim-"+name, "subject": subject, "predicate": "flow",
                        "object": obj, "evidence": [f"line-{n}"]} for name,subject,obj,n in CLAIMS[kind]]}


def link(s, ident, d, source, target, color=P["ink"]):
    s.arrow(ident, d, source=source, target=target, claim="claim-" + ident, color=color)


def cells(s, ident, x, y, width, height, mode="overlay"):
    g = s.group(ident)
    s.rect(ident + "-field", x, y, width, height, fill="#152B3A", radius=3, parent=g)
    positions = [(.22,.26,.11),(.52,.22,.085),(.77,.31,.105),(.35,.65,.13),(.72,.72,.115)]
    for i, (cx, cy, r) in enumerate(positions):
        cx, cy, r = x+cx*width, y+cy*height, r*min(width,height)
        if mode in {"overlay", "membrane", "mask"}:
            rx=r*1.35
            outline=(f"M {cx-rx} {cy} C {cx-rx*1.2} {cy-r*.65} {cx-rx*.4} {cy-r*1.2} {cx} {cy-r} "
                     f"C {cx+rx*.6} {cy-r*1.1} {cx+rx*1.2} {cy-r*.35} {cx+rx} {cy} "
                     f"C {cx+rx*.9} {cy+r*.9} {cx+rx*.2} {cy+r*1.2} {cx} {cy+r} "
                     f"C {cx-rx*.65} {cy+r*1.1} {cx-rx*1.15} {cy+r*.5} {cx-rx} {cy} Z")
            s.path(f"{ident}-membrane-{i}",outline,stroke="#76D2BD",fill="#237F86" if mode=="mask" else "none",sw=1.5,parent=g)
        if mode in {"overlay", "nuclei"}:
            for j in range(6):
                theta=2*math.pi*j/6+i*.2
                s.ellipse(f"{ident}-nucleus-{i}-{j}", cx+math.cos(theta)*r*.75, cy+math.sin(theta)*r*.55,
                          r*.16,r*.2,fill="#99B8F0",parent=g)
        if mode in {"overlay", "marker"}:
            for j, (dx,dy) in enumerate([(-.8,-.35),(.7,.2),(.4,-.65)]):
                s.ellipse(f"{ident}-spot-{i}-{j}", cx+dx*r, cy+dy*r, 1.4, 1.4, fill="#E8B67F", parent=g)
    return g


def biomedical():
    s = Scene(1200, 730, 180, "Organoid imaging workflow — synthetic illustration",
              "Editable demonstration. No real images, results, effect sizes or clinical claims.")
    s.panel("overview", "a", "Organoid perturbation and image-based profiling", 28, 12, 1144, 324)
    # Four equally spaced stages; the objects carry the biological meaning.
    stages = [("Culture expansion",156),("Paired perturbations",448),("Image acquisition",740),("Object-level analysis",1032)]
    for i, (label,cx) in enumerate(stages):
        s.text(f"stage-{i}", label, cx, 72, size=18, weight="bold", anchor="middle")
        s.path(f"stage-rule-{i}", f"M {cx-104} 86 H {cx+104}", P["teal"] if i%2==0 else P["blue"], sw=2)
    s.asset("culture-dish","culture",64,158,183,110)
    s.asset("organoid","organoid-1",97,114,55,55)
    s.asset("organoid","organoid-2",159,130,38,38)
    s.path("culture-seeding", "M 128 167 L 141 192", P["line"], sw=1.4, stroke_dasharray="3 4")
    s.asset("plate-96","plate",343,130,214,135)
    # Two small semantic condition labels, not invented measurements.
    s.ellipse("ref-key",350,288,4,4,fill=P["teal"])
    s.text("ref-label","Reference",362,294,size=16)
    s.ellipse("pert-key",466,288,4,4,fill=P["orange"])
    s.text("pert-label","Perturbed",478,294,size=16)
    s.asset("microscope","microscope",661,109,174,170)
    cells(s,"field",927,118,86,76)
    cells(s,"mask",1037,118,86,76,"mask")
    link(s,"image-to-mask","M 1018 156 H 1030","field","mask",P["teal"])
    s.text("raw-label","Channels",970,214,size=16,anchor="middle")
    s.text("mask-label","Objects",1080,214,size=16,anchor="middle")
    s.rect("feature-table",944,236,163,57,fill=P["blue_light"],radius=3)
    for i in range(1,3): s.path(f"table-h{i}",f"M 944 {236+i*19} H 1107","#BDCDD9",sw=.8)
    for i in range(1,4): s.path(f"table-v{i}",f"M {944+i*40.75} 236 V 293","#BDCDD9",sw=.8)
    s.text("features-label","Per-object features",1026,318,size=16,anchor="middle")
    link(s,"culture-to-plate","M 266 192 H 319","culture","plate")
    link(s,"plate-to-imager","M 573 192 H 629","plate","microscope")
    link(s,"imager-to-field","M 850 156 H 902","microscope","field")
    link(s,"mask-to-features","M 1080 220 V 230","mask","feature-table",P["teal"])
    s.text("culture-caption","3D culture",156,294,size=16,color=P["muted"],anchor="middle")
    s.text("imager-caption","Matched imaging settings",741,294,size=16,color=P["muted"],anchor="middle")
    s.path("row-rule","M 28 348 H 1172","#CDD8DE",sw=1)
    # Lower detail panels expand acquisition and the output measurements.
    s.panel("acquisition", "b", "Registered channels",28,366,577,296)
    s.panel("readouts", "c", "Morphology readouts",650,366,522,296)
    channel_group=s.group("registered-channels")
    for i,(mode,label,col) in enumerate([("nuclei","Nuclei","#99B8F0"),("membrane","Membrane","#76D2BD"),("marker","Marker","#E8B67F")]):
        x=49+i*125
        cell_group=cells(s,"channel-"+mode,x,429,104,101,mode)
        s.layers["artwork"].remove(cell_group)
        channel_group.append(cell_group)
        s.text("channel-label-"+mode,label,x+52,555,size=16,anchor="middle",color=P["muted"])
        s.path("channel-key-"+mode,f"M {x+25} 568 H {x+79}",col,sw=3)
    cells(s,"combined",454,429,132,128)
    s.text("overlay-label","Overlay",520,582,size=16,anchor="middle")
    s.path("channel-bracket","M 49 598 V 610 H 403 V 598",P["line"],sw=1.3)
    s.text("registration-label","Same field · spatially aligned",224,638,size=16,anchor="middle",color=P["muted"])
    link(s,"channels-to-overlay","M 414 478 H 443","registered-channels","combined",P["teal"])
    # Native paths illustrate measurement definitions, not biological responses.
    shape="M 0 -38 C 20 -49 46 -23 41 -1 C 51 25 18 43 -3 37 C -30 44 -48 15 -39 -6 C -49 -24 -20 -46 0 -38 Z"
    for i,(label,sub) in enumerate([("Area","Object footprint"),("Boundary","Shape descriptor"),("Count","Objects per field")]):
        cx=735+i*178
        if i<2:
            g=s.group(f"readout-{i}",transform=f"translate({cx} 483)")
            s.path(f"readout-shape-{i}",shape,P["teal"],P["teal_light"] if i==0 else "none",sw=2,parent=g)
            if i==0:
                for j in range(-2,3):
                    s.path(f"area-hatch-{j}",f"M {-22+j*5} -20 L {2+j*5} 20",P["teal"],sw=.8,opacity=.35,parent=g)
            else:
                segments=[((0,-38),(20,-49),(46,-23),(41,-1)),((41,-1),(51,25),(18,43),(-3,37)),
                          ((-3,37),(-30,44),(-48,15),(-39,-6)),((-39,-6),(-49,-24),(-20,-46),(0,-38))]
                for j,points in enumerate(segments):
                    for k,t in enumerate((0,1/3,2/3)):
                        weights=((1-t)**3,3*(1-t)**2*t,3*(1-t)*t*t,t**3)
                        px=sum(a*p[0] for a,p in zip(weights,points)); py=sum(a*p[1] for a,p in zip(weights,points))
                        s.ellipse(f"boundary-point-{j}-{k}",px,py,2.8,2.8,fill=P["teal"],parent=g)
        else:
            cells(s,"count-field",cx-51,438,102,96,"mask")
        s.text(f"readout-title-{i}",label,cx,571,size=18,weight="bold",anchor="middle")
        s.text(f"readout-detail-{i}",sub,cx,597,size=15.5,color=P["muted"],anchor="middle")
    s.text("paired-summary","Compare conditions using matched readouts",916,638,size=16,color=P["muted"],anchor="middle")
    s.path("bottom-rule","M 28 677 H 1172","#CDD8DE",sw=1)
    s.text("fixture-note","Schematic example · synthetic fields · no measured treatment effect",28,707,size=15,color=P["muted"])
    return s, manifest("bio")


def phantom(s,ident,x,y,w,mask=False):
    g=s.group(ident)
    s.rect(ident+"-bg",x,y,w,w,fill="#173043" if not mask else "#F2F5F6",parent=g)
    s.ellipse(ident+"-outer",x+w*.5,y+w*.52,w*.36,w*.39,fill="#869BA9" if not mask else "none",parent=g)
    s.ellipse(ident+"-inner",x+w*.5,y+w*.53,w*.24,w*.29,fill="#3F5A6C" if not mask else "none",parent=g)
    s.path(ident+"-target",f"M {x+w*.35} {y+w*.3} C {x+w*.62} {y+w*.16} {x+w*.72} {y+w*.55} {x+w*.59} {y+w*.69} C {x+w*.33} {y+w*.83} {x+w*.19} {y+w*.53} {x+w*.35} {y+w*.3} Z",
           P["teal"],P["teal"] if mask else "#C9D6DE",sw=1.5,parent=g)
    return g


def network():
    s=Scene(1200,710,180,"Multi-scale feature fusion — synthetic method diagram",
            "Synthetic architecture and phantom; not a reproduction or experimental result.")
    s.panel("pipeline","a","Multi-scale encoding and dense prediction",28,12,1144,307)
    phantom(s,"input",50,124,113)
    s.text("input-label","Input image",106,270,size=17,anchor="middle")
    s.text("input-note","Synthetic phantom",106,296,size=15,color=P["muted"],anchor="middle")
    configs=[("e1",239,118,82,110,3,"Fine scale"),("e2",420,142,65,84,4,"Mid scale"),("e3",583,166,48,60,5,"Coarse scale")]
    for i,(ident,x,y,w,h,depth,label) in enumerate(configs):
        s.feature_stack(ident,x,y,w,h,depth,P["blue"],P["blue_light"])
        s.text(ident+"-label",f"Encoder {i+1}",x+w*.5+6,270,size=17,weight="bold",anchor="middle")
        s.text(ident+"-scale",label,x+w*.5+6,296,size=15,color=P["muted"],anchor="middle")
    s.rect("fusion",734,126,145,111,fill=P["teal_light"],stroke=P["teal"],stroke_width=1.5,radius=7)
    s.text("fusion-label","Multi-scale\nfusion",806,168,size=20,weight="bold",anchor="middle",color=P["teal"])
    s.rect("head",924,126,69,111,fill=P["orange_light"],stroke=P["orange"],stroke_width=1.4,radius=5)
    s.text("head-label","Seg.\nhead",958,167,size=17,anchor="middle")
    phantom(s,"output",1052,124,113,True)
    s.text("output-label","Output mask",1108,270,size=17,anchor="middle")
    link(s,"input-e1","M 176 181 H 224","input","e1")
    link(s,"e1-e2","M 342 181 H 405","e1","e2")
    link(s,"e2-e3","M 511 193 H 569","e2","e3")
    link(s,"e3-fusion","M 663 196 H 721","e3","fusion",P["blue"])
    link(s,"e2-fusion","M 456 124 V 97 H 699 V 167 H 729","e2","fusion",P["blue"])
    link(s,"e1-fusion","M 280 105 V 65 H 717 V 144 H 729","e1","fusion",P["blue"])
    link(s,"fusion-head","M 888 181 H 913","fusion","head",P["teal"])
    link(s,"head-output","M 1004 181 H 1041","head","output")
    s.path("network-divider","M 28 330 H 1172","#CDD8DE",sw=1)
    s.panel("detail","b","Fusion module: align, concatenate, mix",28,349,1144,293)
    # Dashed callout encodes magnification, never biological flow.
    s.arrow("fusion-callout","M 806 244 V 315 H 1145 V 395",color=P["line"],sw=1.2,relation="callout")
    s.rect("detail-tint",38,399,1124,248,fill="#F5F9FA",radius=8,parent=s.layers["background"])
    for i,(x,y,w,h,depth) in enumerate([(130,431,58,50,2),(140,501,48,44,3),(150,565,38,38,4)]):
        s.feature_stack(f"input-f{i}",x,y,w,h,depth,P["blue"],P["blue_light"])
        s.text(f"input-f{i}-label",f"F{i+1}",94,y+h/2+5,size=17,anchor="middle",color=P["blue"])
    s.rect("align",330,430,120,180,fill="#FFFFFF",stroke="#A6BAC7",stroke_width=1.2,radius=5)
    s.text("align-text","Align\nresolution",390,501,size=18,anchor="middle")
    for i,(sx,sy) in enumerate([(202,456),(207,523),(212,584)]):
        d=f"M {sx} {sy} H 319"
        link(s,f"align-in-{i}",d,f"input-f{i}","align",P["blue"])
    aligned_group=s.group("aligned-features")
    for i,(col,light) in enumerate([(P["blue"],P["blue_light"]),(P["teal"],P["teal_light"]),(P["violet"],P["violet_light"])]):
        group=s.feature_stack(f"aligned-{i}",499+i*44,470-i*15,54,111,2,col,light)
        s.layers["artwork"].remove(group)
        aligned_group.append(group)
    s.text("aligned-label","Common grid",571,623,size=17,anchor="middle")
    link(s,"align-stack","M 461 520 H 484","align","aligned-features",P["blue"])
    s.rect("concat",678,448,55,143,fill=P["teal_light"],stroke=P["teal"],stroke_width=1.4,radius=3)
    s.text("concat-text","Concat",705,526,size=16,anchor="middle",transform="rotate(-90 705 526)")
    link(s,"stack-concat","M 657 520 H 667","aligned-features","concat",P["teal"])
    s.rect("mix",785,466,119,109,fill=P["orange_light"],stroke=P["orange"],stroke_width=1.3,radius=5)
    s.text("mix-label","Convolution\nmixing",844,511,size=17,anchor="middle")
    link(s,"concat-mix","M 744 520 H 774","concat","mix",P["teal"])
    s.feature_stack("fused",977,462,87,113,4,P["teal"],P["teal_light"])
    link(s,"mix-fused","M 916 520 H 964","mix","fused",P["orange"])
    s.text("fused-label","Fused features",1026,623,size=17,weight="bold",anchor="middle",color=P["teal"])
    s.text("network-note","Synthetic architecture · feature maps are symbolic · no benchmark results",28,693,size=15,color=P["muted"])
    return s,manifest("net")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",required=True)
    args=parser.parse_args()
    out=Path(args.out).resolve()
    package=HERE.parent.resolve()
    if out==package or package in out.parents:
        parser.error("Generated binary figures must stay outside the text-only skill package")
    for name, builder in [("organoid-workflow",biomedical),("multiscale-network",network)]:
        dest=out/name
        dest.mkdir(parents=True,exist_ok=True)
        s,facts=builder()
        shutil.copyfile(HERE/"visual-source.txt",dest/"source.txt")
        svg=s.save(dest/"figure.svg",facts)
        save_json(dest/"export-checks.json",export_svg(svg,dest,300,("pdf","png")))
        save_json(dest/"source-facts.json",facts)
        print(str(svg),flush=True)


if __name__=="__main__":
    main()
