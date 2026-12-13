"""Frame-synced sound for scene 2000: reads events_2000.json written by scene2000.py.

  python3 scene/make_audio_2000.py <events_2000.json> <out.wav> [duration_s]
All sounds are synthesised here (nothing to license).
"""
import json
import sys
import wave

import numpy as np

SR = 44100
ev = json.load(open(sys.argv[1]))
DUR = float(sys.argv[3]) if len(sys.argv) > 3 else 5.5
N = int(SR * DUR)
out = np.zeros(N)
rng = np.random.default_rng(2000)


def add(t0, sig, gain=1.0):
    i = int(t0 * SR)
    if i >= N or i < 0:
        return
    j = min(N, i + len(sig))
    out[i:j] += gain * sig[: j - i]


def env(n, a=0.004, d=0.1, sustain=0.0):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * (sustain + (1 - sustain) * np.exp(-t / max(d, 1e-4)))


def band(n, lo, hi):
    x = rng.standard_normal(n)
    f = np.fft.rfft(x)
    fr = np.fft.rfftfreq(n, 1 / SR)
    f[(fr < lo) | (fr > hi)] = 0
    y = np.fft.irfft(f, n)
    return y / (np.max(np.abs(y)) + 1e-9)


def sine(freq, n):
    return np.sin(2 * np.pi * freq * np.arange(n) / SR)


def tri(f0, f1, dur):
    n = int(SR * dur)
    f = np.linspace(f0, f1, n)
    return (2 / np.pi) * np.arcsin(np.sin(2 * np.pi * np.cumsum(f) / SR))


def click(freq=1800, dur=0.03, noise=0.8):
    n = int(SR * dur)
    return (noise * band(n, 1000, 8000) + 0.5 * sine(freq, n)) * env(n, 0.0005, 0.006)


def thump(freq=70, dur=0.18):
    n = int(SR * dur)
    return (sine(freq, n) + 0.5 * band(n, 40, 220)) * env(n, 0.002, 0.05)


def whoosh(dur, lo=300, hi=3500):
    n = int(SR * dur)
    t = np.arange(n) / SR
    return band(n, lo, hi) * np.sin(np.pi * t / dur) ** 2


def pop(strength=1.0):
    n = int(SR * rng.uniform(0.015, 0.045))
    f = rng.uniform(300, 2500)
    return strength * (0.7 * band(n, f, f * 2.2) + 0.3 * sine(f * 0.6, n)) * env(n, 0.0005, 0.008)


for e in ev:
    n, t = e["name"], e["t"]
    if n == "step":
        add(t, thump(rng.uniform(60, 85), 0.14), 0.55)
        add(t, band(int(SR * 0.05), 800, 4500) * env(int(SR * 0.05), 0.002, 0.012), 0.22)
    elif n == "hum":
        n_ = int((e["t1"] - t) * SR)
        tt = np.arange(n_) / SR
        hum = (sine(100, n_) + 0.6 * sine(200, n_) + 0.35 * sine(300, n_) + 0.2 * sine(60, n_)) * (0.85 + 0.15 * np.sin(2 * np.pi * 7 * tt))
        hum += 0.3 * band(n_, 200, 900)
        hum *= np.minimum(1, tt / 0.12) * np.minimum(1, (e["t1"] - t - tt) / 0.04)
        add(t, hum, 0.13)
    elif n == "pop":
        add(t, pop(rng.uniform(0.5, 1.0)), 0.4)
    elif n == "ding":
        m = int(SR * 0.9)
        add(t, (sine(2093, m) + 0.5 * sine(3135, m)) * env(m, 0.002, 0.28), 0.3)
    elif n == "handle":
        add(t, click(2600, 0.02), 0.3)
        add(t + 0.03, thump(180, 0.05), 0.2)
    elif n == "door":
        m = int((e["t1"] - t) * SR)
        tt = np.arange(m) / SR
        creak = band(m, 400, 1400) * (0.5 + 0.5 * np.sin(2 * np.pi * 38 * tt)) * np.sin(np.pi * tt / (m / SR)) ** 0.7
        add(t, creak, 0.25)
        add(t, click(500, 0.04), 0.3)                 # latch releases
    elif n == "door_stop":
        add(t, thump(95, 0.2), 0.5)
        add(t, click(900, 0.04), 0.25)
    elif n == "grab":
        add(t, band(int(SR * 0.09), 1500, 6000) * env(int(SR * 0.09), 0.003, 0.03), 0.45)
        add(t, thump(140, 0.07), 0.25)
    elif n == "rustle":
        tt = t
        while tt < e["t1"]:
            m = int(SR * rng.uniform(0.02, 0.05))
            add(tt, band(m, 2200, 8000) * env(m, 0.002, 0.012), 0.28)
            tt += rng.uniform(0.02, 0.06)
    elif n == "tick":
        add(t, click(1500, 0.02, 0.6), 0.35)
        add(t, thump(210, 0.04), 0.15)
    elif n == "kernel_pop":
        add(t, pop(1.0), 0.5)
        m = int(SR * 0.7)
        add(t + 0.02, (sine(1568, m) + 0.6 * sine(2349, m)) * env(m, 0.01, 0.35), 0.12)
    elif n == "flap":
        tt, rate = t, e.get("rate", 7.0)
        while tt < e["t1"]:
            m = int(SR * 0.07)
            add(tt, band(m, 120, 1500) * env(m, 0.004, 0.025), 0.45)
            tt += 1.0 / rate
    elif n == "swoop":
        add(t, whoosh(0.55, 200, 2500), 0.3)
    elif n == "snatch":
        add(t, click(900, 0.05), 0.5)
        add(t, whoosh(0.25, 400, 3000), 0.2)
    elif n == "sad":
        m = int(SR * 0.3)
        add(t, tri(392, 330, 0.3) * env(m, 0.01, 0.25), 0.22)
        m = int(SR * 0.5)
        add(t + 0.32, tri(330, 262, 0.5) * env(m, 0.01, 0.4), 0.22)

out = np.tanh(out * 1.3)
out *= 0.8 / max(1e-6, np.max(np.abs(out)))
with wave.open(sys.argv[2], "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((out * 32767).astype(np.int16).tobytes())
print("wrote", sys.argv[2], round(DUR, 2), "s,", len(ev), "cues")
