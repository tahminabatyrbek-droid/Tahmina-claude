"""Gentle banknote rain (PNG sequence, 1080x1920 RGBA) — generic note, not a real currency design."""
import os, math, random
from PIL import Image
random.seed(7)
note = Image.open("gfx/note.png").convert("RGBA")
os.makedirs("money", exist_ok=True)
N, FR = 9, 42
notes = []
for i in range(N):
    s = random.uniform(0.38, 0.62)
    notes.append(dict(x=random.uniform(40, 1040), y0=random.uniform(-700, -200), v=random.uniform(1500, 2100),
                      r0=random.uniform(-40, 40), vr=random.uniform(-160, 160), s=s, sw=random.uniform(20, 60), ph=random.uniform(0, 6)))
for f in range(FR):
    t = f / 30
    cv = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    for n in notes:
        im = note.resize((int(560 * n["s"]), int(290 * n["s"])), Image.LANCZOS)
        flip = abs(math.cos(n["ph"] + t * 5))           # paper flutter
        im = im.resize((im.width, max(2, int(im.height * (0.35 + 0.65 * flip)))))
        im = im.rotate(n["r0"] + n["vr"] * t, expand=True, resample=Image.BICUBIC)
        x = n["x"] + n["sw"] * math.sin(n["ph"] + t * 4) - im.width / 2
        y = n["y0"] + n["v"] * t
        a = min(1, (FR - 1 - f) / 8)
        if a < 1: im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
        cv.alpha_composite(im, (int(x), int(y))) if -im.height < y < 1920 and -im.width < x < 1080 else None
    cv.save(f"money/f{f:02d}.png")
print("money frames", FR)
