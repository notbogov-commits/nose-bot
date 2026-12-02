#!/usr/bin/env python3
"""Multi-source image fetcher. usage: fetch2.py <outdir> <source> <limit> <query...>
sources: ov (Openverse), loc (Library of Congress photos), aic (Art Institute Chicago), met (Met Museum)
"""
import json, os, sys, time, urllib.parse, urllib.request
from PIL import Image, ImageDraw

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) slideshow-builder/1.0"}

def get(url, tries=4):
    for k in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40).read()
        except Exception:
            if k == tries - 1: raise
            time.sleep(2 + 3 * k)

def gj(url): return json.loads(get(url))

def s_ov(q, n):
    d = gj("https://api.openverse.org/v1/images/?" + urllib.parse.urlencode({"q": q, "page_size": n, "excluded_source": "wikimedia"}))
    return [(r.get("title") or "", r["url"], f"{r.get('foreign_landing_url')} | {r.get('license')} | {r.get('creator')}")
            for r in d.get("results", []) if (r.get("width") or 1000) >= 640]

def s_loc(q, n):
    d = gj("https://www.loc.gov/photos/?" + urllib.parse.urlencode({"q": q, "fo": "json", "c": n * 2}))
    out = []
    for r in d.get("results", []):
        urls = [u for u in (r.get("image_url") or []) if "150px" not in u and "/static/" not in u]
        if not urls: continue
        u = urls[-1].split("#")[0]
        out.append((r.get("title", "")[:80], u, r.get("url", "") + " | LoC"))
    return out[:n]

def s_aic(q, n):
    d = gj("https://api.artic.edu/api/v1/artworks/search?" + urllib.parse.urlencode({"q": q, "fields": "id,title,image_id,is_public_domain", "limit": n * 2}))
    return [(r["title"], f"https://www.artic.edu/iiif/2/{r['image_id']}/full/1686,/0/default.jpg", f"https://www.artic.edu/artworks/{r['id']} | AIC PD")
            for r in d["data"] if r.get("image_id") and r.get("is_public_domain")][:n]

def s_met(q, n):
    d = gj("https://collectionapi.metmuseum.org/public/collection/v1.1/search?" + urllib.parse.urlencode({"hasImages": "true", "q": q, "limit": n * 2}))
    out = []
    for oid in (d.get("objectIDs") or [])[: n * 2]:
        try: o = gj(f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{oid}")
        except Exception: continue
        if o.get("primaryImage") and o.get("isPublicDomain"):
            out.append((o.get("title", ""), o["primaryImage"], o.get("objectURL", "") + " | Met PD"))
        if len(out) >= n: break
    return out

SRC = {"ov": s_ov, "loc": s_loc, "aic": s_aic, "met": s_met}

def main():
    out, src, n, q = sys.argv[1], sys.argv[2], int(sys.argv[3]), " ".join(sys.argv[4:])
    os.makedirs(out, exist_ok=True)
    try: res = SRC[src](q, n)
    except Exception as e: print("search fail", src, q, e); return
    existing = len([f for f in os.listdir(out) if f.endswith(".jpg")])
    thumbs = []
    for title, url, info in res:
        fn = os.path.join(out, f"{existing + len(thumbs) + 1:03d}.jpg")
        try:
            data = get(url); tmp = fn + ".tmp"; open(tmp, "wb").write(data)
            im = Image.open(tmp); im.draft("RGB", (2400, 2400)); im = im.convert("RGB")
            if max(im.size) > 2600: im.thumbnail((2600, 2600))
            if max(im.size) < 500: os.remove(tmp); continue
            im.save(fn, quality=92); os.remove(tmp)
        except Exception as e:
            print("skip", title[:40], e); continue
        thumbs.append((fn, title))
        with open(os.path.join(out, "sources.txt"), "a") as f: f.write(f"{os.path.basename(fn)}\t{src}:{q}\t{title}\t{info}\n")
        print(os.path.basename(fn), im.size, src, title[:60])
    if thumbs:
        cols = 4; cw, ch = 400, 260; rows = (len(thumbs) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * cw, rows * ch), (30, 30, 30)); d = ImageDraw.Draw(sheet)
        for k, (fn, title) in enumerate(thumbs):
            im = Image.open(fn); im.thumbnail((cw - 10, ch - 40)); x, y = (k % cols) * cw, (k // cols) * ch
            sheet.paste(im, (x + 5, y + 5)); d.text((x + 6, y + ch - 32), os.path.basename(fn) + " " + title[:45], fill=(255, 255, 0))
        sheet.save(os.path.join(out, f"sheet_{existing + 1:03d}.jpg"), quality=80)

main()
