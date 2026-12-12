"""Таргетолог баннері: 1080x1350 (Instagram 4:5)."""
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

W, H = 1080, 1350
F = "fonts/"
GREEN = (28, 72, 50)

cut = Image.open("cutout.png").convert("RGBA")
src = Image.open("src.jpg").convert("RGB")
a = np.array(cut.getchannel("A"))
ys = np.where(a.max(1) > 128)[0]
head_top = ys[0]

# ---------------------------------------------------------------- background
yy, xx = np.mgrid[0:H, 0:W]
d = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H * 0.35) / H) ** 2)
bgv = 222 - 60 * np.clip(d / 0.8, 0, 1) ** 1.3
canvas = Image.fromarray(np.stack([bgv] * 3, -1).astype(np.uint8), "RGB").convert("RGBA")

# ghost portrait (big, grey, soft) at the top
g = ImageOps.grayscale(cut.convert("RGB")).convert("RGBA")
g.putalpha(cut.getchannel("A"))
gs = 1.55
g = g.resize((int(g.width * gs), int(g.height * gs)), Image.LANCZOS).filter(ImageFilter.GaussianBlur(4))
ga = np.array(g.getchannel("A")).astype(float) * 0.22
fade = np.clip(1 - (np.arange(g.height) - 520) / 500, 0, 1)[:, None]
g.putalpha(Image.fromarray((ga * fade).astype(np.uint8)))
canvas.alpha_composite(g, (int(W / 2 - g.width / 2 + 40), int(-head_top * gs - 60)))

# ---------------------------------------------------------------- big word
word = "ТАРГЕТОЛОГ"
size = 220
f = ImageFont.truetype(F + "Montserrat.ttf", size)
f.set_variation_by_axes([900])
track = -6
while True:
    tw = sum(f.getlength(c) for c in word) + track * (len(word) - 1)
    if tw <= W - 70:
        break
    size -= 4
    f = ImageFont.truetype(F + "Montserrat.ttf", size)
    f.set_variation_by_axes([900])
txt = Image.new("RGBA", (W, 400), (0, 0, 0, 0))
td = ImageDraw.Draw(txt)
x = (W - tw) / 2
for c in word:
    td.text((x, 60), c, font=f, fill=(255, 255, 255, 255))
    x += f.getlength(c) + track
bb = txt.getbbox()
TEXT_TOP = 175
sh = Image.new("RGBA", txt.size, (0, 0, 0, 0))
sh.putalpha(txt.getchannel("A").filter(ImageFilter.GaussianBlur(14)).point(lambda v: v // 4))
canvas.alpha_composite(sh, (0, TEXT_TOP - bb[1] + 8))
canvas.alpha_composite(txt, (0, TEXT_TOP - bb[1]))
text_bottom = TEXT_TOP + (bb[3] - bb[1])

# ---------------------------------------------------------------- subject in front
s = 0.74
subj = cut.resize((int(cut.width * s), int(cut.height * s)), Image.LANCZOS)
subj = ImageEnhance.Contrast(subj).enhance(1.04)
sx = 20
am = np.array(subj.getchannel('A')).astype(float)
am *= np.clip(np.arange(subj.width) / 170, 0, 1)[None, :] ** 1.5
subj.putalpha(Image.fromarray(am.astype(np.uint8)))
sy = int(TEXT_TOP + 55 - head_top * s)          # head overlaps the word
# soft contact shadow
shadow = Image.new("RGBA", subj.size, (0, 0, 0, 0))
shadow.putalpha(subj.getchannel("A").filter(ImageFilter.GaussianBlur(22)).point(lambda v: int(v * 0.28)))
canvas.alpha_composite(shadow, (sx + 18, sy + 14))
canvas.alpha_composite(subj, (sx, sy))

# ---------------------------------------------------------------- white fog at bottom
rng = np.random.default_rng(3)
fog = np.zeros((H, W))
base = np.clip((yy - 820) / 420, 0, 1) ** 1.6
noise = Image.fromarray((rng.random((H // 40, W // 40)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
noise = np.array(noise.filter(ImageFilter.GaussianBlur(30))) / 255.0
fog = np.clip(base * (0.8 + 0.45 * noise) * 1.25, 0, 1)
fogim = Image.new("RGBA", (W, H), (250, 250, 249, 0))
fogim.putalpha(Image.fromarray((fog * 255).astype(np.uint8)))
canvas.alpha_composite(fogim)

# ---------------------------------------------------------------- circle inset
r = 92
crop = src.crop((180, 60, 960, 840)).resize((2 * r, 2 * r), Image.LANCZOS)
m = Image.new("L", (2 * r, 2 * r), 0)
ImageDraw.Draw(m).ellipse((0, 0, 2 * r - 1, 2 * r - 1), fill=255)
cx, cy = 925, text_bottom + 150
ring = Image.new("RGBA", (2 * r + 40, 2 * r + 40), (0, 0, 0, 0))
rm = Image.new("L", ring.size, 0)
ImageDraw.Draw(rm).ellipse((14, 18, 2 * r + 26, 2 * r + 30), fill=110)
ring.paste((0, 0, 0, 255), (0, 0), rm.filter(ImageFilter.GaussianBlur(10)))
ImageDraw.Draw(ring).ellipse((14, 14, 2 * r + 26, 2 * r + 26), fill=(255, 255, 255, 255))
canvas.alpha_composite(ring, (cx - r - 20, cy - r - 20))
ci = crop.convert("RGBA")
ci.putalpha(m)
canvas.alpha_composite(ci, (cx - r, cy - r))

# ---------------------------------------------------------------- script name
def script(text, size, cx, cy):
    f = ImageFont.truetype(F + "GreatVibes-Regular.ttf", size)
    im = Image.new("RGBA", (W + 400, size * 2), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((200, size // 3), text, font=f, fill=GREEN + (255,))
    bb = im.getbbox()
    im = im.crop(bb)
    shd = Image.new("RGBA", im.size, (0, 0, 0, 0))
    shd.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(6)).point(lambda v: v // 3))
    canvas.alpha_composite(shd, (int(cx - im.width / 2 + 4), int(cy - im.height / 2 + 6)))
    canvas.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))
    return im.size

script("Тахмина", 270, W / 2 - 10, 1120)

sub = "INSTAGRAM  •  TIKTOK  ТАРГЕТ"
fs = ImageFont.truetype(F + "Montserrat.ttf", 34)
fs.set_variation_by_axes([700])
tr = 7
tw = sum(fs.getlength(c) for c in sub) + tr * (len(sub) - 1)
d = ImageDraw.Draw(canvas)
y = 1262
d.line((W / 2 - tw / 2 - 70, y + 21, W / 2 - tw / 2 - 25, y + 21), fill=GREEN, width=2)
d.line((W / 2 + tw / 2 + 25, y + 21, W / 2 + tw / 2 + 70, y + 21), fill=GREEN, width=2)
x = W / 2 - tw / 2
for c in sub:
    d.text((x, y), c, font=fs, fill=GREEN)
    x += fs.getlength(c) + tr

canvas.convert("RGB").save("tahmina_targetolog_banner.jpg", quality=95)
print("ok")
