#!/usr/bin/env python3
"""Shot list for 'Айсберг знаков зодиака'. Writes edl.json. Only chapter titles carry text."""
import json, os, itertools
S = os.path.dirname(os.path.abspath(__file__)) + "/.."
IMG, GFX, DL = S + "/img", S + "/gfx", S + "/dl"
moves = itertools.cycle(["in", "out"])
shots = []
def im(t, ref, motion=None): shots.append({"t": t, "type": "image", "src": f"{IMG}/{ref}.jpg", "motion": motion or next(moves)})
def gfx(t, name, motion=None): shots.append({"t": t, "type": "still", "src": f"{GFX}/{name}", "motion": motion or next(moves)})
def hl(t, ref, text): shots.append({"t": t, "type": "highlight", "src": f"{IMG}/{ref}.jpg", "text": text, "motion": next(moves)})
def mascot(t, gif): shots.append({"t": t, "type": "mascot", "gif": f"{DL}/m_{gif}.gif", "bg": f"{DL}/bg.png"})
def duo(t, ref, side):
    gif = f"{DL}/m_usermirror.mov" if side == "left" else f"{DL}/m_main.gif"
    shots.append({"t": t, "type": "duo", "src": f"{IMG}/{ref}.jpg", "side": side, "gif": gif})
def title(t, text, bg=None): shots.append({"t": t, "type": "title", "text": text, "num": None, "bg": f"{IMG}/{bg}.jpg" if bg else None})

# ── ИНТРО ──
hl(0.08, "japan/014", "1966"); im(7.28, "japan/016"); im(14.54, "japan/045"); im(19.80, "sky/016")
hl(25.46, "kteaser/001", "1969"); gfx(30.40, "cipher2_g.jpg"); im(35.48, "killer2/002"); im(39.40, "sky/015")
mascot(43.16, "main")
# ── 1 ──
title(52.68, "Гороскоп, придуманный ради принцессы", "newspaper/001")
im(56.54, "newspaper/010"); im(62.40, "newspaper/006"); hl(67.88, "zodiac/008", "21 августа 1930"); im(73.50, "newspaper/028")
im(77.80, "cheiro/013"); im(81.60, "cheiro/002"); im(85.40, "newspaper/012"); im(88.80, "newspaper/016")
im(93.82, "newspaper/014"); duo(97.20, "newspaper/013", "left"); im(100.92, "newspaper/001"); im(106.16, "newspaper/018")
im(110.60, "airship/001"); hl(116.14, "zodiac/007", "1937"); im(123.38, "zodiac/002"); im(127.50, "sky/029"); im(131.14, "sky/006")
# ── 2 ──
title(136.72, "Откуда взялись двенадцать знаков", "babylon/021")
im(140.18, "babylon/021"); im(144.20, "babylon/010"); im(148.24, "babylon/001"); im(151.30, "babylon/031")
hl(154.36, "babylon/004", "410 год до н. э."); im(160.24, "babylon/008"); im(163.34, "sky/017"); duo(168.06, "greek/004", "right")
im(172.22, "greek/024"); im(177.50, "greek/030"); im(182.86, "sky/004"); im(186.40, "babylon/014")
im(189.60, "babylon/033"); im(195.64, "zodiac/004"); im(200.02, "sky/037")
# ── 3 ──
title(207.32, "Знак, которого нет в гороскопе", "sky/019")
im(211.30, "nasa/019"); im(215.34, "nasa/012"); im(220.50, "forer/029"); im(226.38, "nasa/015")
im(230.50, "sky/014"); im(234.62, "sky/028"); hl(239.62, "extra/008", "Змееносец"); im(242.90, "sky/031")
im(246.98, "sky/025"); duo(250.36, "forer/017", "left"); im(255.52, "sky/024"); im(261.00, "sky/026")
im(266.54, "hess2/045"); im(270.30, "hess2/041"); im(273.96, "sky/027"); im(278.20, "extra/014")
mascot(282.26, "phone")
# ── 4 ──
title(288.80, "Год, когда боялись рожать дочерей", "edo/039")
im(292.90, "edo/039"); im(299.50, "edo/042"); im(307.26, "edo/034"); im(311.50, "edo/027")
hl(315.70, "edo/025", "1666"); im(323.22, "edo/031"); duo(329.30, "edo/045", "right"); im(335.88, "edo/028"); im(340.00, "edo/026")
im(344.28, "japan_old/003"); im(350.50, "japan_old/001"); im(357.36, "japan/012"); im(362.28, "japan_old/006")
im(367.14, "japan_old/005"); hl(374.66, "japan/020", "−463 000 рождений"); im(381.28, "dragon/044")
im(386.18, "japan/018"); im(392.60, "japan/019"); im(399.10, "dragon/049")
# ── 5 ──
title(407.00, "Поколение, рождённое по гороскопу", "dragon/002")
im(410.92, "dragon/002"); im(417.20, "dragon/016"); im(421.80, "dragon/018"); im(426.54, "dragon/027")
hl(434.18, "dragon/028", "+15,5 %"); duo(439.96, "dragon/036", "left"); im(443.80, "dragon/039"); im(447.60, "virgo2/016")
im(452.54, "dragon/033"); im(457.76, "dragon/055"); im(463.50, "virgo2/002"); im(467.80, "dragon/005")
im(471.94, "dragon/031"); im(477.82, "dragon/012"); im(482.50, "dragon/020")
# ── 6 ──
title(490.74, "Астролог, предсказавший свою смерть", "rome/033")
im(494.60, "rome/002"); im(500.18, "rome/058"); im(505.00, "rome/044"); im(510.08, "rome/005")
im(514.62, "zodiac/006"); im(518.32, "rome/008"); hl(522.76, "rome/004", "«Его растерзают собаки»"); im(527.00, "rome/033"); im(531.12, "rome/062")
im(535.00, "rome/065"); im(538.96, "rome/032"); duo(544.04, "rome/015", "right"); hl(548.00, "rome/016", "96 год")
im(551.18, "rome/035"); im(555.10, "rome/038"); im(559.14, "rome/017")
# ── 7 ──
title(565.20, "Папа римский против звёзд", "church/017")
im(566.00, "church/013"); hl(568.18, "church/006", "1586"); im(575.12, "church/001"); im(579.40, "sky/023"); im(583.88, "church/014")
im(588.30, "church/017"); im(594.98, "church/007"); duo(599.70, "church/031", "left"); im(604.36, "church/005"); im(609.20, "church/019")
# ── 8 ──
title(614.12, "Тайный советник Белого дома", "reagan/050")
im(616.00, "reagan/049"); hl(618.00, "reagan/024", "30 марта 1981"); im(622.60, "reagan/050"); im(626.06, "reagan/017"); im(631.60, "reagan/021")
im(639.50, "outro/011"); duo(645.80, "reagan/018", "right"); im(650.50, "reagan/016"); im(657.50, "reagan/034")
im(662.70, "reagan/042"); im(667.94, "reagan/027"); im(674.30, "reagan/028"); hl(679.28, "forer/028", "Удачные дни — зелёным,\nплохие — красным")
im(683.84, "reagan/013"); im(690.68, "reagan/012"); im(696.84, "reagan/019"); im(702.00, "reagan/026")
im(708.00, "sky/013"); im(712.60, "forer2/038"); im(717.36, "reagan/032")
mascot(723.66, "mug")
# ── 9 ──
title(731.30, "Полёт, после которого арестовали астрологов", "hess2/019")
hl(731.40, "hess2/019", "10 мая 1941"); im(734.50, "hess/001"); im(740.88, "hess2/020"); im(747.00, "hess/008"); im(751.14, "hess2/012")
duo(756.10, "hess2/054", "left"); im(761.50, "hess2/055"); im(767.08, "hess2/031"); im(772.08, "hess2/033")
im(778.00, "hess2/052"); im(783.84, "outro/009"); im(789.32, "hess/003"); im(794.00, "hess2/036"); im(798.28, "hess2/039")
# ── 10 ──
title(803.48, "Почему гороскоп всегда «про вас»", "forer2/028")
im(807.32, "forer2/021"); im(813.50, "forer2/028"); im(819.74, "forer2/023"); hl(823.50, "forer2/029", "4,26 из 5")
im(829.18, "outro/013"); im(835.50, "forer2/040"); im(839.10, "forer2/015"); duo(843.50, "forer2/017", "right")
im(848.04, "forer/014"); im(852.16, "forer2/046"); im(858.60, "forer2/036"); im(862.64, "forer/012")
im(868.80, "forer2/043"); im(872.14, "forer2/044"); im(877.00, "outro/003"); im(881.86, "forer2/045")
im(885.82, "outro2/008"); im(891.92, "sky/021")
hl(898.56, "outro/020", "2,49 из 12")
im(904.78, "forer2/006"); im(911.18, "outro/016")
# ── 11 ──
title(918.76, "Знак, с которым не берут на работу", "virgo2/009")
im(923.10, "virgo2/009"); duo(930.86, "forer/015", "left"); im(934.60, "virgo2/013"); im(938.28, "virgo2/005")
im(943.50, "virgo/014"); hl(949.20, "virgo2/011", "35,6 %"); im(954.40, "virgo/020"); im(958.80, "virgo2/021"); im(963.34, "virgo2/004")
# ── 12 ──
title(968.76, "Шифр убийцы по имени Зодиак", "killer/020")
im(972.80, "killer/020"); im(978.50, "killer/030"); im(983.50, "killer/034"); im(988.00, "killer/032")
im(992.04, "killer/021"); duo(997.88, "killer/042", "right"); im(1003.96, "killer2/010"); im(1010.16, "killer2/007")
im(1015.82, "extra/018"); im(1020.50, "extra/029"); im(1025.30, "killer2/009"); gfx(1030.80, "cipher_g.jpg")
hl(1035.56, "killer2/001", "5 декабря 2020"); im(1040.00, "killer2/003"); im(1044.48, "killer/068"); im(1048.72, "killer2/006")
im(1055.32, "killer2/020"); im(1061.14, "kteaser/003"); hl(1068.66, "killer/067", "Убийцу так и не нашли")
# ── ФИНАЛ ──
im(1075.42, "outro/022"); im(1081.50, "outro/028"); im(1085.40, "outro/024"); hl(1089.40, "outro/030", "27 % верят в астрологию")
im(1095.30, "outro/014"); im(1099.42, "outro/010"); hl(1105.00, "outro/018", "2,3 млрд долларов")
mascot(1109.02, "mug")

# ── паузы между блоками: голос молчит G секунд, в паузе — название блока ──
VC = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "voicecut.json")))["cut"]
VD = VC[1] - VC[0]
def vcut(t): return t - VD if t >= VC[1] else (VC[0] if t > VC[0] else t)
for sh in shots: sh["t"] = round(vcut(sh["t"]), 3)
G = 3.0
cuts = [vcut(c) for c in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cuts.json")))]
def shift(t): return t + G * sum(1 for c in cuts if c <= t)
for i, sh in enumerate(shots):
    if sh["type"] == "title":
        k = min(range(len(cuts)), key=lambda j: abs(cuts[j] - sh["t"]))
        c_new = cuts[k] + G * k
        sh["t"] = round(c_new - 0.7, 3)
        shots[i + 1]["_fixed"] = round(c_new + G - 0.7, 3)
for i, sh in enumerate(shots):
    if sh["type"] == "title":
        nxt = next(x for x in shots[i + 1:] if x["type"] in ("image", "duo", "still"))
        sh["bg"] = nxt["src"]
for sh in shots:
    if sh["type"] != "title": sh["t"] = round(sh.pop("_fixed", None) or shift(sh["t"]), 3)
INTRO = 8.0
INTRO_TEXT = ("Друзья, сразу извинюсь:\nсегодня у меня немного хриплый голос —\nпростыл, но очень хотел показать вам этот айсберг.\n\n"
              "Устраивайтесь поудобнее.\nА в конце не забудьте поставить лайк и подписаться.\n\nПриятного просмотра!")
for sh in shots: sh["t"] = round(sh["t"] + INTRO, 3)
shots.insert(0, {"t": 0.0, "type": "intro", "text": INTRO_TEXT, "bg": f"{DL}/bg.png"})
edl = {"audio": f"{DL}/voice_final8c.wav", "music": f"{DL}/music2_loop.wav", "end": round(1158.95 - VD + INTRO, 3), "music_vol": 0.0824, "shots": shots}
json.dump(edl, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "edl.json"), "w"), ensure_ascii=False, indent=1)
ts = [s["t"] for s in shots] + [edl["end"]]
short = [(round(a, 1), round(b - a, 1)) for a, b in zip(ts, ts[1:]) if b - a < 3.2]
bad = [s["src"] for s in shots if "src" in s and not os.path.exists(s["src"])]
print(len(shots), "shots; short:", short, "missing:", bad, "sorted:", ts == sorted(ts))
