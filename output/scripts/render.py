import subprocess, sys, math, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import mediapipe as mp
from mediapipe.tasks.python import vision, BaseOptions

D = '/tmp/claude-0/s/262099285499/scratchpad/'
W, H, FPS = 1080, 1920, 30
DUR = 94.30
N = int(DUR * FPS)
PREVIEW = [float(x) for x in sys.argv[1:]]  # if given, render only these timestamps to png

WHITE = (255, 255, 255)
NAVY = (8, 22, 52)
CYAN = (64, 210, 255)

FONTS = {
    'heavy': D + 'assets/fonts/Montserrat900.ttf',
    'xbold': D + 'assets/fonts/Montserrat800.ttf',
    'cond': D + 'assets/fonts/Oswald700.ttf',
    'num': D + 'assets/fonts/Anton.ttf',
    'ui': '/usr/share/fonts/opentype/inter/Inter-SemiBold.otf',
    'uil': '/usr/share/fonts/opentype/inter/Inter-Medium.otf',
}
_fc = {}
def font(k, s):
    if (k, s) not in _fc: _fc[(k, s)] = ImageFont.truetype(FONTS[k], s)
    return _fc[(k, s)]

# ---------- easing ----------
def clamp(x, a=0., b=1.): return max(a, min(b, x))
def e_cubic(x): x = clamp(x); return 1 - (1 - x) ** 3
def e_expo(x): x = clamp(x); return 1 if x >= 1 else 1 - 2 ** (-10 * x)
def e_back(x, s=1.7):
    x = clamp(x); x -= 1; return x * x * ((s + 1) * x + s) + 1
def e_inout(x): x = clamp(x); return x * x * (3 - 2 * x)

# ---------- text rasterising ----------
_tc = {}
def text_img(text, fk, size, color, track=0, stroke=0, shadow=True, alpha=255):
    key = (text, fk, size, color, track, stroke, shadow, alpha)
    if key in _tc: return _tc[key]
    f = font(fk, size)
    widths = [f.getlength(c) for c in text]
    tw = int(sum(widths) + track * (len(text) - 1))
    asc, desc = f.getmetrics()
    pad = 40 + stroke
    im = Image.new('RGBA', (tw + 2 * pad, asc + desc + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = pad
    col = color + (alpha,)
    for c, w in zip(text, widths):
        if stroke:
            d.text((x, pad), c, font=f, fill=(0, 0, 0, 0), stroke_width=stroke, stroke_fill=col)
        else:
            d.text((x, pad), c, font=f, fill=col)
        x += w + track
    if shadow:
        a = im.split()[3].filter(ImageFilter.GaussianBlur(14)).point(lambda v: v * 0.45)
        sh = Image.new('RGBA', im.size, (2, 10, 30, 0)); sh.putalpha(a)
        base = Image.new('RGBA', im.size, (0, 0, 0, 0))
        base.alpha_composite(sh, (0, 6)); base.alpha_composite(im); im = base
    # tight vertical box (keep pad horizontally for shadow)
    _tc[key] = (im, pad, asc)
    return _tc[key]

def fit_size(text, fk, width, track_ratio=0.0, start=400):
    s = start
    while s > 10:
        f = font(fk, s)
        w = sum(f.getlength(c) for c in text) + track_ratio * s * (len(text) - 1)
        if w <= width: return s
        s -= 4
    return s

# ---------- elements ----------
class El:
    def __init__(self, t0, t1, x, y, anim='rise', behind=False, dur=0.45, out=0.28, anchor='c', layer=1):
        self.t0, self.t1, self.x, self.y = t0, t1, x, y
        self.anim, self.behind, self.dur, self.out, self.anchor = anim, behind, dur, out, anchor
    def state(self, t):
        if t < self.t0 or t > self.t1 + self.out: return None
        p = (t - self.t0) / self.dur
        q = clamp((t - self.t1) / self.out) if t > self.t1 else 0.0
        return p, q

class Text(El):
    def __init__(self, text, fk, size, color, t0, t1, x, y, track=0, stroke=0, alpha=255, strike=None, **k):
        super().__init__(t0, t1, x, y, **k)
        self.img, self.pad, self.asc = text_img(text, fk, size, color, track, stroke, shadow=not k.get('behind', False) or stroke == 0, alpha=alpha)
        self.size = size; self.strike = strike; self.color = color
    def draw(self, canvas, t):
        s = self.state(t)
        if not s: return
        p, q = s
        im = self.img
        a = 1.0; sc = 1.0; dy = 0; clip = None
        if self.anim == 'zoom':
            e = e_expo(p); sc = 1.45 - 0.45 * e; a = clamp(p * 2.2)
        elif self.anim == 'pop':
            e = e_back(p); sc = 0.55 + 0.45 * e; a = clamp(p * 3)
        elif self.anim == 'rise':
            e = e_expo(p); dy = int((1 - e) * self.size * 0.9); clip = True; a = clamp(p * 3)
        elif self.anim == 'fade':
            a = e_cubic(p); dy = int((1 - e_cubic(p)) * 20)
        elif self.anim == 'slowzoom':
            a = e_cubic(p * 1.5); sc = 1.18 - 0.18 * e_cubic(p) + 0.03 * clamp((t - self.t0) / 4)
        # exit
        if q > 0:
            a *= 1 - e_cubic(q); dy -= int(e_cubic(q) * 30)
        if a <= 0.01: return
        if sc != 1.0:
            im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.BILINEAR)
        if clip:
            # mask reveal: text slides up from under a line at its baseline
            ph = self.pad + int(self.asc * 1.08)
            reveal = im.crop((0, 0, im.width, ph + int(self.size * 0.3)))
            sub = Image.new('RGBA', reveal.size, (0, 0, 0, 0))
            sub.alpha_composite(reveal, (0, dy))
            im = sub
        if a < 1:
            al = im.split()[3].point(lambda v: int(v * a)); im = im.copy(); im.putalpha(al)
        if self.anchor == 'l':
            x = int(self.x - self.pad * sc)
        else:
            x = int(self.x - im.width / 2)
        y = int(self.y - (self.pad + self.asc * 0.62) * sc)
        canvas.alpha_composite(im, (x, y)) if 0 <= x and 0 <= y else paste_safe(canvas, im, x, y)
        if self.strike is not None and q < 1:
            ps = clamp((t - self.strike) / 0.35)
            if ps > 0:
                L = int((im.width - 2 * self.pad * sc) * e_expo(ps))
                d = ImageDraw.Draw(canvas)
                yy = int(self.y + self.size * 0.02)
                x0 = int(x + self.pad * sc)
                d.rounded_rectangle([x0 - 8, yy - 5, x0 - 8 + L + 16, yy + 5], 5, fill=CYAN + (int(255 * a),))

def paste_safe(canvas, im, x, y):
    x0, y0 = max(0, x), max(0, y)
    cr = im.crop((x0 - x, y0 - y, min(im.width, W - x), min(im.height, H - y)))
    if cr.width > 0 and cr.height > 0: canvas.alpha_composite(cr, (x0, y0))

class Sticker(El):
    def __init__(self, name, t0, t1, x, y, size=210, rot=0, shake=None, **k):
        super().__init__(t0, t1, x, y, anim='pop', dur=0.5, **k)
        im = Image.open(D + f'st_{name}.png')
        self.img = im.resize((size, size), Image.LANCZOS); self.rot = rot; self.shake = shake
    def draw(self, canvas, t):
        s = self.state(t)
        if not s: return
        p, q = s
        sc = 0.3 + 0.7 * e_back(p, 2.4)
        a = clamp(p * 4) * (1 - e_cubic(q)); sc *= 1 - 0.3 * e_cubic(q)
        if a <= 0.01: return
        rot = self.rot * (1 - e_cubic(p)) * 3 + self.rot + 2.0 * math.sin((t - self.t0) * 2.4)
        dy = 8 * math.sin((t - self.t0) * 2.0 + self.x)
        dx = 0
        if self.shake and self.shake <= t <= self.shake + 0.45:
            k = (t - self.shake) / 0.45; dx = int(10 * math.sin(k * 40) * (1 - k)); rot += 6 * math.sin(k * 34) * (1 - k)
        im = self.img.resize((int(self.img.width * sc), int(self.img.height * sc)), Image.BILINEAR).rotate(rot, Image.BICUBIC, expand=True)
        if a < 1:
            al = im.split()[3].point(lambda v: int(v * a)); im.putalpha(al)
        paste_safe(canvas, im, int(self.x - im.width / 2 + dx), int(self.y - im.height / 2 + dy))

class Line(El):
    """accent line growing from x (left) with given length"""
    def __init__(self, t0, t1, x, y, length, thick=6, color=CYAN, **k):
        super().__init__(t0, t1, x, y, dur=0.6, **k); self.length = length; self.thick = thick; self.color = color
    def draw(self, canvas, t):
        s = self.state(t)
        if not s: return
        p, q = s
        L = int(self.length * e_expo(p)); a = 1 - e_cubic(q)
        if L < 2 or a <= 0: return
        x0 = int(self.x - self.length / 2) if self.anchor == 'c' else self.x
        if q > 0: x0 += int(self.length * e_cubic(q)); L = int(L * (1 - e_cubic(q)))
        ImageDraw.Draw(canvas).rounded_rectangle([x0, self.y, x0 + L, self.y + self.thick], self.thick // 2, fill=self.color + (int(255 * a),))

class Panel(El):
    """navy translucent rounded card"""
    def __init__(self, t0, t1, box, radius=34, alpha=200, **k):
        super().__init__(t0, t1, 0, 0, dur=0.5, **k); self.box = box; self.radius = radius; self.alpha = alpha
    def draw(self, canvas, t):
        s = self.state(t)
        if not s: return
        p, q = s
        e = e_expo(p); a = clamp(p * 2.5) * (1 - e_cubic(q))
        x0, y0, x1, y1 = self.box
        cy = (y0 + y1) / 2; hh = (y1 - y0) / 2 * (0.6 + 0.4 * e)
        lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        d.rounded_rectangle([x0, int(cy - hh), x1, int(cy + hh)], self.radius, fill=NAVY + (int(self.alpha * a),),
                            outline=CYAN + (int(110 * a),), width=2)
        canvas.alpha_composite(lay)

class Icon(El):
    """drawn vector icons: check, down-arrow, comment"""
    def __init__(self, kind, t0, t1, x, y, size=60, color=CYAN, **k):
        super().__init__(t0, t1, x, y, anim='pop', dur=0.4, **k); self.kind = kind; self.size = size; self.color = color
        S = size * 4
        im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = color + (255,)
        if kind == 'check':
            d.ellipse([0, 0, S - 1, S - 1], fill=c)
            d.line([(S * .27, S * .52), (S * .44, S * .68), (S * .74, S * .35)], fill=NAVY + (255,), width=int(S * .1), joint='curve')
        elif kind == 'down':
            d.rectangle([S * .4, S * .05, S * .6, S * .6], fill=c)
            d.polygon([(S * .12, S * .52), (S * .88, S * .52), (S * .5, S * .95)], fill=c)
        elif kind == 'comment':
            d.rounded_rectangle([S * .05, S * .08, S * .95, S * .72], int(S * .2), fill=c)
            d.polygon([(S * .25, S * .66), (S * .5, S * .66), (S * .22, S * .92)], fill=c)
            for i in range(3):
                cx = S * (.3 + .2 * i); d.ellipse([cx - S * .055, S * .34, cx + S * .055, S * .45], fill=NAVY + (255,))
        self.img = im.resize((size, size), Image.LANCZOS)
    def draw(self, canvas, t):
        s = self.state(t)
        if not s: return
        p, q = s
        sc = 0.3 + 0.7 * e_back(p, 2.2); a = clamp(p * 4) * (1 - e_cubic(q))
        if self.kind == 'down': dy = int(10 * math.sin((t - self.t0) * 6))
        else: dy = 0
        im = self.img.resize((max(1, int(self.size * sc)),) * 2, Image.BILINEAR)
        if a < 1: im.putalpha(im.split()[3].point(lambda v: int(v * a)))
        paste_safe(canvas, im, int(self.x - im.width / 2), int(self.y - im.height / 2 + dy))

# ---------- timeline ----------
E = []
def T(*a, **k): E.append(Text(*a, **k))
def lead(t): return t - 0.07  # appear just before the syllable lands

BIG_BEHIND = dict(behind=True, anim='slowzoom', dur=0.9, out=0.4)

# S1 hook 0 - 2.45
T('НИША РАЗБОРЫ', 'ui', 30, WHITE, 0.15, 2.35, 540, 190, track=12, anim='fade', dur=0.6)
E.append(Line(0.25, 2.35, 540, 225, 120, thick=4))
s = fit_size('КОНСАЛТИНГ', 'cond', 1000)
T('КОНСАЛТИНГ', 'cond', s, WHITE, 0.0, 2.40, 540, 410, **BIG_BEHIND)
T('ТАРГЕТТІ ҚАЛАЙ', 'heavy', 66, WHITE, lead(1.26), 2.40, 540, 1290, anim='rise')
T('ЖҮРГІЗУ КЕРЕК?', 'heavy', 66, CYAN, lead(1.90), 2.40, 540, 1375, anim='rise')

# S2 2.54 - 6.40 moderation
s = fit_size('МОДЕРАЦИЯ', 'cond', 1020)
T('МОДЕРАЦИЯ', 'cond', s, WHITE, lead(3.46), 6.30, 540, 520, stroke=4, **BIG_BEHIND)
T('ӨТЕ СЕЗІМТАЛ', 'heavy', 80, CYAN, lead(4.20), 6.30, 540, 1310, anim='zoom', dur=0.5)
T('сезімтал нишалардың бірі', 'uil', 36, WHITE, lead(5.28), 6.30, 540, 1395, anim='fade', track=1)

# S4 9.90 - 14.05 platforms + ban
E.append(Sticker('instagram', lead(9.90), 14.0, 250, 1210, rot=-8, shake=12.76))
E.append(Sticker('tiktok', lead(10.82), 14.0, 540, 1170, rot=4, shake=12.80))
E.append(Sticker('whatsapp', lead(11.76), 14.0, 830, 1210, rot=8, shake=12.84))
T('BUSINESS', 'ui', 24, WHITE, lead(11.76) + 0.15, 14.0, 830, 1355, track=8, anim='fade')
T('БАН', 'cond', 230, CYAN, lead(12.76), 14.0, 540, 1505, anim='zoom', dur=0.45)
T('ҚАУПІ ЖОҒАРЫ', 'ui', 34, WHITE, lead(13.58), 14.0, 540, 1655, track=10, anim='fade')

# S5 14.12 - 18.45 forbidden words
T('ЕҢ АЛДЫМЕН', 'ui', 30, WHITE, lead(14.12), 18.40, 540, 1170, track=12, anim='fade')
E.append(Line(lead(14.12), 18.40, 540, 1203, 90, thick=4))
T('ҚАНДАЙ СӨЗДЕР', 'heavy', 80, WHITE, lead(16.40), 18.40, 540, 1295, anim='rise')
T('ҚОЛДАНУҒА БОЛМАЙДЫ?', 'heavy', 58, CYAN, lead(17.12), 18.40, 540, 1380, anim='rise')

# S6 18.50 - 24.45 money b-roll, crossed phrases
T('ҚОЛДАНБА', 'ui', 32, CYAN, 18.60, 24.30, 540, 560, track=16, anim='fade')
E.append(Line(18.6, 24.3, 540, 595, 90, thick=4))
T('100% НЕСИЕ', 'heavy', 84, WHITE, lead(18.98), 24.30, 540, 760, anim='zoom', strike=20.0)
T('МИЛЛИОНЕР БОЛУ', 'heavy', 70, WHITE, lead(20.82), 24.30, 540, 880, anim='zoom', strike=21.45)
T('ҚАРЫЗЫҢДЫ ЖАБАМЫЗ', 'heavy', 62, WHITE, lead(21.62), 24.30, 540, 990, anim='zoom', strike=22.5)
T('НЕСИЕҢДІ ЖАПТЫРАМЫЗ', 'heavy', 58, WHITE, lead(22.92), 24.30, 540, 1095, anim='zoom', strike=23.95)

# S7 24.54 - 29.84 guaranteed results
s = fit_size('КЕПІЛДЕНДІРІЛГЕН', 'cond', 1020)
T('КЕПІЛДЕНДІРІЛГЕН', 'cond', s, WHITE, lead(24.92), 29.80, 540, 410, **BIG_BEHIND)
T('ҚАРЖЫЛЫҚ НӘТИЖЕ', 'heavy', 66, WHITE, lead(26.02), 29.80, 540, 1290, anim='rise')
T('УӘДЕ ЕТПЕ', 'heavy', 66, WHITE, lead(27.32), 29.80, 540, 1375, anim='rise')
T('АУЛАҚ БОЛ', 'cond', 120, CYAN, lead(28.90), 29.80, 540, 1500, anim='zoom', dur=0.4)

# S8 29.94 - 33.70 growth photo
T('САПАЛЫ · МАҚСАТТЫ', 'heavy', 54, WHITE, lead(30.74), 33.60, 540, 1250, anim='rise', track=2)
T('ЛИДТЕР', 'cond', 250, CYAN, lead(32.26), 33.60, 540, 1430, anim='zoom', dur=0.5)
T('қалай аламыз?', 'uil', 40, WHITE, lead(32.84), 33.60, 540, 1600, anim='fade')

# S9 33.74 - 36.90 point 01
T('01', 'num', 420, WHITE, lead(33.74), 36.80, 240, 400, alpha=235, **BIG_BEHIND)
T('НАҚТЫ', 'heavy', 84, WHITE, lead(35.88), 36.80, 540, 1290, anim='rise')
T('ШАРТТАР', 'heavy', 84, CYAN, lead(36.10), 36.80, 540, 1385, anim='rise')
T('креативке жазамыз', 'uil', 38, WHITE, lead(36.52), 36.80, 540, 1475, anim='fade', out=0.15)

# S10 36.94 - 43.40 contract b-roll checklist
E.append(Panel(37.2, 43.30, (110, 1120, 970, 1530)))
T('ТАЛАПТАР', 'ui', 28, CYAN, 37.35, 43.30, 170, 1175, anchor='l', track=12, anim='fade')
E.append(Icon('check', lead(37.78), 43.30, 200, 1268, size=58))
T('Инфода қарыз жоқ', 'xbold', 50, WHITE, lead(37.78), 43.30, 255, 1268, anchor='l', anim='fade')
E.append(Icon('check', lead(39.20), 43.30, 200, 1360, size=58))
T('Ашық просрочка жоқ', 'xbold', 50, WHITE, lead(39.20), 43.30, 255, 1360, anchor='l', anim='fade')
E.append(Line(lead(42.02), 43.30, 170, 1420, 740, thick=2, anchor='l'))
T('АЛДЫН-АЛА КӨРСЕТЕМІЗ', 'heavy', 46, CYAN, lead(42.02), 43.30, 540, 1478, anim='rise')

# S11 43.86 why
T('НЕГЕ?', 'cond', fit_size('НЕГЕ?', 'cond', 900), CYAN, lead(43.86), 44.95, 540, 420, behind=True, anim='zoom', dur=0.35, out=0.3)

# S13 50.74 - 52.9 fewer low-quality leads
T('САПАСЫЗ ӨТІНІМ', 'heavy', 72, WHITE, lead(50.74), 52.85, 540, 1300, anim='rise')
T('АЗАЯДЫ', 'cond', 150, CYAN, lead(51.94), 52.85, 500, 1450, anim='zoom', dur=0.4)
E.append(Icon('down', lead(51.94) + 0.1, 52.85, 745, 1440, size=86))

# S14 53.24 - 56.0 point 02
T('02', 'num', 420, WHITE, lead(53.24), 55.85, 840, 400, alpha=235, **BIG_BEHIND)
T('АУДИТОРИЯНЫ', 'heavy', 72, WHITE, lead(53.96), 55.85, 540, 1290, anim='rise')
T('ДҰРЫС СЕГМЕНТТЕУ', 'heavy', 66, CYAN, lead(54.78), 55.85, 540, 1380, anim='rise')

# S16 61.04 - 63.6 one creative per audience
T('ӘР АУДИТОРИЯҒА', 'ui', 34, WHITE, lead(61.04), 63.55, 540, 1260, track=10, anim='fade')
T('ЖЕКЕ КРЕАТИВ', 'cond', 160, CYAN, lead(62.06), 63.55, 540, 1395, anim='zoom', dur=0.45)

# S17 63.74 - 68.45 point 03
T('03', 'num', 420, WHITE, lead(63.74), 68.40, 240, 400, alpha=235, **BIG_BEHIND)
T('ШЫНАЙЫ', 'heavy', 92, WHITE, lead(64.46), 68.40, 540, 1290, anim='rise')
T('ПІКІРЛЕР', 'heavy', 92, CYAN, lead(65.40), 68.40, 540, 1395, anim='rise')
T('клиент видеолары → креатив', 'uil', 36, WHITE, lead(66.74), 68.40, 540, 1490, anim='fade')

# S18 permission
E.append(Panel(lead(69.66), 70.50, (300, 1312, 780, 1398), radius=43, alpha=215))
E.append(Icon('check', lead(69.66) + 0.1, 70.50, 350, 1355, size=46))
T('рұқсатымен ғана', 'xbold', 36, WHITE, lead(69.66) + 0.1, 70.50, 390, 1355, anchor='l', anim='fade')

# S19 guarantee in reviews too
T('КЕПІЛДІК', 'heavy', 96, WHITE, lead(72.68), 74.85, 540, 1330, anim='zoom', strike=74.14)
T('пікірлерде де жоқ', 'uil', 38, WHITE, lead(73.56), 74.85, 540, 1430, anim='fade')

# S20 testing 76 - 83
T('БІР КРЕАТИВКЕ БАЙЛАНБА', 'ui', 30, WHITE, lead(76.22), 82.90, 540, 1110, track=8, anim='fade')
E.append(Line(lead(76.22), 82.90, 540, 1143, 90, thick=4))
T('ОФФЕР', 'heavy', 96, WHITE, lead(78.38), 82.90, 540, 1250, anim='zoom', dur=0.35)
T('ВИЗУАЛ', 'heavy', 96, CYAN, lead(78.74), 82.90, 540, 1355, anim='zoom', dur=0.35)
T('МӘТІН', 'heavy', 96, WHITE, lead(79.40), 82.90, 540, 1460, anim='zoom', dur=0.35)
T('ТЕСТ', 'cond', fit_size('ТЕСТ', 'cond', 880), CYAN, lead(80.02), 82.90, 540, 420, behind=True, anim='zoom', dur=0.5, out=0.4)

# S21 83.26 - 90.2 main goal
T('БАСТЫ МАҚСАТ', 'ui', 32, CYAN, lead(84.50), 90.15, 540, 1180, track=14, anim='fade')
E.append(Line(lead(84.50), 90.15, 540, 1215, 90, thick=4))
T('КӨП ЛИД ЕМЕС', 'heavy', 76, WHITE, lead(85.26), 90.15, 540, 1300, anim='rise', strike=86.3)
T('ПОТЕНЦИАЛДЫ', 'heavy', 64, WHITE, lead(88.92), 90.15, 540, 1395, anim='rise')
T('КЛИЕНТ', 'cond', 200, CYAN, lead(89.40), 90.15, 540, 1550, anim='zoom', dur=0.4)

# S22 CTA 90.28 - end
T('КЕЛЕСІ', 'heavy', 96, WHITE, lead(90.28), 95, 540, 1250, anim='rise')
T('ҚАЙ НИША?', 'heavy', 96, CYAN, lead(91.08), 95, 540, 1355, anim='rise')
E.append(Panel(lead(92.90), 95, (230, 1440, 850, 1530), radius=45, alpha=225))
E.append(Icon('comment', lead(92.90) + 0.1, 95, 290, 1485, size=54))
T('КОММЕНТАРИЙГЕ ЖАЗ', 'xbold', 38, WHITE, lead(92.90) + 0.1, 95, 335, 1485, anchor='l', anim='fade')

# ---------- b-roll / camera ----------
BROLL = [  # (t0, t1, source, src_start)
    (18.50, 24.45, 'b2', 0.0),
    (29.90, 33.72, 'photo', 0.0),
    (36.90, 43.45, 'b1', 1.5),
]
PUNCH = [(0.0, 1.0), (3.46, 0.6), (12.76, 0.5), (43.86, 0.7), (53.24, 0.5), (63.74, 0.5), (80.02, 0.6), (90.28, 0.6)]
def zoom_at(t):
    z = 1.0
    for t0, amt in PUNCH:
        if t >= t0:
            k = t - t0
            z += 0.07 * amt * e_expo(k / 0.35) * max(0, 1 - max(0, k - 1.2) / 1.4)
    return max(1.0, z)

def lower_active(t):
    v = 0
    for e in E:
        if isinstance(e, (Text, Sticker, Panel)) and not e.behind and e.y > 1000 or isinstance(e, Panel):
            if e.t0 - 0.3 <= t <= e.t1 + 0.5:
                v = max(v, clamp(min((t - e.t0 + 0.3) / 0.5, (e.t1 + 0.5 - t) / 0.5)))
    return v

def behind_active(t):
    return any(e.behind and e.t0 - 0.05 <= t <= e.t1 + e.out for e in E)

# vignette + bottom gradient
yy, xx = np.mgrid[0:H, 0:W]
vig = 1 - 0.28 * np.clip(((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H * 0.42) / (H * 0.7)) ** 2, 0, 1)
vig = vig[..., None].astype(np.float32)
grad = np.clip((yy - 950) / 750, 0, 1) ** 1.3 * 0.72
grad = grad[..., None].astype(np.float32)
navy_f = np.array(NAVY, np.float32)

def reader(path, ss=0, extra=''):
    vf = f'fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H}' + extra
    return subprocess.Popen(['ffmpeg', '-v', 'error', '-ss', str(ss), '-i', path, '-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                            stdout=subprocess.PIPE, bufsize=W * H * 3 * 2)
def readf(p):
    b = p.stdout.read(W * H * 3)
    if len(b) < W * H * 3: return None
    return np.frombuffer(b, np.uint8).reshape(H, W, 3)

seg = vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
    base_options=BaseOptions(model_asset_path=D + 'assets/selfie_multiclass_256x256.tflite'),
    output_confidence_masks=True, running_mode=vision.RunningMode.IMAGE))
def person_mask(rgb):
    small = np.ascontiguousarray(rgb[::2, ::2])
    r = seg.segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=small))
    m = r.confidence_masks[0].numpy_view()
    if m.ndim == 3: m = m[..., 0]
    m = 1 - m
    im = Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR).filter(ImageFilter.GaussianBlur(2))
    a = np.asarray(im).astype(np.float32) / 255
    return np.clip((a - 0.35) / 0.3, 0, 1)

main = reader(D + 'dl/main.mov', extra=',eq=contrast=1.05:saturation=0.92:gamma=0.98,colorbalance=bs=0.05:bm=0.02:bh=-0.01')
photo = Image.open(D + 'dl/photo.jpg').convert('RGB')
pw = W; ph = int(photo.height * W / photo.width)
photo = photo.resize((int(pw * 1.25), int(max(ph, H) * 1.25)), Image.LANCZOS)
broll_proc = {}

def broll_frame(t):
    for t0, t1, src, ss in BROLL:
        if t0 - 0.2 <= t <= t1 + 0.2:
            k = t - t0
            if src == 'photo':
                z = 1.0 + 0.10 * clamp(k / (t1 - t0))
                cw, ch = int(W * 1.25 / z), int(H * 1.25 / z)
                cx, cy = photo.width / 2 + 30 * k, photo.height / 2 - 20 * k
                cr = photo.crop((int(cx - cw / 2), int(cy - ch / 2), int(cx - cw / 2) + cw, int(cy - ch / 2) + ch)).resize((W, H), Image.BILINEAR)
                f = np.asarray(cr)
            else:
                if src not in broll_proc:
                    broll_proc[src] = reader(D + f'dl/{src}.mp4', ss, ',eq=contrast=1.06:saturation=0.8:brightness=-0.03,colorbalance=bs=0.08:bm=0.04')
                f = readf(broll_proc[src])
                if f is None: return None
            # alpha for crossfade
            a = min(clamp((t - t0 + 0.2) / 0.25), clamp((t1 + 0.2 - t) / 0.25))
            return f, e_inout(a), k
    return None

enc = None
if not PREVIEW:
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                            '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p', D + 'video_noaudio.mp4'], stdin=subprocess.PIPE)
targets = sorted(int(p * FPS) for p in PREVIEW)
last = max(targets) if targets else N - 1
for i in range(last + 1):
    t = i / FPS
    fr = readf(main)
    if fr is None: break
    want = (not targets) or i in targets
    br = broll_frame(t)
    if not want: continue
    # camera punch-in
    z = zoom_at(t)
    if z > 1.001:
        cw, ch = int(W / z), int(H / z); x0 = (W - cw) // 2; y0 = int((H - ch) * 0.38)
        fr = np.asarray(Image.fromarray(fr).crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BILINEAR))
    f = fr.astype(np.float32)
    on_broll = br is not None and br[1] > 0
    pmask = None
    if behind_active(t) and not (on_broll and br[1] > 0.99):
        pmask = person_mask(fr)
    f *= vig
    if on_broll:
        bf = br[0].astype(np.float32) * vig
        bf = bf * 0.78 + navy_f * 0.22
        # small scale punch on entry
        f = f * (1 - br[1]) + bf * br[1]
        if pmask is not None: pmask = pmask * (1 - br[1])
    g = lower_active(t)
    if g > 0:
        f = f * (1 - grad * g) + navy_f * grad * g
    canvas = Image.fromarray(np.clip(f, 0, 255).astype(np.uint8)).convert('RGBA')
    # behind layer
    if any(e.behind for e in E if e.t0 <= t <= e.t1 + e.out):
        lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        for e in E:
            if e.behind: e.draw(lay, t)
        if pmask is not None:
            la = np.asarray(lay).copy()
            la[..., 3] = (la[..., 3].astype(np.float32) * (1 - pmask)).astype(np.uint8)
            lay = Image.fromarray(la)
        canvas.alpha_composite(lay)
    for e in E:
        if not e.behind: e.draw(canvas, t)
    out = canvas.convert('RGB')
    if targets:
        out.save(D + f'prev/p_{t:06.2f}.jpg', quality=88)
    else:
        enc.stdin.write(out.tobytes())
        if i % 150 == 0: print(f'{t:.1f}s', flush=True)
if enc:
    enc.stdin.close(); enc.wait()
print('done')
