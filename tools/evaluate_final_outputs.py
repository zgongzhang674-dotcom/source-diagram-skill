"""Inspect actual candidate exports and a local edit's unchanged pixel region."""
from pathlib import Path
import json,sys,time,subprocess
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'submission/scripts'))
from common import pdf_module,digest,save_json,parse_svg,svg_ids
from audit import check_package
from PIL import Image,ImageChops,ImageDraw

OUT=ROOT/'.setup/final-revision';records=[]
for name,folder in [('conditional-mechanism',ROOT/'drafts/conditional-mechanism'),
                    ('crispri-workflow',ROOT/'drafts/paper-redraw'),
                    ('table-before',OUT/'integrity/before'),('table-after',OUT/'integrity/after')]:
    checks=json.loads((folder/'export-checks.json').read_text())
    assert checks['status']=='ok'
    assert checks['source']['sha256']==digest(folder/'figure.svg')
    with pdf_module().open(folder/'figure.pdf') as doc:
        page=doc[0]
        spans=[sp for block in page.get_text('dict')['blocks'] if 'lines' in block for line in block['lines'] for sp in line['spans'] if sp['text'].strip()]
        overlaps=[]
        for i,a in enumerate(spans):
            assert page.rect.contains(pdf_module().Rect(a['bbox'])),a
            for b in spans[i+1:]:
                r=pdf_module().Rect(a['bbox']) & pdf_module().Rect(b['bbox'])
                if not r.is_empty and r.width>1 and r.height>2: overlaps.append([a['text'],b['text']])
        assert not overlaps,overlaps
        assert not page.get_images()
        with Image.open(folder/'figure.png') as png:
            expected=[round(page.rect.width/72*300),round(page.rect.height/72*300)]
            assert all(abs(a-b)<=1 for a,b in zip(expected,png.size))
        records.append({'name':name,'status':'passed','width_mm':round(page.rect.width/72*25.4,2),
            'height_mm':round(page.rect.height/72*25.4,2),'min_font_pt':round(min(x['size'] for x in spans),2),
            'text_spans':len(spans),'span_overlaps':overlaps,'embedded_rasters':0,'svg_sha256':digest(folder/'figure.svg')})

# The changed label is the only permitted raster difference, not merely a kept ID.
folder=ROOT/'.setup/visual-tests/edited'
before=Image.open(folder/'original.png').convert('RGB');after=Image.open(folder/'figure.png').convert('RGB')
assert before.size==after.size
diff=ImageChops.difference(before,after);bbox=diff.getbbox();assert bbox
with pdf_module().open(ROOT/'drafts/visual-v2/organoid-workflow/figure.pdf') as doc:
    hits=doc[0].search_for('Reference');assert len(hits)==1
    r=hits[0];sx=before.width/doc[0].rect.width;sy=before.height/doc[0].rect.height
    allowed=(int((r.x0-5)*sx),int((r.y0-5)*sy),int((r.x1+5)*sx),int((r.y1+5)*sy))
outside=diff.copy();ImageDraw.Draw(outside).rectangle(allowed,fill=(0,0,0))
assert outside.getbbox() is None,{'changed_bbox':bbox,'allowed':allowed,'outside':outside.getbbox()}
records.append({'name':'complex_edit_pixel_preservation','status':'passed','changed_pixel_bbox':list(bbox),
                'allowed_label_box':list(allowed),'changed_pixels_outside_label_box':0})

package=check_package(ROOT/'submission');assert package['status']=='passed',package
records.append({'name':'submission_text_resource_limits','status':'passed','file_count':package['file_count'],'total_bytes':package['total_bytes']})
save_json(OUT/'package-audit.json',package)
save_json(OUT/'output-evaluation.json',{'scope':'Actual local exports and a synthetic requested edit; no aesthetic score or official-case claim.','checks':records})
print(json.dumps(records,ensure_ascii=False,indent=2))
