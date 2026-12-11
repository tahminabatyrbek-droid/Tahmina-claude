"""Light background blur: person mask (u2net_human_seg) per frame, temporally smoothed;
face/skin pixels are never filtered, only the background is softened."""
import subprocess, sys, numpy as np, cv2
from PIL import Image
from rembg import new_session
src, dst = sys.argv[1], sys.argv[2]
W, H = 1080, 1920
sess = new_session("u2net_human_seg")
dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-t", "59.7", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
                        "-i", src, "-map", "0:v", "-map", "1:a", "-t", "59.7", "-c:v", "libx264", "-preset", "medium", "-crf", "13",
                        "-pix_fmt", "yuv420p", "-c:a", "copy", dst], stdin=subprocess.PIPE)
ema = None; n = 0
while True:
    buf = dec.stdout.read(W * H * 3)
    if len(buf) < W * H * 3: break
    f = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
    small = Image.fromarray(cv2.resize(f, (360, 640), interpolation=cv2.INTER_AREA))
    m = np.asarray(sess.predict(small)[0], np.float32) / 255.0
    ema = m if ema is None else 0.6 * ema + 0.4 * m
    mk = cv2.dilate(ema, np.ones((5, 5), np.uint8))
    mk = cv2.GaussianBlur(mk, (0, 0), 2.5)
    mk = cv2.resize(mk, (W, H), interpolation=cv2.INTER_LINEAR)[..., None]
    lo = cv2.resize(f, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    lo = cv2.GaussianBlur(lo, (0, 0), 2.2)
    bg = cv2.resize(lo, (W, H), interpolation=cv2.INTER_LINEAR).astype(np.float32)
    out = f.astype(np.float32) * mk + bg * (1 - mk)
    enc.stdin.write(np.clip(out, 0, 255).astype(np.uint8).tobytes())
    n += 1
    if n % 150 == 0: print("frames", n, flush=True)
enc.stdin.close(); enc.wait(); print("done", n)
