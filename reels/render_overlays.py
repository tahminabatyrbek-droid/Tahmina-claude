"""Renders caption PNGs (full frame) and pop-animated sticker frame sequences."""
import html, json, os, re, subprocess
from PIL import Image
from captions import CAPTIONS, STICKERS, BADGES

os.makedirs("caps", exist_ok=True)
os.makedirs("stk", exist_ok=True)

def markup(t):
    t = html.escape(t)
    t = re.sub(r"\[\[(.+?)\]\]", r'<span class="hl">\1</span>', t)
    t = re.sub(r"\{\{(.+?)\}\}", r'<span class="hl red">\1</span>', t)
    t = re.sub(r"~~(.+?)~~", r'<span class="st">\1</span>', t)
    return t

CSS = """
*{margin:0;padding:0;box-sizing:border-box}html,body{background:transparent}
.f{width:1080px;height:1920px;position:relative;display:none}
.cap{position:absolute;left:50px;right:50px;top:1450px;text-align:center;font-family:Montserrat;font-weight:800;font-size:66px;
 line-height:1.32;color:#fff;letter-spacing:-.005em;
 text-shadow:0 0 2px #000,0 3px 0 rgba(0,0,0,.55),0 6px 22px rgba(0,0,0,.55)}
.hl{display:inline-block;background:#FFD24D;color:#17110A;padding:0 18px 4px;margin:4px 2px;border-radius:16px;transform:rotate(-2.2deg);
 text-shadow:none;box-shadow:0 10px 26px rgba(0,0,0,.38)}
.hl.red{background:#FF5146;color:#fff;transform:rotate(2deg)}
.st{position:relative;display:inline-block;color:#FFD24D}
.st::after{content:"";position:absolute;left:-8px;right:-8px;top:50%;height:10px;border-radius:6px;background:#FF5146;transform:rotate(-4deg);box-shadow:0 3px 10px rgba(0,0,0,.4)}
.s{width:320px;height:320px;position:relative;display:none}
.em{position:absolute;left:50px;top:50px;width:220px;height:220px;border-radius:50%;background:#fff;display:flex;align-items:center;justify-content:center;
 font-family:'Noto Color Emoji';font-size:128px;line-height:1;box-shadow:0 18px 40px rgba(0,0,0,.35);border:6px solid #FFD24D}
.bd{position:absolute;left:40px;top:80px;width:240px;height:160px;border-radius:40px;background:#FFD24D;display:flex;align-items:center;justify-content:center;
 font-family:Oswald;font-weight:700;font-size:118px;color:#17110A;box-shadow:0 18px 40px rgba(0,0,0,.35)}
"""
rot = [-8, 7, -5, 9, -7, 6, -9, 5]
caps = "".join(f'<div class="f" id="c{i}"><div class="cap">{markup(t)}</div></div>' for i, (_, _, t) in enumerate(CAPTIONS))
stks = "".join(f'<div class="s" id="s{i}"><div class="em" style="transform:rotate({rot[i % len(rot)]}deg)">{e}</div></div>'
               for i, (_, _, e, _) in enumerate(STICKERS))
bdgs = "".join(f'<div class="s" id="b{i}"><div class="bd" style="transform:rotate({-6 if i % 2 == 0 else 5}deg)">{n}</div></div>'
               for i, (_, _, n) in enumerate(BADGES))
page = f'<!DOCTYPE html><html><head><meta charset="utf-8"><link rel="stylesheet" href="../carousel/fonts/fonts.css">' \
       f'<link rel="stylesheet" href="../case/fonts/fonts.css"><style>{CSS}</style></head><body>{caps}{stks}{bdgs}</body></html>'
open("overlays.html", "w").write(page)

jobs = [{"id": f"c{i}", "w": 1080, "h": 1920, "out": f"caps/c{i}.png"} for i in range(len(CAPTIONS))]
jobs += [{"id": f"s{i}", "w": 320, "h": 320, "out": f"stk/s{i}.png"} for i in range(len(STICKERS))]
jobs += [{"id": f"b{i}", "w": 320, "h": 320, "out": f"stk/b{i}.png"} for i in range(len(BADGES))]
json.dump(jobs, open("overlay_jobs.json", "w"))
js = """
const {chromium}=require('playwright');const jobs=require(process.cwd()+'/overlay_jobs.json');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:1920}});
await p.goto('file://'+process.cwd()+'/overlays.html');await p.evaluate(()=>document.fonts.ready);
for(const j of jobs){await p.setViewportSize({width:j.w,height:j.h});
 await p.evaluate(id=>{document.querySelectorAll('.f,.s').forEach(e=>e.style.display=e.id===id?'block':'none')},j.id);
 await p.waitForTimeout(40);await p.screenshot({path:j.out,omitBackground:true});}
await b.close();})();"""
open("render_overlays.js", "w").write(js)
subprocess.run(["node", "render_overlays.js"], check=True)

# pop animation frames for stickers/badges: overshoot then settle (constant canvas size)
curve = [0.25, 0.55, 0.85, 1.12, 1.18, 1.10, 1.03, 0.98, 1.0]
for f in sorted(os.listdir("stk")):
    if not f.endswith(".png") or "_" in f: continue
    base = Image.open(f"stk/{f}").convert("RGBA")
    d = f"stk/{f[:-4]}_seq"; os.makedirs(d, exist_ok=True)
    for k, sc in enumerate(curve):
        canvas = Image.new("RGBA", (320, 320), (0, 0, 0, 0))
        im = base.resize((max(1, int(320 * sc)),) * 2, Image.LANCZOS)
        if sc > 1:
            c = (im.width - 320) // 2; im = im.crop((c, c, c + 320, c + 320))
            canvas.alpha_composite(im)
        else:
            o = (320 - im.width) // 2; canvas.alpha_composite(im, (o, o))
        if k < 2:
            a = canvas.getchannel("A").point(lambda v: int(v * (0.5 + 0.25 * k))); canvas.putalpha(a)
        canvas.save(f"{d}/f{k:02d}.png")
print("overlays:", len(CAPTIONS), "captions,", len(STICKERS), "stickers,", len(BADGES), "badges")
