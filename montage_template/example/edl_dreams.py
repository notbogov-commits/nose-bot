#!/usr/bin/env python3
"""Shot list for 'Айсберг сновидений' (voice times, before pauses/intro)."""
import json, os, itertools
S = os.path.dirname(os.path.abspath(__file__)) + "/.."
IMG, DL, ODL = S + "/img", S + "/dl", S + "/../dl"
W = json.load(open(S + "/wl.json"))
def ws(key, n=0):
    m = [t for t, w in W if w.lower().strip(".,«»").startswith(key.lower())]; return m[n]
moves = itertools.cycle(["in", "out"])
shots = []
def im(t, ref): shots.append({"t": t, "type": "image", "src": f"{IMG}/{ref}.jpg", "motion": next(moves)})
def hl(key, ref, text, n=0, dt=0.0): shots.append({"t": round(ws(key, n) - 0.6 + dt, 2), "type": "highlight", "src": f"{IMG}/{ref}.jpg", "text": text, "motion": next(moves)})
def mascot(t, gif): shots.append({"t": t, "type": "mascot", "gif": f"{ODL}/m_{gif}.gif", "bg": f"{DL}/bg.jpg"})
side = itertools.cycle(["left", "right"])
def duo(t, ref):
    sd = next(side); gif = f"{ODL}/m_usermirror.mov" if sd == "left" else f"{ODL}/m_main.gif"
    shots.append({"t": t, "type": "duo", "src": f"{IMG}/{ref}.jpg", "side": sd, "gif": gif})
def title(t, text): shots.append({"t": t, "type": "title", "text": text, "num": None, "bg": None})

# ── ВСТУПЛЕНИЕ ──
im(0.0, "p00/014"); im(5.6, "p00/035"); im(9.2, "dk/063"); duo(12.7, "p00/013"); im(18.5, "p00/062")
mascot(22.6, "main")
# ── 1 ──
title(26.9, "Взрыв, который слышишь только ты")
im(26.9, "dk/069"); im(29.8, "p01/040"); im(35.5, "p01/001"); hl("в", "p01/009", "В конце 1980-х", dt=41.02 - ws("в"))
im(43.9, "p01/024"); im(49.9, "p01/004"); im(54.4, "p01/045"); im(60.5, "p01/044"); duo(66.0, "p01/013")
hl("каждый", "p01/014", "Каждый пятый"); im(76.5, "p01/008"); im(81.1, "p01/030")
# ── 2 ──
title(85.7, "Утро, которое никак не наступает")
im(85.7, "p02/003"); im(91.9, "p02/006"); hl("5", "p02/031", "5 или 6 раз подряд")
im(100.6, "dk/106"); im(105.4, "p02/015"); im(110.6, "dk/095"); im(113.6, "dk/075"); im(120.3, "dk/025")
im(123.9, "p02/030"); im(128.9, "p02/057")
# ── 3 ──
title(134.0, "Ловушка осознанного сна")
im(134.0, "p03/022"); im(139.2, "dk/035"); duo(144.6, "p03/009"); im(147.7, "p03/037"); im(153.3, "p03/027")
im(158.8, "p03/031"); im(162.9, "dk/041"); im(169.4, "p03/046"); im(172.7, "dk/036")
hl("осознанный", "p03/021", "Осознанный кошмар"); im(182.4, "p03/014"); im(186.7, "p03/015")
# ── 4 ──
title(192.2, "Сон, в котором видишь свою смерть")
im(192.2, "p04/003"); im(197.2, "dk/030"); im(203.0, "p01/002"); im(209.5, "p04/065"); im(213.1, "p04/058")
im(218.1, "p04/006"); im(221.2, "p04/009"); im(224.1, "p04/069"); im(230.2, "p02/045"); duo(237.6, "p04/017")
im(243.2, "p04/031"); im(246.4, "p04/040"); im(250.2, "p04/043"); im(253.9, "p04/053")
# ── 5 ──
title(259.0, "Кто сидит у вас на груди")
im(259.0, "p05/001"); im(263.8, "p05/046"); im(269.3, "p05/010"); im(276.3, "p05/049")
im(280.8, "p05/038"); hl("1781", "p05/041", "1781"); im(289.6, "p05/023"); im(294.5, "p05/030"); im(298.4, "p05/029")
# ── 6 ──
title(305.1, "Что вы делаете ночью и не помните")
im(305.1, "dk/111"); im(311.9, "p06/076"); im(318.0, "p06/006"); im(323.3, "p06/034");
duo(328.6, "p08/046"); im(335.0, "p06/045"); hl("2500", "p06/041", "2500 калорий"); im(343.3, "p06/011")
im(347.2, "p06/061"); im(351.2, "p06/020"); im(355.5, "p06/068")
# ── 7 ──
title(361.6, "Когда тело играет сон наяву")
im(361.6, "p06/064"); im(366.7, "p05/055"); im(372.9, "p01/010"); im(376.3, "p07/016"); im(379.7, "dk/065")
im(384.0, "p07/075"); hl("1986", "dk/059", "1986"); im(391.6, "p07/004"); im(398.9, "dk/078"); im(402.0, "p07/013")
im(405.2, "p07/018"); duo(410.0, "p07/073"); im(416.1, "p07/030"); im(419.1, "p07/040"); hl("33", "p07/036", "33 шва", n=1)
im(428.0, "p07/042"); im(433.5, "p07/083"); im(440.5, "p08/073"); im(448.2, "p01/003")
hl("за", "p01/037", "За 10–15 лет", dt=453.86 - 0.6 - (ws("за") - 0.6)); im(457.6, "dk/072")
# ── 8 ──
title(463.6, "Убийство, совершённое во сне")
mascot(463.6, "phone"); im(468.8, "p08/074"); im(472.6, "p00/073"); im(479.5, "dk/017"); im(483.1, "p08/080")
im(487.3, "p08/086"); im(491.5, "p08/030"); duo(495.7, "p08/081"); im(499.0, "p08/084");
im(504.3, "p08/005"); im(511.3, "p08/010"); im(516.7, "p08/083"); im(520.1, "p08/082"); im(523.2, "p08/031")
im(528.1, "p08/097"); hl("открытыми", "p08/096", "С открытыми глазами", dt=-0.15); im(539.2, "p08/012")
im(544.0, "p00/015"); im(547.9, "p00/043"); im(550.7, "p00/057"); im(553.5, "dk/109"); im(558.7, "p00/012")
hl("признали", "p00/009", "Признали невиновным"); im(569.8, "dk/045"); im(573.0, "p08/065"); duo(580.1, "p08/063")
im(584.4, "p00/010"); im(588.4, "p08/060"); hl("через", "p08/064", "Через 21 год", n=0, dt=591.84 - ws("через"))
im(596.0, "p08/041"); im(602.6, "p03/016"); im(609.2, "p10/001"); im(615.9, "p00/006")
# ── 9 ──
title(620.9, "Когда сны прорываются в реальность")
im(620.9, "p09/031"); im(625.1, "p01/046"); hl("микросон", "p09/038", "Микросон"); im(636.9, "p02/038")
im(642.2, "p09/042"); duo(646.7, "p09/059"); hl("201", "p09/062", "201 час", n=1)
im(656.7, "p09/065"); im(659.6, "p09/018"); im(662.5, "p09/023"); im(665.7, "p09/052"); im(670.3, "dk/056")
im(674.9, "p09/025"); im(681.8, "p00/038")
# ── 10 ──
title(692.4, "Сон, из которого не возвращаются")
mascot(692.4, "mug"); im(697.2, "p10/057"); im(702.9, "p10/014"); im(709.7, "p10/016"); im(712.7, "p10/019")
hl("1986", "p10/007", "1986", n=1); im(721.0, "dk/004"); im(726.0, "dk/108"); im(728.9, "p10/008"); im(732.4, "p10/023")
im(736.6, "p10/060"); im(741.1, "p10/053"); duo(746.6, "p10/061"); im(752.4, "p05/043"); im(757.4, "p10/058")
im(762.0, "p05/024"); im(767.7, "p10/067"); im(772.0, "p10/032"); im(778.4, "p10/037"); hl("1984", "p10/036", "1984")
im(789.0, "p10/038"); im(794.3, "p10/041"); im(797.4, "p10/040"); im(803.2, "p10/045")
# ── ФИНАЛ ──
im(808.8, "p00/044"); im(812.0, "p10/048")
mascot(819.6, "main")
json.dump(shots, open(S + "/shots_voice.json", "w"), ensure_ascii=False, indent=1)
# ── паузы 3 с перед блоками, без интро ──
G = 3.0
cuts = json.load(open(S + "/cuts.json"))
def shift(t): return t + G * sum(1 for c in cuts if c <= t)
for i, sh in enumerate(shots):
    if sh["type"] == "title":
        k = min(range(len(cuts)), key=lambda j: abs(cuts[j] - sh["t"]))
        c_new = cuts[k] + G * k
        sh["t"] = round(c_new - 0.7, 3); shots[i + 1]["_fixed"] = round(c_new + G - 0.7, 3)
        sh["bg"] = next(x for x in shots[i + 1:] if x["type"] in ("image", "duo", "still"))["src"]
for sh in shots:
    if sh["type"] != "title": sh["t"] = round(sh.pop("_fixed", None) or shift(sh["t"]), 3)
edl = {"audio": f"{DL}/voice_final.wav", "music": S + "/music/lightless_loop.wav", "end": 853.45, "music_vol": 0.22, "shots": shots}
json.dump(edl, open(S + "/work/edl.json", "w"), ensure_ascii=False, indent=1)

srcs = [s["src"] for s in shots if "src" in s]
print(len(shots), "shots; missing:", [s for s in srcs if not os.path.exists(s)], "dups:", sorted({s for s in srcs if srcs.count(s) > 1}))
ts = [s["t"] for s in shots if s["type"] != "title"]; print("sorted", ts == sorted(ts))
print("short", [(round(a,1), round(b-a,1)) for a, b in zip(ts, ts[1:]) if b - a < 3.0])
