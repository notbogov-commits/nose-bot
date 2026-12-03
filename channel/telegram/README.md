# ТГ-канал ИИнсайда: как устроена автоматизация

```
Claude по расписанию (каждые 2 часа с 07:40 до 21:40 МСК)
  └─ ищет новости → пишет посты по style.md → проверяет tools/lint.py → кладёт в queue/ → push в ветку tg-queue
GitHub Actions (каждые 15 минут, .github/workflows/telegram.yml)
  └─ берёт из queue/ посты, которым пришло время → снова проверяет lint (не прошёл — не публикует)
     → рисует карточку → публикует → переносит в posted/
```

- `style.md` — правила постов: позиционирование, темы, рубрики, голос, стоп-лист нейроштампов.
- `launch.md` — название, описание, закреплённый пост, первая неделя.
- `tools/lint.py` — проверка постов на штампы и формат.
- `queue/` — очередь. Пост можно поправить или удалить на GitHub до времени публикации.
- `posted/` — опубликованное и `log.jsonl` с результатами.
- `tools/card.py` — карточка «заголовок + кубик».
- `tools/publish.py` — публикатор. Проверка без отправки: `DRY_RUN=1 python3 channel/telegram/tools/publish.py`.

## Разовая настройка (делает автор)

1. **Канал.** Telegram → «Новый канал» → название «ИИнсайд | новости», публичный, ссылка например `@iinside_news`.
   Аватар: `channel/design/channel-art/avatar-2000.jpg`.
2. **Бот.** Написать @BotFather → `/newbot` → имя «ИИнсайд Публикатор» → username, например `iinside_publisher_bot`.
   BotFather пришлёт токен. **Токен никому не пересылать, в чат с Claude тоже.**
3. **Бот — админ канала.** Канал → Администраторы → Добавить → найти бота → оставить право «Публикация сообщений».
4. **Секрет на GitHub.** Репозиторий → Settings → Secrets and variables → Actions:
   - вкладка Secrets → New repository secret: имя `TG_BOT_TOKEN`, значение — токен;
   - вкладка Variables → New repository variable: имя `TG_CHANNEL`, значение — `@хэндл_канала`.
5. **Воркфлоу в main.** Расписание GitHub Actions работает только из основной ветки, поэтому файл
   `.github/workflows/telegram.yml` нужно влить в `main`.
6. Проверка: Actions → «Telegram publish» → Run workflow.
