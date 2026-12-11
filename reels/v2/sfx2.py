"""Synthesized SFX for v2: cash-register 'ka-ching' and banknote counting (soft, not aggressive)."""
import numpy as np, wave, os
SR = 48000
os.makedirs("audio", exist_ok=True)
rng = np.random.default_rng(3)
def save(name, x):
    x = x / (np.abs(x).max() + 1e-9) * 0.8
    s = (np.repeat(x[:, None], 2, 1) * 32767).astype(np.int16)
    with wave.open(f"audio/{name}", "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(s.tobytes())
def env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(1, t / a) * np.exp(-t / d)
# ka-ching: drawer clack + two bell strikes
n = int(1.4 * SR); x = np.zeros(n); t = np.arange(n) / SR
clk = rng.standard_normal(int(0.03 * SR)) * env(int(0.03 * SR), 0.001, 0.006)
x[:len(clk)] += 0.6 * clk
for st, amp in ((0.09, 1.0), (0.17, 0.8)):
    i = int(st * SR); tt = t[: n - i]
    bell = sum(a * np.sin(2 * np.pi * f * tt) * np.exp(-tt / d)
               for f, a, d in ((2093, 1, .45), (3136, .55, .30), (4186, .35, .22), (5274, .18, .14), (2637, .3, .35)))
    x[i:] += amp * bell * np.minimum(1, tt / 0.002)
save("kaching.wav", x)
# banknote counting: fast paper flicks
n = int(1.3 * SR); x = np.zeros(n)
for k in range(14):
    i = int((0.02 + k * 0.085 + rng.uniform(-.006, .006)) * SR)
    m = int(0.045 * SR)
    nz = rng.standard_normal(m)
    nz = np.convolve(nz, [1, -0.85], "same")          # brighter paper
    x[i:i + m] += nz * env(m, 0.002, 0.012) * (0.8 + 0.2 * rng.random()) * (1 - k / 22)
save("count.wav", x)
print("sfx ok")
