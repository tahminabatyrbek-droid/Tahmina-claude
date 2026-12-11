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

GRADE = ("eq=contrast=1.06:brightness=0.012:saturation=0.88:gamma=0.98,"
         "colorbalance=rs=0.06:gs=0.02:bs=-0.06:rm=0.05:gm=0.015:bm=-0.05:rh=0.03:gh=0.01:bh=-0.035,"
         "curves=master='0/0.03 0.5/0.5 1/0.97',vignette=PI/5.5")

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
              f"eq=saturation=0.86,{GRADE},setsar=1,fps={FPS}")
        run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-t", f"{D+0.3:.3f}", "-i", img,
             "-vf", vf, *ENCn, out])
    else:  # p2: floating rounded card over blurred, dimmed expert footage
        bg = (f"[0:v]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS,scale={W}:{H},"
              f"boxblur=26:2,eq=brightness=-0.10:saturation=0.75,{GRADE}[bg]")
        cw, ch = 840, 1260
        card = (f"[1:v]scale={int(cw*1.10)}:-2,crop={cw}:{ch}:x='(iw-{cw})*(0.15+0.7*t/{D:.3f})':y='(ih-{ch})*0.5',"
                f"format=rgba[c0];[2:v]scale={cw}:{ch},format=gray[m0];[c0][m0]alphamerge,eq=saturation=0.9[card]")
        ov = (f"[bg][card]overlay=x=(W-w)/2:y='150+120*exp(-t*6)':shortest=1,{GRADE},setsar=1,tpad=stop_mode=clone:stop=4[v]")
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

# ---- titles (original-time windows)
T = [("t0", 0.05, 2.24, 1550), ("t1", 4.95, 6.30, 0), ("t2", 14.02, 15.64, 0),
     ("t3", 15.70, 19.38, 0), ("t3b", 17.70, 19.38, 0), ("t4", 29.40, 34.30, 0),
     ("t5", 34.52, 36.30, 0), ("t6", 36.36, 38.30, 0), ("t7", 40.90, 42.30, 0),
     ("t8", 44.25, 47.72, 0), ("t9", 51.05, 52.52, 0), ("t10", 52.54, 54.66, 0),
     ("t11", 55.10, END, 0)]
inputs, chains, last = ["-loop", "1", "-i", "grad.png"], ["[0:v][1:v]overlay=0:0:shortest=1[g0]"], "[g0]"
for k, (tid, oa, ob, _) in enumerate(T):
    s, e = newt(oa), newt(ob)
    d = e - s
    inputs += ["-loop", "1", "-t", f"{d:.3f}", "-i", f"titles/{tid}.png"]
    idx = k + 2
    chains.append(f"[{idx}:v]format=rgba,fade=t=in:st=0:d=0.28:alpha=1,fade=t=out:st={max(0,d-0.22):.3f}:d=0.22:alpha=1,"
                  f"setpts=PTS+{s:.3f}/TB[tt{k}]")
    nxt = f"[o{k}]"
    chains.append(f"{last}[tt{k}]overlay=x=0:y='46*max(0\\,1-(t-{s:.3f})/0.32)':enable='between(t,{s:.3f},{e:.3f})':eof_action=pass{nxt}")
    last = nxt

# ---- audio mix: music ducked by voice + SFX
sfx_w = [newt(x) for x in (2.24, 31.12, 34.30, 38.30, 42.30, 15.70, 29.40, 36.36)]
sfx_i = [newt(x) for x in (0.05, 14.02, 44.25, 52.54)]
nT = len(T)
ai = nT + 2
inputs += ["-i", f"{OUT}/voice.wav", "-i", "audio/music.wav"]
inputs += sum([["-i", "audio/whoosh.wav"] for _ in sfx_w], [])
inputs += sum([["-i", "audio/impact.wav"] for _ in sfx_i], [])
v_idx, m_idx = ai, ai + 1
a = [f"[{v_idx}:a]asplit=2[vo][key]",
     f"[{m_idx}:a]atrim=0:{TOTAL:.3f},volume=0.24,afade=t=out:st={TOTAL-2.5:.3f}:d=2.5[mraw]",
     "[mraw][key]sidechaincompress=threshold=0.03:ratio=6:attack=40:release=400:makeup=1[mus]"]
sl = []
for j, t0 in enumerate(sfx_w):
    ii = m_idx + 1 + j
    a.append(f"[{ii}:a]volume=0.22,adelay={int(max(0,t0-0.32)*1000)}|{int(max(0,t0-0.32)*1000)}[w{j}]"); sl.append(f"[w{j}]")
for j, t0 in enumerate(sfx_i):
    ii = m_idx + 1 + len(sfx_w) + j
    a.append(f"[{ii}:a]volume=0.28,adelay={int(t0*1000)}|{int(t0*1000)}[i{j}]"); sl.append(f"[i{j}]")
a.append(f"[vo][mus]{''.join(sl)}amix=inputs={2+len(sl)}:normalize=0:duration=first,alimiter=limit=0.89[aout]")

fc = ";".join(chains + a)
run(["ffmpeg", "-y", "-v", "error", "-i", f"{OUT}/base.mp4", *inputs, "-filter_complex", fc,
     "-map", last, "-map", "[aout]", "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-profile:v", "high",
     "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
     "-t", f"{TOTAL:.3f}", "reels_final.mp4"])
print(f"done: {TOTAL:.2f}s")
