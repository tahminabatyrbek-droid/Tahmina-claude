"""Synthesises an original, royalty-free soundtrack for the reel:
melodic deep-house beat (120 BPM) + whooshes on every cut + camera shutter.
Everything is generated here, so there are no copyright problems on IG/TikTok."""
import numpy as np
from scipy import signal
from scipy.io import wavfile
import timeline as T

SR = 48000
N = int(SR * T.END) + SR
rng = np.random.default_rng(2027)


def t_arr(dur):
    return np.arange(int(SR * dur)) / SR


def place(buf, x, at, gain=1.0):
    i = int(at * SR)
    if i >= len(buf):
        return
    j = min(len(buf), i + len(x))
    if x.ndim == 1 and buf.ndim == 2:
        x = np.stack([x, x], 1)
    buf[i:j] += x[: j - i] * gain


def lp(x, fc, order=2):
    b, a = signal.butter(order, min(fc, SR / 2 - 100) / (SR / 2), "low")
    return signal.lfilter(b, a, x, axis=0)


def hp(x, fc, order=2):
    b, a = signal.butter(order, fc / (SR / 2), "high")
    return signal.lfilter(b, a, x, axis=0)


def bp(x, lo, hi, order=2):
    b, a = signal.butter(order, [lo / (SR / 2), hi / (SR / 2)], "band")
    return signal.lfilter(b, a, x, axis=0)


def midi(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def reverb(x, secs=2.2, mix=0.25, seed=1):
    r = np.random.default_rng(seed)
    n = int(SR * secs)
    env = np.exp(-np.linspace(0, 7, n))
    ir = np.stack([r.standard_normal(n) * env, r.standard_normal(n) * env], 1)
    ir = lp(ir, 6000)
    ir /= np.sqrt((ir ** 2).sum(0))
    wet = np.stack([signal.fftconvolve(x[:, c], ir[:, c])[: len(x)] for c in range(2)], 1)
    return x * (1 - mix) + wet * mix * 1.6


# ---------------------------------------------------------------- instruments
def kick():
    t = t_arr(0.45)
    f = 45 + 110 * np.exp(-t * 32)
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t * 7.5)
    click = rng.standard_normal(len(t)) * np.exp(-t * 400) * 0.25
    return np.tanh((body + lp(click, 4000)) * 1.6)


def clap():
    t = t_arr(0.35)
    n = rng.standard_normal(len(t))
    env = np.zeros_like(t)
    for d in (0, 0.011, 0.022):
        env += (t >= d) * np.exp(-(t - d).clip(0) * 60)
    env += np.exp(-t * 14) * 0.35
    return bp(n * env, 900, 5500) * 0.8


def hat(open_=False):
    t = t_arr(0.25 if open_ else 0.06)
    n = rng.standard_normal(len(t))
    return hp(n, 7500, 4) * np.exp(-t * (18 if open_ else 90)) * 0.35


def saw_voice(freq, dur, detune=0.12, voices=5):
    t = t_arr(dur)
    out = np.zeros_like(t)
    for k in range(voices):
        d = (k - (voices - 1) / 2) * detune / voices
        f = freq * 2 ** (d / 12)
        ph = (t * f + rng.random()) % 1.0
        out += 2 * ph - 1
    return out / voices


def pad_chord(notes, dur, cutoff):
    x = sum(saw_voice(midi(n), dur) for n in notes) / len(notes)
    x = lp(x, cutoff, 2)
    t = t_arr(dur)
    env = np.minimum(1, t / 0.25) * np.minimum(1, (dur - t) / 0.3).clip(0, 1)
    return x * env


def pluck(freq, dur=0.45):
    t = t_arr(dur)
    x = (np.sin(2 * np.pi * freq * t) + 0.5 * np.sin(4 * np.pi * freq * t) * np.exp(-t * 18)
         + 0.25 * np.sin(6 * np.pi * freq * t) * np.exp(-t * 30))
    return x * np.exp(-t * 9) * np.minimum(1, t / 0.003)


def sub(freq, dur):
    t = t_arr(dur)
    x = np.sin(2 * np.pi * freq * t) + 0.15 * np.sin(4 * np.pi * freq * t)
    env = np.minimum(1, t / 0.01) * np.minimum(1, (dur - t) / 0.05).clip(0, 1)
    return x * env


def whoosh(dur=0.55, lo=300, hi=6000, rev=False):
    t = t_arr(dur)
    n = rng.standard_normal(len(t))
    # time-varying band-pass by sweeping a one-pole state-variable filter
    fc = lo * (hi / lo) ** (t / dur)
    if rev:
        fc = fc[::-1]
    y = np.zeros_like(n)
    low = band = 0.0
    q = 0.6
    for i in range(len(n)):
        f = 2 * np.sin(np.pi * fc[i] / SR)
        low += f * band
        high = n[i] - low - q * band
        band += f * high
        y[i] = band
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 2
    y = y * env
    return y / (np.abs(y).max() + 1e-9)


def shutter():
    """Two-stage mechanical camera shutter + tiny mirror slap."""
    out = np.zeros(int(SR * 0.35))
    for at, g, col in ((0.0, 1.0, 3200), (0.085, 0.75, 2400)):
        t = t_arr(0.06)
        n = rng.standard_normal(len(t)) * np.exp(-t * 140)
        tone = np.sin(2 * np.pi * col * t) * np.exp(-t * 90) * 0.6
        tone += np.sin(2 * np.pi * 820 * t) * np.exp(-t * 60) * 0.5
        s = bp(n, 1200, 9000) + tone
        i = int(at * SR)
        out[i:i + len(s)] += s * g
    return out / np.abs(out).max()


def riser(dur):
    t = t_arr(dur)
    n = rng.standard_normal(len(t))
    y = np.zeros_like(n)
    for k in range(8):
        a, b_ = int(len(t) * k / 8), int(len(t) * (k + 1) / 8)
        fc = 400 * (12000 / 400) ** ((k + 0.5) / 8)
        y[a:b_] = bp(n[a:b_], fc * 0.7, min(fc * 1.4, 20000))
    return y * (t / dur) ** 2 * 0.5


def impact():
    t = t_arr(2.2)
    f = 32 + 60 * np.exp(-t * 6)
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.2)
    n = lp(rng.standard_normal(len(t)), 1800) * np.exp(-t * 5) * 0.6
    return np.tanh((boom + n) * 1.4)


# ---------------------------------------------------------------- arrangement
drums = np.zeros((N, 2))
bass = np.zeros((N, 2))
music = np.zeros((N, 2))
fx = np.zeros((N, 2))

# Am9 – Fmaj7 – Cmaj7 – G6, one chord per bar (2 s)
CHORDS = [[57, 60, 64, 67, 71], [53, 57, 60, 64, 69], [48, 55, 59, 64, 67], [55, 59, 62, 64, 71]]
ROOTS = [33, 29, 36, 31]
ARP = [[69, 72, 76, 79, 76, 72, 71, 72], [65, 69, 72, 76, 72, 69, 67, 69],
       [67, 71, 72, 76, 72, 71, 67, 64], [67, 71, 74, 79, 74, 71, 69, 71]]
BAR = 4 * T.BEAT
n_bars = int(np.ceil(T.END / BAR))

for b in range(n_bars):
    t0 = b * BAR
    c = b % 4
    in_intro = t0 < T.DREAMS_START
    in_cta = t0 >= T.CTA_START
    cutoff = 900 + 1400 * min(1, t0 / T.DREAMS_START) if in_intro else 3200
    ch = pad_chord(CHORDS[c], BAR + 0.3, cutoff)
    place(music, ch, t0, 0.32)
    # arpeggio plucks (8ths)
    for k, n in enumerate(ARP[c]):
        tt = t0 + k * T.BEAT / 2
        p = pluck(midi(n + 12 * (not in_intro and not in_cta)))
        pan = 0.5 + 0.35 * np.sin(k)
        st = np.stack([p * (1 - pan), p * pan], 1)
        place(music, st, tt, 0.22 if not in_intro else 0.15)

    if not in_intro:
        for beat in range(4):
            tb = t0 + beat * T.BEAT
            if tb >= T.END - 0.6:
                break
            if in_cta and b == int(T.CTA_START / BAR):
                continue                    # breath after the drop-out
            place(drums, kick(), tb, 0.95)
            if beat in (1, 3):
                place(drums, clap(), tb, 0.45)
            place(drums, hat(open_=True), tb + T.BEAT / 2, 0.55)
            for s in (0.25, 0.75):
                place(drums, hat(), tb + s * T.BEAT, 0.35)
            # off-beat sub bass, house style
            place(bass, sub(midi(ROOTS[c] + 12), T.BEAT * 0.42), tb + T.BEAT / 2, 0.55)

# intro: soft ticks during the instruction text, riser into the drop
for i in range(int((T.DREAMS_START - T.INSTR_START) / (T.BEAT / 2))):
    place(drums, hat(), T.INSTR_START + i * T.BEAT / 2, 0.22)
place(fx, riser(T.DREAMS_START - T.INSTR_START - 0.4), T.INSTR_START + 0.2, 0.45)
place(fx, impact(), T.DREAMS_START, 0.75)
place(fx, impact(), T.CTA_START, 0.55)
# hook stingers: soft kick+pluck accents on the hook words
for tt in (0.15, 1.0, 1.75, 2.4):
    place(drums, kick() * 0.5, tt, 0.6)

# whooshes centred on each cut
for tc in T.cut_times():
    w = whoosh(0.55, 350, 7000)
    st = np.stack([w * 0.8, w], 1)
    place(fx, st, tc - 0.32, 0.30)

# camera shutter
place(fx, shutter(), T.SHUTTER_T, 0.85)
place(fx, shutter(), T.CTA_START + 0.05, 0.5)

# sidechain pump on music + bass from kicks (only where kicks play)
pump = np.ones(N)
kt = []
for b in range(n_bars):
    t0 = b * BAR
    if t0 < T.DREAMS_START or (T.CTA_START <= t0 < T.CTA_START + BAR):
        continue
    kt += [t0 + k * T.BEAT for k in range(4)]
tt = np.arange(N) / SR
for k in kt:
    i = int(k * SR)
    seg = np.arange(int(T.BEAT * SR))
    j = min(N, i + len(seg))
    pump[i:j] = np.minimum(pump[i:j], 1 - 0.6 * np.exp(-seg[: j - i] / SR * 9))

music = reverb(music, 2.5, 0.3, seed=3) * pump[:, None]
bass = lp(bass, 400) * pump[:, None]
drums = reverb(drums, 0.9, 0.08, seed=5)
fx = reverb(fx, 1.6, 0.18, seed=7)

mix = music * 0.9 + bass * 0.9 + drums * 0.85 + fx * 1.0
# master: gentle glue + soft clip, fade-in/out, trim
mix = mix[: int(SR * T.END)]
fade_in = np.minimum(1, tt[: len(mix)] / 0.05)
fade_out = np.clip((T.END - tt[: len(mix)]) / 1.4, 0, 1)
mix *= (fade_in * fade_out)[:, None]
mix = np.tanh(mix * 1.15)
mix /= np.abs(mix).max() / 0.92
wavfile.write("build/soundtrack.wav", SR, (mix * 32767).astype(np.int16))
print("audio ok", mix.shape[0] / SR, "s")
