"""Проверка постов из очереди на пустой нейротекст и ошибки формата (см. style.md).

python3 lint.py [файл.md ...]   — без аргументов проверяет всю очередь.
Код выхода 1, если есть ошибки. Предупреждения не блокируют.
"""
import os
import re
import sys

from publish import QUEUE, TG, parse
from quality import photo_problems, repeats

BANNED = [
    r"революционн", r"\bпрорыв", r"новая эра", r"нову[юо] эр", r"правила игры", r"важный шаг",
    r"знаков(ый|ое|ая|ым)", r"ключев(ой|ая|ое|ые|ым)", r"беспрецедентн", r"уникальн",
    r"инновационн", r"впечатляющ", r"захватывающ",
    r"важно отметить", r"стоит отметить", r"стоит подчеркнуть", r"следует отметить",
    r"давайте разбер", r"в современном мире", r"\bв эпоху\b", r"сегодня поговорим", r"не секрет,? что",
    r"как известно",
    r"\bявляется\b", r"\bявляются\b", r"осуществля", r"\bв рамках\b", r"\bв целях\b", r"\bданн(ый|ая|ое|ые)\b",
    r"имеет место", r"на сегодняшний день", r"способствует", r"позволяет обеспечить",
    r",\s*(подчёркивая|подчеркивая|отражая|демонстрируя|открывая новые)",
    r"эксперты (считают|отмечают|полагают)", r"по мнению (экспертов|аналитиков)",
    r"таким образом", r"в итоге можно", r"время покажет", r"будущее уже здесь",
    r"не просто [^.,!?]{1,40}, а ", r"это не [^.,!?]{1,30}, это ",
    r"utm_source",
]
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿⭐✅]")


def palette_neighbours(path):
    """Соседние по времени посты с обложкой не должны быть одной палитры (автор 2026-12-06: «меняй цвет»)."""
    meta, _ = parse(path)
    if meta.get("type", "news") not in ("news", "text") or meta.get("video_url"):
        return []
    me = str(meta.get("publish_at", ""))
    rows = []
    for folder in ("posted", "queue"):
        d = os.path.join(TG, folder)
        for n in os.listdir(d):
            fp = os.path.join(d, n)
            if not n.endswith(".md") or os.path.abspath(fp) == os.path.abspath(path):
                continue
            try:
                m2, _ = parse(fp)
            except Exception:
                continue
            if m2.get("type", "news") in ("news", "text") and not m2.get("video_url"):
                rows.append((str(m2.get("publish_at", "")), m2.get("theme", "ai"), n))
    rows.sort()
    before = [r for r in rows if r[0] < me][-1:]
    after = [r for r in rows if r[0] > me][:1]
    return [f"палитра {meta.get('theme', 'ai')} та же, что у соседнего поста {n}: смени theme"
            for t, th, n in before + after if th == meta.get("theme", "ai")]


def check(path):
    meta, body = parse(path)
    errors, warns = [], []
    low = body.lower()
    for pat in BANNED:
        m = re.search(pat, low)
        if m:
            errors.append(f"стоп-лист: «{m.group(0).strip()}»")
    if meta.get("type") == "delete":
        return errors, warns
    if meta.get("type", "news") == "poll":
        return errors, warns
    text = re.sub(r"<[^>]+>", "", body)
    if meta.get("type", "news") in ("news", "text") and not (meta.get("card_title") or meta.get("image")):
        errors.append("нет card_title (запасная карточка нужна всегда)")
    if "publish_at" not in meta:
        errors.append("нет publish_at")
    n_emoji = len(EMOJI.findall(text))
    if n_emoji > 2:
        errors.append(f"эмодзи: {n_emoji} (максимум 2)")
    dashes = text.count("—")
    if dashes > 3:
        errors.append(f"тире: {dashes} (максимум 3)")
    if meta.get("type") == "edit":
        return errors, warns
    errors += palette_neighbours(path)
    # обложка: только постер с настоящим подходящим фото (автор 2026-12-06: «откажись от таких фонов»)
    if meta.get("type", "news") in ("news", "text") and not meta.get("video_url"):
        if meta.get("layout", "poster") != "poster":
            errors.append(f"layout: {meta.get('layout')} — старый стиль запрещён, только poster")
        img = meta.get("image")
        if not img:
            errors.append("нет фото: скачай подходящее фото в media/ и укажи image: (без фото пост не выходит)")
        else:
            p = img if os.path.isabs(img) else os.path.join(TG, img)
            errors += [f"фото: {x}" for x in photo_problems(p)]
    # темы не повторять (автор 2026-12-06: «ты темы повторяешь, одно и то же постишь»)
    e2, w2 = repeats(path)
    errors += e2
    warns += w2
    # лента новостей Telegram: короткий крючок и крупный заголовок в квадратной миниатюре
    first = text.strip().splitlines()[0] if text.strip() else ""
    if len(first) > 70:
        warns.append(f"первая строка {len(first)} знаков: в ленте лучше до 60–70")
    # обложка-постер (основной стиль с 2026-12-06): факты, цитата и маркер должны читаться в миниатюре
    if meta.get("facts") and meta.get("type") != "edit":
        errors.append("facts больше не используем (автор 2026-12-06: плашки в углу не нужны)")
    if meta.get("quote") and meta.get("type") != "edit":
        errors.append("quote больше не используем (автор 2026-12-06: без стикеров)")
    ct = meta.get("card_title", "")
    if ct and len(ct) > 20:
        errors.append(f"card_title «{ct}» длиннее 20 знаков: буквы станут мелкими (лучше 10–16)")
    if meta.get("focus"):
        try:
            fx, fy = [float(x) for x in meta["focus"].replace(" ", "").split(",")]
            assert 0 <= fx <= 1 and 0 <= fy <= 1
        except Exception:
            errors.append("focus: нужно «x, y» в долях 0..1 от исходного фото")
    if (meta.get("card_title") or meta.get("image") or meta.get("photo_url") or meta.get("video_url")) and len(body) > 900:
        errors.append(f"длина {len(body)} знаков при карточке (максимум 900)")
    if meta.get("card_label", "").lower() != "дайджест":
        if '<a href="' not in body:
            errors.append("нет ссылки на источник")
        bullets = [l for l in text.splitlines() if re.match(r"\s*([-•*]|\d+[.)])\s", l)]
        if len(bullets) >= 3:
            warns.append("список в новости: лучше абзацы")
    if re.search(r"источник\s*</a>\s*$", body.strip().lower()):
        warns.append("«Источник» в конце: лучше вшить ссылку в слово")
    if text.count("<b>") > 1 or body.count("<b>") > 2:
        warns.append("жирный не только в первой строке")
    last = text.strip().splitlines()[-2:] if text.strip() else []
    if any(EMOJI.sub("", l).strip().endswith("?") for l in last):
        warns.append("вопрос в конце: не чаще раза в неделю")
    if re.search(r"(?:^|[.!?]\s)([А-ЯЁA-Z][^.!?]{0,20}\.\s){3,}", text):
        warns.append("рубленые фразы подряд")
    if re.search(r"\w+, \w+ и \w+(ее|ее|ой|ый|ые)\b", low):
        warns.append("похоже на тройку прилагательных")
    if "*" in text or "**" in body:
        errors.append("звёздочки markdown в тексте (нужен HTML)")
    return errors, warns


def main(paths):
    if not paths:
        paths = [os.path.join(QUEUE, n) for n in sorted(os.listdir(QUEUE)) if n.endswith(".md")]
    bad = False
    for p in paths:
        errors, warns = check(p)
        status = "ОШИБКИ" if errors else "ок"
        print(f"{os.path.basename(p)}: {status}")
        for e in errors:
            print(f"  ✗ {e}")
        for w in warns:
            print(f"  ! {w}")
        bad |= bool(errors)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
