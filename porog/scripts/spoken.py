import sys
# Только текст для чтения: без заголовков, пометок и служебных абзацев.
out=[]
for l in open(sys.argv[1],encoding='utf8'):
    l=l.strip()
    if not l or l=='---' or l[:2] in ('# ','> ','! ') or l.startswith('## ') or l.startswith('### '): continue
    out.append(l)
print('\n'.join(out))
