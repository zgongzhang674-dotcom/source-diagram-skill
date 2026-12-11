"""Runnable synthetic example: values, categories and legend share one CSV.

Use --updated to demonstrate a changed value and a newly used category.
These are invented interface-test values, not a biological experiment.
"""
from pathlib import Path
import argparse
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from scene import Scene, PALETTE as P
from table_encoding import TableEncoding
from common import digest,export_svg,save_json


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',required=True)
    p.add_argument('--updated',action='store_true')
    args=p.parse_args();out=Path(args.out).resolve();out.mkdir(parents=True,exist_ok=True)
    table=out/'conditions.csv'
    table.write_text('id,category,value,unit\na,reference,12.00,µM\nb,perturbed,24.00,µM\nc,'+
                     ('rescue,30.50' if args.updated else 'perturbed,18.00')+',µM\n',encoding='utf-8')
    facts={'sources':[{'id':'table','path':'conditions.csv','sha256':digest(table),'kind':'synthetic_example'}],
           'evidence':[],'entities':[],'claims':[],
           'scope':'Three synthetic conditions; no biological relationship or measured effect asserted.'}
    s=Scene(1000,450,180,title='Synthetic table-linked conditions')
    s.text('title','Source-linked conditions',28,38,size=25,weight='bold')
    encoding=TableEncoding(s,'table',table,'id','category',[
        {'id':'reference','label':'Reference','color':P['teal'],'shape':'circle'},
        {'id':'perturbed','label':'Perturbed','color':P['orange'],'shape':'square'},
        {'id':'rescue','label':'Rescue','color':P['violet'],'shape':'diamond'}])
    for i,key in enumerate('abc'):
        x=28+i*324
        s.rect('panel-'+key,x,67,292,257,fill='#F5F8FA',radius=8)
        s.text('condition-'+key,'Condition '+key.upper(),x+146,104,size=21,weight='bold',anchor='middle')
        s.asset('organoid','object-'+key,x+96,123,100,100)
        encoding.symbol('category-'+key,key,x+99,257)
        s.table_text('value-'+key,'table',table,'id',key,'value',x+120,263,unit_column='unit',size=18)
    encoding.legend('legend',50,366,columns=3,column_gap=233,size=18)
    s.text('scope','Synthetic values · table-linked symbols and legend · no measured effect',28,424,size=16,color=P['muted'])
    svg=s.save(out/'figure.svg',facts)
    save_json(out/'source-facts.json',facts)
    save_json(out/'export-checks.json',export_svg(svg,out,300,('pdf','png')))
    print(svg)


if __name__=='__main__':main()
