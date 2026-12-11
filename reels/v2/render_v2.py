"""Renders v2 overlays: captions, stickers, badges, intro title, B-roll graphics, banknote."""
import html, json, os, re, subprocess, sys
from PIL import Image
from captions2 import CAPTIONS, STICKERS, BADGES

SRC = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "src")
for d in ("caps", "stk", "gfx"): os.makedirs(d, exist_ok=True)
SKY, BLUE, NAVY = "#6FD3FF", "#1E88E5", "#0B2545"

def markup(t):
    t = html.escape(t)
    t = re.sub(r"\[\[(.+?)\]\]", r'<span class="k">\1</span>', t)
    t = re.sub(r"\$\$(.+?)\$\$", r'<span class="k m">\1</span>', t)
    t = re.sub(r"\{\{(.+?)\}\}", r'<span class="w">\1</span>', t)
    t = re.sub(r"~~(.+?)~~", r'<span class="st">\1</span>', t)
    return t

STAR = '<svg viewBox="0 0 24 24"><path d="M12 2.5l2.9 6.1 6.6.8-4.9 4.6 1.3 6.6L12 17.3l-5.9 3.3 1.3-6.6L2.5 9.4l6.6-.8z"/></svg>'
PERSON = ('<svg viewBox="0 0 100 100"><circle cx="50" cy="36" r="18" fill="#fff" opacity=".95"/>'
          '<path d="M16 96c2-22 16-34 34-34s32 12 34 34z" fill="#fff" opacity=".95"/></svg>')
stars = lambda n=5: "".join(f'<i class="star">{STAR}</i>' for _ in range(n))

CSS = f"""
*{{margin:0;padding:0;box-sizing:border-box}}html,body{{background:transparent}}
.f{{width:1080px;height:1920px;position:relative;display:none;overflow:hidden}}
.p{{width:1080px;height:860px;position:relative;display:none;overflow:hidden}}
.cap{{position:absolute;left:60px;right:60px;top:1480px;text-align:center;font-family:Montserrat;font-weight:800;font-size:60px;
 line-height:1.62;color:#fff;text-shadow:0 2px 6px rgba(11,37,69,.5)}}
.bx{{background:rgba(11,37,69,.66);padding:4px 24px 8px;border-radius:24px;-webkit-box-decoration-break:clone;box-decoration-break:clone}}
.k{{color:{SKY};font-size:78px;font-weight:900;letter-spacing:-.01em}}
.k.m{{color:#fff;text-shadow:0 0 18px rgba(111,211,255,.95),0 0 4px {BLUE},0 4px 14px rgba(11,37,69,.6)}}
.w{{display:inline-block;background:{BLUE};color:#fff;padding:0 22px 6px;margin:4px 2px;border-radius:18px;font-size:70px;
 text-shadow:none;box-shadow:0 10px 26px rgba(11,37,69,.35)}}
.st{{position:relative;display:inline-block;color:{SKY}}}
.st::after{{content:"";position:absolute;left:-8px;right:-8px;top:52%;height:9px;border-radius:6px;background:#fff;transform:rotate(-3deg);box-shadow:0 2px 8px rgba(11,37,69,.6)}}
.s{{width:320px;height:320px;position:relative;display:none}}
.em{{position:absolute;left:60px;top:60px;width:200px;height:200px;border-radius:50%;background:#fff;display:flex;align-items:center;justify-content:center;
 font-family:'Noto Color Emoji';font-size:112px;line-height:1;box-shadow:0 16px 36px rgba(11,37,69,.30);border:7px solid {SKY}}}
.bd{{position:absolute;left:50px;top:90px;width:220px;height:140px;border-radius:36px;background:#fff;display:flex;align-items:center;justify-content:center;
 font-family:Montserrat;font-weight:900;font-size:96px;color:{BLUE};box-shadow:0 16px 36px rgba(11,37,69,.28);border:6px solid {SKY}}}
/* graphics */
.bgl{{position:absolute;inset:0;background:radial-gradient(900px 700px at 80% 10%,#fff 0,rgba(255,255,255,0) 60%),linear-gradient(160deg,#EAF7FF,#CDEBFF 60%,#B5E2FF)}}
.dot{{position:absolute;border-radius:50%;background:{SKY};opacity:.25}}
.phone{{position:absolute;background:#fff;border-radius:54px;padding:18px;box-shadow:0 30px 70px rgba(11,37,69,.22)}}
.scr{{width:100%;height:100%;border-radius:38px;overflow:hidden;position:relative;background:#F3FAFF}}
.post{{background:#fff;margin:0 0 14px;padding:14px 0 10px}}
.post .hd{{display:flex;align-items:center;gap:12px;padding:0 16px 10px}}
.av{{width:44px;height:44px;border-radius:50%;background:linear-gradient(135deg,{SKY},{BLUE})}}
.ln{{height:12px;border-radius:6px;background:#D6E6F2}}
.post img{{width:100%;height:250px;object-fit:cover;display:block}}
.post .ic{{display:flex;gap:16px;padding:10px 16px 0}}
.post .ic i{{width:30px;height:30px;border-radius:50%;border:4px solid {NAVY};opacity:.75}}
.chip{{position:absolute;font-family:Montserrat;font-weight:900;color:#fff;background:{BLUE};border-radius:999px;padding:14px 34px;box-shadow:0 18px 40px rgba(30,136,229,.35)}}
.card{{position:absolute;left:110px;width:860px;background:#fff;border-radius:40px;padding:34px 40px;display:flex;gap:28px;align-items:flex-start;
 box-shadow:0 24px 60px rgba(11,37,69,.16)}}
.card .av{{width:110px;height:110px;flex:none}}
.star{{display:inline-block;width:44px;height:44px;margin-right:4px}}.star svg{{width:100%;height:100%;fill:{SKY}}}
.rec{{position:absolute;top:34px;left:34px;display:flex;align-items:center;gap:12px;font-family:Montserrat;font-weight:800;font-size:30px;color:#fff}}
.rec b{{width:24px;height:24px;border-radius:50%;background:#FF4D5E}}
.play{{position:absolute;left:50%;top:50%;width:150px;height:150px;margin:-75px 0 0 -75px;border-radius:50%;background:rgba(255,255,255,.9);
 display:flex;align-items:center;justify-content:center;box-shadow:0 18px 40px rgba(11,37,69,.25)}}
.play::after{{content:"";border-left:54px solid {BLUE};border-top:34px solid transparent;border-bottom:34px solid transparent;margin-left:12px}}
.bubble{{position:absolute;background:#fff;border-radius:34px 34px 34px 8px;padding:26px 30px;box-shadow:0 20px 44px rgba(11,37,69,.16)}}
.lbl{{position:absolute;background:#fff;border-radius:36px;padding:44px 48px;box-shadow:0 26px 60px rgba(11,37,69,.18)}}
.row{{display:flex;align-items:center;gap:22px;margin-top:30px}}
.ck{{width:50px;height:50px;border-radius:50%;background:{SKY};display:flex;align-items:center;justify-content:center;flex:none}}
.ck::after{{content:"";width:20px;height:11px;border-left:6px solid #fff;border-bottom:6px solid #fff;transform:rotate(-45deg) translate(2px,-2px)}}
.mag{{position:absolute;width:250px;height:250px;border-radius:50%;border:22px solid {BLUE};background:rgba(111,211,255,.18);box-shadow:0 20px 50px rgba(11,37,69,.25)}}
.mag::after{{content:"";position:absolute;width:44px;height:150px;background:{BLUE};border-radius:22px;left:200px;top:180px;transform:rotate(-45deg)}}
.ttl{{position:absolute;left:0;right:0;top:1180px;text-align:center;font-family:Montserrat;color:#fff;text-shadow:0 4px 24px rgba(11,37,69,.6)}}
.ttl .a{{font-weight:800;font-size:58px;letter-spacing:.14em}}
.ttl .b{{font-weight:900;font-size:150px;line-height:1.0;margin-top:8px}}
.ttl .b span{{color:{SKY}}}
.ttl .u{{width:180px;height:10px;border-radius:6px;background:{SKY};margin:26px auto 0}}
.note{{width:520px;height:250px;border-radius:26px;background:linear-gradient(135deg,#E9FBFF,#A9E6FF 55%,#6FD3FF);border:8px solid #fff;
 position:relative;box-shadow:0 18px 40px rgba(11,37,69,.28)}}
.note .c{{position:absolute;left:50%;top:50%;width:140px;height:140px;margin:-70px;border-radius:50%;border:10px solid #fff;background:{BLUE};
 color:#fff;font-family:Montserrat;font-weight:900;font-size:86px;display:flex;align-items:center;justify-content:center}}
.note .e{{position:absolute;width:70px;height:70px;border-radius:50%;border:6px solid rgba(255,255,255,.9)}}
"""
def bg(): return '<div class="bgl"></div><div class="dot" style="width:260px;height:260px;left:-80px;top:520px"></div><div class="dot" style="width:150px;height:150px;right:60px;top:60px"></div>'
def post():
    return (f'<div class="post"><div class="hd"><div class="av"></div><div><div class="ln" style="width:150px"></div>'
            f'<div class="ln" style="width:90px;margin-top:8px;opacity:.6"></div></div></div>'
            f'<img src="file://{SRC}/p1.jpg"><div class="ic"><i></i><i></i><i></i></div></div>')

G = {}
G["feed"] = (f'<div class="p" id="g_feed">{bg()}'
             f'<div class="phone" style="left:330px;top:60px;width:420px;height:860px;transform:rotate(-3deg)"><div class="scr">{post()*4}</div></div>'
             f'<div class="phone" style="left:60px;top:150px;width:300px;height:620px;opacity:.55;transform:rotate(-9deg)"><div class="scr">{post()*4}</div></div>'
             f'<div class="phone" style="left:730px;top:150px;width:300px;height:620px;opacity:.55;transform:rotate(7deg)"><div class="scr">{post()*4}</div></div>'
             f'<div class="chip" style="right:70px;top:640px;font-size:64px">×100</div></div>')
def review(top, w1, w2):
    return (f'<div class="card" style="top:{top}px"><div class="av"></div><div style="flex:1"><div style="white-space:nowrap">{stars()}</div>'
            f'<div class="ln" style="width:{w1}px;height:20px;margin-top:22px"></div><div class="ln" style="width:{w2}px;height:20px;margin-top:14px"></div>'
            f'<div class="ln" style="width:{w2-120}px;height:20px;margin-top:14px"></div></div></div>')
G["rev"] = (f'<div class="f" id="g_rev">{bg()}{review(330, 560, 500)}'
            f'<div style="position:absolute;inset:0;transform:rotate(-2deg)">{review(640, 520, 540)}</div>{review(950, 580, 460)}'
            f'<div class="chip" style="left:110px;top:200px;font-size:52px">★ 5.0</div></div>')
G["vrev"] = (f'<div class="p" id="g_vrev">{bg()}'
             f'<div class="phone" style="left:340px;top:40px;width:400px;height:880px"><div class="scr" style="background:linear-gradient(170deg,{SKY},{BLUE})">'
             f'<div style="position:absolute;left:70px;top:190px;width:230px;height:230px">{PERSON}</div>'
             f'<div class="rec"><b></b>REC 00:15</div><div class="play" style="top:62%"></div></div></div>'
             f'<div class="bubble" style="left:20px;top:170px;width:330px;padding:22px 20px"><div style="white-space:nowrap">{stars(5)}</div><div class="ln" style="width:180px;margin-top:16px"></div></div>'
             f'<div class="bubble" style="left:770px;top:420px;width:250px;border-radius:34px 34px 8px 34px"><div class="ln" style="width:180px"></div>'
             f'<div class="ln" style="width:120px;margin-top:12px"></div><div style="font-family:Noto Color Emoji;font-size:54px;margin-top:10px">❤️</div></div></div>')
G["label"] = (f'<div class="p" id="g_label">{bg()}'
              f'<div class="lbl" style="left:120px;top:90px;width:620px"><div style="font-family:Montserrat;font-weight:900;font-size:58px;color:{NAVY};letter-spacing:.06em">ҚҰРАМЫ</div>'
              + "".join(f'<div class="row"><div class="ck"></div><div class="ln" style="width:{w}px;height:22px"></div></div>' for w in (380, 300, 420, 260, 340))
              + '</div><div class="mag" style="left:690px;top:200px"></div></div>')
G["cmt"] = (f'<div class="p" id="g_cmt">{bg()}'
            f'<div class="bubble" style="left:90px;top:110px;width:600px;display:flex;gap:22px;align-items:center"><div class="av" style="width:80px;height:80px"></div>'
            f'<div><div class="ln" style="width:300px;height:18px"></div><div class="ln" style="width:220px;height:18px;margin-top:12px"></div></div></div>'
            f'<div class="bubble" style="left:330px;top:330px;width:640px;display:flex;gap:22px;align-items:center;border-radius:34px 34px 8px 34px"><div class="av" style="width:80px;height:80px"></div>'
            f'<div><div class="ln" style="width:340px;height:18px"></div><div class="ln" style="width:200px;height:18px;margin-top:12px"></div></div>'
            f'<div style="font-family:Noto Color Emoji;font-size:50px">❤️</div></div>'
            f'<div style="position:absolute;left:90px;right:90px;top:590px;height:120px;border-radius:60px;background:#fff;border:5px solid {SKY};display:flex;align-items:center;'
            f'padding:0 44px;font-family:Montserrat;font-weight:700;font-size:44px;color:#7A93A8;box-shadow:0 20px 44px rgba(11,37,69,.14)">Нишаңызды жазыңыз…'
            f'<div style="margin-left:auto;width:76px;height:76px;border-radius:50%;background:{BLUE};display:flex;align-items:center;justify-content:center;'
            f'font-family:Noto Color Emoji;font-size:40px">💬</div></div></div>')
TITLE = ('<div class="f" id="t0"><div class="ttl"><div class="a">БАД НИШАСЫНА</div><div class="b">Таргет<br><span>разбор</span></div><div class="u"></div></div></div>')
NOTE = '<div class="s" id="note" style="width:560px;height:290px"><div class="note" style="margin:20px"><div class="c">₸</div>' \
       '<div class="e" style="left:30px;top:30px"></div><div class="e" style="right:30px;bottom:30px"></div></div></div>'

caps = "".join(f'<div class="f" id="c{i}"><div class="cap"><span class="bx">{markup(t)}</span></div></div>' for i, (_, _, t) in enumerate(CAPTIONS))
rot = [-7, 6, -5, 8, -6, 5]
stks = "".join(f'<div class="s" id="s{i}"><div class="em" style="transform:rotate({rot[i % len(rot)]}deg)">{e}</div></div>' for i, (_, _, e, _) in enumerate(STICKERS))
bdgs = "".join(f'<div class="s" id="b{i}"><div class="bd" style="transform:rotate({-4 if i % 2 == 0 else 4}deg)">{n}</div></div>' for i, (_, _, n) in enumerate(BADGES))
page = ('<!DOCTYPE html><html><head><meta charset="utf-8"><link rel="stylesheet" href="../../carousel/fonts/fonts.css">'
        f'<style>{CSS}</style></head><body>{caps}{stks}{bdgs}{"".join(G.values())}{TITLE}{NOTE}</body></html>')
open("overlays2.html", "w").write(page)

jobs = [{"id": f"c{i}", "w": 1080, "h": 1920, "out": f"caps/c{i}.png", "t": 1} for i in range(len(CAPTIONS))]
jobs += [{"id": f"s{i}", "w": 320, "h": 320, "out": f"stk/s{i}.png", "t": 1} for i in range(len(STICKERS))]
jobs += [{"id": f"b{i}", "w": 320, "h": 320, "out": f"stk/b{i}.png", "t": 1} for i in range(len(BADGES))]
jobs += [{"id": "g_" + k, "w": 1080, "h": 1920 if k == "rev" else 860, "out": f"gfx/{k}.png", "t": 0} for k in G]
jobs += [{"id": "t0", "w": 1080, "h": 1920, "out": "gfx/t0.png", "t": 1}, {"id": "note", "w": 560, "h": 290, "out": "gfx/note.png", "t": 1}]
json.dump(jobs, open("jobs2.json", "w"))
open("render2.js", "w").write("""
const {chromium}=require('playwright');const jobs=require(process.cwd()+'/jobs2.json');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:1920}});
await p.goto('file://'+process.cwd()+'/overlays2.html');await p.evaluate(()=>document.fonts.ready);
for(const j of jobs){await p.setViewportSize({width:j.w,height:j.h});
 await p.evaluate(id=>{document.querySelectorAll('.f,.s,.p').forEach(e=>e.style.display=e.id===id?'block':'none')},j.id);
 await p.waitForTimeout(60);await p.screenshot({path:j.out,omitBackground:!!j.t});}
await b.close();})();""")
subprocess.run(["node", "render2.js"], check=True)

# pop sequences (overshoot then settle, constant canvas)
curve = [0.3, 0.6, 0.88, 1.06, 1.09, 1.04, 1.0]
for f in sorted(os.listdir("stk")):
    if not f.endswith(".png"): continue
    base = Image.open(f"stk/{f}").convert("RGBA")
    d = f"stk/{f[:-4]}_seq"; os.makedirs(d, exist_ok=True)
    for k, sc in enumerate(curve):
        cv = Image.new("RGBA", (320, 320), (0, 0, 0, 0))
        im = base.resize((max(1, int(320 * sc)),) * 2, Image.LANCZOS)
        if sc > 1:
            c = (im.width - 320) // 2; cv.alpha_composite(im.crop((c, c, c + 320, c + 320)))
        else:
            o = (320 - im.width) // 2; cv.alpha_composite(im, (o, o))
        if k < 2: cv.putalpha(cv.getchannel("A").point(lambda v: int(v * (0.5 + 0.25 * k))))
        cv.save(f"{d}/f{k:02d}.png")
print("ok", len(jobs))
