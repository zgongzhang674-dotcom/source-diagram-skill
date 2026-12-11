"""Recompose a disclosed subset of ENCODE Fig.1a; not an official challenge answer."""
from pathlib import Path
import math
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"submission/scripts"))
from scene import Scene,PALETTE as P
from common import digest,save_json,export_svg

OUT=ROOT/"drafts/paper-redraw"
SOURCE=OUT/"source-notes.txt"
RELATIONS=[
    ("repress", "complex", "transcription", "inhibition", 3),
    ("library-delivery", "library", "delivery", "sequence", 4),
    ("delivery-phenotype", "delivery", "phenotyping", "sequence", 4),
    ("phenotype-sequence", "phenotyping", "sequencing", "sequence", 5),
    ("sequence-analysis", "sequencing", "analysis", "sequence", 5),
    ("analysis-validation", "analysis", "validation", "sequence", 5),
]
ENTITY_LINES={"complex":3,"transcription":3,"library":4,"delivery":4,"phenotyping":4,
              "sequencing":5,"analysis":5,"validation":5,"growth":6,"protein-sort":6,"rna-sort":6}


def cell(s,ident,x,y,r=18,color=P["teal"],parent=None):
    g=s.group(ident,parent)
    s.ellipse(ident+"-membrane",x,y,r,r*.87,fill="#EEF6F3",stroke=color,stroke_width=1.3,parent=g)
    s.ellipse(ident+"-cytoplasm",x,y,r*.82,r*.70,fill="#E1EEEA",parent=g)
    s.ellipse(ident+"-nucleus",x-r*.15,y+r*.04,r*.35,r*.32,fill="#BCCCD2",stroke="#8DA6B2",stroke_width=.8,parent=g)
    s.path(ident+"-guide",f"M {x+r*.25} {y-r*.45} q 5 4 0 8 t 0 8",color,sw=2,parent=g)
    return g


def rna(s,ident,x,y,color,parent=None):
    s.path(ident,f"M {x} {y} q -8 9 0 17 t 0 17 t 0 17",color,sw=3,parent=parent)


def main():
    s=Scene(1200,804,180,"CRISPRi pooled screening — source-bound redraw",
            "A recomposed subset of Yao et al. Nature Methods 2024 Fig.1a. New vector artwork; not quantitative results.")
    s.panel("mechanism-panel","a","CRISPRi: transcriptional repression",26,12,1148,243)
    s.rect("mechanism-bg",26,54,1148,209,fill="#F5F8FA",radius=8,parent=s.layers["background"])
    # DNA is continuous: this is repression, not a nuclease cut.
    dna=s.group("target-dna")
    for offset,col in [(0,"#82949C"),(9,"#B7C4CA")]:
        s.path(f"dna-{offset}",f"M 78 {189+offset} H 693",col,sw=2,parent=dna)
    for i in range(47):
        x=82+i*13
        s.path(f"base-{i}",f"M {x} 189 V 198","#A9B9C0",sw=1,parent=dna)
    s.rect("target-site",217,186,123,17,fill=P["teal_light"],stroke=P["teal"],stroke_width=1.3,parent=dna)
    complex_group=s.group("complex")
    s.path("dcas9-protein","M 202 151 C 180 123 206 88 233 101 C 243 70 287 70 300 98 C 336 88 363 123 345 148 C 369 177 341 199 311 183 C 293 206 248 191 244 178 C 218 185 192 173 202 151 Z",
           "#6E8B9D","#CBDFE8",sw=1.6,parent=complex_group)
    s.ellipse("krab-domain",346,109,47,25,fill="#ECD8D8",stroke="#AA6B6E",stroke_width=1.5,parent=complex_group)
    s.text("dcas9-label","dCas9",270,131,size=21,weight="bold",anchor="middle")
    s.text("krab-label","KRAB",346,115,size=18,weight="bold",anchor="middle",color="#8B5155")
    s.path("guide-rna","M 180 175 H 258 Q 271 175 271 162 V 150 Q 271 140 260 140 Q 249 140 249 150 V 161",P["teal"],sw=3.5)
    s.text("guide-label","sgRNA",122,160,size=18,color=P["teal"])
    s.text("locus-label","Target locus",279,237,size=17,anchor="middle",color=P["muted"])
    trans=s.group("transcription")
    s.rect("gene",514,182,154,24,fill="#5C6B74",radius=1,parent=trans)
    s.path("transcript-indicator","M 527 177 V 157 H 561 L 555 152 M 561 157 L 555 162",P["ink"],sw=1.6,parent=trans)
    s.text("transcription-label","Transcription",591,237,size=17,anchor="middle")
    s.arrow("repress","M 400 110 H 545 V 148",color="#A65E65",sw=2.5,relation="inhibition",source="complex",target="transcription",claim="c-repress")
    s.text("repress-label","Repression",497,90,size=17,color="#A65E65",anchor="middle")
    s.text("mechanism-explainer","Nuclease-inactive Cas9\nwith a repressive domain",802,116,size=19)
    s.path("mechanism-explain-rule","M 801 160 H 1128","#C2D1D9",sw=1)
    s.text("no-cut-label","DNA remains uncut in this schematic",802,193,size=16,color=P["muted"])
    s.text("not-scale","Schematic · not molecular scale",802,230,size=16,color=P["muted"])
    # Six equal-width steps. Arrows express experimental sequence only.
    s.panel("screen-panel","b","Pooled screen: delivery to validation",26,285,1148,196)
    lib=s.group("library")
    for i,col in enumerate([P["blue"],P["teal"],P["orange"],P["violet"],P["blue"]]):
        rna(s,f"library-guide-{i}",91+i*13,346+(i%2)*6,col,lib)
    delivery=s.group("delivery")
    for i,(x,y) in enumerate([(282,373),(318,354),(333,392)]): cell(s,f"delivered-cell-{i}",x,y,19,[P["teal"],P["blue"],P["violet"]][i],delivery)
    for i in range(3):
        x=267+i*18
        s.ellipse(f"virus-{i}",x,331,5,5,fill=P["orange_light"],stroke=P["orange"],stroke_width=1.1,parent=delivery)
        for j in range(6):
            t=j*math.pi/3
            s.path(f"virus-spike-{i}-{j}",f"M {x+5*math.cos(t)} {331+5*math.sin(t)} L {x+8*math.cos(t)} {331+8*math.sin(t)}",P["orange"],sw=.9,parent=delivery)
    phenotype=s.group("phenotyping")
    for i,col in enumerate([P["teal"],P["orange"],P["violet"]]):
        cell(s,f"phenotype-cell-{i}",492+(i-1)*29,362+(i%2)*25,17,col,phenotype)
    s.path("phenotype-bracket","M 448 406 H 535",P["muted"],sw=1.4,parent=phenotype)
    seq=s.group("sequencing")
    s.rect("sequencer-body",639,337,92,71,fill="#E7EEF2",stroke="#7B8D98",stroke_width=1.5,radius=5,parent=seq)
    s.rect("sequencer-screen",651,349,51,31,fill="#344F62",radius=2,parent=seq)
    for i,col in enumerate([P["teal"],P["orange"],P["violet"]]):
        s.path(f"readout-wave-{i}",f"M 656 {358+i*7} h 7 l 5 -4 l 4 5 h 8 l 5 -3 h 9",col,sw=1.1,parent=seq)
    s.rect("sequencer-slot",649,390,66,5,fill="#A7B6BE",radius=2,parent=seq)
    ana=s.group("analysis")
    for i,col in enumerate([P["teal"],P["blue"],P["violet"]]):
        s.rect(f"analysis-strip-{i}",826,347+i*19,94,11,fill="#EAF0F3",parent=ana)
        for j in range(4): s.rect(f"analysis-band-{i}-{j}",835+j*20,350+i*19,12,5,fill=col,opacity=.35+.15*j,parent=ana)
    val=s.group("validation")
    for i in range(2):
        s.ellipse(f"validation-well-{i}",1044+i*42,370,18,24,fill=P["teal_light"] if not i else P["orange_light"],stroke=P["line"],stroke_width=1.2,parent=val)
        cell(s,f"validation-cell-{i}",1044+i*42,371,10,P["teal"] if not i else P["orange"],val)
    xs=[117,309,501,693,885,1077]
    for i,(title,detail) in enumerate([("Guide library","Pooled sgRNAs"),("Lentiviral delivery","Low multiplicity"),("Phenotype assay","Alternatives in c"),("Guide sequencing","Readout"),("Abundance analysis","Between conditions"),("Guide validation","Individual effects")]):
        s.text(f"screen-title-{i}",title,xs[i],440,size=17,weight="bold",anchor="middle")
        s.text(f"screen-detail-{i}",detail,xs[i],465,size=16,color=P["muted"],anchor="middle")
    for i,(name,a,b,rel,n) in enumerate(RELATIONS[1:]):
        s.arrow(name,f"M {xs[i]+64} 373 H {xs[i+1]-65}",relation=rel,source=a,target=b,claim="c-"+name)
    s.path("panel-divider","M 26 491 H 1174","#C9D5DB",sw=1)
    s.panel("phenotype-panel","c","Alternative phenotype measurements",26,509,1148,204)
    # Three alternatives; no arrows between them and no fabricated result plots.
    for x in (410,800): s.path(f"phenotype-separator-{x}",f"M {x} 555 V 714","#D8E1E5",sw=1)
    g=s.group("growth")
    cell(s,"growth-single",90,611,21,P["teal"],g)
    for i,(x,y) in enumerate([(235,589),(272,608),(235,630)]): cell(s,f"growth-multiple-{i}",x,y,19,P["teal"],g)
    s.path("growth-transition","M 132 611 H 185 L 179 606 M 185 611 L 179 616",P["ink"],sw=1.7,parent=g)
    s.text("growth-title","Growth selection",210,682,size=18,weight="bold",anchor="middle")
    s.text("growth-note","Population abundance",210,708,size=16,color=P["muted"],anchor="middle")
    g=s.group("protein-sort")
    cell(s,"protein-cell",490,611,27,P["blue"],g)
    for i in range(3):
        x=464+i*22
        s.path(f"antibody-{i}",f"M {x} 580 V 567 M {x} 567 l -6 -7 M {x} 567 l 6 -7",P["blue"],sw=2,parent=g)
    for i,color in enumerate(["#BAD1E3",P["blue"]]):
        cell(s,f"protein-bin-{i}",644+i*69,610,23,color,g)
    s.path("protein-sort-path","M 531 611 H 595 M 595 611 L 620 591 M 595 611 L 620 630",P["ink"],sw=1.5,parent=g)
    s.text("protein-title","Antibody-based sorting",606,682,size=18,weight="bold",anchor="middle")
    s.text("protein-note","Protein-associated signal",606,708,size=16,color=P["muted"],anchor="middle")
    g=s.group("rna-sort")
    cell(s,"rna-cell",881,610,31,P["violet"],g)
    for i in range(3):
        xx=866+i*14
        s.path(f"rna-signal-{i}",f"M {xx} 595 q -3 4 0 8 t 0 8",P["violet"],sw=1.8,parent=g)
        s.ellipse(f"probe-{i}",xx+2,601,2.4,2.4,fill=P["orange"],parent=g)
    for i,color in enumerate(["#CFC4DF",P["violet"]]):cell(s,f"rna-bin-{i}",1039+i*65,610,23,color,g)
    s.path("rna-sort-path","M 924 611 H 987 M 987 611 L 1010 591 M 987 611 L 1010 630",P["ink"],sw=1.5,parent=g)
    s.text("rna-title","FlowFISH sorting",997,682,size=18,weight="bold",anchor="middle")
    s.text("rna-note","RNA-associated signal",997,708,size=16,color=P["muted"],anchor="middle")
    s.path("footer-rule","M 26 735 H 1174","#C9D5DB",sw=1)
    s.text("citation","Based on Yao et al., Nature Methods (2024), Fig. 1a · selected CRISPRi workflow",26,762,size=16.5,color=P["muted"])
    s.text("disclosure","Recomposed vectors; other branches and quantitative panels omitted. No experimental results plotted.",26,789,size=16.5,color=P["muted"])
    notes=SOURCE.read_text(encoding="utf-8").splitlines()
    facts={"sources":[{"id":"curator-notes","path":"source-notes.txt","sha256":digest(SOURCE),
                       "version":"publisher article and Fig.1a checked 2026-12-11","kind":"curator_paraphrase",
                       "primary_url":"https://www.nature.com/articles/s41592-024-02216-7"}],
           "evidence":[{"id":f"e{i}","source":"curator-notes","locator":{"kind":"lines","start":i},"excerpt":notes[i-1]} for i in (3,4,5,6)],
           "entities":[{"id":e,"evidence":[f"e{n}"]} for e,n in ENTITY_LINES.items()],
           "claims":[{"id":"c-"+name,"subject":a,"object":b,"predicate":rel,"evidence":[f"e{n}"]} for name,a,b,rel,n in RELATIONS],
           "scope":"Selected CRISPRi workflow from Fig.1a; excludes other modalities and targeting strategies, drug-response and reporter readouts, all quantitative panels.",
           "omitted_claims":{},
           "primary_material_review":"Publisher article Results and Fig.1a visually read by agent; notes are not primary text."}
    s.save(OUT/"figure.svg",facts)
    save_json(OUT/"source-facts.json",facts)
    save_json(OUT/"export-checks.json",export_svg(OUT/"figure.svg",OUT,300,("pdf","png")))
    print(str(OUT/"figure.svg"))


if __name__=="__main__":main()
