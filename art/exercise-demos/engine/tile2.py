import sys, json
from PIL import Image
out = sys.argv[1]; base = sys.argv[2]; rows = []
for slug in sys.argv[3:]:
    r = json.load(open(f'{base}/{slug}/result.json'))
    rows.append([Image.open(f).convert('RGB').resize((400, 310)) for f in r['files'].values()])
W = max(len(r) for r in rows) * 400; s = Image.new('RGB', (W, 310 * len(rows)), 'white')
for j, r in enumerate(rows):
    for i, im in enumerate(r): s.paste(im, (i * 400, j * 310))
s.save(out)
