"""Original vector recomposition of a disclosed subset of Kim et al. (2011) Fig.8.

The paper, figure and Discussion were actually inspected. This is a historical
paper-specific mechanism example, not an assertion of universal current consensus.
"""
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'submission/scripts'))
from scene import Scene, PALETTE as P
from common import digest,save_json,export_svg

OUT=ROOT/'drafts/conditional-mechanism'
NOTES='''SOURCE: Curator paraphrases of Kim, Kundu, Viollet and Guan, Nature Cell Biology (2011), doi:10.1038/ncb2152; Fig.8, Fig.2 caption and Discussion inspected 2026-12-12. https://pmc.ncbi.nlm.nih.gov/articles/PMC3987946/
SCOPE: Paper-reported glucose response model using mouse Ulk1 residue numbering. Conceptual vector objects, not molecular structures or measured results. TSC/Rheb intermediates are summarized; other nutrient responses are excluded.
HIGH: In glucose-sufficient conditions the model has inactive AMPK and active mTORC1. mTORC1 phosphorylation of Ulk1 Ser757 prevents AMPK association and activation; Ulk1 is inactive.
LOW: In glucose-starved conditions AMPK suppresses mTORC1 through TSC2 and Raptor, reducing Ulk1 Ser757 phosphorylation. AMPK associates with Ulk1 and activates it by phosphorylation of Ser317 and Ser777. Active Ulk1 promotes autophagy.
COMPLEX: Fig.8 depicts Ulk1 with Atg13 and FIP200. AMPK is associated with the active complex in the low-glucose model.
LIMIT: Discussion states that mouse Ulk1 Ser777 is not conserved in human Ulk1. This diagram does not generalize these residue labels to humans or summarize later literature.
'''


def protein(s,ident,label,x,y,w=130,h=58,fill=None,stroke=None,parent=None):
    g=s.group(ident,parent)
    s.ellipse(ident+'-body',x,y,w/2,h/2,fill=fill or P['blue_light'],
              stroke=stroke or P['blue'],stroke_width=1.7,parent=g)
    s.text(ident+'-label',label,x,y+7,size=21,weight='bold',anchor='middle',parent=g)
    return g


def phosphate(s,ident,x,y,label,color,parent):
    s.ellipse(ident,x,y,13,13,fill='#FFFFFF',stroke=color,stroke_width=2,parent=parent)
    s.text(ident+'-p','P',x,y+5,size=17,color=color,weight='bold',anchor='middle',parent=parent)
    s.text(ident+'-site',label,x,y-24,size=18,color=color,anchor='middle',parent=parent)


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    src=OUT/'source-notes.txt';src.write_text(NOTES,encoding='utf-8')
    s=Scene(1200,760,180,title='Conditional ULK1 regulation — Kim et al. (2011)',
            description='Selected historical paper model, mouse Ulk1 numbering. New editable vectors; not a comprehensive current pathway.')
    s.text('figure-title','Glucose-dependent regulation of ULK1',28,34,size=27,weight='bold')
    s.text('scope','Mouse Ulk1 numbering · model reported by Kim et al. (2011)',28,65,size=18,color=P['muted'])
    s.path('divider','M 600 99 V 615','#CED8DD',sw=1)
    s.text('panel-a','a',28,113,size=25,weight='bold')
    s.text('high-condition','Glucose sufficient',64,112,size=23,weight='bold')
    s.text('panel-b','b',628,113,size=25,weight='bold')
    s.text('low-condition','Glucose starved',664,112,size=23,weight='bold')

    protein(s,'high-ampk','AMPK',150,201,fill='#F1F4F5',stroke='#91A3AC')
    s.text('high-ampk-state','Inactive',150,254,size=18,anchor='middle',color=P['muted'])
    protein(s,'high-mtor','mTORC1',430,201,150,fill=P['orange_light'],stroke=P['orange'])
    s.text('high-mtor-state','Active',430,254,size=18,anchor='middle',color=P['orange'])
    high=s.group('high-complex')
    protein(s,'high-ulk','ULK1',310,399,158,72,P['violet_light'],P['violet'],high)
    protein(s,'high-atg13','ATG13',426,365,112,49,'#F3F1F7',P['violet'],high)
    protein(s,'high-fip200','FIP200',430,439,120,49,'#F3F1F7',P['violet'],high)
    phosphate(s,'s757',267,371,'Ser757',P['orange'],high)
    s.text('high-ulk-state','Inactive ULK1',310,506,size=21,weight='bold',anchor='middle')
    s.text('binding-blocked','AMPK association is blocked',310,537,size=18,anchor='middle',color=P['muted'])
    s.text('high-phosphorylation','Ser757 phosphorylation',315,295,size=18,anchor='middle',color=P['orange'])
    s.arrow('high-inhibits','M 506 201 H 546 V 315 H 310 V 352',color=P['orange'],relation='inhibition',
            source='high-mtor',target='high-ulk',claim='c-high',condition_labels=['high-condition','scope'])

    protein(s,'low-ampk','AMPK',750,201,fill=P['teal_light'],stroke=P['teal'])
    s.text('low-ampk-state','Active',750,254,size=18,anchor='middle',color=P['teal'])
    protein(s,'low-mtor','mTORC1',1040,201,150,fill='#F1F4F5',stroke='#91A3AC')
    s.text('low-mtor-state','Suppressed',1040,254,size=18,anchor='middle',color=P['muted'])
    s.text('mediators','via TSC2 / Raptor',897,177,size=17,anchor='middle',color=P['orange'])
    s.arrow('low-suppresses','M 820 201 H 958',color=P['orange'],relation='inhibition',
            source='low-ampk',target='low-mtor',claim='c-low-mtor',condition_labels=['low-condition','scope'])
    low=s.group('low-complex')
    protein(s,'low-ulk','ULK1',910,399,158,72,P['violet_light'],P['violet'],low)
    protein(s,'low-atg13','ATG13',1026,365,112,49,'#F3F1F7',P['violet'],low)
    protein(s,'low-fip200','FIP200',1030,439,120,49,'#F3F1F7',P['violet'],low)
    protein(s,'bound-ampk','AMPK',800,463,128,53,P['teal_light'],P['teal'],low)
    phosphate(s,'s317',865,370,'Ser317',P['teal'],low)
    phosphate(s,'s777',945,370,'Ser777',P['teal'],low)
    s.text('low-s757','Ser757 phosphorylation reduced',905,304,size=17,anchor='middle',color=P['muted'])
    s.arrow('low-activates','M 681 201 H 648 V 399 H 821',color=P['teal'],relation='activation',
            source='low-ampk',target='low-ulk',claim='c-low-ulk',condition_labels=['low-condition','scope'])
    s.arrow('binding','M 840 446 L 865 427',color=P['teal'],relation='binding',
            source='bound-ampk',target='low-ulk',claim='c-binding',condition_labels=['low-condition','scope'])
    s.text('low-ulk-state','Active ULK1',910,506,size=21,weight='bold',anchor='middle')
    s.text('autophagy','Autophagy',910,589,size=24,weight='bold',anchor='middle')
    s.arrow('autophagy-activation','M 910 521 V 557',color=P['teal'],relation='activation',
            source='low-ulk',target='autophagy',claim='c-autophagy',condition_labels=['low-condition','scope'])

    s.path('footer-divider','M 28 626 H 1172','#CED8DD',sw=1)
    s.path('legend-arrow','M 30 655 H 68 L 61 650 M 68 655 L 61 660',P['teal'],sw=2)
    s.text('legend-activation','Activation',82,661,size=17)
    s.path('legend-bar','M 240 655 H 278 M 278 649 V 661',P['orange'],sw=2)
    s.text('legend-inhibition','Inhibition',292,661,size=17)
    s.ellipse('legend-p',465,655,11,11,fill='#FFFFFF',stroke=P['ink'],stroke_width=1.6)
    s.text('legend-p-label','P',465,660,size=16,anchor='middle')
    s.text('legend-phosphorylation','Phosphorylation',486,661,size=17)
    s.text('species-limit','Ser777 is not conserved in human ULK1.',28,701,size=18,weight='bold')
    s.text('reference','Recomposed subset of Fig. 8 · doi:10.1038/ncb2152 · intermediates summarized; no measured values',28,734,size=16.5,color=P['muted'])

    notes=NOTES.splitlines()
    claims=[('c-high','high-mtor','high-ulk','inhibition',3,'Glucose sufficient'),
            ('c-low-mtor','low-ampk','low-mtor','inhibition',4,'Glucose starved'),
            ('c-low-ulk','low-ampk','low-ulk','activation',4,'Glucose starved'),
            ('c-binding','bound-ampk','low-ulk','binding',4,'Glucose starved'),
            ('c-autophagy','low-ulk','autophagy','activation',4,'Glucose starved')]
    entity_lines={'high-ampk':3,'high-mtor':3,'high-ulk':3,'low-ampk':4,'low-mtor':4,'low-ulk':4,
                  'bound-ampk':5,'autophagy':4,'high-atg13':5,'high-fip200':5,'low-atg13':5,'low-fip200':5,
                  'high-complex':5,'low-complex':5}
    facts={'sources':[{'id':'notes','path':'source-notes.txt','sha256':digest(src),'kind':'curator_paraphrase',
                       'primary_url':'https://pmc.ncbi.nlm.nih.gov/articles/PMC3987946/','figure':'8'}],
           'evidence':[{'id':'e'+str(i),'source':'notes','locator':{'kind':'lines','start':i},'excerpt':notes[i-1]} for i in range(2,7)],
           'entities':[{'id':ident,'evidence':['e'+str(n)]} for ident,n in entity_lines.items()],
           'claims':[{'id':ident,'subject':a,'object':b,'predicate':rel,'evidence':['e'+str(n),'e2'],
                      'conditions':[condition,'Mouse Ulk1 numbering']} for ident,a,b,rel,n,condition in claims],
           'scope':'Selected 2011 mouse-residue model; TSC/Rheb detail and other nutrient responses excluded.',
           'omitted_claims':{},'source_review':'Primary figure and related Discussion actually inspected; notes are paraphrases.'}
    for parent,children in [('high-complex',('high-ulk','high-atg13','high-fip200')),
                            ('low-complex',('low-ulk','low-atg13','low-fip200','bound-ampk'))]:
        for child in children:
            ident='member-'+child
            facts['claims'].append({'id':ident,'subject':parent,'predicate':'contains','object':child,'evidence':['e5']})
            s.contains(ident,parent,child,ident)
    save_json(OUT/'source-facts.json',facts)
    svg=s.save(OUT/'figure.svg',facts)
    save_json(OUT/'export-checks.json',export_svg(svg,OUT,300,('pdf','png')))
    print(svg)


if __name__=='__main__':main()
