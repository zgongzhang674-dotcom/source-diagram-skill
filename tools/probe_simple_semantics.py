"""Probe whether the simple renderer loses source uncertainty, conditions or claims."""
from pathlib import Path
import argparse,copy,json,sys
p=argparse.ArgumentParser();p.add_argument('--skill-dir',default='submission');p.add_argument('--out',required=True);a=p.parse_args()
skill=Path(a.skill_dir).resolve();sys.path.insert(0,str(skill/'scripts'))
from figure import validate
from common import save_json
spec=json.loads((skill/'examples/diagram.json').read_text());base=skill/'examples'
records=[]
uncertain=copy.deepcopy(spec)
next(c for c in uncertain['claims'] if c['id']=='activation-claim')['certainty']='uncertain'
resolved,report=validate(uncertain,base)
edge=next(x for x in resolved['edges'] if x['id']=='a-activates-b')
records.append({'case':'source_uncertainty','accepted':not report['errors'],'effective_edge_certainty':edge.get('certainty','supported')})
missing=copy.deepcopy(spec);missing['edges']=missing['edges'][1:]
_,report=validate(missing,base)
records.append({'case':'omitted_entire_relationship','invalid_input_accepted':not report['errors'],'errors':report['errors']})
conditional=copy.deepcopy(spec)
next(c for c in conditional['claims'] if c['id']=='activation-claim')['conditions']=['under condition C']
_,report=validate(conditional,base)
records.append({'case':'source_condition_not_displayed','invalid_input_accepted':not report['errors'],'errors':report['errors']})
out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
save_json(out/'observations.json',{'scope':'Synthetic behavior probe, not evidence for a real biological claim or official score diagnosis','observations':records})
print(json.dumps(records,indent=2))
