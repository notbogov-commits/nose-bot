# Ролик 03: авторы и лицензии

## Кадры игры (исключение из правила «только Викисклад», по просьбе автора)
- gta6-beach-car.jpg, gta6-vice-city.jpg, gta6-pool.jpg, gta6-robbery.jpg, gta6-club.jpg,
  gta6-art-car.jpg, gta6-art-couple.jpg, gta6-art-gas.jpg: официальные скриншоты и арты Grand Theft Auto VI
  © Rockstar Games, https://www.rockstargames.com/VI (уменьшены до ширины 2560). Используются как цитата
  в разборе игры, права принадлежат Rockstar Games. Логотипы игры в ролик не берём.
- clips/*.mp4: короткие (2,6–8 с, без звука) фрагменты официального видео «Grand Theft Auto VI: An Extended Look»
  © Rockstar Games, https://www.rockstargames.com/videos/rk721912 (файл с videos-rockstargames-com.akamaized.net).
  Отрезки исходника: city 16:35, beach 18:28, angry 9:15, run 9:11, fight 9:07, phone 18:15,
  lounge 19:11. Показываются в рамке-плашке как пример из игры.

## Комментарий зрителя
- Комментарий «Врешь и не краснеешь!» под роликом 01, автор — YouTube-канал @сохраненки-пин;
  его аватарка (assets/commenter-avatar.jpg) показана рядом с ником в карточке комментария.
- video01-thumb.jpg — обложка нашего ролика 01 (с YouTube), показана в карточке комментария.

## Графика
- Сцена «мужчина с собакой» (хук и вопрос) — реконструкция, нарисована кодом (`dogscene.py`):
  открытых кадров этой сцены нет, её показывали только журналистам.
- Закатный фон, пальмы, солнце, силуэт города, звёзды розыска, плашки интерфейса — нарисованы кодом
  (`build_min1.py`), без чужих шрифтов и логотипов.

## Телеграм-канал
- tg-avatar.jpg — аватарка нашего телеграм-канала @iinside_news (из `channel/telegram/avatar.jpg`, ветка tg-queue).
- QR-код на t.me/iinside_news сгенерирован кодом (`qrcard.py`, библиотека qrcode), проверен декодером OpenCV в готовых кадрах.

## Музыка и звуки
- Музыка: «Easy Lemon» – Kevin MacLeod (incompetech.com), лицензия CC BY 4.0, https://creativecommons.org/licenses/by/4.0/
- Звуки природы: «Common Blackbird song (Turdus merula)» — Diana Tudor, CC BY 4.0 (Викисклад), фрагмент.
- Эффекты синтезированы в коде.
