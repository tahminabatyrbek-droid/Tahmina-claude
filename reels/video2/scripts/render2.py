import os, sys, json, math, subprocess, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
from lib import *  # F, colors, easing, text_sprite, rrect, place, pop, broll_bg, speaker, T, SFX, Wd, Ht, FPS
from edl import W as WORDS, KEEPS, DUR, n2o, o2n

HERE = os.path.dirname(os.path.abspath(__file__))
GREEN = (37, 211, 102)

def wt(sub, after=0.0):
    for w, s, e in WORDS:
        if s >= after - 0.01 and sub.lower() in w.lower(): return s
    raise ValueError(sub)

def S(): pass
# ---------------- scene timeline (orig times) ----------------
P = {}  # photo cache
def photo(name):
    if name in P: return P[name]
    p = os.path.join(HERE, "photos", name + ".jpg")
    P[name] = None
    if os.path.exists(p):
        im = Image.open(p).convert("RGB"); r = max(Wd * 1.12 / im.width, Ht * 1.12 / im.height)
        im = im.resize((int(im.width * r), int(im.height * r)), Image.LANCZOS)
        if name == "trust": im = im.filter(ImageFilter.GaussianBlur(9))
        P[name] = np.array(im)
    return P[name]

GRAD = None
def photo_bg(name, t, t0, t1, darken=0.45):
    global GRAD
    ph = photo(name)
    if ph is None: return broll_bg(t)
    k = clamp((t - t0) / max(0.1, t1 - t0)); s = 1.0 + 0.07 * (1 - k)
    h, w = ph.shape[:2]; cw, ch = int(Wd * 1.12 / s), int(Ht * 1.12 / s)
    cw = min(cw, w); ch = min(ch, h)
    x0 = (w - cw) // 2 + int((k - 0.5) * 30); y0 = (h - ch) // 2
    x0 = max(0, min(w - cw, x0))
    crop = ph[y0:y0 + ch, x0:x0 + cw]
    img = cv2.resize(crop, (Wd, Ht), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    if GRAD is None:
        y = np.linspace(0, 1, Ht)[:, None, None]
        GRAD = (1 - 0.55 * np.clip((y - 0.45) / 0.45, 0, 1)) * (1 - 0.5 * np.clip((0.22 - y) / 0.22, 0, 1))
    img = img * GRAD * (1 - darken) + np.array([8, 8, 12]) * darken
    return np.clip(img, 0, 255).astype(np.uint8)

# section title cards
SECTIONS = [("01", "ЭКСПЕРТНОСТЬ", "Дәрігердің тәжірибесін көрсету", 27.81, 30.24),
            ("02", "ӘЛЕУМЕТТІК ДӘЛЕЛ", "Отзыв, пікір, кейс", 44.49, 46.37),
            ("03", "ҚОРҚЫНЫШТЫ ЖОЮ", "Пациенттің сұрақтарына жауап", 65.67, 68.02),
            ("04", "ҚҰНДЫЛЫҚ", "Қызметтің ішін ашып көрсету", 85.53, 88.43)]
T_HOOK = (0.828, 3.45)
SC = []  # (start_out, end_out, kind, data)
def add(kind, a, b, **kw): SC.append((T(a), T(b), kind, kw))
add("hook", *T_HOOK)
add("hooks", 3.78, 10.29)
add("photo", 30.24, 35.40, name="doctor", fn="ad")
add("split", 35.40, 44.10, fn="staj")
add("photo", 46.37, 54.62, name="consult", fn="proof")
add("broll", 54.62, 61.84, fn="case")
add("photo", 68.02, 71.48, name="worried", fn="fear")
add("split", 71.48, 82.94, fn="faq")
add("broll", 91.21, 101.92, fn="checkup")
add("photo", 118.70, 125.54, name="trust", fn="quote")
add("broll", 125.54, 131.71, fn="pillars")
for n, ttl, sub, a, b in SECTIONS: add("section", a, b, n=n, ttl=ttl, sub=sub)
CTA0 = T(131.71)
def scene_at(t):
    for s in SC:
        if s[0] <= t < s[1]: return s
    return None

# ---------------- subtitles ----------------
FSUB = F("xb", 66)
def clean(w): return w.replace("*", "").replace("«", "").replace("»", "").strip(",.:?")
def build_chunks():
    ch, cur = [], []
    toks = [(i, w) for i, (w, s, e) in enumerate(WORDS) if clean(w) and w != "—"]
    for n, (i, w) in enumerate(toks):
        cur.append(i)
        txt = " ".join(clean(WORDS[j][0]) for j in cur)
        nxt = toks[n + 1] if n + 1 < len(toks) else None
        brk = w.rstrip("»").endswith((",", ".", "?", ":")) or len(cur) >= 3 or len(txt) >= 18
        if nxt and len(txt + " " + clean(nxt[1])) > 23: brk = True
        if nxt and WORDS[nxt[0]][1] - WORDS[i][2] > 0.25: brk = True
        if brk: ch.append(cur); cur = []
    if cur: ch.append(cur)
    out = []
    for k, c in enumerate(ch):
        s = T(WORDS[c[0]][1]); e = T(WORDS[c[-1]][2]) + 0.25
        if k + 1 < len(ch): e = min(e, T(WORDS[ch[k + 1][0]][1]))
        out.append((c, s, e))
    return out
CHUNKS = build_chunks()
def sub_sprite(c, active):
    spans = []
    for n, j in enumerate(c):
        w = WORDS[j][0]; kw = "*" in w
        col = GOLD if (j == active or (kw and j <= active)) else WHITE
        spans.append((clean(w) + (" " if n < len(c) - 1 else ""), col))
    return text_sprite(spans, FSUB)
def draw_subs(cv, t, y):
    for c, s, e in CHUNKS:
        if s <= t < e:
            active = c[0]
            for j in c:
                if T(WORDS[j][1]) <= t + 0.02: active = j
            k = (t - s) / 0.18; a = eo(k * 1.3)
            if t > e - 0.08: a *= clamp((e - t) / 0.08)
            place(cv, sub_sprite(c, active), Wd / 2, y + 12 * (1 - eo(k)), 0.92 + 0.08 * eo(k), a)

# ---------------- components ----------------
def label(txt, col=GOLD, size=32): return text_sprite([(txt, col)], F("sb", size), track=6)
def title(spans, size=70): return text_sprite(spans, F("xb", size))

def chip_list(cv, t, items, y0, gap=150, w=860, num=True, strike_at=None, dark=False):
    for i, (name, tt) in enumerate(items):
        if t < tt: continue
        y = y0 + i * gap; k = (t - tt) / 0.4; sx = Wd / 2 + 60 * (1 - eo(k)); al = eo(k * 1.3)
        fill = (255, 255, 255, 235) if dark else (255, 255, 255, 26)
        place(cv, rrect(w, 118, 28, fill, outline=None if dark else (255, 255, 255, 44), width=2), sx, y, 1, al)
        tc = INK if dark else WHITE
        x = sx - w / 2 + 50
        if num:
            n = text_sprite([(f"0{i+1}", GOLD)], F("db", 40), shadow=False); place(cv, n, x + n.width / 2 - 40, y, 1, al); x += 80
        ts = text_sprite([(name, tc)], F("b", 50), shadow=False); place(cv, ts, x + ts.width / 2 - 40, y, 1, al)
        if strike_at is not None and t > strike_at:
            kk = eo((t - strike_at - i * 0.08) / 0.3); d = ImageDraw.Draw(cv)
            x0 = sx - w / 2 + 40; x1 = x0 + (w - 80) * kk
            if kk > 0: d.line((x0, y, x1, y), fill=RED, width=8)

def grid4(cv, t, items, by, lt):
    for i, (name, sub, tt) in enumerate(items):
        col, row = i % 2, i // 2; cx = 290 + col * 500; cy = by + row * 240
        if t < tt:
            place(cv, rrect(460, 205, 32, (255, 255, 255, 10), outline=(255, 255, 255, 30), width=2), cx, cy, 1, eo((lt - 0.4) / 0.4) * 0.8)
            continue
        kk = (t - tt) / 0.4
        place(cv, rrect(460, 205, 32, (255, 255, 255, 235)), cx, cy, 0.9 + 0.1 * eback(kk), eo(kk * 1.4))
        al = eo((kk - 0.15) * 1.6)
        place(cv, text_sprite([(f"0{i+1}", GOLD)], F("db", 32), shadow=False), cx - 175, cy - 55, 1, al)
        nm = text_sprite([(name, INK)], F("xb", 46 if len(name) < 12 else 38), shadow=False)
        place(cv, nm, cx - 195 + nm.width / 2 - 40, cy + 25, 1, al)

def split_base(cv, t, frame, t0, t1):
    lt = t - t0
    top = speaker(frame, 1.0 + 0.04 * eio(lt / (t1 - t0)), 540, 620)
    k = eo(lt / 0.45); ph = int(1920 - (1920 - 1000) * k)
    cv.paste(Image.fromarray(top).convert("RGBA"), (0, int((ph - 1920) * 0.24)))
    py = ph - 40
    if py < Ht:
        bg = Image.fromarray(broll_bg(t)).convert("RGBA").crop((0, 0, Wd, Ht - py))
        mask = rrect(Wd, Ht - py + 60, 48, (255, 255, 255, 255)).split()[3].crop((0, 0, Wd, Ht - py))
        cv.paste(bg, (0, py), mask)
    return k, lt

# ---------------- scenes ----------------
def sc_hooks(cv, t, t0, t1, frame):
    lt = t - t0
    place(cv, label("ҚОЛДАНБАЙМЫЗ", RED), Wd / 2, 330, 1, eo(lt / 0.4))
    place(cv, title([("Қорқытатын ", WHITE), ("хуктар", RED)]), Wd / 2, 420, 1, eo(lt / 0.4))
    items = [("Кистаңыз бар ма?", T(wt("Кистаңыз"))), ("Миомаңыз бар ма?", T(wt("миомаңыз"))), ("Бөліністер мазалай ма?", T(wt("бөліністер")))]
    chip_list(cv, t, items, 640, gap=160, num=False, strike_at=T(wt("хуктарды", 8)))
    tt = T(wt("хуктарды", 8))
    if t > tt + 0.3:
        pop(cv, rrect(300, 80, 40, (255, 77, 77, 255)), Wd / 2, 1150, t, tt + 0.3)
        pop(cv, text_sprite([("×  ЖОҚ", WHITE)], F("xb", 40), shadow=False), Wd / 2, 1150, t, tt + 0.3)

def sc_ad(cv, t, t0, t1, frame):
    lt = t - t0
    place(cv, label("ЖАРНАМА МЫСАЛЫ"), Wd / 2, 300, 1, eo(lt / 0.4))
    k = (lt - 0.25) / 0.5
    if k > 0:
        place(cv, rrect(900, 420, 40, (255, 255, 255, 240)), Wd / 2, 760 + 40 * (1 - eo(k)), 1, eo(k))
        lines = [[("20 жылдық тәжірибесі бар", GOLD[:3] and (196, 140, 20))], [("акушер-гинекологтан", INK)], [("толық тексеруден өтіңіз", INK)]]
        for i, sp in enumerate(lines):
            place(cv, text_sprite(sp, F("xb", 54), shadow=False), Wd / 2, 660 + i * 92 + 40 * (1 - eo(k)), 1, eo((k - 0.2 - i * 0.12) * 2))
        place(cv, text_sprite([("✓ Тәжірибе  ·  ✓ Сенім", (110, 112, 122))], F("m", 30), shadow=False), Wd / 2, 920 + 40 * (1 - eo(k)), 1, eo((k - 0.6) * 2))

def sc_staj(cv, t, t0, t1, frame):
    k, lt = split_base(cv, t, frame, t0, t1)
    if k < 0.6: return
    by = 960
    place(cv, label("ТЕК СТАЖ — ЖЕТКІЛІКСІЗ"), Wd / 2, by + 95, 1, eo((lt - 0.3) / 0.4))
    items = [("Білімі", "", T(wt("білімі", 36))), ("Курстары", "", T(wt("курстары", 36))),
             ("Сертификаттары", "", T(wt("сертификаттары", 36))), ("Бағыттары", "", T(wt("бағыттарда", 36)))]
    grid4(cv, t, items, by + 260, lt)

def sc_proof(cv, t, t0, t1, frame):
    lt = t - t0
    place(cv, label("ӘЛЕУМЕТТІК ДӘЛЕЛДЕР"), Wd / 2, 300, 1, eo(lt / 0.4))
    place(cv, title([("Пациенттер ", WHITE), ("сенеді", GOLD)]), Wd / 2, 390, 1, eo(lt / 0.4))
    items = [("Шынайы отзывтар", T(wt("отзывтар", 46))), ("Пациент пікірлері", T(wt("пікірлері", 46))),
             ("Емдеу процесі", T(wt("процестері", 46))), ("Кейстер (рұқсатпен)", T(wt("кейстерді", 46)))]
    chip_list(cv, t, items, 640, gap=150, dark=True)
    if t > T(wt("отзывтар", 46)):
        stars = text_sprite([("★★★★★", GOLD)], F("b", 56)); pop(cv, stars, Wd / 2, 1250, t, T(wt("отзывтар", 46)) + 0.2)

def sc_case(cv, t, t0, t1, frame):
    lt = t - t0
    place(cv, label("ПАЦИЕНТ КЕЙСІ"), Wd / 2, 300, 1, eo(lt / 0.4))
    place(cv, title([("Отзыв ", WHITE), ("құрылымы", GOLD)]), Wd / 2, 390, 1, eo(lt / 0.4))
    steps = [("Шағым", "қандай шағыммен келді", T(wt("шағыммен", 54))), ("Тексеру", "қандай тексеруден өтті", T(wt("тексеруден", 54))),
             ("Ем", "қандай ем алды", T(wt("ем", 59))), ("Нәтиже", "емнен кейінгі пікірі", T(wt("ем", 59)) + 0.45)]
    x = 250; y0 = 600; gap = 165; d = ImageDraw.Draw(cv)
    last = max([i for i, s in enumerate(steps) if t >= s[2]], default=-1)
    if last >= 0:
        y1 = y0 + gap * last * eo((t - steps[last][2]) / 0.4) if last > 0 else y0
        d.line((x, y0, x, y0 + gap * max(0, last - 1)), fill=GOLD, width=6)
        if last > 0: d.line((x, y0 + gap * (last - 1), x, y0 + gap * (last - 1) + gap * eo((t - steps[last][2]) / 0.4)), fill=GOLD, width=6)
    for i, (n, s, tt) in enumerate(steps):
        y = y0 + i * gap
        if t < tt:
            place(cv, rrect(40, 40, 20, (255, 255, 255, 40)), x, y, 1, eo(lt / 0.4)); continue
        k = (t - tt) / 0.4
        place(cv, rrect(56, 56, 28, (255, 200, 87, 255)), x, y, 0.6 + 0.4 * eback(k), 1)
        place(cv, text_sprite([(str(i + 1), INK)], F("xb", 30), shadow=False), x, y, 1, eo(k))
        nm = text_sprite([(n, WHITE)], F("xb", 54)); place(cv, nm, x + 60 + nm.width / 2 - 40 + 30 * (1 - eo(k)), y - 22, 1, eo(k))
        sb = text_sprite([(s, GREY)], F("m", 34), shadow=False); place(cv, sb, x + 60 + sb.width / 2 - 40 + 30 * (1 - eo(k)), y + 32, 1, eo(k))

def sc_fear(cv, t, t0, t1, frame):
    lt = t - t0
    place(cv, label("ПАЦИЕНТТІҢ ҚОРҚЫНЫШЫ"), Wd / 2, 300, 1, eo(lt / 0.4))
    for i, (w, key) in enumerate([("Гинеколог", "гинекологқа"), ("Тексеру", "тексеруден"), ("Операция", "операциядан")]):
        tt = T(wt(key, 67)); pop(cv, title([(w, WHITE)], 84), Wd / 2, 620 + i * 150, t, tt)
    tt = T(wt("қорқады", 67))
    if t > tt: pop(cv, rrect(380, 90, 45, (255, 77, 77, 255)), Wd / 2, 1100, t, tt); pop(cv, text_sprite([("= ҚОРҚЫНЫШ", WHITE)], F("xb", 42), shadow=False), Wd / 2, 1100, t, tt)

def sc_faq(cv, t, t0, t1, frame):
    k, lt = split_base(cv, t, frame, t0, t1)
    if k < 0.6: return
    by = 960
    place(cv, label("ДӘРІГЕР КАМЕРАҒА ЖАУАП БЕРЕДІ"), Wd / 2, by + 95, 1, eo((lt - 0.3) / 0.4))
    qs = [("Операция қалай өтеді?", T(wt("операция", 71))), ("Тексеру ауырта ма?", T(wt("ауырсыну", 71))), ("Қалпына келу қанша уақыт?", T(wt("қалпына", 78)))]
    for i, (q, tt) in enumerate(qs):
        if t < tt: continue
        y = by + 230 + i * 150; kk = (t - tt) / 0.4
        place(cv, rrect(900, 120, 30, (255, 255, 255, 235)), Wd / 2 + 50 * (1 - eo(kk)), y, 1, eo(kk * 1.3))
        place(cv, rrect(64, 64, 32, (255, 200, 87, 255)), Wd / 2 - 380 + 50 * (1 - eo(kk)), y, 1, eo(kk * 1.3))
        place(cv, text_sprite([("?", INK)], F("xb", 40), shadow=False), Wd / 2 - 380 + 50 * (1 - eo(kk)), y, 1, eo(kk * 1.3))
        s = text_sprite([(q, INK)], F("b", 44), shadow=False); place(cv, s, Wd / 2 - 320 + s.width / 2 - 40 + 50 * (1 - eo(kk)), y, 1, eo(kk * 1.3))

def sc_checkup(cv, t, t0, t1, frame):
    lt = t - t0
    ph = photo("checkup")
    if ph is not None:
        a = eo((lt - 0.1) / 0.5)
        if "chk_card" not in P:
            im = Image.fromarray(cv2.resize(ph[int(ph.shape[0] * 0.36) - int(ph.shape[1] * 0.28):int(ph.shape[0] * 0.36) + int(ph.shape[1] * 0.28)], (900, 500), interpolation=cv2.INTER_AREA)).convert("RGBA")
            m = rrect(900, 500, 40, (255, 255, 255, 255)).split()[3]; im.putalpha(m); P["chk_card"] = im
        place(cv, P["chk_card"], Wd / 2, 520 + 30 * (1 - a), 1, a); y0 = 860
        place(cv, label("ЧЕКАП ІШІНДЕ НЕ БАР?"), Wd / 2, 230, 1, eo(lt / 0.4))
    else:
        place(cv, label("ЖАЙ «ҚАБЫЛДАУ» ЕМЕС"), Wd / 2, 300, 1, eo(lt / 0.4))
        place(cv, title([("Чекап ", WHITE), ("ішінде не бар?", GOLD)]), Wd / 2, 390, 1, eo(lt / 0.4)); y0 = 620
    items = [("Не кіреді", T(wt("чекапқа", 91))), ("Қандай тексерулер", T(wt("тексерулер", 91))),
             ("Қандай мәселелер", T(wt("мәселелермен", 91))), ("Ем жоспары", T(wt("жоспарын", 91)))]
    chip_list(cv, t, items, y0, gap=140, dark=True)

def sc_quote(cv, t, t0, t1, frame):
    lt = t - t0
    place(cv, label("АДАМ ЖАРНАМАНЫ КӨРГЕНДЕ"), Wd / 2, 300, 1, eo(lt / 0.4))
    tt = T(wt("бұл", 118.7))
    if t > tt:
        k = (t - tt) / 0.5
        place(cv, rrect(920, 380, 44, (14, 15, 19, 215), outline=(255, 200, 87, 120), width=2), Wd / 2, 760, 0.95 + 0.05 * eo(k), eo(k))
        place(cv, text_sprite([("“", GOLD)], F("dblk", 120), shadow=False), Wd / 2 - 380, 620, 1, eo(k))
        for i, sp in enumerate([[("Бұл дәрігерге", WHITE)], [("денсаулығымды", WHITE)], [("сеніп тапсыра аламын", GOLD)]]):
            place(cv, text_sprite(sp, F("xb", 60), shadow=False), Wd / 2, 670 + i * 86, 1, eo((k - 0.15 - i * 0.15) * 2))

def sc_pillars(cv, t, t0, t1, frame):
    lt = t - t0
    place(cv, label("КРЕАТИВТІҢ НЕГІЗГІ"), Wd / 2, 300, 1, eo(lt / 0.4))
    place(cv, title([("3 ", GOLD), ("тірегі", WHITE)], 84), Wd / 2, 400, 1, eo(lt / 0.4))
    items = [("Экспертность", "Дәрігердің білімі мен тәжірибесі", T(wt("экспертность", 125))),
             ("Доверие", "Сенім мен қорқынышсыз байланыс", T(wt("доверие", 125))),
             ("Реальные доказательства", "Отзыв, кейс, нақты нәтиже", T(wt("реальные", 125)))]
    for i, (n, s, tt) in enumerate(items):
        if t < tt: continue
        y = 640 + i * 215; k = (t - tt) / 0.45
        place(cv, rrect(900, 180, 36, (255, 255, 255, 240)), Wd / 2, y + 40 * (1 - eo(k)), 0.94 + 0.06 * eback(k), eo(k * 1.3))
        place(cv, text_sprite([(f"0{i+1}", GOLD)], F("db", 40), shadow=False), Wd / 2 - 385, y - 20 + 40 * (1 - eo(k)), 1, eo(k))
        nm = text_sprite([(n, INK)], F("xb", 50 if len(n) < 15 else 42), shadow=False)
        place(cv, nm, Wd / 2 - 330 + nm.width / 2 - 40, y - 22 + 40 * (1 - eo(k)), 1, eo(k))
        sb = text_sprite([(s, (110, 112, 122))], F("m", 32), shadow=False)
        place(cv, sb, Wd / 2 - 330 + sb.width / 2 - 40, y + 42 + 40 * (1 - eo(k)), 1, eo(k))

def sc_section(cv, t, t0, t1, d):
    lt = t - t0
    k = eo(lt / 0.5)
    n = text_sprite([(d["n"], GOLD)], F("dblk", 260), shadow=False)
    place(cv, n, Wd / 2, 700 + 60 * (1 - k), 0.9 + 0.1 * eback(lt / 0.5), k)
    d2 = ImageDraw.Draw(cv); lw = int(260 * eio((lt - 0.15) / 0.5))
    if lw > 0: d2.rounded_rectangle((Wd / 2 - lw, 860, Wd / 2 + lw, 866), 3, fill=GOLD)
    tl = text_sprite([(d["ttl"], WHITE)], F("dblk", 84 if len(d["ttl"]) < 14 else 70))
    place(cv, tl, Wd / 2, 960 + 30 * (1 - eo((lt - 0.15) / 0.5)), 1, eo((lt - 0.15) / 0.5))
    place(cv, text_sprite([(d["sub"], GREY)], F("m", 40), shadow=False), Wd / 2, 1050, 1, eo((lt - 0.35) / 0.5))

def sc_hook(cv, t):
    if "hookgrad" not in P:
        g = np.zeros((560, Wd, 4), np.uint8); g[..., 3] = (np.linspace(215, 0, 560)[:, None]).astype(np.uint8); P["hookgrad"] = Image.fromarray(g)
    cv.alpha_composite(P["hookgrad"], (0, 0))
    t0 = T(wt("Гинекология")); t1 = T(wt("таргетті"))
    if t >= t0:
        k = (t - t0) / 0.5
        place(cv, text_sprite([("ГИНЕКОЛОГИЯ", WHITE)], F("dblk", 112), track=2), Wd / 2, 200, 0.97 + 0.03 * eo(k), eo(k * 1.2))
        d = ImageDraw.Draw(cv); lw = int(380 * eio((t - t0 - 0.15) / 0.5))
        if lw > 0: d.rounded_rectangle((Wd / 2 - lw, 280, Wd / 2 + lw, 287), 4, fill=GOLD)
    if t >= t1: pop(cv, text_sprite([("таргетті қалай жүргізу керек?", GOLD)], F("sb", 54)), Wd / 2, 350, t, t1)

FN = dict(hooks=sc_hooks, ad=sc_ad, staj=sc_staj, proof=sc_proof, case=sc_case, fear=sc_fear, faq=sc_faq,
          checkup=sc_checkup, quote=sc_quote, pillars=sc_pillars)

# ---------------- speaker overlays (top keyword pills / big words) ----------------
def kw_pill(cv, t, txt, tt, e, col=WHITE, bg=(20, 20, 26, 215), size=46, y=300, strike=False):
    if not (tt <= t < e): return
    ts = text_sprite([(txt, col)], F("b", size), shadow=False); w = ts.width - 80 + 90
    pop(cv, rrect(w, size + 54, (size + 54) // 2, bg, outline=(255, 255, 255, 60), width=2), Wd / 2, y, t, tt)
    pop(cv, ts, Wd / 2, y, t, tt)
    if strike and t > tt + 0.35:
        kk = eo((t - tt - 0.35) / 0.3); d = ImageDraw.Draw(cv); x0 = Wd / 2 - w / 2 + 30
        d.line((x0, y, x0 + (w - 60) * kk, y), fill=RED, width=7)
def big_word(cv, t, txt, tt, e, col=WHITE, y=300, size=110, under=GOLD):
    if not (tt <= t < e): return
    k = (t - tt) / 0.35
    pop(cv, text_sprite([(txt, col)], F("dblk", size)), Wd / 2, y, t, tt)
    lw = int(220 * eio((t - tt - 0.1) / 0.4)); d = ImageDraw.Draw(cv)
    if lw > 0 and under: d.rounded_rectangle((Wd / 2 - lw, y + size * 0.62, Wd / 2 + lw, y + size * 0.62 + 7), 3, fill=under)

def overlays(cv, t):
    E = lambda o: T(o)
    kw_pill(cv, t, "Аудитория бұған үйреніп кеткен", T(wt("үйреніп", 10)), E(14.32))
    kw_pill(cv, t, "Білімі + тәжірибесі бар маман", T(wt("маман", 14)), E(22.35), col=GOLD)
    big_word(cv, t, "СЕНІМ", T(wt("сенім", 22)), E(26.10))
    kw_pill(cv, t, "Ол үшін не істейміз?", T(wt("Ол", 26)), E(27.81), size=50)
    kw_pill(cv, t, "Тек отзыв", T(wt("Тек", 61.8)), T(wt("нақты", 61.8)), strike=True)
    big_word(cv, t, "НАҚТЫ ДӘЛЕЛ", T(wt("нақты", 61.8)), E(65.21), size=96)
    big_word(cv, t, "СЕНІМ ↑", T(wt("сенімін", 83)), E(85.20))
    kw_pill(cv, t, "«Гинеколог қабылдауы»", T(wt("гинеколог", 88)), E(91.21), strike=True, size=50)
    big_word(cv, t, "АШЫП КӨРСЕТ", T(wt("ашып", 101.9)), E(105.2), size=96)
    kw_pill(cv, t, "Тек ауруды еске салу", T(wt("ауруды", 114)), T(wt("шектелмеуі", 114)) + 1.6, strike=True, size=48)

def cta(cv, t):
    if t < CTA0: return
    lt = t - CTA0; k = eo(lt / 0.5); y = 1390 + 120 * (1 - k)
    place(cv, rrect(900, 330, 44, (14, 15, 19, 225), outline=(255, 255, 255, 40), width=2), Wd / 2, y, 1, k)
    place(cv, text_sprite([("КЕЛЕСІ РАЗБОР · ҚАЙ НИША?", GOLD)], F("sb", 28), shadow=False, track=4), Wd / 2, y - 110, 1, k)
    pulse = 1 + 0.035 * math.sin(max(0, lt - 0.5) * 6.5) if lt > 0.5 else 1
    place(cv, rrect(800, 120, 60, (255, 200, 87, int(70 + 50 * math.sin(lt * 6.5)) if lt > 0.5 else 0)), Wd / 2, y + 10, pulse * 1.06, k)
    place(cv, rrect(760, 112, 56, (255, 255, 255, 255)), Wd / 2, y + 10, pulse, k)
    bt = text_sprite([("Комментарийге жазыңыз", INK)], F("xb", 44), shadow=False); place(cv, bt, Wd / 2 + 30, y + 10, pulse, k)
    # speech bubble icon
    bx = Wd / 2 + 30 - (bt.width - 80) / 2 - 40; ic = rrect(44, 34, 12, (255, 200, 87, 255)).copy()
    place(cv, ic, bx, y + 6, pulse, k)
    place(cv, text_sprite([("↓ Пікіріңізді қалдырыңыз", (200, 202, 210))], F("m", 32), shadow=False), Wd / 2, y + 115, 1, eo((lt - 0.3) / 0.5))

# ---------------- framing ----------------
PUNCH = [(T(wt(w, a)), amt) for w, a, amt in [("маман", 14, 0.06), ("сенім", 22, 0.10), ("жеткіліксіз", 35, 0.07), ("нақты", 61.8, 0.10),
         ("қорқады", 67, 0.06), ("сенімін", 83, 0.08), ("жасамайсыз", 88, 0.06), ("ашып", 101.9, 0.08), ("шектелмеуі", 114, 0.07),
         ("сеніп", 118.7, 0.05), ("Комментарийге", 131, 0.06)]]
BASES = [1.0, 1.08, 1.0, 1.05, 1.12, 1.0, 1.06]
def seg_index(t):
    acc = 0
    for i, (a, b) in enumerate(KEEPS):
        acc += b - a
        if t < acc: return i, acc - (b - a)
    return len(KEEPS) - 1, acc
def framing(t):
    i, start = seg_index(t)
    if t < T(T_HOOK[1]): return 1.20 - 0.08 * eo(t / 1.5)
    s = BASES[i % len(BASES)] + 0.03 * eio((t - start) / 3.0)
    for pt, amt in PUNCH:
        if start <= pt <= t: s += amt * eo((t - pt) / 0.22)
    return s

# ---------------- SFX ----------------
SFX.clear(); SFX.append((0.0, "whoosh")); SFX.append((T(wt("Гинекология")), "hit"))
for a, b, kind, d in SC:
    if kind == "hook": continue
    SFX.append((a - 0.1, "whoosh")); SFX.append((b - 0.1, "whoosh_s"))
    if kind == "section": SFX.append((a + 0.05, "hit"))
for w, a in [("Кистаңыз", 3), ("миомаңыз", 3), ("бөліністер", 3), ("білімі", 36), ("курстары", 36), ("сертификаттары", 36), ("бағыттарда", 36),
             ("отзывтар", 46), ("пікірлері", 46), ("процестері", 46), ("кейстерді", 46), ("шағыммен", 54), ("тексеруден", 54), ("ем", 59),
             ("гинекологқа", 67), ("тексеруден", 67), ("операциядан", 67), ("операция", 71), ("ауырсыну", 71), ("қалпына", 78),
             ("чекапқа", 91), ("тексерулер", 91), ("мәселелермен", 91), ("жоспарын", 91), ("экспертность", 125), ("доверие", 125), ("реальные", 125),
             ("үйреніп", 10), ("маман", 14), ("Ол", 26), ("гинеколог", 88), ("ауруды", 114)]:
    SFX.append((T(wt(w, a)), "pop"))
for w, a in [("сенім", 22), ("нақты", 61.8), ("сенімін", 83), ("ашып", 101.9), ("хуктарды", 8)]:
    SFX.append((T(wt(w, a)), "hit"))
SFX.append((CTA0 - 0.05, "whoosh")); SFX.append((T(wt("Комментарийге", 131)), "pop"))
json.dump(sorted(SFX), open(os.path.join(HERE, "sfx.json"), "w"))

# ---------------- main ----------------
def render_frame(t, frame):
    sc = scene_at(t)
    if sc and sc[2] in ("hooks", "photo", "broll", "section"):
        a, b, kind, d = sc
        fn = FN.get(d.get("fn"))
        if kind == "photo": base = photo_bg(d["name"], t, a, b)
        else: base = broll_bg(t)
        cv = Image.fromarray(base).convert("RGBA")
        if kind == "section": sc_section(cv, t, a, b, d)
        elif kind == "hooks": sc_hooks(cv, t, a, b, frame)
        else: fn(cv, t, a, b, frame)
        k = (t - a) / 0.28
        if k < 1: cv = Image.blend(Image.fromarray(speaker(frame, framing(t))).convert("RGBA"), cv, eio(k))
        if kind != "section": draw_subs(cv, t, 1500)
        return cv
    if sc and sc[2] == "split":
        a, b, kind, d = sc
        cv = Image.new("RGBA", (Wd, Ht), (0, 0, 0, 255)); FN[d["fn"]](cv, t, a, b, frame); draw_subs(cv, t, 880)
        return cv
    cv = Image.fromarray(speaker(frame, framing(t))).convert("RGBA")
    if sc and sc[2] == "hook": sc_hook(cv, t); return cv
    overlays(cv, t); cta(cv, t)
    draw_subs(cv, t, 1075 if t >= CTA0 else 1330)
    return cv

def main(only=None, out="video_only.mp4"):
    nfr = int(DUR * FPS)
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", os.path.join(HERE, "graded.mp4"), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    if only is None:
        enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{Wd}x{Ht}", "-r", "30", "-i", "-",
                                "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p", os.path.join(HERE, out)], stdin=subprocess.PIPE)
    cur = -1; frame = None
    for n in range(nfr):
        if only is not None and n > max(only): break
        t = n / FPS
        oi = int(round(n2o(t + 0.5 / FPS) * FPS - 0.5))
        while cur < oi:
            buf = dec.stdout.read(Wd * Ht * 3)
            if len(buf) < Wd * Ht * 3: break
            frame = np.frombuffer(buf, np.uint8).reshape(Ht, Wd, 3); cur += 1
        if only is not None and n not in only: continue
        o = np.array(render_frame(t, frame).convert("RGB"))
        if only is not None: Image.fromarray(o).resize((360, 640)).save(os.path.join(HERE, f"frames/t_{n:05d}.jpg"), quality=85)
        else: enc.stdin.write(o.tobytes())
        if n % 300 == 0: print(n, "/", nfr, flush=True)
    if only is None: enc.stdin.close(); enc.wait()
    dec.kill()

if __name__ == "__main__":
    if len(sys.argv) > 1: main(set(int(float(x) * FPS) for x in sys.argv[1:]))
    else: main()
