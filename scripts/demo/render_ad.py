"""Turns the screencast frames and camera cues into a 30 fps 1080p video with smooth eased zooms."""
import bisect
import json
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).parent
SW, SH = 2880, 1620          # source frame size
OW, OH = 1920, 1080          # output size
FPS = 30
DUR_IN = 1.35                # zoom transition, seconds
PAD = 150

data = json.loads((HERE / "timeline.json").read_text())
frames = data["frames"]
files = sorted((HERE / "frames3").glob("*.jpg"))
cues = data["cues"]
t0 = next(c["t"] for c in cues if c["kind"] == "start")
t_end = next(c["t"] for c in cues if c["kind"] == "end") - t0
rel = [f - t0 for f in frames]


def full():
    return (SW / 2, SH / 2, SW)


def target(rect, zmax):
    if not rect:
        return full()
    x, y, w, h = rect["x"] - PAD, rect["y"] - PAD, rect["w"] + 2 * PAD, rect["h"] + 2 * PAD
    cw = max(w, h * 16 / 9, SW / zmax)
    cw = min(cw, SW)
    ch = cw * 9 / 16
    cx = min(max(x + w / 2, cw / 2), SW - cw / 2)
    cy = min(max(y + h / 2, ch / 2), SH - ch / 2)
    return (cx, cy, cw)


def ease(k):
    return 4 * k ** 3 if k < 0.5 else 1 - (-2 * k + 2) ** 3 / 2


keys = [(c["t"] - t0, target(c.get("rect"), c.get("zoom", 1.6))) for c in cues if c["kind"] == "cam"]


# Precompute piecewise segments: each key starts from wherever the camera is at that moment.
segs = []
cur = full()
for i, (kt, tgt) in enumerate(keys):
    segs.append((kt, cur, tgt))
    nxt = keys[i + 1][0] if i + 1 < len(keys) else 1e9
    if nxt - kt >= DUR_IN:
        cur = tgt
    else:
        k = ease((nxt - kt) / DUR_IN)
        cur = tuple(a + (b - a) * k if j < 2 else math.exp(math.log(a) + (math.log(b) - math.log(a)) * k) for j, (a, b) in enumerate(zip(cur, tgt)))


def cam(t):
    i = bisect.bisect_right([s[0] for s in segs], t) - 1
    if i < 0:
        return 0, 0, SW, SH
    kt, a, b = segs[i]
    k = ease(min(1.0, (t - kt) / DUR_IN))
    cx = a[0] + (b[0] - a[0]) * k
    cy = a[1] + (b[1] - a[1]) * k
    cw = math.exp(math.log(a[2]) + (math.log(b[2]) - math.log(a[2])) * k)
    if b[2] < SW - 1:  # slow push-in while holding on a highlight
        hold = max(0.0, t - kt - DUR_IN)
        cw *= 1 - 0.035 * min(1.0, hold / 4.0) * k
    ch = cw * 9 / 16
    cx = min(max(cx, cw / 2), SW - cw / 2)
    cy = min(max(cy, ch / 2), SH - ch / 2)
    return cx - cw / 2, cy - ch / 2, cw, ch


out = sys.argv[1] if len(sys.argv) > 1 else str(HERE / "ad3_video.mp4")
n_out = int(t_end * FPS)
ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}", "-r", str(FPS), "-i", "-",
                       "-vf", f"fade=t=in:st=0:d=0.5,fade=t=out:st={t_end - 1.2:.2f}:d=1.1,format=yuv420p",
                       "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
cache = (None, None)
for i in range(n_out):
    t = i / FPS
    j = max(0, bisect.bisect_right(rel, t) - 1)
    if cache[0] != j:
        cache = (j, Image.open(files[j]).convert("RGB"))
    x, y, w, h = cam(t)
    w = min(w, SW); h = min(h, SH); x = min(max(0.0, x), SW - w); y = min(max(0.0, y), SH - h)
    frame = cache[1].resize((OW, OH), Image.LANCZOS, box=(x, y, x + w, y + h))
    ff.stdin.write(frame.tobytes())
ff.stdin.close()
ff.wait()
print("wrote", out, n_out / FPS, "s")
