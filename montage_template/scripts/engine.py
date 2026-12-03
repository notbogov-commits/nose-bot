#!/usr/bin/env python3
"""ПОРОГ slideshow engine.
edl.json: {"audio": voice, "music": music, "end": seconds, "shots": [ {t, type, ...}, ... ]}
shot types:
  image  : src, motion (in|out|left|right|up|down), caption (optional, lower-third)
  mascot : gif (path), bg (path)
  title  : text, num (optional), bg (optional image path for blurred background)
Each shot lasts until next shot's t. Shots crossfade into each other (XF seconds).
"""
import numpy as np
import json, os, subprocess, sys, hashlib, random
from PIL import Image, ImageFilter, ImageEnhance, ImageDraw, ImageFont, ImageOps

W, H, FPS = 1920, 1080, 30
OUT_W, OUT_H = 2560, 1440        # upload resolution: YouTube gives 1440p the VP9 encode (much sharper)
XF = 1.4                      # crossfade length
HERE = os.path.dirname(os.path.abspath(__file__))
FONT_T = os.path.join(HERE, "Oswald.ttf")
FONT_S = os.path.join(HERE, "Inter.ttf")
PARTICLES = os.path.join(HERE, "particles.mov")
DUST = os.path.join(HERE, "dust.mov")
FONT_TNR = os.path.join(HERE, "TNR.ttf")
RED = (214, 22, 22)

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.stderr.write(r.stderr[-3000:]); raise SystemExit(f"ffmpeg failed: {' '.join(cmd[:6])}")

def font(path, size, wght=None):
    f = ImageFont.truetype(path, size)
    if wght:
        try: f.set_variation_by_axes([wght] if path == FONT_T else [14, wght][-2:] if False else [wght])
        except Exception:
            try: f.set_variation_by_name(b"Bold")
            except Exception: pass
    return f

def grade(im):
    """unified dark cold palette: desaturate, crush, split-tone teal shadows / pale cold highlights, heavy vignette"""
    a = np.asarray(im.convert("RGB")).astype(np.float32) / 255
    L = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    a = L[..., None] + (a - L[..., None]) * 0.22                     # saturation x0.42
    a = np.clip((a - 0.04) / 0.96, 0, 1) ** 1.38                     # crush blacks, darker mids
    a = np.clip((a - 0.5) * 1.18 + 0.5, 0, 1)                         # contrast
    L = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    sh = (1 - L)[..., None] ** 2; hi = L[..., None] ** 2
    a = a + sh * np.array([-0.06, 0.015, 0.07]) + (L*(1-L))[..., None] * np.array([-0.05, 0.02, 0.06]) + hi * np.array([-0.02, 0.0, 0.03])
    h, w = L.shape; y, x = np.ogrid[-1:1:h * 1j, -1:1:w * 1j]
    r = np.sqrt(x * x * 0.9 + y * y * 1.1); v = np.clip(1 - np.clip(r - 0.45, 0, 1) ** 1.6 * 0.95, 0.12, 1)
    a = np.clip(a * v[..., None] * 0.85, 0, 1)
    return Image.fromarray((a * 255).astype(np.uint8))

def lift(im, target=0.20):
    """dark sources: gamma-lift shadows until the graded picture's median brightness reaches target"""
    sm = im.copy(); sm.thumbnail((320, 320))
    def med(x): return float(np.median(np.asarray(grade(x).convert("L"))[sm.height // 5: -sm.height // 5 or None, sm.width // 5: -sm.width // 5 or None])) / 255
    if med(sm) >= target: return im
    for g in (0.85, 0.72, 0.62, 0.54, 0.47, 0.41):
        lut = [int(255 * (v / 255) ** g) for v in range(256)] * 3
        if med(sm.point(lut)) >= target: break
    return im.point(lut)

def cover(im, w, h):
    return ImageOps.fit(im, (w, h), Image.LANCZOS)

BG_TARGET = 0.14   # median brightness of the blurred background behind framed pictures (zodiac look: 0.10-0.17)

def bg_fill(im, w, h, blur=6):
    """visible smoky background from the picture itself: blurred, graded, lifted until it reads (never near-black)"""
    bg = cover(im, max(8, w // 8), max(8, h // 8)).filter(ImageFilter.GaussianBlur(blur)).resize((w, h), Image.BICUBIC)
    bg = grade(ImageEnhance.Color(bg).enhance(0.8))
    a = np.asarray(bg).astype(np.float32) / 255
    med = float(np.median(a.mean(2)))
    if med < BG_TARGET:
        g = np.log(BG_TARGET) / np.log(max(med, 0.01))      # gamma that maps median -> target
        a = a ** max(g, 0.3)
    elif med > BG_TARGET * 1.6:
        a = a * (BG_TARGET * 1.6 / med)
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))

def is_framed(src):
    try:
        im = ImageOps.exif_transpose(Image.open(src)); ar = im.width / im.height
        return not (1.45 <= ar <= 2.05 and im.width >= 900)
    except Exception:
        return False

def prep_still(src, out, scale=2):
    """compose image onto 16:9 canvas (cover if close to 16:9, otherwise fit on blurred bg)"""
    CW, CH = W * scale, H * scale
    im = Image.open(src); im = lift(ImageOps.exif_transpose(im).convert("RGB"))
    ar = im.width / im.height
    if 1.45 <= ar <= 2.05 and im.width >= 900:
        canvas = cover(im, CW, CH)
    else:
        bg = bg_fill(im, CW, CH)
        mh, mw = int(CH * 0.86), int(CW * 0.86)
        fg = im.copy(); fg.thumbnail((mw, mh), Image.LANCZOS)
        if fg.height < mh * 0.7 and fg.width < mw * 0.7:   # small source: upscale
            k = min(mw / fg.width, mh / fg.height) * 0.85
            fg = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
        sh = Image.new("L", (fg.width + 120, fg.height + 120), 0)
        ImageDraw.Draw(sh).rectangle([60, 60, 60 + fg.width, 60 + fg.height], fill=170)
        sh = sh.filter(ImageFilter.GaussianBlur(30))
        x, y = (CW - fg.width) // 2, (CH - fg.height) // 2
        bg.paste(Image.new("RGB", sh.size, 0), (x - 60, y - 40), sh)
        ref = Image.new("RGB", (CW, CH), (40, 40, 40)); ref.paste(fg, (x, y))   # grade card in place (same vignette as before)
        bg.paste(grade(ref).crop((x, y, x + fg.width, y + fg.height)), (x, y)); canvas = bg
    (canvas if ar < 1.45 or ar > 2.05 or im.width < 900 else grade(canvas)).save(out, quality=93)

def text_w(d, s, f):
    b = d.textbbox((0, 0), s, font=f); return b[2] - b[0]

def caption_png(text, out):
    """lower-third: red bar + white text, for dates / names / numbers"""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONT_T, 54); f.set_variation_by_name("Medium")
    lines = text.split("\n")
    y = H - 110 - 66 * (len(lines) - 1)
    maxw = max(text_w(d, l, f) for l in lines)
    pad = Image.new("RGBA", (maxw + 90, 66 * len(lines) + 40), (0, 0, 0, 150))
    pad = pad.filter(ImageFilter.GaussianBlur(0))
    im.alpha_composite(pad, (70, y - 22))
    d.rectangle([70, y - 22, 78, y - 22 + pad.height], fill=RED + (255,))
    for i, l in enumerate(lines):
        d.text((105, y + 66 * i - 8), l, font=f, fill=(240, 240, 240, 255))
    im.save(out)

def spaced(d, text, f, track):
    return sum(text_w(d, ch, f) for ch in text) + track * (len(text) - 1)

def draw_spaced(d, x, y, text, f, track, fill):
    for ch in text:
        d.text((x, y), ch, font=f, fill=fill); x += text_w(d, ch, f) + track

def title_still(text, num, bg, out, k=1, blur=14, transparent=False):
    if transparent:
        base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    elif bg:
        base = cover(lift(ImageOps.exif_transpose(Image.open(bg)).convert("RGB")), W, H).filter(ImageFilter.GaussianBlur(blur))
        base = grade(ImageEnhance.Brightness(ImageEnhance.Color(base).enhance(0.8)).enhance(0.9))
    else:
        base = Image.new("RGB", (W, H), (6, 6, 8))
    base = base.convert("RGBA"); d = ImageDraw.Draw(base)
    if not text:
        base = base.convert("RGB")
        if k != 1: base = base.resize((W * k, H * k), Image.LANCZOS)
        base.save(out, quality=95); return
    ft = ImageFont.truetype(FONT_TNR, 76); track = 16
    T = text.upper()
    size = 76
    while True:
        if "\n" in T: lines = T.split("\n")
        elif spaced(d, T, ft, track) <= W * 0.84: lines = [T]
        else:
            wds = T.split()
            def cost(k):
                l1, l2 = " ".join(wds[:k]), " ".join(wds[k:])
                m = max(spaced(d, l1, ft, track), spaced(d, l2, ft, track))
                return m - (60 if l1.endswith(",") else 0) + (400 if len(wds[k - 1]) <= 2 else 0)
            best = min(range(1, len(wds)), key=cost)
            lines = [" ".join(wds[:best]), " ".join(wds[best:])]
        if max(spaced(d, l, ft, track) for l in lines) <= W * 0.86 or size <= 56: break
        size -= 4; ft = ImageFont.truetype(FONT_TNR, size); track = int(16 * size / 76)
    lh = 104
    asc, desc = ft.getmetrics(); cap = d.textbbox((0, 0), "Н", font=ft)
    cap_top, cap_h = cap[1], cap[3] - cap[1]
    block_h = lh * (len(lines) - 1) + cap_h
    y0 = (H - block_h) / 2 - cap_top
    for i, l in enumerate(lines):
        draw_spaced(d, (W - spaced(d, l, ft, track)) // 2, int(y0 + i * lh), l, ft, track, (236, 234, 228, 255))
    if transparent: base.save(out); return
    base = base.convert("RGB")
    if k != 1: base = base.resize((W * k, H * k), Image.LANCZOS)
    base.save(out, quality=95)

def intro_still(text, bg, out):
    base = cover(ImageOps.exif_transpose(Image.open(bg)).convert("RGB"), W, H).filter(ImageFilter.GaussianBlur(16))
    base = grade(ImageEnhance.Brightness(ImageEnhance.Color(base).enhance(0.7)).enhance(0.42)).convert("RGBA")
    d = ImageDraw.Draw(base); ft = ImageFont.truetype(FONT_TNR, 50)
    lines = text.split("\n"); lh = 74
    gaps = [lh if l else lh // 2 for l in lines]
    total = sum(gaps) - (lh - 50); y = (H - total) / 2
    for l, g in zip(lines, gaps):
        if l:
            w = text_w(d, l, ft); d.text(((W - w) // 2, int(y)), l, font=ft, fill=(234, 232, 226, 255))
        y += g
    base.convert("RGB").save(out, quality=95)

def stat_still(big, sub, bg, out):
    """big number / short fact card"""
    if bg:
        base = cover(Image.open(bg).convert("RGB"), W // 6, H // 6).filter(ImageFilter.GaussianBlur(3)).resize((W, H), Image.BICUBIC)
        base = ImageEnhance.Brightness(ImageEnhance.Color(base).enhance(0.5)).enhance(0.25)
    else:
        base = Image.new("RGB", (W, H), (8, 8, 10))
    base = grade(base).convert("RGBA"); d = ImageDraw.Draw(base)
    fb = ImageFont.truetype(FONT_T, 210); fb.set_variation_by_name("Bold")
    fs = ImageFont.truetype(FONT_T, 52); fs.set_variation_by_name("Regular")
    bw = text_w(d, big, fb)
    d.text(((W - bw) // 2, H // 2 - 230), big, font=fb, fill=(235, 40, 40, 255))
    y = H // 2 + 60
    for l in sub.split("\n"):
        d.text(((W - text_w(d, l, fs)) // 2, y), l, font=fs, fill=(232, 232, 232, 255)); y += 68
    base.convert("RGB").save(out, quality=95)

def zoom_expr(motion, n):
    p = f"(on/{n})"
    z0, z1 = 1.0, 1.09
    if motion == "out": z = f"{z1}-({z1}-{z0})*{p}"
    elif motion in ("left", "right", "up", "down"): z = "1.10"
    else: z = f"{z0}+({z1}-{z0})*{p}"
    cx, cy = "(iw-iw/zoom)/2", "(ih-ih/zoom)/2"
    if motion == "left":  cx = f"(iw-iw/zoom)*(1-{p})"
    if motion == "right": cx = f"(iw-iw/zoom)*{p}"
    if motion == "up":    cy = f"(ih-ih/zoom)*(1-{p})"
    if motion == "down":  cy = f"(ih-ih/zoom)*{p}"
    return z, cx, cy

def render_image(still, length, motion, out, cap=None):
    """Sub-pixel zoom (no integer rounding -> no jitter). Frames rendered with PIL affine + bicubic and piped to ffmpeg."""
    n = max(2, int(round(length * FPS)))
    src = Image.open(still).convert("RGB")
    SW, SH = src.size
    z0, z1 = (1.0, 1.09) if motion != "out" else (1.09, 1.0)
    if cap:
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
               "-loop", "1", "-framerate", str(FPS), "-i", cap,
               "-filter_complex", f"[1]format=rgba,fade=in:st=0.6:d=0.6:alpha=1,fade=out:st={max(0.7, length - XF - 0.6):.2f}:d=0.5:alpha=1[c];[0][c]overlay=0:0,format=yuv420p",
               "-frames:v", str(n), "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", out]
    else:
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
               "-vf", "format=yuv420p", "-frames:v", str(n), "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    for i in range(n):
        z = z0 + (z1 - z0) * i / (n - 1)
        vw, vh = SW / z, SH / z                      # visible window in source pixels (float)
        ox, oy = (SW - vw) / 2, (SH - vh) / 2        # centred
        sx, sy = vw / W, vh / H
        fr = src.transform((W, H), Image.AFFINE, (sx, 0, ox, 0, sy, oy), resample=Image.BICUBIC)
        p.stdin.write(fr.tobytes())
    p.stdin.close(); err = p.stderr.read(); p.wait()
    if p.returncode: sys.stderr.write(err.decode()[-2000:]); raise SystemExit("ffmpeg failed (render_image)")

def duo_still(src, side, out):
    """blurred full-screen bg + image card on the side opposite the mascot"""
    im = lift(ImageOps.exif_transpose(Image.open(src)).convert("RGB"))
    bg = bg_fill(im, W, H, blur=4)
    card = grade(im.copy()); card.thumbnail((int(W * 0.40), int(H * 0.74)), Image.LANCZOS)
    if card.width < W * 0.30 and card.height < H * 0.6:
        k = min(W * 0.40 / card.width, H * 0.74 / card.height); card = card.resize((int(card.width * k), int(card.height * k)), Image.LANCZOS)
    cx = int(W * (0.70 if side == "left" else 0.30)); cy = H // 2
    x, y = cx - card.width // 2, cy - card.height // 2
    sh = Image.new("L", (card.width + 160, card.height + 160), 0)
    ImageDraw.Draw(sh).rectangle([80, 80, 80 + card.width, 80 + card.height], fill=190)
    sh = sh.filter(ImageFilter.GaussianBlur(36))
    bg.paste(Image.new("RGB", sh.size, 0), (x - 80, y - 60), sh)
    bg.paste(card, (x, y)); bg.save(out, quality=94)

def render_duo(still, gif, side, length, out):
    mx = f"{int(W * 0.30)}-w/2" if side == "left" else f"{int(W * 0.70)}-w/2"
    inp = ["-ignore_loop", "0", "-i", gif] if gif.endswith(".gif") else ["-stream_loop", "-1", "-i", gif]
    run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", str(FPS), "-i", still, *inp, "-filter_complex",
         f"[1]fps={FPS},scale=-1:1060,format=rgba,colorchannelmixer=rr=0.90:gg=0.95:bb=1.04,eq=brightness=-0.035:saturation=0.78[m];[0][m]overlay={mx}:(H-h)/2+40,vignette=angle=PI/4,format=yuv420p",
         "-t", f"{length:.3f}", "-r", str(FPS), "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", out])

def mascot_bg(bg, out):
    """mascot background gets the same colour grade as the pictures (author: «у маскота фон тоже цветкор»)"""
    im = lift(ImageOps.exif_transpose(Image.open(bg)).convert("RGB"))
    grade(cover(im, W, H).filter(ImageFilter.GaussianBlur(6))).save(out, quality=95)

def render_mascot(gif, bg, length, out):
    gb = out + ".bg.jpg"; mascot_bg(bg, gb)
    run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", str(FPS), "-i", gb,
         "-ignore_loop", "0", "-i", gif, "-filter_complex",
         f"[0]scale={W}:{H},"
         f"zoompan=z='1+0.03*on/{int(length*FPS)}':d=1:s={W}x{H}:fps={FPS}[bg];"
         f"[1]fps={FPS},scale=-1:1100,format=rgba,colorchannelmixer=rr=0.90:gg=0.95:bb=1.04,eq=brightness=-0.035:saturation=0.78[m];[bg][m]overlay=(W-w)/2:(H-h)/2+50,format=yuv420p",
         "-t", f"{length:.3f}", "-r", str(FPS), "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", out])

def render_title(still, length, out):
    n = int(round(length * FPS))
    run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", str(FPS), "-i", still,
         "-vf", f"scale={W}:{H},format=yuv420p",
         "-frames:v", str(n), "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", out])

def xfade_chain(clips, durs, out, kinds=None):
    """clips[i] has length durs[i]+XF (last: durs[-1]+XF too). Returns out with length sum(durs)+XF"""
    if len(clips) == 1:
        os.replace(clips[0], out) if False else run(["cp", clips[0], out]); return
    args = ["ffmpeg", "-v", "error", "-y"]
    for c in clips: args += ["-i", c]
    fc, prev, off = [], "[0:v]", 0.0
    for i in range(1, len(clips)):
        off += durs[i - 1]
        lab = f"[x{i}]"
        tr = "fadeblack" if kinds and ({"title", "intro"} & {kinds[i - 1][1], kinds[i][0]}) else "fade"
        fc.append(f"{prev}[{i}:v]xfade=transition={tr}:duration={XF}:offset={off:.3f}{lab}")
        prev = lab
    args += ["-filter_complex", ";".join(fc), "-map", prev, "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-r", str(FPS), out]
    run(args)

def clip_key(s, length):
    tag = ["subpx1"] if s["type"] in ("image", "highlight", "still") else []
    if s["type"] == "duo" or (s["type"] == "image" and is_framed(s["src"])): tag.append("bg2")
    return hashlib.md5(json.dumps([{k: v for k, v in s.items() if k != "t"}, round(length, 3)] + tag, sort_keys=True).encode()).hexdigest()[:10]

def _prerender(job):
    s, length, outdir, key = job
    out = os.path.join(outdir, f"{key}.mp4")
    if os.path.exists(out): return
    tmp = os.path.join(outdir, f"{key}.part.mp4")
    if s["type"] == "image":
        st = os.path.join(outdir, f"{key}_still.jpg"); prep_still(s["src"], st); render_image(st, length, s.get("motion", "in"), tmp)
    elif s["type"] == "highlight":
        st = os.path.join(outdir, f"{key}_hl.jpg"); title_still("", None, s["src"], st, k=2, blur=7)
        tp = os.path.join(outdir, f"{key}_hltext.png"); title_still(s["text"], None, None, tp, transparent=True)
        render_image(st, length, s.get("motion", "in"), tmp, tp)
    elif s["type"] == "still":
        render_image(s["src"], length, s.get("motion", "in"), tmp)
    os.replace(tmp, out)

def build(edl_path, outdir, final, only=None):
    edl = json.load(open(edl_path)); os.makedirs(outdir, exist_ok=True)
    shots = edl["shots"]; end = edl["end"]
    if only:  # (start,end) preview window
        a, b = only
        shots = [s for i, s in enumerate(shots) if s["t"] < b and (shots[i + 1]["t"] if i + 1 < len(shots) else end) > a]
        end = min(end, b)
    jobs = []
    for i, s in enumerate(shots):
        if s["type"] in ("image", "highlight", "still"):
            t1 = shots[i + 1]["t"] if i + 1 < len(shots) else end
            L = t1 - s["t"] + XF; jobs.append((s, L, outdir, clip_key(s, L)))
    from multiprocessing import Pool
    with Pool(4) as pool:
        for k, _ in enumerate(pool.imap_unordered(_prerender, jobs)): print(f"prerender {k+1}/{len(jobs)}", flush=True)
    clips, durs, kinds = [], [], []
    for i, s in enumerate(shots):
        t1 = shots[i + 1]["t"] if i + 1 < len(shots) else end
        dur = t1 - s["t"]; length = dur + XF
        key = clip_key(s, length)
        out = os.path.join(outdir, f"{key}.mp4")
        if not os.path.exists(out):
            if s["type"] == "image":
                st = os.path.join(outdir, f"{key}_still.jpg"); prep_still(s["src"], st)
                cap = None
                if s.get("caption"):
                    cap = os.path.join(outdir, f"{key}_cap.png"); caption_png(s["caption"], cap)
                render_image(st, length, s.get("motion", "in"), out, cap)
            elif s["type"] == "mascot":
                render_mascot(s["gif"], s["bg"], length, out)
            elif s["type"] == "title":
                st = os.path.join(outdir, f"{key}_title.jpg"); title_still(s["text"], s.get("num"), s.get("bg"), st)
                render_title(st, length, out)
            elif s["type"] == "duo":
                st = os.path.join(outdir, f"{key}_duo.jpg"); duo_still(s["src"], s["side"], st)
                render_duo(st, s["gif"], s["side"], length, out)
            elif s["type"] == "highlight":
                st = os.path.join(outdir, f"{key}_hl.jpg"); title_still("", None, s["src"], st, k=2, blur=7)
                tp = os.path.join(outdir, f"{key}_hltext.png"); title_still(s["text"], None, None, tp, transparent=True)
                render_image(st, length, s.get("motion", "in"), out, tp)
            elif s["type"] == "intro":
                st = os.path.join(outdir, f"{key}_intro.jpg"); intro_still(s["text"], s["bg"], st)
                render_title(st, length, out)
            elif s["type"] == "stat":
                st = os.path.join(outdir, f"{key}_stat.jpg"); stat_still(s["big"], s.get("sub", ""), s.get("bg"), st)
                render_title(st, length, out)
            elif s["type"] == "still":   # pre-made full-frame graphic, gentle zoom
                render_image(s["src"], length, s.get("motion", "in"), out)
        clips.append(out); durs.append(dur); kinds.append((s["type"], s["type"]))
        print(f"shot {i+1}/{len(shots)} {s['type']} {dur:.1f}s", flush=True)
    # hierarchical xfade in groups
    level = 0
    while len(clips) > 1:
        nc, nd, nk = [], [], []
        for g in range(0, len(clips), 12):
            gc, gd, gk = clips[g:g + 12], durs[g:g + 12], kinds[g:g + 12]
            o = os.path.join(outdir, f"grp_{level}_{g}.mp4"); xfade_chain(gc, gd, o, gk)
            nc.append(o); nd.append(sum(gd)); nk.append((gk[0][0], gk[-1][1]))
        clips, durs, kinds = nc, nd, nk; level += 1
    video = clips[0]
    t0 = only[0] if only else 0.0
    tot = sum(durs)
    t0 = shots[0]["t"] if only else 0.0
    # audio: voice on top, music ducked under voice
    fc = (f"[1:a]atrim=start={t0}:duration={tot},asetpts=PTS-STARTPTS,aformat=sample_rates=48000:channel_layouts=stereo[v];"
          f"[2:a]atrim=start={t0 % 260}:duration={tot},asetpts=PTS-STARTPTS,aformat=sample_rates=48000:channel_layouts=stereo,volume={edl.get('music_vol', 0.32)}[mu];"
          f"[mu]afade=t=in:st=0:d=2,afade=t=out:st={max(0, tot - 4)}:d=4[mf];"
          f"[v][mf]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.95[a];"
          f"[3:v]setpts=PTS-STARTPTS[du];[0:v][du]overlay=0:0:shortest=1,scale={OUT_W}:{OUT_H}:flags=lanczos,noise=c0s=7:c0f=t+u,"
          f"fade=in:st=0:d=1.0,fade=out:st={tot - 1.5:.2f}:d=1.5[vo]")
    run(["ffmpeg", "-v", "error", "-y", "-i", video, "-i", edl["audio"], "-stream_loop", "-1", "-i", edl["music"], "-stream_loop", "-1", "-i", DUST,
         "-filter_complex", fc, "-map", "[vo]", "-map", "[a]", "-t", f"{tot:.3f}",
         "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-tune", "grain", "-maxrate", "40M", "-bufsize", "80M", "-profile:v", "high", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "320k",
         "-movflags", "+faststart", final])
    print("done", final, f"{tot:.1f}s")

if __name__ == "__main__":
    only = (float(sys.argv[4]), float(sys.argv[5])) if len(sys.argv) > 5 else None
    build(sys.argv[1], sys.argv[2], sys.argv[3], only)
