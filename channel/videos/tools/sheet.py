"""Контактные листы кадров 3×3: python3 ../tools/sheet.py <папка_вывода> t1 t2 …"""
import sys, numpy as np, cv2
sys.path.insert(0,'.'); sys.path.insert(0,'../lib')
import build_full as bf
from multiprocessing import Pool
SP=sys.argv[1]; ts=[float(x) for x in sys.argv[2:]]
def one(t):
    f=(np.clip(bf.make_frame(t),0,1)*255).astype(np.uint8); f=np.ascontiguousarray(cv2.resize(f,(640,360),interpolation=cv2.INTER_AREA))
    cv2.putText(f,f"{t:.1f}",(8,24),cv2.FONT_HERSHEY_SIMPLEX,0.7,(0,255,255),2); return f
with Pool(4) as p: fr=p.map(one,ts)
for i in range(0,len(fr),9):
    g=fr[i:i+9]+[np.zeros_like(fr[0])]*(9-len(fr[i:i+9]))
    rows=[np.hstack(g[r*3:r*3+3]) for r in range(3)]
    cv2.imwrite(f"{SP}/sheet_{i//9:02d}.jpg",cv2.cvtColor(np.vstack(rows),cv2.COLOR_RGB2BGR),[cv2.IMWRITE_JPEG_QUALITY,85])
