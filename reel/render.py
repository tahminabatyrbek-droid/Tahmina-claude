"""Renders the 2027 dreams reel (1080x1920, 30 fps) and muxes the soundtrack.

    python3 make_audio.py && python3 render.py            # full video
    python3 render.py --stills 1.0 4.8 7.2 23.8           # preview frames only

Replace the files in photos/ with your own (same names) and re-run."""
import math
import os
import subprocess
import sys
from functools import lru_cache
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

import timeline as T

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")
PHOTOS = os.path.join(HERE, "photos")
BUILD = os.path.join(HERE, "build")
EMOJI_FONT = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
W, H = T.W, T.H

GOLD_STOPS = [(0.0, (255, 241, 205)), (0.35, (232, 196, 122)), (0.6, (196, 150, 74)),
              (0.8, (240, 210, 145)), (1.0, (178, 132, 60))]
GOLD = (226, 190, 120)
INK = (10, 9, 8)


# ------------------------------------------------------------------ helpers
def ease_out(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def ease_in_out(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def ease_back(x, s=1.7):
    x = min(max(x, 0.0), 1.0) - 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


def prog(t, start, dur):
    return min(max((t - start) / dur, 0.0), 1.0)


@lru_cache(None)
def font(name, size, wght=None):
    f = ImageFont.truetype(os.path.join(FONTS, name), size)
    if wght is not None:
        try:
            f.set_variation_by_axes([wght])
        except Exception:
            pass
    return f


@lru_cache(None)
def emoji_img(ch, size):
    f = ImageFont.truetype(EMOJI_FONT, 109)
    im = Image.new("RGBA", (180, 160), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((10, 10), ch, font=f, embedded_color=True)
    im = im.crop(im.getbbox())
    s = size / im.height
    return im.resize((max(1, int(im.width * s)), size), Image.LANCZOS)


def is_emoji(c):
    o = ord(c)
    return o >= 0x1F000 or 0x2600 <= o <= 0x27BF or o in (0x2B50, 0x23F8, 0xFE0F, 0x200D)


def segments(text):
    segs, cur, cur_e = [], "", None
    for c in text:
        e = is_emoji(c)
        if cur and e != cur_e:
            segs.append((cur_e, cur))
            cur = ""
        cur += c
        cur_e = e
    if cur:
        segs.append((cur_e, cur))
    return segs


def gold_fill(w, h):
    ys = np.linspace(0, 1, h)
    cols = np.zeros((h, 3))
    for c in range(3):
        cols[:, c] = np.interp(ys, [s[0] for s in GOLD_STOPS], [s[1][c] for s in GOLD_STOPS])
    arr = np.repeat(cols[:, None, :], w, 1)
    # faint diagonal sheen
    xx = np.linspace(0, 1, w)[None, :]
    sheen = np.exp(-((xx + ys[:, None] * 0.4 - 0.45) ** 2) / 0.01) * 35
    arr = np.clip(arr + sheen[..., None], 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


@lru_cache(None)
def text_img(text, fname, size, wght=None, color="white", tracking=0, glow=0, shadow=True):
    """Returns an RGBA image of `text` (single line, emoji-aware)."""
    f = font(fname, size, wght)
    asc, desc = f.getmetrics()
    pad = 30 + glow
    pieces, x = [], 0
    for emo, s in segments(text):
        if emo:
            ch = s.replace("️", "") or s
            im = emoji_img(s if "❤" in s else ch, int(size * 0.92))
            pieces.append(("e", im, x))
            x += im.width + int(size * 0.08)
        else:
            if tracking:
                for c in s:
                    pieces.append(("t", c, x))
                    x += f.getlength(c) + tracking
                x -= tracking
            else:
                pieces.append(("t", s, x))
                x += f.getlength(s)
    tw, th = int(math.ceil(x)) + pad * 2, asc + desc + pad * 2
    mask = Image.new("L", (tw, th), 0)
    md = ImageDraw.Draw(mask)
    emojis = []
    for kind, s, px in pieces:
        if kind == "t":
            md.text((pad + px, pad), s, font=f, fill=255)
        else:
            emojis.append((s, int(pad + px), int(pad + asc - s.height * 0.86)))
    if color == "gold":
        fill = gold_fill(tw, th).convert("RGBA")
    else:
        fill = Image.new("RGBA", (tw, th), color if isinstance(color, tuple) else (255, 255, 255))
    txt = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    txt.paste(fill, (0, 0), mask)
    out = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        sh.putalpha(mask.filter(ImageFilter.GaussianBlur(10)).point(lambda v: int(v * 0.75)))
        out.alpha_composite(sh, (0, 4))
    if glow:
        g = Image.new("RGBA", (tw, th), GOLD + (0,))
        g.putalpha(mask.filter(ImageFilter.GaussianBlur(glow)).point(lambda v: int(v * 0.55)))
        out.alpha_composite(g)
    out.alpha_composite(txt)
    for im, ex, ey in emojis:
        out.alpha_composite(im, (ex, max(0, ey)))
    return out


def put(canvas, im, cx, cy, alpha=1.0, scale=1.0, dy=0.0, blur=0.0):
    """Composite `im` centred at (cx, cy) with opacity/scale/offset/blur."""
    if alpha <= 0.003:
        return
    if scale != 1.0:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BICUBIC)
    if blur > 0.3:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    if alpha < 0.999:
        a = im.getchannel("A").point(lambda v: int(v * alpha))
        im = im.copy()
        im.putalpha(a)
    x, y = int(cx - im.width / 2), int(cy - im.height / 2 + dy)
    cw, ch = canvas.size
    l, tp = max(-x, 0), max(-y, 0)
    r, b = min(im.width, cw - x), min(im.height, ch - y)
    if r <= l or b <= tp:
        return
    canvas.alpha_composite(im.crop((l, tp, r, b)), (x + l, y + tp))


def reveal(canvas, im, cx, cy, t, start, dur=0.45, rise=46):
    """Premium text entrance: rise + fade + de-blur."""
    p = prog(t, start, dur)
    if p <= 0:
        return
    e = ease_out(p)
    put(canvas, im, cx, cy, alpha=e, dy=(1 - e) * rise, blur=(1 - e) * 8)


# ------------------------------------------------------------------ photos
def load_photo(name):
    im = Image.open(os.path.join(PHOTOS, name))
    im = ImageOps.exif_transpose(im).convert("RGB")
    im = ImageEnhance.Color(im).enhance(1.10)
    im = ImageEnhance.Contrast(im).enhance(1.05)
    return im


@lru_cache(None)
def dream_assets(i):
    name, title, emo = T.DREAMS[i]
    im = load_photo(name)
    # blurred cover background (slightly larger for slow zoom)
    bw, bh = int(W * 1.12), int(H * 1.12)
    s = max(bw / im.width, bh / im.height)
    bg = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.BICUBIC)
    l, tp = (bg.width - bw) // 2, (bg.height - bh) // 2
    bg = bg.crop((l, tp, l + bw, tp + bh)).filter(ImageFilter.GaussianBlur(38))
    bg = ImageEnhance.Brightness(bg).enhance(0.42)
    # card: full photo, never cropped
    maxw, maxh = 980, 960
    s = min(maxw / im.width, maxh / im.height)
    cw, ch = int(im.width * s), int(im.height * s)
    photo = im.resize((cw, ch), Image.LANCZOS)
    r = 34
    m = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, cw - 1, ch - 1), r, fill=255)
    bd = 3
    card = Image.new("RGBA", (cw + 2 * bd + 120, ch + 2 * bd + 120), (0, 0, 0, 0))
    ox, oy = 60, 60
    # shadow
    sh = Image.new("L", card.size, 0)
    ImageDraw.Draw(sh).rounded_rectangle((ox, oy + 18, ox + cw + 2 * bd, oy + ch + 2 * bd + 18), r + bd, fill=170)
    card.paste((0, 0, 0, 255), (0, 0), sh.filter(ImageFilter.GaussianBlur(26)))
    # gold border
    gm = Image.new("L", card.size, 0)
    ImageDraw.Draw(gm).rounded_rectangle((ox, oy, ox + cw + 2 * bd, oy + ch + 2 * bd), r + bd, fill=255)
    card.paste(gold_fill(*card.size).convert("RGBA"), (0, 0), gm)
    ph = photo.convert("RGBA")
    ph.putalpha(m)
    card.alpha_composite(ph, (ox + bd, oy + bd))
    pm = Image.new("L", card.size, 0)
    pm.paste(m, (ox + bd, oy + bd))
    lines = title.split("\n")
    return dict(bg=bg, card=card, card_mask=pm, card_h=ch + 2 * bd, lines=lines, emo=emo)


@lru_cache(None)
def gloss_band(w, h):
    xx = np.arange(w)[None, :]
    yy = np.arange(h)[:, None]
    d = (xx + yy * 0.55)
    return d


@lru_cache(None)
def vignette():
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.6)) ** 2)
    a = np.clip((d - 0.55) / 0.75, 0, 1) ** 1.6 * 200
    v = np.zeros((H, W, 4), np.uint8)
    v[..., 3] = a.astype(np.uint8)
    return Image.fromarray(v, "RGBA")


@lru_cache(None)
def dark_bg():
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H * 0.45) / H) ** 2)
    c0, c1 = np.array([34, 26, 17]), np.array([5, 5, 6])
    k = np.clip(d / 0.75, 0, 1)[..., None]
    arr = c0 * (1 - k) + c1 * k
    return Image.fromarray(arr.astype(np.uint8), "RGB").convert("RGBA")


# ------------------------------------------------------------------ bokeh
@lru_cache(None)
def bokeh_sprite(r):
    s = r * 4
    im = Image.new("L", (s, s), 0)
    ImageDraw.Draw(im).ellipse((s / 2 - r, s / 2 - r, s / 2 + r, s / 2 + r), fill=255)
    im = im.filter(ImageFilter.GaussianBlur(r * 0.35))
    out = Image.new("RGBA", (s, s), (255, 214, 150, 0))
    out.putalpha(im)
    return out


_rng = np.random.default_rng(7)
PARTICLES = [dict(x=_rng.uniform(0, W), y=_rng.uniform(0, H), v=_rng.uniform(25, 90),
                  r=int(_rng.choice([3, 4, 6, 9, 14, 22])), a=_rng.uniform(0.12, 0.5),
                  ph=_rng.uniform(0, 6.28)) for _ in range(46)]


def draw_bokeh(canvas, t, strength=1.0):
    for p in PARTICLES:
        y = (p["y"] - p["v"] * t) % (H + 200) - 100
        x = p["x"] + 22 * math.sin(t * 0.8 + p["ph"])
        a = p["a"] * strength * (0.6 + 0.4 * math.sin(t * 2.3 + p["ph"]))
        put(canvas, bokeh_sprite(p["r"]), x, y, alpha=a)


def ambient_montage(t, speed=0.9, alpha=0.30):
    """Blurred dream photos drifting behind the typography."""
    base = dark_bg().copy()
    n = len(T.DREAMS)
    k = t / speed
    i0 = int(k) % n
    f = k - int(k)
    for idx, a in ((i0, 1 - ease_in_out(f)), ((i0 + 1) % n, ease_in_out(f))):
        if a < 0.01:
            continue
        bg = dream_assets(idx)["bg"]
        z = 1.0 + 0.04 * f
        im = bg.resize((int(bg.width * z), int(bg.height * z)), Image.BILINEAR)
        l, tp = (im.width - W) // 2, (im.height - H) // 2
        im = im.crop((l, tp, l + W, tp + H)).convert("RGBA")
        im.putalpha(int(255 * alpha * a))
        base.alpha_composite(im)
    return base


# ------------------------------------------------------------------ scenes
SERIF, SERIF_I, SANS = "PlayfairDisplay.ttf", "PlayfairDisplay-Italic.ttf", "Montserrat.ttf"


def label(text, size=30, color=GOLD, wght=600, tracking=9):
    return text_img(text, SANS, size, wght, color, tracking, 0, True)


def scene_hook(t):
    c = ambient_montage(t, 0.55, 0.42)
    draw_bokeh(c, t, 1.0)
    c.alpha_composite(vignette())
    put(c, label("ТЕК САҒАН АРНАЛҒАН  ✦", 30), W / 2, 420, alpha=ease_out(prog(t, 0.05, 0.4)))
    # 2027 — big gold numerals
    p = prog(t, 0.0, 0.6)
    big = text_img("2027", SERIF, 330, 800, "gold", 4, 26, True)
    put(c, big, W / 2, 680, alpha=ease_out(p), scale=1.35 - 0.35 * ease_out(p), blur=(1 - ease_out(p)) * 10)
    reveal(c, text_img("жылы сені не", SERIF_I, 104, 500, "white"), W / 2, 935, t, 0.55)
    reveal(c, text_img("күтіп тұрғанын", SERIF_I, 104, 500, "white"), W / 2, 1065, t, 1.0)
    reveal(c, text_img("білгің келе ме?", SERIF, 112, 800, "gold", 0, 14), W / 2, 1205, t, 1.45)
    # gold rule
    rp = ease_out(prog(t, 1.9, 0.5))
    if rp > 0:
        ImageDraw.Draw(c).rectangle((W / 2 - 160 * rp, 1330, W / 2 + 160 * rp, 1332), fill=GOLD + (255,))
    reveal(c, label("👇  СОҢЫНА ДЕЙІН ҚАРА", 30, (255, 255, 255)), W / 2, 1405, t, 2.05)
    return c


def viewfinder(c, cx, cy, w, h, a, col=(255, 255, 255)):
    d = ImageDraw.Draw(c)
    L, th = 70, 6
    colA = col + (int(255 * a),)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = cx + sx * w / 2, cy + sy * h / 2
            d.rectangle(sorted([x, x - sx * L])[0:1] + [min(y, y - sy * th)] + sorted([x, x - sx * L])[1:] + [max(y, y - sy * th)], fill=colA)
            d.rectangle([min(x, x - sx * th), min(y, y - sy * L), max(x, x - sx * th), max(y, y - sy * L)], fill=colA)


def scene_instr(t):
    lt = t - T.INSTR_START
    c = ambient_montage(t, 0.45, 0.36)
    draw_bokeh(c, t, 0.9)
    c.alpha_composite(vignette())
    # "Бір тілек тіле ❤️" pops in
    p = prog(lt, 0.05, 0.45)
    put(c, text_img("Бір тілек тіле ❤️", SERIF, 106, 700, "white"), W / 2, 640,
        alpha=ease_out(p), scale=0.85 + 0.15 * ease_back(p), blur=(1 - ease_out(p)) * 6)
    reveal(c, label("ЖӘНЕ", 30), W / 2, 790, lt, 0.55)
    reveal(c, text_img("Видеоны тоқтатып,", SANS, 70, 600, "white"), W / 2, 905, lt, 0.75)
    reveal(c, text_img("скриншот жаса!", SERIF_I, 110, 700, "gold", 0, 18), W / 2, 1050, lt, 1.05)
    # camera viewfinder snaps around the text, shutter flash at SHUTTER_T
    vp = ease_back(prog(lt, 1.15, 0.45))
    if vp > 0:
        sp = prog(t, T.SHUTTER_T, 0.18)
        k = 1.0 - 0.05 * math.sin(math.pi * sp)
        viewfinder(c, W / 2, 850, (990 + 60 * (1 - vp)) * k, (690 + 140 * (1 - vp)) * k, min(1, vp))
    # pause icon, pulsing
    ip = ease_out(prog(lt, 1.4, 0.4))
    if ip > 0:
        pulse = 1 + 0.06 * math.sin((t - T.INSTR_START) * 2 * math.pi / T.BEAT)
        r = 64 * pulse
        d = ImageDraw.Draw(c)
        cx, cy = W / 2, 1330
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=GOLD + (int(255 * ip),), width=4)
        for sx in (-1, 1):
            d.rounded_rectangle((cx + sx * 17 - 8, cy - 24, cx + sx * 17 + 8, cy + 24), 4, fill=(255, 255, 255, int(255 * ip)))
    reveal(c, label("ТОҚТАТ  •  СКРИНШОТ  •  КОММЕНТ", 26, (255, 255, 255), 500, 7), W / 2, 1450, lt, 1.6)
    # shutter flash
    fp = (t - T.SHUTTER_T)
    if 0 <= fp < 0.35:
        a = (1 - fp / 0.35) ** 2 * 0.85
        c.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(255 * a))))
    return c


def scene_dream(i, lt):
    A = dream_assets(i)
    # background, slow zoom
    z = 1.0 + 0.05 * (lt / T.SLIDE)
    bg = A["bg"]
    bw, bh = int(W * 1.0 / z * 1.12 / 1.12 * 1.0), 0
    cw, ch = int(bg.width / z), int(bg.height / z)
    l, tp = (bg.width - cw) // 2, (bg.height - ch) // 2
    c = bg.crop((l, tp, l + cw, tp + ch)).resize((W, H), Image.BILINEAR).convert("RGBA")
    draw_bokeh(c, lt + i * 3.1, 0.55)
    c.alpha_composite(vignette())
    # card, gentle push-in (whole card scales -> photo never cropped)
    card = A["card"]
    cs = 0.985 + 0.035 * ease_in_out(lt / T.SLIDE)
    card_cy = 920
    put(c, card, W / 2, card_cy, scale=cs)
    # gloss sweep across the photo
    gp = prog(lt, 0.12, 0.65)
    if 0 < gp < 1:
        cw2, ch2 = card.size
        dmap = gloss_band(cw2, ch2)
        pos = -200 + gp * (cw2 + ch2 * 0.55 + 400)
        band = np.exp(-((dmap - pos) ** 2) / (2 * 70 ** 2)) * 70
        band = band * (np.array(A["card_mask"]) / 255.0)
        g = Image.new("RGBA", card.size, (255, 248, 230, 0))
        g.putalpha(Image.fromarray(band.astype(np.uint8)))
        put(c, g, W / 2, card_cy, scale=cs)
    card_bottom = card_cy + A["card_h"] * cs / 2
    card_top = card_cy - A["card_h"] * cs / 2
    # number above the card
    reveal(c, label(f"№ {i + 1:02d}", 30), W / 2, card_top - 42, lt, 0.0, 0.2, 16)
    # title under the card
    lines = A["lines"]
    y = card_bottom + 95
    for k, line in enumerate(lines):
        last = k == len(lines) - 1
        txt = line + ("  " + A["emo"] if last else "")
        if len(lines) == 1 or last:
            im = text_img(txt, SERIF, 92, 700, "gold", 0, 10)
        else:
            im = text_img(txt, SERIF_I, 80, 500, "white")
        reveal(c, im, W / 2, y, lt, 0.0 + 0.05 * k, 0.25, 30)
        y += 108
    return c


@lru_cache(None)
def hud_static():
    hud = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pill_txt = text_img("⏸  ТОҚТАТ  &  СКРИНШОТ ЖАСА", SANS, 30, 700, INK, 5, 0, False)
    pw, ph = pill_txt.width - 20, 76
    d = ImageDraw.Draw(hud)
    box = (W / 2 - pw / 2, 175 - ph / 2, W / 2 + pw / 2, 175 + ph / 2)
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).rounded_rectangle(box, ph / 2, fill=255)
    hud.paste(gold_fill(W, H).convert("RGBA"), (0, 0), m)
    put(hud, pill_txt, W / 2, 177)
    return hud


def draw_hud(c, t):
    lt = t - T.DREAMS_START
    a = ease_out(prog(lt, 0, 0.3))
    if lt > T.DREAMS_END - T.DREAMS_START - 0.1:
        a *= max(0, 1 - (lt - (T.DREAMS_END - T.DREAMS_START - 0.1)) / 0.1)
    hud = hud_static()
    pulse = 1 + 0.025 * math.sin(lt * 2 * math.pi / T.BEAT)
    if a < 1 or pulse != 1:
        put(c, hud.crop((0, 100, W, 260)), W / 2, 180, alpha=a, scale=pulse)
    # progress dots
    n = len(T.DREAMS)
    cur = min(n - 1, int(lt / T.SLIDE))
    d = ImageDraw.Draw(c)
    gap = 34
    x0 = W / 2 - gap * (n - 1) / 2
    for k in range(n):
        x = x0 + k * gap
        if k == cur:
            d.rounded_rectangle((x - 14, 262, x + 14, 272), 5, fill=GOLD + (int(255 * a),))
        else:
            d.ellipse((x - 5, 262, x + 5, 272), fill=(255, 255, 255, int((150 if k < cur else 70) * a)))


def scene_cta(t):
    lt = t - T.CTA_START
    c = ambient_montage(t, 0.9, 0.40)
    draw_bokeh(c, t, 1.2)
    c.alpha_composite(vignette())
    p = prog(lt, 0.05, 0.6)
    put(c, text_img("2027", SERIF, 210, 800, "gold", 4, 22), W / 2, 520,
        alpha=ease_out(p), scale=1.25 - 0.25 * ease_out(p), blur=(1 - ease_out(p)) * 8)
    reveal(c, text_img("жылы арманың", SERIF_I, 100, 500, "white"), W / 2, 700, lt, 0.35)
    reveal(c, text_img("орындалсын! ✨", SERIF, 112, 800, "gold", 0, 14), W / 2, 835, lt, 0.65)
    rp = ease_out(prog(lt, 1.0, 0.5))
    if rp > 0:
        ImageDraw.Draw(c).rectangle((W / 2 - 150 * rp, 950, W / 2 + 150 * rp, 952), fill=GOLD + (255,))
    reveal(c, text_img("Қандай арман түсті?", SANS, 66, 700, "white"), W / 2, 1060, lt, 1.2)
    # comment bubble
    bp_ = prog(lt, 1.6, 0.5)
    if bp_ > 0:
        e = ease_back(bp_)
        pulse = 1 + 0.03 * math.sin(lt * 2 * math.pi / (T.BEAT * 2))
        txt = text_img("💬  Комментарийге жаз ❤️", SANS, 50, 700, INK, 0, 0, False)
        bw, bh = txt.width + 40, 124
        bub = Image.new("RGBA", (bw + 40, bh + 60), (0, 0, 0, 0))
        m = Image.new("L", bub.size, 0)
        md = ImageDraw.Draw(m)
        md.rounded_rectangle((20, 10, 20 + bw, 10 + bh), bh / 2, fill=255)
        md.polygon([(bw / 2 + 10, 8 + bh), (bw / 2 + 50, 8 + bh), (bw / 2 + 20, bh + 50)], fill=255)
        sh = Image.new("RGBA", bub.size, (0, 0, 0, 0))
        sh.putalpha(m.filter(ImageFilter.GaussianBlur(16)).point(lambda v: v // 2))
        bub2 = Image.new("RGBA", bub.size, (0, 0, 0, 0))
        bub2.alpha_composite(sh, (0, 0))
        bub2.paste(gold_fill(*bub.size).convert("RGBA"), (0, 0), m)
        bub2.alpha_composite(txt, ((bub.width - txt.width) // 2, 10 + (bh - txt.height) // 2))
        put(c, bub2, W / 2, 1255, alpha=min(1, bp_ * 2), scale=(0.6 + 0.4 * e) * pulse)
    # bouncing hand
    hp_ = prog(lt, 2.1, 0.4)
    if hp_ > 0:
        bounce = abs(math.sin(lt * math.pi / T.BEAT)) * 22
        put(c, emoji_img("👇", 84), W / 2, 1430 + bounce, alpha=ease_out(hp_))
    reveal(c, label("САҚТАП ҚОЙ  •  ДОСЫҢА ЖІБЕР", 26, (255, 255, 255), 500, 7), W / 2, 1560, lt, 2.4)
    # fade to black at the very end
    if t > T.END - 0.6:
        a = (t - (T.END - 0.6)) / 0.6
        c.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(255 * min(1, a)))))
    return c


# ------------------------------------------------------------------ timeline
def raw_scene(t):
    if t < T.INSTR_START:
        return scene_hook(t)
    if t < T.DREAMS_START:
        return scene_instr(t)
    if t < T.DREAMS_END:
        i = int((t - T.DREAMS_START) / T.SLIDE)
        return scene_dream(i, t - T.DREAMS_START - i * T.SLIDE)
    return scene_cta(t)


def zoom(im, z):
    if abs(z - 1) < 1e-3:
        return im
    if z > 1:
        cw, ch = int(W / z), int(H / z)
        l, tp = (W - cw) // 2, (H - ch) // 2
        return im.crop((l, tp, l + cw, tp + ch)).resize((W, H), Image.BILINEAR)
    small = im.resize((int(W * z), int(H * z)), Image.BILINEAR)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    out.paste(small, ((W - small.width) // 2, (H - small.height) // 2))
    return out


def zoom_blur(im, z, steps=3):
    """Cheap radial motion blur: average a few zoom levels."""
    if abs(z - 1) < 0.01:
        return zoom(im, z)
    acc = None
    for k in range(steps):
        zz = 1 + (z - 1) * (0.7 + 0.3 * k / (steps - 1))
        f = np.asarray(zoom(im, zz).convert("RGB"), np.float32)
        acc = f if acc is None else acc + f
    return Image.fromarray((acc / steps).astype(np.uint8), "RGB").convert("RGBA")


def frame(t):
    cuts = T.cut_times()
    half = T.TRANS / 2
    out = None
    for tc in cuts:
        if tc - half <= t < tc + half:
            p = (t - (tc - half)) / T.TRANS        # 0..1 across the cut
            a = raw_scene(tc - 1e-3) if t < tc else None
            if t < tc:
                # outgoing: punch in with motion blur, scene frozen at its last frame
                img = raw_scene(min(t, tc - 1e-3))
                out = zoom_blur(img, 1 + 0.22 * ease_in_out(p * 2) ** 2)
            else:
                img = raw_scene(t)
                out = zoom_blur(img, 1.22 - 0.22 * ease_out((p - 0.5) * 2))
            flash = math.exp(-((p - 0.5) ** 2) / 0.012) * 0.38
            out = out.copy()
            out.alpha_composite(Image.new("RGBA", (W, H), (255, 246, 228, int(255 * flash))))
            break
    if out is None:
        out = raw_scene(t)
    if T.DREAMS_START <= t < T.DREAMS_END:
        draw_hud(out, t)
    return out.convert("RGB")


def render_index(n):
    return frame(n / T.FPS).tobytes()


def main():
    os.makedirs(BUILD, exist_ok=True)
    if "--stills" in sys.argv:
        for s in sys.argv[sys.argv.index("--stills") + 1:]:
            frame(float(s)).save(os.path.join(BUILD, f"still_{float(s):05.2f}.jpg"), quality=92)
        return
    nframes = int(round(T.END * T.FPS))
    out = os.path.join(HERE, "2027_armandar_reel.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(T.FPS), "-i", "-",
           "-i", os.path.join(BUILD, "soundtrack.wav"),
           "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-profile:v", "high",
           "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-shortest", "-movflags", "+faststart", out]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with Pool(os.cpu_count()) as pool:
        for k, buf in enumerate(pool.imap(render_index, range(nframes), chunksize=4)):
            ff.stdin.write(buf)
            if k % 60 == 0:
                print(f"frame {k}/{nframes}", flush=True)
    ff.stdin.close()
    ff.wait()
    print("wrote", out)


if __name__ == "__main__":
    main()
