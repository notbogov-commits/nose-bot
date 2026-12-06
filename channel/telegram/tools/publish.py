"""Публикует в Telegram посты из очереди, которым пришло время.

Переменные окружения:
  TG_BOT_TOKEN  токен бота (секрет GitHub, в коде не хранить)
  TG_CHANNEL    @хэндл канала или его числовой id
  DRY_RUN=1     ничего не отправлять, только показать

Формат поста: channel/telegram/queue/<имя>.md

---
publish_at: 2026-12-04T09:30+03:00
type: news            # news | poll | text | edit (message_id, edit_mode: caption|text|media) | delete (message_id)
                      # edit_mode: media — заменить картинку поста (берётся как у news: image/theme/card_title…), тело — новая подпись
card_title: Короткий заголовок на карточку
card_emotion: sly     # happy | neutral | sly | surprised
card_color: cold      # cold | warm
card_label: Новость
image: путь/к/своей/картинке.jpg   # вместо карточки, необязательно
layout: poster        # раскладка обложки: poster (по умолчанию, фото на весь квадрат) | card | marker
facts: 170 см · 62 кг; Массово — 2027   # poster: до 3 фактов на плашках справа сверху, через «;»
quote: Краснеть я пока не умею          # poster: цитата на жёлтом стикере
focus: 0.76, 0.38     # poster: где на исходном фото главное (доли ширины и высоты): кадр + красный круг
focus_r: 0.085        # poster: радиус круга в долях стороны, необязательно
zoom: 2.6             # poster: приблизить кадр к focus (1 — весь кадр), необязательно
bg: orange            # цветной фон карточки, необязательно: ios | orange | pink | mint | sky
theme: vice           # стилизация под тему: vice | cyber | space | hardware | ai | money | fire | ice | sunset | gold | lime
                      # фото (photo_url или image) перекрашивается в цвета темы + заголовок card_title + кубик
pin: yes              # закрепить пост, необязательно
photo_url: https://…  # настоящее фото из первоисточника (иначе карточка)
video_url: https://….mp4  # настоящее видео из первоисточника, до 45 МБ
footer: no            # не добавлять подпись канала
---
Текст поста в HTML-разметке Telegram (<b>, <i>, <a href="">).

Для type: poll первая строка тела — вопрос, строки «- вариант» — ответы.
"""
import datetime as dt
import json
import os
import shutil
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
TG = os.path.dirname(HERE)
QUEUE = os.path.join(TG, "queue")
POSTED = os.path.join(TG, "posted")
LOG = os.path.join(TG, "posted", "log.jsonl")
CAPTION_LIMIT = 1024
MSK = dt.timezone(dt.timedelta(hours=3))

sys.path.insert(0, HERE)


def parse(path):
    raw = open(path, encoding="utf-8").read()
    meta, body = {}, raw
    if raw.startswith("---"):
        _, head, body = raw.split("---", 2)
        for line in head.splitlines():
            line = line.split("#", 1)[0] if " #" in line else line
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
    return meta, body.strip()


def when(meta):
    t = dt.datetime.fromisoformat(meta["publish_at"])
    return t if t.tzinfo else t.replace(tzinfo=MSK)


def api(token, method, fields, files=None):
    base = os.environ.get("TG_API", "https://api.telegram.org")
    url = f"{base}/bot{token}/{method}"
    if files:
        boundary = uuid.uuid4().hex
        parts = []
        for k, v in fields.items():
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
        for k, p in files.items():
            ctype = "video/mp4" if p.endswith(".mp4") else ("image/png" if p.endswith(".png") else "image/jpeg")
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"; filename="{os.path.basename(p)}"\r\n'
                         f"Content-Type: {ctype}\r\n\r\n".encode() + open(p, "rb").read() + b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode())
        data = b"".join(parts)
        headers = {"Content-Type": f"multipart/form-data; boundary={boundary}"}
    else:
        data = json.dumps(fields).encode()
        headers = {"Content-Type": "application/json"}
    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            res = json.load(r)
    except urllib.error.HTTPError as e:
        res = json.load(e)
    if not res.get("ok"):
        raise RuntimeError(f"{method}: {res.get('description')}")
    return res["result"]


FOOTER = '\n\n<a href="https://t.me/iinside_news">ИИнсайд · новости от ИИ</a>'
MAX_UPLOAD = 45 * 1024 * 1024


def download(url, tmp, kind):
    """Скачивает фото или видео из первоисточника. None, если не вышло."""
    ext = ".mp4" if kind == "video" else ".jpg"
    out = os.path.join(tmp, "media" + ext)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (iinside-publisher)"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            ctype = r.headers.get("Content-Type", "")
            data = r.read(MAX_UPLOAD + 1)
    except Exception as e:
        print(f"не скачал {url}: {e}")
        return None
    if len(data) > MAX_UPLOAD or not ctype.startswith("video" if kind == "video" else "image"):
        print(f"не подходит {url}: {ctype}, {len(data)} байт")
        return None
    if kind == "photo" and "png" in ctype:
        out = out[:-4] + ".png"
    open(out, "wb").write(data)
    return out


STOCK = ("gettyimages", "shutterstock", "reuters", "apnews", "ap.org", "tass", "istockphoto", "alamy")


def og_image(body):
    """og:image первой ссылки-первоисточника в тексте поста (публикатор видит интернет, писатель — нет)."""
    import re
    for href in re.findall(r'href="(https?://[^"]+)"', body):
        if "t.me/" in href:
            continue
        try:
            req = urllib.request.Request(href, headers={"User-Agent": "Mozilla/5.0 (iinside-publisher)"})
            with urllib.request.urlopen(req, timeout=20) as r:
                page = r.read(600_000).decode("utf-8", "replace")
        except Exception as e:
            print(f"не открыл {href}: {e}")
            continue
        m = (re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', page)
             or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', page)
             or re.search(r'<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)', page))
        if m:
            url = urllib.parse.urljoin(href, m.group(1).replace("&amp;", "&"))
            if not any(x in url.lower() for x in STOCK):
                return url
    return None


def styled(meta, tmp, photo, real=True):
    from card import make_styled, make_poster
    if meta.get("layout", "poster") == "poster" and photo and real:
        # основной стиль с 2026-12-06: фото во весь квадрат + факты, цитата и маркер поверх
        num = lambda v: [float(x) for x in v.replace(" ", "").split(",")] if v else None
        return make_poster(meta.get("card_title", ""), os.path.join(tmp, "poster.jpg"), photo,
                           theme=meta.get("theme", "ai"), emotion=meta.get("card_emotion", "sly"),
                           label=meta.get("card_label", "Новость"),
                           facts=[f.strip() for f in meta.get("facts", "").split(";") if f.strip()],
                           quote=meta.get("quote") or None, focus=num(meta.get("focus")),
                           focus_r=float(meta.get("focus_r", 0.085)), zoom=float(meta.get("zoom", 1)))
    return make_styled(meta.get("card_title", ""), os.path.join(tmp, "styled.jpg"), photo=photo,
                       theme=meta["theme"], emotion=meta.get("card_emotion", "sly"),
                       color=meta.get("card_color", "warm"), label=meta.get("card_label", "Новость"),
                       layout=meta.get("layout", "card") if meta.get("layout") != "poster" else "card", bg_color=meta.get("bg"),
                       big=True, title_pos="top")


def picture(meta, tmp):
    if meta.get("image"):
        p = meta["image"]
        p = p if os.path.isabs(p) else os.path.join(TG, p)
        return styled(meta, tmp, p) if meta.get("theme") else p
    if meta.get("theme"):
        return styled(meta, tmp, None)
    if meta.get("card_title"):
        from card import make_card
        out = os.path.join(tmp, "card.jpg")
        return make_card(meta["card_title"], out, meta.get("card_emotion", "neutral"),
                         meta.get("card_color", "cold"), meta.get("card_label", "Новость"))
    return None


def send(token, chat, meta, body, dry):
    kind = meta.get("type", "news")
    if kind == "delete":
        mid = int(meta["message_id"])
        if not dry:
            api(token, "deleteMessage", {"chat_id": chat, "message_id": mid})
        return f"deleted {mid}"
    if kind == "edit":
        # правка уже опубликованного поста: message_id и edit_mode (caption — пост с картинкой, text — без)
        mid = int(meta["message_id"])
        if meta.get("edit_mode") == "media":
            cap = body + (FOOTER if meta.get("footer", "yes") != "no" else "")
            with tempfile.TemporaryDirectory() as tmp:
                pic = picture(meta, tmp)
                if dry:
                    shutil.copy(pic, os.path.join(QUEUE, "_preview.jpg"))
                    return f"edit media {mid}, {len(cap)} знаков"
                media = {"type": "photo", "media": "attach://photo", "caption": cap, "parse_mode": "HTML"}
                api(token, "editMessageMedia", {"chat_id": chat, "message_id": mid,
                                                "media": json.dumps(media, ensure_ascii=False)}, {"photo": pic})
            return mid
        if dry:
            return f"edit {mid}"
        if meta.get("edit_mode", "caption") == "caption":
            api(token, "editMessageCaption", {"chat_id": chat, "message_id": mid,
                                              "caption": body, "parse_mode": "HTML"})
        else:
            api(token, "editMessageText", {"chat_id": chat, "message_id": mid, "text": body,
                                           "parse_mode": "HTML",
                                           "link_preview_options": {"is_disabled": True}})
        return mid
    if kind == "poll":
        lines = [l for l in body.splitlines() if l.strip()]
        question = lines[0]
        options = [l.lstrip("- ").strip() for l in lines[1:] if l.startswith("-")]
        if dry:
            return f"poll: {question} {options}"
        return api(token, "sendPoll", {"chat_id": chat, "question": question,
                                       "options": [{"text": o} for o in options],
                                       "is_anonymous": True})["message_id"]
    if meta.get("footer", "yes") != "no":
        body = body + FOOTER
    with tempfile.TemporaryDirectory() as tmp:
        if meta.get("video_url"):
            vid = None if dry else download(meta["video_url"], tmp, "video")
            if vid:
                if len(body) <= CAPTION_LIMIT:
                    return api(token, "sendVideo", {"chat_id": chat, "parse_mode": "HTML", "caption": body,
                                                    "supports_streaming": "true"}, {"video": vid})["message_id"]
                first = api(token, "sendVideo", {"chat_id": chat}, {"video": vid})["message_id"]
                api(token, "sendMessage", {"chat_id": chat, "parse_mode": "HTML", "text": body,
                                           "link_preview_options": {"is_disabled": True}})
                return first
        pic = None
        if meta.get("photo_url") and not dry:
            pic = download(meta["photo_url"], tmp, "photo")
            if pic and meta.get("theme"):
                pic = styled(meta, tmp, pic)
        # автор 2026-12-05: однотонных обложек не бывает. Нет фото — берём og:image первоисточника,
        # нет и его — градиентный фон.
        if not pic and meta.get("theme") and not meta.get("image") and not dry:
            url = og_image(body)
            pic = download(url, tmp, "photo") if url else None
            if pic:
                print(f"фото из первоисточника: {url}")
                pic = styled(meta, tmp, pic)
        if not pic and meta.get("theme") and not meta.get("image"):
            from card import ios_mesh
            warm = meta.get("theme") in ("fire", "sunset", "gold", "money") or meta.get("card_color") == "warm"
            grad = os.path.join(tmp, "gradient.jpg")
            ios_mesh(False, seed=sum(map(ord, meta.get("card_title", ""))), palette="orange" if warm else "apple").save(grad)
            pic = styled(meta, tmp, grad, real=False)
        pic = pic or picture(meta, tmp)
        if dry:
            if pic:
                keep = os.path.join(QUEUE, "_preview.jpg")
                shutil.copy(pic, keep)
            return f"{'photo+' if pic else ''}text, {len(body)} знаков"
        common = {"chat_id": chat, "parse_mode": "HTML"}
        if pic and len(body) <= CAPTION_LIMIT:
            return api(token, "sendPhoto", {**common, "caption": body}, {"photo": pic})["message_id"]
        first = None
        if pic:
            first = api(token, "sendPhoto", {"chat_id": chat}, {"photo": pic})["message_id"]
        mid = api(token, "sendMessage", {**common, "text": body,
                                         "link_preview_options": {"is_disabled": True}})["message_id"]
        return first or mid


def next_due(now, window):
    """Ближайший publish_at в очереди в пределах окна (или None)."""
    best = None
    for name in os.listdir(QUEUE):
        if not name.endswith(".md"):
            continue
        try:
            t = when(parse(os.path.join(QUEUE, name))[0])
        except Exception:
            continue
        if now < t <= now + window and (best is None or t < best):
            best = t
    return best


def main():
    """Публикует всё, чему пришло время. С WAIT_MINUTES ждёт посты, поставленные чуть вперёд."""
    import time
    wait = dt.timedelta(minutes=int(os.environ.get("WAIT_MINUTES", "0") or 0))
    deadline = dt.datetime.now(dt.timezone.utc) + wait
    while True:
        publish_due()
        now = dt.datetime.now(dt.timezone.utc)
        nxt = next_due(now, deadline - now) if wait else None
        if not nxt:
            break
        pause = (nxt - now).total_seconds() + 5
        print(f"Жду следующий пост до {nxt.isoformat()} ({int(pause)} с)")
        time.sleep(pause)


def publish_due():
    token = os.environ.get("TG_BOT_TOKEN", "")
    chat = os.environ.get("TG_CHANNEL", "")
    dry = os.environ.get("DRY_RUN") == "1"
    if not dry and not (token and chat):
        print("Нет TG_BOT_TOKEN или TG_CHANNEL: публикатор ещё не настроен, жду.")
        return
    now = dt.datetime.now(dt.timezone.utc)
    os.makedirs(POSTED, exist_ok=True)
    sent = 0
    for name in sorted(os.listdir(QUEUE)):
        if not name.endswith(".md"):
            continue
        path = os.path.join(QUEUE, name)
        try:
            meta, body = parse(path)
            if when(meta) > now:
                continue
            # не публиковать то, что опоздало больше чем на 12 часов: новость уже несвежая
            late = now - when(meta) > dt.timedelta(hours=12)
            from lint import check
            lint_errors = check(path)[0]
            if late:
                result = "skipped: late"
            elif lint_errors:
                result = "rejected: " + "; ".join(lint_errors)
            else:
                result = send(token, chat, meta, body, dry)
                sent += 1
                if meta.get("pin") == "yes" and not dry:
                    try:
                        api(token, "pinChatMessage", {"chat_id": chat, "message_id": result,
                                                      "disable_notification": True})
                        # служебное «…закрепил(а) сообщение» идёт следующим номером сразу после поста
                        try:
                            api(token, "deleteMessage", {"chat_id": chat, "message_id": result + 1})
                        except Exception as e:
                            print(f"не удалил сообщение о закреплении: {e}")
                    except Exception as e:
                        print(f"не закрепил {name}: {e}")
        except Exception as e:  # пост с ошибкой остаётся в очереди, остальные идут дальше
            print(f"ОШИБКА {name}: {e}")
            continue
        print(f"{name}: {result}")
        if not dry:
            shutil.move(path, os.path.join(POSTED, name))
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps({"file": name, "at": now.isoformat(), "result": result},
                                   ensure_ascii=False) + "\n")
    print(f"Опубликовано: {sent}")


if __name__ == "__main__":
    main()
