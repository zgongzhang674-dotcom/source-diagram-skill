"""Table-backed categorical symbols and a legend made from the symbols actually used.

No statistics or biological meaning are inferred. Recreate after data changes.
"""
from pathlib import Path
import re
from common import digest,read_table,semantic_hash


class TableEncoding:
    def __init__(self,scene,source,path,key_column,category_column,categories):
        self.scene,self.source,self.path=scene,source,Path(path).resolve()
        self.key_column,self.category_column=key_column,category_column
        columns,rows=read_table(self.path)
        if key_column not in columns or category_column not in columns:
            raise ValueError("Categorical binding refers to a missing column")
        keys=[row[key_column] for row in rows]
        if any(not key.strip() for key in keys) or len(keys)!=len(set(keys)):
            raise ValueError("Categorical table requires unique non-empty keys")
        self.rows={row[key_column]:(i,row) for i,row in enumerate(rows,1)}
        self.sha256=digest(self.path)
        self.categories={}
        for category in categories:
            ident=category.get('id')
            if not ident or ident in self.categories:
                raise ValueError("Missing/duplicate category id")
            if not isinstance(category.get('label'),str) or not category['label'].strip():
                raise ValueError("Category label required")
            if not re.fullmatch(r'#[0-9A-Fa-f]{6}',category.get('color','')):
                raise ValueError("Category color must be #RRGGBB")
            if category.get('shape') not in {'circle','square','diamond'}:
                raise ValueError("Use circle, square or diamond as redundant category encoding")
            self.categories[ident]=dict(category)
        self.bindings=[]
        self.legend_records=[]
        scene.category_encodings.append(self)

    def _symbol(self,ident,category,x,y,size,parent=None):
        s=self.scene;c=self.categories[category]
        if c['shape']=='circle':
            element=s.ellipse(ident,x,y,size/2,size/2,fill=c['color'],parent=parent)
        elif c['shape']=='square':
            element=s.rect(ident,x-size/2,y-size/2,size,size,fill=c['color'],parent=parent)
        else:
            element=s.path(ident,f'M {x} {y-size/2} L {x+size/2} {y} L {x} {y+size/2} L {x-size/2} {y} Z',stroke='none',fill=c['color'],parent=parent)
        return element

    def symbol(self,ident,key,x,y,size=14,parent=None):
        if str(key) not in self.rows:
            raise ValueError("Categorical key is absent from the table")
        row_number,row=self.rows[str(key)]
        category=row[self.category_column]
        if category not in self.categories:
            raise ValueError("Source category has no reviewed encoding: "+category)
        element=self._symbol(ident,category,x,y,size,parent)
        self.bindings.append({'id':ident,'key':str(key),'row':row_number,'category':category,
                              'semantic_sha256':semantic_hash(element)})
        return element

    def legend(self,ident,x,y,columns=3,column_gap=190,row_gap=30,size=17):
        if self.legend_records or not self.bindings:
            raise ValueError("Draw one legend after all categorical symbols")
        if not isinstance(columns,int) or columns<1:
            raise ValueError("Legend columns must be a positive integer")
        used={record['category'] for record in self.bindings}
        group=self.scene.group(ident)
        for i,category in enumerate(key for key in self.categories if key in used):
            xx,yy=x+(i%columns)*column_gap,y+(i//columns)*row_gap
            marker=self._symbol(ident+'-'+category+'-symbol',category,xx,yy,13,group)
            label=self.scene.text(ident+'-'+category+'-label',self.categories[category]['label'],xx+14,yy+size*.34,size=size,parent=group)
            self.legend_records.append({'category':category,'symbol_id':marker.get('id'),'label_id':label.get('id'),
                'symbol_sha256':semantic_hash(marker),'label_sha256':semantic_hash(label)})
        return group

    def validate(self,sources,ids):
        source=sources.get(self.source)
        if source is None or Path(source['resolved_path']).resolve()!=self.path:
            raise ValueError("Categorical table differs from the independent source manifest")
        if digest(self.path)!=self.sha256:
            raise ValueError("Categorical table changed after composition; rebuild symbols and legend")
        used={record['category'] for record in self.bindings}
        if not used or {record['category'] for record in self.legend_records}!=used:
            raise ValueError("Legend category set differs from the drawn table symbols")
        for record in self.bindings:
            if record['id'] not in ids or semantic_hash(ids[record['id']])!=record['semantic_sha256']:
                raise ValueError("Data category symbol changed after binding: "+record['id'])
        for record in self.legend_records:
            for kind in ('symbol','label'):
                ident=record[kind+'_id']
                if ident not in ids or semantic_hash(ids[ident])!=record[kind+'_sha256']:
                    raise ValueError("Data legend changed after binding: "+ident)

    def provenance(self):
        return {'source':self.source,'resolved_path':str(self.path),'sha256':self.sha256,
                'key_column':self.key_column,'category_column':self.category_column,
                'categories':list(self.categories.values()),'bindings':self.bindings,'legend':self.legend_records}
