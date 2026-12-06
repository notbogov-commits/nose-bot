"""Проверки обложки и темы поста (требование автора 2026-12-06: «фото подходящие, не тусклые,
без чужого текста, без минималистичных фонов; темы не повторять»)."""
import datetime as dt
import os
import re

from PIL import Image, ImageStat

TG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def photo_problems(path):
    """Список проблем фото для постера. Пусто — фото годится."""
    try:
        im = Image.open(path).convert("RGB")
    except Exception as e:
        return [f"фото не открывается: {e}"]
    out = []
    if min(im.size) < 600:
        out.append(f"фото маленькое ({im.width}×{im.height}): в квадрате будет мыльным, нужно от 600 px (лучше от 1000) по короткой стороне")
    sm = im.copy()
    sm.thumbnail((400, 400))
    g = sm.convert("L")
    st = ImageStat.Stat(g)
    mean, std = st.mean[0], st.stddev[0]
    if mean < 55:
        out.append(f"фото тёмное (яркость {mean:.0f}/255): ищи светлее")
    # «цветность» по Хаслеру — Зюсструнку: серое и блёклое фото даёт меньше 25
    px = list(sm.getdata())
    rg = [r - gg for r, gg, b in px]
    yb = [(r + gg) / 2 - b for r, gg, b in px]
    def ms(v):
        m = sum(v) / len(v)
        return m, (sum((x - m) ** 2 for x in v) / len(v)) ** 0.5
    (mrg, srg), (myb, syb) = ms(rg), ms(yb)
    colorful = (srg ** 2 + syb ** 2) ** 0.5 + 0.3 * (mrg ** 2 + myb ** 2) ** 0.5
    if colorful < 22:
        out.append(f"фото блёклое (цветность {colorful:.0f}): нужно живое цветное фото")
    # тусклое: мало контраста и мало цвета одновременно (яркий игровой кадр с мягким светом — норма)
    if std < 24 or (std < 36 and colorful < 32):
        out.append(f"фото тусклое (контраст {std:.0f}, цветность {colorful:.0f}): ищи сочнее")
    # заливки: градиенты, логотипы на фоне, скриншоты интерфейсов — много ровных участков
    w, h = g.size
    flat = tot = 0
    for y in range(0, h - 8, 8):
        for x in range(0, w - 8, 8):
            tot += 1
            if ImageStat.Stat(g.crop((x, y, x + 8, y + 8))).stddev[0] < 2.5:
                flat += 1
    if tot and flat / tot > 0.55:
        out.append(f"на фото {flat * 100 // tot}% ровной заливки: это фон, логотип или скриншот, а нужно настоящее фото")
    return out


STOP = set("этот эта это эти как что для или его она они так уже ещё еще чем при без над под про она оно вас нас мне меня себя свой своя свои который которые теперь новый новая новое новые будет стал стала стало".split())


def _stems(text):
    words = re.findall(r"[a-zа-яё0-9$]{4,}", text.lower())
    return {w[:5] for w in words if w not in STOP}


def _parts(path):
    from publish import parse
    meta, body = parse(path)
    plain = re.sub(r"<[^>]+>", "", body).strip()
    first = plain.splitlines()[0] if plain else ""
    links = set(re.findall(r'href="([^"]+)"', body))
    return meta, first, links


def repeats(path, days=14):
    """Похожие посты за последние дни: одна и та же ссылка или та же тема."""
    meta, first, links = _parts(path)
    if meta.get("type", "news") in ("poll", "edit", "delete"):
        return [], []
    mine = _stems(meta.get("card_title", "") + " " + first)
    name = os.path.basename(path)
    cutoff = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    errors, warns = [], []
    for folder in ("posted", "queue"):
        d = os.path.join(TG, folder)
        for n in sorted(os.listdir(d)):
            if not n.endswith(".md") or n == name or n[:10] < cutoff:
                continue
            try:
                m2, f2, l2 = _parts(os.path.join(d, n))
            except Exception:
                continue
            if m2.get("type", "news") in ("poll", "edit", "delete"):
                continue
            same = (links & l2) - {"https://t.me/iinside_news"}
            if same:
                errors.append(f"та же ссылка, что в {folder}/{n}: {sorted(same)[0][:70]}")
                continue
            other = _stems(m2.get("card_title", "") + " " + f2)
            common = mine & other
            if len(common) >= 3 or (mine and len(common) / max(1, min(len(mine), len(other))) >= 0.5 and len(common) >= 2):
                errors.append(f"тема повторяет {folder}/{n} (общее: {', '.join(sorted(common))})")
            lab = meta.get("card_label", "").lower()
            if lab in ("перевожу", "это про меня", "проверка на враньё", "инструмент недели") and lab == m2.get("card_label", "").lower() and n[:10] >= (dt.date.today() - dt.timedelta(days=2)).isoformat():
                warns.append(f"рубрика «{meta.get('card_label')}» уже была {n[:10]}: не чаще раза в 3 дня")
    return errors, sorted(set(warns))
