import json, sys, textwrap
from PIL import Image, ImageDraw, ImageFont
e=json.load(open('edl.json')); sh=e['shots']; tr=json.load(open('transcript.json'))
cuts=json.load(open('cuts.json')); G=3.0
W=[w for s in tr for w in s['words']]
def orig(t):
    k=sum(1 for i,c in enumerate(cuts) if c+G*i+G<=t+1e-6); return t-G*k
f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',15)
rows=[]
for i,s in enumerate(sh):
    t0=orig(s['t']); t1=orig(sh[i+1]['t']) if i+1<len(sh) else 1122.9
    txt=' '.join(w[2].strip() for w in W if t0<=w[0]<t1)
    rows.append((i,s,t0,txt))
a,b=float(sys.argv[1]),float(sys.argv[2]); sel=[r for r in rows if a<=r[2]<b]
im=Image.new('RGB',(1400,130*len(sel)),(20,20,20)); d=ImageDraw.Draw(im)
for k,(i,s,t0,txt) in enumerate(sel):
    y=k*130
    if s.get('src'):
        th=Image.open(s['src']); th.thumbnail((200,120)); im.paste(th,(5,y+5))
    lab=f"#{i} {t0:.0f}s {s['type']} {s.get('src','').split('/img/')[-1].split('/gfx/')[-1]} {s.get('text','')}"
    d.text((215,y+5),lab,font=f,fill=(255,220,0))
    for j,l in enumerate(textwrap.wrap(txt,130)[:5]): d.text((215,y+28+j*19),l,font=f,fill=(230,230,230))
im.save(sys.argv[3],quality=80)
