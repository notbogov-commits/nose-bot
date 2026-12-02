import sys, os
from PIL import Image, ImageDraw
d = sys.argv[1]; out = sys.argv[2]
fs = sorted(f for f in os.listdir(d) if f.endswith('.jpg') and not f.startswith('sheet'))
cols, cw, ch = 6, 300, 200
rows = (len(fs) + cols - 1) // cols
s = Image.new('RGB', (cols*cw, rows*ch), (25,25,25)); dr = ImageDraw.Draw(s)
for k, f in enumerate(fs):
    im = Image.open(os.path.join(d, f)); im.draft('RGB', (600,600)); im.thumbnail((cw-6, ch-26))
    x, y = (k%cols)*cw, (k//cols)*ch; s.paste(im, (x+3, y+3)); dr.rectangle([x+3,y+ch-22,x+60,y+ch-4], fill=(0,0,0)); dr.text((x+6, y+ch-20), f[:3], fill=(255,255,0))
s.save(out, quality=80)
