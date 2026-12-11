"""Source-aware simple renderer: valid uncertainty/conditions and omission gates."""
from pathlib import Path
import copy,json,sys,subprocess
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'submission/scripts'))
from common import save_json
from figure import validate
OUT=ROOT/'.setup/final-revision/simple-semantics';OUT.mkdir(parents=True,exist_ok=True)
spec=json.loads((ROOT/'submission/examples/diagram.json').read_text());base=ROOT/'submission/examples'
records=[]
def checked(name,value,needle=None):
    resolved,report=validate(value,base)
    if needle is None:assert not report['errors'],report['errors']
    else:assert any(needle in e for e in report['errors']),report['errors']
    records.append({'name':name,'status':'passed','observed_errors':report['errors']})
    return resolved

conditional=copy.deepcopy(spec)
conditional['canvas']['height_mm']=120
conditional['notes'][0]['y']=115
claim=next(c for c in conditional['claims'] if c['id']=='activation-claim')
claim['conditions']=['under condition C'];claim['certainty']='uncertain'
conditional['notes']=[{'x':8,'y':103,'text':'under condition C; dashed = uncertain','font_pt':7,
                       'claims':['activation-claim'],'evidence':['relations']},*conditional['notes']]
resolved=checked('valid_condition_and_uncertainty',conditional)
assert next(e for e in resolved['edges'] if e['claim']=='activation-claim')['certainty']=='uncertain'
bad=copy.deepcopy(conditional);bad['edges'][0]['certainty']='supported'
checked('cannot_upgrade_source_certainty',bad,'certainty disagrees')
bad=copy.deepcopy(conditional);bad['notes']=bad['notes'][1:]
checked('cannot_drop_source_condition',bad,'source condition missing')
bad=copy.deepcopy(spec);bad['edges']=bad['edges'][1:]
checked('cannot_drop_entire_claim',bad,'Source claims were not drawn')
bad['omitted_claims']={'activation-claim':'Deliberately excluded in this synthetic scope test; not a completed biological task'}
checked('explicit_out_of_scope_omission',bad)
bad=copy.deepcopy(spec);bad['omitted_claims']={'activation-claim':'Contradictory'}
checked('cannot_render_and_omit_same_claim',bad,'both rendered and omitted')
bad=copy.deepcopy(conditional);bad['notes'][0]['presentation_only']=True
checked('scientific_condition_cannot_be_editorial',bad,'not presentation-only')
source=OUT/'source.txt'
source.write_text((base/'source.txt').read_text().replace('Entity A activates B.','Under condition C, entity A may activate B.'),encoding='utf-8')
conditional['sources'][0]['path']=str(source)
conditional['sources'][1]['path']=str(base/'data.csv')
next(e for e in conditional['evidence'] if e['id']=='relations')['excerpt']='Under condition C, entity A may activate B. Entity B inhibits C.'
save_json(OUT/'diagram.json',conditional)
run=subprocess.run([sys.executable,'-B',str(ROOT/'submission/scripts/figure.py'),'build','--spec',str(OUT/'diagram.json'),
                    '--out',str(OUT/'rendered'),'--formats','pdf,png'],capture_output=True,text=True)
assert run.returncode==0,run.stdout+run.stderr
records.append({'name':'actual_uncertain_condition_export','status':'passed','artifact':'rendered/figure.svg'})
save_json(OUT/'evaluation.json',{'scope':'Synthetic validation tests; fixture edits test the source contract, not primary biological evidence','checks':records})
print(json.dumps(records,indent=2))
