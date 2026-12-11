"""Meaningful synthetic checks for uncertainty/conditions and full table encoding."""
from pathlib import Path
import copy,json,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'submission/scripts'))
from scene import Scene,PALETTE as P
from table_encoding import TableEncoding
from common import digest,save_json,export_svg,svg_ids,parse_svg
from audit import check_result

OUT=ROOT/'.setup/final-revision/integrity';OUT.mkdir(parents=True,exist_ok=True)
records=[]
def rejects(name,fn):
    try:fn()
    except ValueError as e:records.append({'name':name,'status':'passed','observed_rejection':str(e)})
    else:raise AssertionError(name+' accepted an invalid case')

def fixture(folder,updated):
    folder.mkdir(parents=True,exist_ok=True)
    table=folder/'conditions.csv'
    table.write_text('id,category,value,unit\na,reference,12.00,µM\nb,perturbed,24.00,µM\nc,'+('rescue,30.50' if updated else 'perturbed,18.00')+',µM\n',encoding='utf-8')
    notes=folder/'source.txt';notes.write_text('Synthetic binding fixture, no biological conclusions.\n',encoding='utf-8')
    facts={'sources':[{'id':'table','path':'conditions.csv','sha256':digest(table)},{'id':'brief','path':'source.txt','sha256':digest(notes)}],
           'evidence':[],'entities':[],'claims':[]}
    s=Scene(1000,450,180,title='Synthetic table refresh')
    s.text('heading','Source-linked conditions',28,38,size=25,weight='bold')
    categories=[{'id':'reference','label':'Reference','color':P['teal'],'shape':'circle'},
                {'id':'perturbed','label':'Perturbed','color':P['orange'],'shape':'square'},
                {'id':'rescue','label':'Rescue','color':P['violet'],'shape':'diamond'}]
    enc=TableEncoding(s,'table',table,'id','category',categories)
    for i,key in enumerate('abc'):
        x=28+324*i
        s.rect('panel-'+key,x,67,292,257,fill='#F5F8FA',radius=8)
        s.text('group-'+key,'Condition '+key.upper(),x+146,104,size=21,weight='bold',anchor='middle')
        s.asset('organoid','object-'+key,x+96,123,100,100)
        enc.symbol('category-'+key,key,x+99,257)
        s.table_text('dose-'+key,'table',table,'id',key,'value',x+120,263,unit_column='unit',size=18)
    enc.legend('legend',50,366,columns=3,column_gap=233,size=18)
    s.text('disclosure','Synthetic values · symbols and legend read the same table · no measured effect',28,424,size=16,color=P['muted'])
    return s,facts,enc

for updated in (False,True):
    folder=OUT/('after' if updated else 'before')
    s,facts,enc=fixture(folder,updated)
    svg=s.save(folder/'figure.svg',facts)
    save_json(folder/'export-checks.json',export_svg(svg,folder,300,('pdf','png')))
    expected={'reference','perturbed','rescue'} if updated else {'reference','perturbed'}
    assert {x['category'] for x in enc.legend_records}==expected
    assert svg_ids(parse_svg(svg).getroot())['dose-c'].text==('30.50 µM' if updated else '18.00 µM')
records.append({'name':'category_value_and_legend_refresh','status':'passed','before_categories':2,'after_categories':3,'value_before':'18.00 µM','value_after':'30.50 µM'})
case={'case_id':'synthetic-integrity','output_contract':{'type':'object','required':['case_id','status','artifacts'],
      'properties':{'case_id':{'const':'synthetic-integrity'},'status':{'type':'string'},'artifacts':{'type':'array','items':{'type':'string'}}},'additionalProperties':False}}
result={'case_id':'synthetic-integrity','status':'complete','artifacts':['figure.svg','figure.pdf','figure.png']}
fresh=check_result(case,result,folder,require_review=False)
assert fresh['status']=='passed',fresh['errors']
records.append({'name':'fresh_export_positive_control','status':'passed','contract':fresh['output_contract_check']})
pdf=folder/'figure.pdf';original_bytes=pdf.read_bytes();pdf.write_bytes(original_bytes+b'\n% Unverified modification\n')
stale=check_result(case,result,folder,require_review=False)
assert stale['status']=='failed' and any('verified export' in e for e in stale['errors']),stale
pdf.write_bytes(original_bytes)
records.append({'name':'export_replaced_after_validation','status':'passed','observed_rejection':stale['errors']})
checks_path=folder/'export-checks.json';checks=json.loads(checks_path.read_text());bad=copy.deepcopy(checks);bad['source']='malformed'
save_json(checks_path,bad)
malformed=check_result(case,result,folder,require_review=False)
assert malformed['status']=='failed' and any('source fingerprint' in e for e in malformed['errors'])
save_json(checks_path,checks)
records.append({'name':'malformed_export_record_reports_failure','status':'passed'})
ids=svg_ids(s.root)
ids['category-c'].set('fill','#000000')
rejects('manual_symbol_color_change',lambda:s.save(OUT/'after/invalid.svg',facts))
s,facts,enc=fixture(OUT/'after',True)
svg_ids(s.root)['legend-rescue-label'].text='Wrong class'
rejects('manual_legend_label_change',lambda:s.save(OUT/'after/invalid.svg',facts))
s,facts,enc=fixture(OUT/'after',True);enc.legend_records.pop()
rejects('missing_category_from_legend',lambda:s.save(OUT/'after/invalid.svg',facts))

folder=OUT/'conditions';folder.mkdir(exist_ok=True)
src=folder/'source.txt';src.write_text('Synthetic hypothesis only. A may inhibit B under condition C.\n',encoding='utf-8')
facts={'sources':[{'id':'text','path':'source.txt','sha256':digest(src)}],
       'evidence':[{'id':'e','source':'text','locator':{'kind':'lines','start':1},'excerpt':'A may inhibit B under condition C.'}],
       'entities':[{'id':ident,'evidence':['e']} for ident in ('a','b')],
       'claims':[{'id':'c','subject':'a','predicate':'inhibition','object':'b','certainty':'uncertain','conditions':['under condition C'],'evidence':['e']}]}
s=Scene(500,200,120);s.rect('a',30,60,100,50);s.rect('b',350,60,100,50)
s.text('condition','under condition C',250,40,anchor='middle')
s.arrow('edge','M 132 85 H 345',source='a',target='b',claim='c',relation='inhibition',certainty='uncertain',condition_labels=['condition'])
svg=s.save(folder/'figure.svg',facts)
assert svg_ids(parse_svg(svg).getroot())['edge'].get('stroke-dasharray')
records.append({'name':'uncertainty_and_condition_rendering','status':'passed','dashed':True,'visible_condition':'under condition C'})
svg_ids(s.root)['condition'].text=''
rejects('omitted_source_condition',lambda:s.save(folder/'invalid.svg',facts))
save_json(OUT/'evaluation.json',{'scope':'Synthetic functional checks only; not official cases or aesthetic grades','checks':records})
print(json.dumps(records,ensure_ascii=False,indent=2))
