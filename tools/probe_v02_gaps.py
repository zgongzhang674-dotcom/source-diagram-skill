"""Reproduce narrow v0.2 gaps before modification; not official score attribution."""
from pathlib import Path
import argparse,json,sys
p=argparse.ArgumentParser();p.add_argument('--skill-dir',default='submission');p.add_argument('--out',default='.setup/final-revision/v02-probe');a=p.parse_args()
sys.path.insert(0,str(Path(a.skill_dir).resolve()/'scripts'))
from scene import Scene
from common import digest,export_svg,save_json,SVG
from audit import check_result
out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=True)
src=out/'source.txt';src.write_text('Synthetic audit only. A inhibits B.\n',encoding='utf-8')
facts={'sources':[{'id':'text','path':'source.txt','sha256':digest(src)}],
       'evidence':[{'id':'e1','source':'text','locator':{'kind':'lines','start':1},'excerpt':'A inhibits B.'}],
       'entities':[{'id':x,'evidence':['e1']} for x in ('a','b')],
       'claims':[{'id':'c1','subject':'a','object':'b','predicate':'inhibition','evidence':['e1']}]}
def diagram():
    s=Scene(400,180,100,title='Synthetic audit')
    s.rect('a',30,60,90,45,fill='#E7F3F1');s.text('a-label','A',75,89,anchor='middle')
    s.rect('b',280,60,90,45,fill='#EAF1F7');s.text('b-label','B',325,89,anchor='middle')
    s.arrow('inhibition','M 122 83 H 275',source='a',target='b',relation='inhibition',claim='c1')
    return s
records=[]
def observation(name,fn):
    try:fn();accepted=True;message=None
    except ValueError as exc:accepted=False;message=str(exc)
    records.append({'case':name,'invalid_input_accepted':accepted,'message':message})
observation('scientific_arrow_without_source_manifest',lambda:diagram().save(out/'unsourced.svg'))
s=diagram();s.root.find('.//{'+SVG+'}path[@id="inhibition"]').attrib.pop('marker-end')
observation('inhibition_marker_removed_after_construction',lambda:s.save(out/'marker-lost.svg',facts))
s=diagram();uncertain=json.loads(json.dumps(facts));uncertain['claims'][0]['certainty']='uncertain'
observation('uncertain_claim_rendered_as_solid_supported_relation',lambda:s.save(out/'uncertainty-lost.svg',uncertain))
table=out/'empty.csv';table.write_text('id,value,unit\na,,µM\n',encoding='utf-8')
observation('blank_value_in_source_table',lambda:Scene(100,100).table_text('value','table',table,'id','a','value',1,20,unit_column='unit'))
svg=diagram().save(out/'figure.svg',facts)
save_json(out/'export-checks.json',export_svg(svg,out,300,('pdf','png')))
save_json(out/'review.json',{'reviewer_type':'agent','source_relationship_review':'passed','rendered_preview_review':'passed','preview_files':['figure.png'],'findings':['Synthetic regression record only; this does not assert a real completed scientific review.']})
svg.write_text(svg.read_text(encoding='utf-8').replace('>B<','>Changed B<'),encoding='utf-8')
case={'case_id':'synthetic-audit','output_contract':['case_id','status','artifacts']}
result={'case_id':'synthetic-audit','status':'complete','artifacts':['figure.svg','figure.pdf','figure.png']}
report=check_result(case,result,out)
records.append({'case':'source_edited_after_exports','invalid_input_accepted':report['status']=='passed','audit_errors':report['errors']})
save_json(out/'observations.json',{'scope':'Synthetic regression probes, not official score explanations','observations':records})
print(json.dumps(records,ensure_ascii=False,indent=2))
