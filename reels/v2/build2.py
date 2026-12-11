"""v2 Reels edit (light blue / white): blurred-background expert, B-roll (full + split-screen),
blue captions with key words, gentle stickers, money effect only on money phrases.
usage: python3 build2.py <srcdir>   (srcdir: video.mov, video_blur.mp4, p1.jpg, p2.jpg, p3.jpg)"""
import os, subprocess, sys
from captions2 import CAPTIONS, STICKERS, BADGES, BROLL, MONEY_RAIN, CASH_COUNT

SRC = sys.argv[1] if len(sys.argv) > 1 else "src"
ORIG, VIDEO = f"{SRC}/video.mov", f"{SRC}/video_blur.mp4"
IMG = {"p1": f"{SRC}/p1.jpg", "p2": f"{SRC}/p2.jpg", "p3": f"{SRC}/p3.jpg", "rev": "gfx/rev.png"}
OUT = "out"; os.makedirs(OUT, exist_ok=True)
W, H, FPS, END = 1080, 1920, 30, 59.60

SIL = [(2.121, 2.545), (10.649, 11.156), (14.062, 14.520), (15.641, 16.056), (17.600, 18.038),
       (19.380, 19.767), (22.653, 23.171), (27.962, 29.616), (33.364, 33.729), (36.298, 36.762),
       (47.719, 48.230), (48.959, 49.377), (54.651, 55.185)]
keep, cur = [], 0.0
for s, e in SIL:
    keep.append((cur, s + 0.12)); cur = e - 0.10
keep.append((cur, END))

def newt(t):
    acc = 0.0
    for a, b in keep:
        if t <= a: return acc
        if t <= b: return acc + (t - a)
        acc += b - a
    return acc

EMPH = [(14.0, 15.7), (44.2, 47.7), (52.5, 54.7)]
SPLITS = [24.66, 44.40, 51.05]
cuts = sorted({x for _, a, b, _ in BROLL for x in (a, b)} | set(SPLITS))
pieces = []
for a, b in keep:
    pts = [a] + [c for c in cuts if a < c < b] + [b]
    for x, y in zip(pts, pts[1:]):
        kind = ("v", None)
        for name, pa, pb, mode in BROLL:
            if pa <= x + 1e-6 and y <= pb + 1e-6: kind = (name, mode)
        if y - x < 0.05 and pieces and abs(pieces[-1][1] - x) < 1e-6:
            pieces[-1] = (pieces[-1][0], y, pieces[-1][2]); continue   # never drop time: merge slivers
        pieces.append((x, y, kind))

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: print(" ".join(cmd)); print(r.stderr[-3000:]); sys.exit(1)

def ease(tg, DP, tin=0.40, tout=0.35):
    u = f"max(0,min(1,min(({tg})/{tin},({DP:.3f}-({tg}))/{tout})))"
    return f"({u}*{u}*(3-2*{u}))"

ENC = ["-c:v", "libx264", "-preset", "medium", "-crf", "14", "-pix_fmt", "yuv420p", "-r", str(FPS)]
zoom_cycle = [1.0, 1.08, 1.0, 1.05, 1.0, 1.10]
lst, vi, cum = [], 0, 0.0
for i, (a, b, (kind, mode)) in enumerate(pieces):
    D = b - a
    nfr = round((cum + D) * FPS) - round(cum * FPS); cum += D
    ENCn = ENC + ["-frames:v", str(nfr)]
    out = f"{OUT}/piece_{i:02d}.mp4"; lst.append(out)
    if os.path.exists(out): continue
    if kind != "v":
        pa, pb = [(x, y) for n, x, y, _ in BROLL if n == kind][0]
        off, DP = newt(a) - newt(pa), newt(pb) - newt(pa)   # edited-time position inside the window
        tg = f"(t+{off:.3f})"
    if kind == "v":
        mid = (a + b) / 2
        z0 = 1.14 if any(ea <= mid <= eb for ea, eb in EMPH) else zoom_cycle[vi % len(zoom_cycle)]
        vi += 1
        z = f"({z0}+0.03*t/{D:.3f})"
        vf = (f"trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS,scale=w='trunc({W}*{z}/2)*2':h=-2:eval=frame,"
              f"crop={W}:{H}:x='(iw-{W})/2':y='(ih-{H})*0.42',setsar=1,tpad=stop_mode=clone:stop=4")
        run(["ffmpeg", "-y", "-v", "error", "-i", VIDEO, "-vf", vf, "-an", *ENCn, out])
    elif mode == "full":   # photo / graphic replaces the expert: Ken Burns + soft zoom-settle entrance
        z = f"(1.0+0.06*({tg}/{DP:.3f})+0.10*exp(-{tg}*8))" if kind == "rev" else f"(1.0+0.07*(1-{tg}/{DP:.3f})+0.12*exp(-{tg}*8))"
        vf = (f"scale=1188:2112:force_original_aspect_ratio=increase,crop=1188:2112,"
              f"scale=w='trunc({W}*{z}/2)*2':h=-2:eval=frame,crop={W}:{H}:x='(iw-{W})/2':y='(ih-{H})*0.5',setsar=1,fps={FPS}")
        run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-t", f"{D+0.3:.3f}", "-i", IMG[kind], "-vf", vf, *ENCn, out])
    elif mode == "split":  # graphic panel slides down on top, expert slides down and stays visible below
        E = ease(tg, DP)
        fc = (f"color=c=0xEAF6FF:s={W}x{H}:r={FPS}:d={D+0.3:.3f}[cv];"
              f"[0:v]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS[ex];"
              f"[1:v]scale=w='trunc({W}*(1.0+0.04*{tg}/{DP:.3f})/2)*2':h=-2:eval=frame,crop={W}:900:x='(iw-{W})/2':y=0,format=rgba[pn];"
              f"[cv][ex]overlay=x=0:y='480*{E}'[b1];[b1][pn]overlay=x=0:y='-900+900*{E}':shortest=1,setsar=1,tpad=stop_mode=clone:stop=4[v]")
        run(["ffmpeg", "-y", "-v", "error", "-i", VIDEO, "-loop", "1", "-t", f"{D+0.3:.3f}", "-i", f"gfx/{kind}_panel.png",
             "-filter_complex", fc, "-map", "[v]", "-an", *ENCn, out])
    else:  # card: product photo in a white-framed rounded card over the softly blurred, light-tinted expert
        cw, ch = 780, 1170
        fc = (f"[0:v]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS,scale={W}:{H},boxblur=18:2,eq=brightness=0.05:saturation=0.85,"
              f"drawbox=c=0xCDEBFF@0.38:t=fill[bg];"
              f"[1:v]scale={int(cw*1.10)}:-2,crop={cw}:{ch}:x='(iw-{cw})*(0.15+0.7*{tg}/{DP:.3f})':y='(ih-{ch})*0.5',format=rgba[c0];"
              f"[2:v]scale={cw}:{ch},format=gray[m0];[c0][m0]alphamerge[card];[3:v]format=rgba[fr];"
              f"[fr][card]overlay=12:12[cd];"
              f"[bg][cd]overlay=x=(W-w)/2:y='140+90*exp(-{tg}*6)':shortest=1,setsar=1,tpad=stop_mode=clone:stop=4[v]")
        run(["ffmpeg", "-y", "-v", "error", "-i", VIDEO, "-loop", "1", "-t", f"{D:.3f}", "-i", IMG["p2"],
             "-loop", "1", "-t", f"{D:.3f}", "-i", "../cardmask.png", "-loop", "1", "-t", f"{D:.3f}", "-i", "gfx/cardframe.png",
             "-filter_complex", fc, "-map", "[v]", "-an", *ENCn, out])
    print(f"piece {i:02d} {kind:5s} {a:6.2f}-{b:6.2f} ({D:.2f}s)")

with open(f"{OUT}/list.txt", "w") as f:
    f.writelines(f"file '{os.path.basename(p)}'\n" for p in lst)
run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", f"{OUT}/list.txt", "-c", "copy", f"{OUT}/base.mp4"])

# voice: untouched timbre (no pitch/voice change) — cleanup + loudness only
parts = [f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.006,afade=t=out:st={b-a-0.006:.3f}:d=0.006[a{i}]"
         for i, (a, b) in enumerate(keep)]
af = ";".join(parts) + ";" + "".join(f"[a{i}]" for i in range(len(keep))) + \
     f"concat=n={len(keep)}:v=0:a=1,aresample=48000,highpass=f=75,lowpass=f=15000,afftdn=nf=-32," \
     "equalizer=f=220:t=q:w=1.2:g=-2,equalizer=f=3200:t=q:w=1.0:g=2.5," \
     "acompressor=threshold=-26dB:ratio=3:attack=8:release=140:makeup=4,loudnorm=I=-15:TP=-1.5:LRA=7[voice]"
run(["ffmpeg", "-y", "-v", "error", "-i", ORIG, "-filter_complex", af, "-map", "[voice]", "-ac", "2", f"{OUT}/voice.wav"])
TOTAL = sum(b - a for a, b in keep)

# overlays
OV = [("img", "gfx/t0.png", 0.05, 2.24, 0, 0, 40)]
OV += [("img", f"caps/c{i}.png", sa, sb, 0, 0, 18) for i, (sa, sb, _) in enumerate(CAPTIONS)]
POS = {"L": (12, 560), "R": (748, 520)}
OV += [("seq", f"stk/s{i}_seq", sa, sb, *POS[side], 0) for i, (sa, sb, _, side) in enumerate(STICKERS)]
OV += [("seq", f"stk/b{i}_seq", sa, sb, 740, 10, 0) for i, (sa, sb, _) in enumerate(BADGES)]
OV += [("rain", "money", MONEY_RAIN, MONEY_RAIN + 1.40, 0, 0, 0)]
inputs, chains, last = ["-loop", "1", "-i", "grad2.png"], ["[0:v][1:v]overlay=0:0:shortest=1[g0]"], "[g0]"
for k, (kind, path, oa, ob, x, y, rise) in enumerate(OV):
    s = newt(oa); e = newt(ob) if kind != "rain" else s + 1.40
    d = e - s; idx = k + 2
    if kind == "img":
        inputs += ["-loop", "1", "-t", f"{d:.3f}", "-i", path]
        pre = f"[{idx}:v]format=rgba,fade=t=in:st=0:d={0.25 if rise > 30 else 0.12}:alpha=1,"
    else:
        inputs += ["-framerate", str(FPS), "-i", f"{path}/f%02d.png"]
        pre = f"[{idx}:v]format=rgba,tpad=stop_mode=clone:stop_duration={d:.3f},trim=duration={d:.3f}," if kind == "seq" else f"[{idx}:v]format=rgba,"
    chains.append(pre + f"fade=t=out:st={max(0, d - 0.14):.3f}:d=0.14:alpha=1,setpts=PTS+{s:.3f}/TB[tt{k}]")
    yexp = f"{y}+{rise}*max(0\\,1-(t-{s:.3f})/0.22)" if rise else str(y)
    chains.append(f"{last}[tt{k}]overlay=x={x}:y='{yexp}':enable='between(t,{s:.3f},{e:.3f})':eof_action=pass[o{k}]")
    last = f"[o{k}]"

# audio: voice first, light music ducked, soft whooshes, cash sounds only on money phrases
sfx = [("../audio/whoosh.wav", newt(pa) - 0.30, 0.16) for _, pa, _, _ in BROLL if pa > 0.5]
sfx += [("../audio/pop.wav", newt(st[0]), 0.15) for st in STICKERS] + [("../audio/pop.wav", newt(bd[0]), 0.15) for bd in BADGES]
sfx += [("audio/kaching.wav", newt(MONEY_RAIN) + 0.15, 0.20), ("audio/count.wav", newt(CASH_COUNT) + 0.05, 0.16)]
ai = len(OV) + 2
inputs += ["-i", f"{OUT}/voice.wav", "-i", "../audio/music.wav"]
for p, _, _ in sfx: inputs += ["-i", p]
a = [f"[{ai}:a]asplit=2[vo][key]",
     f"[{ai+1}:a]atrim=0:{TOTAL:.3f},volume=0.20,afade=t=out:st={TOTAL-2.5:.3f}:d=2.5[mraw]",
     "[mraw][key]sidechaincompress=threshold=0.03:ratio=6:attack=40:release=400:makeup=1[mus]"]
sl = []
for j, (_, t0, vol) in enumerate(sfx):
    ms = int(max(0, t0) * 1000)
    a.append(f"[{ai+2+j}:a]volume={vol},adelay={ms}|{ms}[x{j}]"); sl.append(f"[x{j}]")
a.append(f"[vo][mus]{''.join(sl)}amix=inputs={2+len(sl)}:normalize=0:duration=first,alimiter=limit=0.89[aout]")
run(["ffmpeg", "-y", "-v", "error", "-i", f"{OUT}/base.mp4", *inputs, "-filter_complex", ";".join(chains + a),
     "-map", last, "-map", "[aout]", "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-profile:v", "high",
     "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
     "-t", f"{TOTAL:.3f}", "reels_blue.mp4"])
print(f"done: {TOTAL:.2f}s")
