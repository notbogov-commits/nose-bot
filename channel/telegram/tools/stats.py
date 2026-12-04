"""Собирает активность канала: просмотры и реакции каждого поста, число подписчиков.

Берёт публичную страницу t.me/s/<канал> (её видит любой без входа) и число подписчиков
через Bot API. Пишет channel/telegram/stats.md (таблица для писателя) и stats.json.
Запускается из GitHub Actions; чаще раза в 5 часов не обновляет (FORCE=1 — обновить сразу).
"""
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.join(os.path.dirname(__file__), "..")
POSTED = os.path.join(ROOT, "posted")
OUT_MD = os.path.join(ROOT, "stats.md")
OUT_JSON = os.path.join(ROOT, "stats.json")
MSK = dt.timezone(dt.timedelta(hours=3))


def num(s):
    s = s.strip().replace(",", ".").upper()
    mult = 1000 if s.endswith("K") else 1_000_000 if s.endswith("M") else 1
    s = s.rstrip("KM")
    try:
        return int(float(s) * mult)
    except ValueError:
        return 0


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def parse_page(page):
    posts = {}
    chunks = re.split(r'(?=<div class="tgme_widget_message_wrap)', page)
    for c in chunks:
        m = re.search(r'data-post="[^"/]+/(\d+)"', c)
        if not m:
            continue
        mid = int(m.group(1))
        views = re.search(r'tgme_widget_message_views">([^<]+)<', c)
        when = re.search(r'<time datetime="([^"]+)"', c)
        reactions = 0
        for r in re.findall(r'class="tgme_reaction[^"]*">(.*?)</span>', c, re.S):
            tail = re.search(r'([\d.,]+[KM]?)\s*$', html.unescape(re.sub(r"<[^>]+>", " ", r)))
            if tail:
                reactions += num(tail.group(1))
        posts[mid] = {"views": num(views.group(1)) if views else 0,
                      "reactions": reactions,
                      "at": when.group(1) if when else ""}
    return posts


def subscribers(token, chat):
    if not token:
        return None
    try:
        url = f"https://api.telegram.org/bot{token}/getChatMemberCount?chat_id={urllib.request.quote(chat)}"
        return json.loads(fetch(url)).get("result")
    except Exception as e:  # статистика не должна ронять публикатор
        print("подписчики:", e)
        return None


def meta_of(name):
    path = os.path.join(POSTED, name)
    meta = {}
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return meta
    head = text.split("---")[1] if text.startswith("---") else ""
    for line in head.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.split("#")[0].strip()
    body = text.split("---", 2)[-1].strip()
    first = re.sub(r"<[^>]+>", "", body.splitlines()[0]) if body else ""
    meta["first"] = first[:70]
    return meta


def main():
    if os.path.exists(OUT_JSON) and not os.environ.get("FORCE"):
        try:
            prev = dt.datetime.fromisoformat(json.load(open(OUT_JSON))["updated"])
            if dt.datetime.now(dt.timezone.utc) - prev < dt.timedelta(hours=5):
                print("Статистика свежая, пропускаю.")
                return
        except Exception:
            pass
    chat = os.environ.get("TG_CHANNEL", "@iinside_news")
    handle = chat.lstrip("@")
    try:
        page = fetch(f"https://t.me/s/{handle}")
    except Exception as e:
        print("Не открылась t.me/s:", e)
        return
    posts = parse_page(page)
    # вторая страница: посты постарше
    if posts:
        try:
            posts.update({k: v for k, v in parse_page(fetch(f"https://t.me/s/{handle}?before={min(posts)}")).items()
                          if k not in posts})
        except Exception:
            pass
    files = {}
    log = os.path.join(POSTED, "log.jsonl")
    if os.path.exists(log):
        for line in open(log, encoding="utf-8"):
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row.get("result"), int):
                files[row["result"]] = row["file"]
    rows = []
    for mid in sorted(posts):
        p = posts[mid]
        name = files.get(mid, "")
        m = meta_of(name) if name else {}
        at = dt.datetime.fromisoformat(p["at"]).astimezone(MSK) if p["at"] else None
        rows.append({"id": mid, "file": name, **p,
                     "msk": at.strftime("%d.%m %H:%M") if at else "",
                     "hours": round((dt.datetime.now(dt.timezone.utc) - at).total_seconds() / 3600, 1) if at else None,
                     "theme": m.get("theme", ""), "layout": m.get("layout", ""),
                     "card_title": m.get("card_title", ""), "first": m.get("first", "")})
    subs = subscribers(os.environ.get("TG_BOT_TOKEN", ""), chat)
    now = dt.datetime.now(dt.timezone.utc)
    json.dump({"updated": now.isoformat(), "subscribers": subs, "posts": rows},
              open(OUT_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    out = [f"# Активность канала (обновлено {now.astimezone(MSK):%Y-%m-%d %H:%M} МСК)", "",
           f"Подписчиков: **{subs if subs is not None else '?'}**. Постов на странице: {len(rows)}.", "",
           "Просмотры набираются ~сутки: свежие посты сравнивай только с постами того же возраста.", "",
           "| id | вышел, МСК | часов назад | 👁 | реакции | обложка | первая строка | файл |",
           "|---|---|---|---|---|---|---|---|"]
    for r in reversed(rows):
        out.append(f"| {r['id']} | {r['msk']} | {r['hours']} | {r['views']} | {r['reactions']} | "
                   f"{r['card_title']} ({r['theme']}) | {r['first'].replace('|', '/')} | {r['file']} |")
    open(OUT_MD, "w", encoding="utf-8").write("\n".join(out) + "\n")
    print(f"Статистика: {len(rows)} постов, подписчиков {subs}")


if __name__ == "__main__":
    sys.exit(main())
