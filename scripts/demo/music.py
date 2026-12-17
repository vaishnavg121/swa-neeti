"""Original ambient score for the overview video: warm pads, a soft bell arpeggio, sub bass,
a simple stereo reverb, and gentle sound cues (whoosh, pop, click, title swell) at the recorded times."""
import json
import sys
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
SR = 48000
rng = np.random.default_rng(7)

data = json.loads((HERE / "timeline.json").read_text())
cues = data["cues"]
t0 = next(c["t"] for c in cues if c["kind"] == "start")
DUR = next(c["t"] for c in cues if c["kind"] == "end") - t0 + 0.5
N = int(DUR * SR)
t = np.arange(N) / SR


def midi(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def onepole(x, cutoff):
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    # vectorised enough for our length: process in python loop over chunks via lfilter-like recurrence
    for i in range(len(x)):
        acc = (1 - a) * x[i] + a * acc
        y[i] = acc
    return y


def env(n, attack, release):
    e = np.ones(n)
    a = min(int(attack * SR), n // 2); r = min(int(release * SR), n // 2)
    e[:a] = np.linspace(0, 1, a) ** 2
    e[-r:] *= np.linspace(1, 0, r) ** 2
    return e


# Chords: Dmaj9 - Bm9 - Gmaj9 - Asus2 (warm, hopeful), 4 seconds each
chords = [[50, 57, 62, 64, 66, 69], [47, 54, 59, 61, 62, 66], [43, 50, 55, 57, 59, 62], [45, 52, 57, 59, 64, 69]]
bar = 4.0
L = np.zeros(N); R = np.zeros(N)

# pads
ci = 0
start = 0.0
while start < DUR:
    ch = chords[ci % 4]
    s = int(start * SR); n = min(int((bar + 1.6) * SR), N - s)
    if n <= 0:
        break
    tt = np.arange(n) / SR
    e = env(n, 1.4, 1.8)
    for k, note in enumerate(ch):
        f = midi(note + 12 if k >= 3 else note)
        for det, pan in ((-0.12, 0.25), (0.12, 0.75)):
            ph = rng.uniform(0, 2 * np.pi)
            v = np.sin(2 * np.pi * f * (1 + det / 100) * tt + ph) + 0.18 * np.sin(2 * np.pi * 2 * f * tt + ph)
            v *= e * (0.05 if k < 3 else 0.032)
            L[s:s + n] += v * (1 - pan); R[s:s + n] += v * pan
    # sub bass
    fb = midi(ch[0] - 12)
    v = np.sin(2 * np.pi * fb * tt) * e * 0.07
    L[s:s + n] += v; R[s:s + n] += v
    start += bar; ci += 1

# bell arpeggio (eighths at 75 bpm feel), sparse and soft, starting after the hook
step = 0.4
pattern = [0, 2, 4, 5, 4, 2, 3, 5]
ti, k = 2.0, 0
while ti < DUR - 2:
    ch = chords[int(ti // bar) % 4]
    note = ch[2 + pattern[k % 8] % 4] + 12
    if rng.random() < 0.82:
        s = int(ti * SR); n = min(int(1.6 * SR), N - s)
        tt = np.arange(n) / SR
        f = midi(note)
        v = (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2.01 * f * tt) * np.exp(-tt * 6)) * np.exp(-tt * 3.2)
        v *= 0.028 * (0.8 + 0.4 * rng.random())
        pan = 0.3 + 0.4 * rng.random()
        L[s:s + n] += v * (1 - pan); R[s:s + n] += v * pan
    ti += step; k += 1

def band(x, lo, hi):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= np.exp(-0.5 * (np.log(np.maximum(f, 1) / np.sqrt(lo * hi)) / (np.log(hi / lo) / 2)) ** 2)
    return np.fft.irfft(X, len(x))


# soft noise air bed
air = band(rng.standard_normal(N), 200, 1800)
air *= 0.0025 / air.std()
L += air; R += np.roll(air, 977)


def reverb(x, seed):
    out = np.zeros_like(x)
    for d, g in ((1557, .78), (1617, .76), (1491, .77), (1422, .75), (1277, .74), (1356, .73)):
        d = int(d * SR / 44100 * (1 + 0.01 * seed))
        y = x.copy()
        for i in range(d, len(y), d):
            seg = y[i - d:min(i, len(y) - d)]
            y[i:i + len(seg)] += g * seg
        out += y
    return out / 6


mus_L = 0.55 * L + 0.45 * reverb(L, 0)
mus_R = 0.55 * R + 0.45 * reverb(R, 1)
# gentle master fade
fade = np.ones(N)
fi, fo = int(2.0 * SR), int(3.0 * SR)
fade[:fi] = np.linspace(0, 1, fi) ** 2
fade[-fo:] = np.linspace(1, 0, fo) ** 1.5
mus_L *= fade; mus_R *= fade

# sound cues
sfx = np.zeros(N)


def place(sig, at, gain):
    s = int(at * SR)
    if s < 0 or s >= N:
        return
    n = min(len(sig), N - s)
    sfx[s:s + n] += sig[:n] * gain


def whoosh():
    n = int(1.0 * SR); tt = np.arange(n) / SR
    lo = band(rng.standard_normal(n), 150, 900); hi = band(rng.standard_normal(n), 900, 3500)
    lo /= lo.std(); hi /= hi.std()
    k = np.sin(np.pi * tt / 1.0) ** 2
    v = (lo * (1 - tt) + 0.5 * hi * tt) * k
    return v * 0.25


def pop():
    n = int(0.6 * SR); tt = np.arange(n) / SR
    return (np.sin(2 * np.pi * 1318.5 * tt) + 0.5 * np.sin(2 * np.pi * 1975.5 * tt)) * np.exp(-tt * 9) * 0.5


def click():
    n = int(0.05 * SR); tt = np.arange(n) / SR
    return rng.standard_normal(n) * np.exp(-tt * 140) * 0.35


def swell():
    n = int(1.8 * SR); tt = np.arange(n) / SR
    v = sum(np.sin(2 * np.pi * midi(m) * tt) for m in (62, 69, 74)) / 3
    return v * np.sin(np.pi * tt / 1.8) ** 2 * 0.35


W = whoosh(); P = pop(); C = click(); S = swell()
for c in cues:
    at = c["t"] - t0
    if c["kind"] == "whoosh":
        place(W, at - 0.15, 0.10)
    elif c["kind"] == "pop":
        place(P, at + 0.05, 0.14)
    elif c["kind"] == "click":
        place(C, at, 0.12)
    elif c["kind"] == "title":
        place(S, at, 0.12)

mix_L = mus_L + sfx
mix_R = mus_R + sfx
peak = max(np.abs(mix_L).max(), np.abs(mix_R).max())
g = 0.6 / peak
out = np.stack([mix_L * g, mix_R * g], axis=1)
pcm = (np.clip(out, -1, 1) * 32767).astype(np.int16)
path = sys.argv[1] if len(sys.argv) > 1 else str(HERE / "score.wav")
with wave.open(path, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
print("wrote", path, round(DUR, 1), "s")
