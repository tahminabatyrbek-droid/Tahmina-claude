"""Premium Reels edit: БАД нишасына таргет разбор.

Pipeline (ffmpeg):
  1. cut long pauses (keeps every spoken word, order unchanged)
  2. per-piece warm-beige grade + zoom-cut / slow push-in
  3. photos inserted on matching phrases (Ken Burns entrance, floating card)
  4. kinetic titles, synthesized music (ducked under voice), whoosh/impact SFX
"""
import json, os, subprocess, sys

SRC = sys.argv[1] if len(sys.argv) > 1 else "src"
VIDEO = f"{SRC}/video.mov"
P1, P2, P3 = f"{SRC}/p1.jpg", f"{SRC}/p2.jpg", f"{SRC}/p3.jpg"
OUT = "out"
os.makedirs(OUT, exist_ok=True)
W, H, FPS = 1080, 1920, 30
END = 59.60

# silences detected at -42 dB (start, end); keep 0.12 s before / 0.10 s after
SIL = [(2.121, 2.545), (10.649, 11.156), (14.062, 14.520), (15.641, 16.056), (17.600, 18.038),
       (19.380, 19.767), (22.653, 23.171), (27.962, 29.616), (33.364, 33.729), (36.298, 36.762),
       (47.719, 48.230), (48.959, 49.377), (54.651, 55.185)]
keep, cur = [], 0.0
for s, e in SIL:
    keep.append((cur, s + 0.12)); cur = e - 0.10
keep.append((cur, END))

def newt(t):
    """map an original timestamp to the edited timeline"""
    acc = 0.0
    for a, b in keep:
        if t <= a: return acc
        if t <= b: return acc + (t - a)
        acc += b - a
    return acc

# photo windows in original time (phrase they illustrate)
PHOTOS = [
    ("p1", 0.00, 2.24),    # «БАД нишасына таргет разбор» — hook
    ("p3", 31.12, 34.30),  # «Ішінде не бар, қандай компоненттер бар, сапасы қалай»
    ("p2", 38.30, 42.30),  # «Яғни клиент неге дәл осы өнімді, дәл сізден сатып алуы керек»
]
EMPH = [(14.0, 15.7), (44.2, 47.7), (52.5, 54.7)]  # punch-in moments

# split keep-intervals at photo boundaries -> pieces
SPLITS = [6.34, 24.66, 44.40, 51.05, 57.60]
cuts = sorted({x for _, a, b in PHOTOS for x in (a, b)} | set(SPLITS))
pieces = []
for a, b in keep:
    pts = [a] + [c for c in cuts if a < c < b] + [b]
    for x, y in zip(pts, pts[1:]):
        if y - x < 0.05: continue
        kind = "v"
        for name, pa, pb in PHOTOS:
            if pa <= x + 1e-6 and y <= pb + 1e-6: kind = name
        pieces.append((x, y, kind))

GRADE = "null"  # original colors, no grade

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: print(" ".join(cmd)); print(r.stderr[-3000:]); sys.exit(1)

ENC = ["-c:v", "libx264", "-preset", "medium", "-crf", "14", "-pix_fmt", "yuv420p", "-r", str(FPS)]
zoom_cycle = [1.0, 1.10, 1.0, 1.06, 1.0, 1.12]
lst = []
vi = 0
cum = 0.0
for i, (a, b, kind) in enumerate(pieces):
    D = b - a
    nfr = round((cum + D) * FPS) - round(cum * FPS)  # frame-exact so A/V never drifts
    cum += D
    ENCn = ENC + ["-frames:v", str(nfr)]
    out = f"{OUT}/piece_{i:02d}.mp4"
    lst.append(out)
    if os.path.exists(out):  # cached
        continue
    if kind == "v":
        mid = (a + b) / 2
        z0 = 1.16 if any(ea <= mid <= eb for ea, eb in EMPH) else zoom_cycle[vi % len(zoom_cycle)]
        vi += 1
        z = f"({z0}+0.035*t/{D:.3f})"
        vf = (f"trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS,"
              f"scale=w='trunc({W}*{z}/2)*2':h=-2:eval=frame,"
              f"crop={W}:{H}:x='(iw-{W})/2':y='(ih-{H})*0.42',{GRADE},setsar=1,tpad=stop_mode=clone:stop=4")
        run(["ffmpeg", "-y", "-v", "error", "-i", VIDEO, "-vf", vf, "-an", *ENCn, out])
    elif kind in ("p1", "p3"):
        img = P1 if kind == "p1" else P3
        pa, pb = [(x, y) for n, x, y in PHOTOS if n == kind][0]
        off, DP = a - pa, pb - pa   # keep the move continuous across pieces of one photo
        tg = f"(t+{off:.3f})"
        # Ken Burns with a quick zoom-settle entrance
        z = f"(1.0+0.07*(1-{tg}/{DP:.3f})+0.14*exp(-{tg}*7))"
        vf = (f"scale=1188:2112:force_original_aspect_ratio=increase,crop=1188:2112,"   # cover 9:16 with headroom
              f"scale=w='trunc({W}*{z}/2)*2':h=-2:eval=frame,"
              f"crop={W}:{H}:x='(iw-{W})/2':y='(ih-{H})*0.5',"
              f"{GRADE},setsar=1,fps={FPS}")
        run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-t", f"{D+0.3:.3f}", "-i", img,
             "-vf", vf, *ENCn, out])
    else:  # p2: floating rounded card over blurred, dimmed expert footage
        bg = (f"[0:v]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS,scale={W}:{H},"
              f"boxblur=26:2,eq=brightness=-0.10,{GRADE}[bg]")
        cw, ch = 780, 1170
        card = (f"[1:v]scale={int(cw*1.10)}:-2,crop={cw}:{ch}:x='(iw-{cw})*(0.15+0.7*t/{D:.3f})':y='(ih-{ch})*0.5',"
                f"format=rgba[c0];[2:v]scale={cw}:{ch},format=gray[m0];[c0][m0]alphamerge[card]")
        ov = (f"[bg][card]overlay=x=(W-w)/2:y='150+90*exp(-t*6)':shortest=1,{GRADE},setsar=1,tpad=stop_mode=clone:stop=4[v]")
        run(["ffmpeg", "-y", "-v", "error", "-i", VIDEO,
             "-loop", "1", "-t", f"{D:.3f}", "-i", P2,
             "-loop", "1", "-t", f"{D:.3f}", "-i", "cardmask.png",
             "-filter_complex", f"{bg};{card};{ov}", "-map", "[v]", "-an", *ENCn, out])
    print(f"piece {i:02d} {kind} {a:6.2f}-{b:6.2f} ({D:.2f}s)")

with open(f"{OUT}/list.txt", "w") as f:
    f.writelines(f"file '{os.path.basename(p)}'\n" for p in lst)
run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", f"{OUT}/list.txt", "-c", "copy", f"{OUT}/base.mp4"])

# ---- voice: same cuts, 6 ms micro-fades at joins, cleanup + loudness
parts = []
for i, (a, b) in enumerate(keep):
    d = b - a
    parts.append(f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.006,afade=t=out:st={d-0.006:.3f}:d=0.006[a{i}]")
af = ";".join(parts) + ";" + "".join(f"[a{i}]" for i in range(len(keep))) + \
     f"concat=n={len(keep)}:v=0:a=1,aresample=48000,highpass=f=75,lowpass=f=15000,afftdn=nf=-32," \
     "equalizer=f=220:t=q:w=1.2:g=-2,equalizer=f=3200:t=q:w=1.0:g=2.5," \
     "acompressor=threshold=-26dB:ratio=3:attack=8:release=140:makeup=4,loudnorm=I=-15:TP=-1.5:LRA=7[voice]"
run(["ffmpeg", "-y", "-v", "error", "-i", VIDEO, "-filter_complex", af, "-map", "[voice]", "-ac", "2", f"{OUT}/voice.wav"])

TOTAL = sum(b - a for a, b in keep)

# ---- overlays: intro title, captions with highlighted key words, pop stickers, section badges
from captions import CAPTIONS, STICKERS, BADGES
OV = [("img", "titles/t0.png", 0.05, 2.24, 0, 0, 46)]
OV += [("img", f"caps/c{i}.png", sa, sb, 0, 0, 22) for i, (sa, sb, _) in enumerate(CAPTIONS)]
POS = {"L": (12, 560), "R": (748, 520)}
OV += [("seq", f"stk/s{i}_seq", sa, sb, *POS[side], 0) for i, (sa, sb, _, side) in enumerate(STICKERS)]
OV += [("seq", f"stk/b{i}_seq", sa, sb, 380, 190, 0) for i, (sa, sb, _) in enumerate(BADGES)]
inputs, chains, last = ["-loop", "1", "-i", "grad.png"], ["[0:v][1:v]overlay=0:0:shortest=1[g0]"], "[g0]"
for k, (kind, path, oa, ob, x, y, rise) in enumerate(OV):
    s, e = newt(oa), newt(ob)
    d = e - s
    idx = k + 2
    if kind == "img":
        inputs += ["-loop", "1", "-t", f"{d:.3f}", "-i", path]
        fin = 0.28 if rise > 30 else 0.12
        pre = f"[{idx}:v]format=rgba,fade=t=in:st=0:d={fin}:alpha=1,"
    else:
        inputs += ["-framerate", str(FPS), "-i", f"{path}/f%02d.png"]
        pre = f"[{idx}:v]format=rgba,tpad=stop_mode=clone:stop_duration={d:.3f},trim=duration={d:.3f},"
    chains.append(pre + f"fade=t=out:st={max(0, d - 0.14):.3f}:d=0.14:alpha=1,setpts=PTS+{s:.3f}/TB[tt{k}]")
    yexp = f"{y}+{rise}*max(0\\,1-(t-{s:.3f})/0.22)" if rise else str(y)
    nxt = f"[o{k}]"
    chains.append(f"{last}[tt{k}]overlay=x={x}:y='{yexp}':enable='between(t,{s:.3f},{e:.3f})':eof_action=pass{nxt}")
    last = nxt

# ---- audio mix: music ducked by voice + SFX
sfx_w = [newt(x) for x in (2.24, 31.12, 34.30, 38.30, 42.30)]
sfx_i = [newt(x) for x in (0.05, 14.08, 52.52)]
sfx_p = [newt(st[0]) for st in STICKERS] + [newt(bd[0]) for bd in BADGES]
ai = len(OV) + 2
inputs += ["-i", f"{OUT}/voice.wav", "-i", "audio/music.wav"]
inputs += sum([["-i", "audio/whoosh.wav"] for _ in sfx_w], [])
inputs += sum([["-i", "audio/impact.wav"] for _ in sfx_i], [])
inputs += sum([["-i", "audio/pop.wav"] for _ in sfx_p], [])
v_idx, m_idx = ai, ai + 1
a = [f"[{v_idx}:a]asplit=2[vo][key]",
     f"[{m_idx}:a]atrim=0:{TOTAL:.3f},volume=0.24,afade=t=out:st={TOTAL-2.5:.3f}:d=2.5[mraw]",
     "[mraw][key]sidechaincompress=threshold=0.03:ratio=6:attack=40:release=400:makeup=1[mus]"]
sl = []
ii = m_idx + 1
for j, t0 in enumerate(sfx_w):
    ms = int(max(0, t0 - 0.32) * 1000)
    a.append(f"[{ii}:a]volume=0.22,adelay={ms}|{ms}[w{j}]"); sl.append(f"[w{j}]"); ii += 1
for j, t0 in enumerate(sfx_i):
    ms = int(t0 * 1000)
    a.append(f"[{ii}:a]volume=0.26,adelay={ms}|{ms}[i{j}]"); sl.append(f"[i{j}]"); ii += 1
for j, t0 in enumerate(sfx_p):
    ms = int(t0 * 1000)
    a.append(f"[{ii}:a]volume=0.20,adelay={ms}|{ms}[p{j}]"); sl.append(f"[p{j}]"); ii += 1
a.append(f"[vo][mus]{''.join(sl)}amix=inputs={2+len(sl)}:normalize=0:duration=first,alimiter=limit=0.89[aout]")

fc = ";".join(chains + a)
run(["ffmpeg", "-y", "-v", "error", "-i", f"{OUT}/base.mp4", *inputs, "-filter_complex", fc,
     "-map", last, "-map", "[aout]", "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-profile:v", "high",
     "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
     "-t", f"{TOTAL:.3f}", "reels_final.mp4"])
print(f"done: {TOTAL:.2f}s")
