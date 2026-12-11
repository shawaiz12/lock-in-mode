from paths import OUT_ROOT
import os
import sys
from PIL import Image
out=sys.argv[1]; rows=[]
for slug in sys.argv[2:]:
    import json; r=json.load(open(f'{OUT_ROOT}/batch2/{slug}/result.json'))
    ims=[Image.open(f).convert('RGB').resize((400,310)) for f in r['files'].values()]
    rows.append(ims)
W=max(len(r) for r in rows)*400; s=Image.new('RGB',(W,310*len(rows)),'white')
for j,r in enumerate(rows):
    for i,im in enumerate(r): s.paste(im,(i*400,j*310))
s.save(out)
