"""Synthesise the One Last Kernel soundtrack (all sounds generated here: nothing to license).

  python3 scene/make_audio.py <out.wav>
Timeline matches the 600-frame cut at 30 fps (20 s): hook 0-2, 2000 2-7, 2026 7-11, 2050 11-16, ending 16-20.
"""
import sys
import wave

import numpy as np

SR = 44100
DUR = 20.0
N = int(SR * DUR)
rng = np.random.default_rng(2050)
out = np.zeros(N)


def t_of(seg_start, frame):
    """Seconds for a frame number inside a segment (frame 1 = segment start)."""
    return seg_start + (frame - 1) / 30.0


def add(t0, sig, gain=1.0):
    i = int(t0 * SR)
    if i >= N or i < 0:
        return
    j = min(N, i + len(sig))
    out[i:j] += gain * sig[: j - i]


def env(n, a=0.005, d=0.1, sustain=0.0):
    """Attack/decay envelope over n samples."""
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4)) * (sustain + (1 - sustain) * np.exp(-t / max(d, 1e-4)))
    return e


def bandnoise(n, lo, hi):
    x = rng.standard_normal(n)
    f = np.fft.rfft(x)
    fr = np.fft.rfftfreq(n, 1 / SR)
    f[(fr < lo) | (fr > hi)] = 0
    y = np.fft.irfft(f, n)
    return y / (np.max(np.abs(y)) + 1e-9)


def sine(freq, n, phase=0.0):
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * freq * t + phase)


def sweep(f0, f1, n):
    t = np.arange(n) / SR
    f = f0 + (f1 - f0) * (t / t[-1])
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def scream(dur, f_lo=520, f_hi=980):
    n = int(SR * dur)
    t = np.arange(n) / SR
    f0 = f_lo + (f_hi - f_lo) * np.minimum(1, t / (dur * 0.35)) + 25 * np.sin(2 * np.pi * 6.5 * t)
    ph = 2 * np.pi * np.cumsum(f0) / SR
    y = np.zeros(n)
    for k in range(1, 14):
        w = np.exp(-(((k * f0) - 950) / 500) ** 2) + 0.7 * np.exp(-(((k * f0) - 2600) / 900) ** 2) + 0.05
        y += np.sin(k * ph) * w / k ** 0.5
    y += 0.25 * bandnoise(n, 1500, 6000) * np.minimum(1, t * 8)
    e = np.minimum(1, t / 0.04) * np.minimum(1, (dur - t) / 0.2)
    return y / np.max(np.abs(y)) * e


def click(freq=1800, dur=0.03, noise=0.8):
    n = int(SR * dur)
    return (noise * bandnoise(n, 1000, 8000) + 0.5 * sine(freq, n)) * env(n, 0.0005, 0.006)


def pop(strength=1.0):
    n = int(SR * rng.uniform(0.015, 0.045))
    f = rng.uniform(300, 2500)
    return strength * (0.7 * bandnoise(n, f, f * 2.2) + 0.3 * sine(f * 0.6, n)) * env(n, 0.0005, 0.008)


def whoosh(dur, lo=300, hi=3500):
    n = int(SR * dur)
    t = np.arange(n) / SR
    x = bandnoise(n, lo, hi) * np.sin(np.pi * t / dur) ** 2
    return x


def flaps(t0, t1, rate=7.5, gain=0.5, mech=False):
    t = t0
    while t < t1:
        n = int(SR * 0.07)
        if mech:
            y = np.sign(sine(170, n)) * 0.5 * env(n, 0.001, 0.03) + 0.3 * bandnoise(n, 800, 4000) * env(n, 0.001, 0.02)
        else:
            y = bandnoise(n, 120, 1400) * env(n, 0.004, 0.025) * 1.0
        add(t, y, gain)
        t += 1.0 / rate


# ------------------------------------------------------------------ HOOK (0-2 s)
add(0.05, scream(1.6, 560, 1000), 0.55)
add(0.0, whoosh(0.5, 100, 900), 0.15)

# ------------------------------------------------------------------ 2000 (2-7 s)
S2000 = 2.0
t_on, t_off = t_of(S2000, 2), t_of(S2000, 69)
n = int((t_off - t_on) * SR)
tt = np.arange(n) / SR
hum = (sine(100, n) + 0.6 * sine(200, n) + 0.35 * sine(300, n) + 0.2 * sine(60, n)) * (0.8 + 0.2 * np.sin(2 * np.pi * 7 * tt))
hum += 0.35 * bandnoise(n, 200, 900) * (0.7 + 0.3 * np.sin(2 * np.pi * 3.1 * tt))
hum *= np.minimum(1, tt / 0.15) * np.minimum(1, (t_off - t_on - tt) / 0.05)
add(t_on, hum, 0.13)
add(t_of(S2000, 69), (sine(2093, int(SR * 0.9)) + 0.5 * sine(3135, int(SR * 0.9))) * env(int(SR * 0.9), 0.002, 0.28), 0.28)
add(t_of(S2000, 72), click(400, 0.05), 0.4)          # door latch
add(t_of(S2000, 78), click(300, 0.04), 0.3)
for k in range(14):                                    # bag rustle
    add(t_of(S2000, 86) + k * 0.045 + rng.uniform(0, 0.02), bandnoise(int(SR * 0.04), 2500, 7000) * env(int(SR * 0.04), 0.002, 0.015), 0.22)
add(t_of(S2000, 100), pop(0.8), 0.35)                  # kernel pops into view
add(t_of(S2000, 110), (sine(1568, int(SR * 0.7)) + 0.6 * sine(2349, int(SR * 0.7))) * env(int(SR * 0.7), 0.01, 0.35), 0.12)  # treasure chime
add(t_of(S2000, 110) + 0.0, whoosh(0.4, 400, 2500), 0.12)
flaps(t_of(S2000, 112), t_of(S2000, 142), 7.5, 0.55)
add(t_of(S2000, 120), whoosh(0.5, 200, 2500), 0.3)    # pigeon swooping
add(t_of(S2000, 126), click(900, 0.05), 0.5)           # snatch
sad = np.concatenate([sweep(440, 330, int(SR * 0.3)), sweep(330, 262, int(SR * 0.45))]) * 0.0
tri = lambda f0, f1, d: (2 / np.pi) * np.arcsin(np.sin(2 * np.pi * np.cumsum(np.linspace(f0, f1, int(SR * d))) / SR))
add(t_of(S2000, 137), tri(392, 330, 0.3) * env(int(SR * 0.3), 0.01, 0.25), 0.22)
add(t_of(S2000, 137) + 0.32, tri(330, 262, 0.5) * env(int(SR * 0.5), 0.01, 0.4), 0.22)

# ------------------------------------------------------------------ 2026 (7-11 s)
S26 = 7.0
for f in (1, 14, 27):                                   # phone shutter clicks while filming
    add(t_of(S26, f), click(2200, 0.02), 0.35)
    add(t_of(S26, f) + 0.045, click(1500, 0.02), 0.3)
add(t_of(S26, 1) - 0.02, (sine(880, int(SR * 0.09))) * env(int(SR * 0.09), 0.002, 0.06), 0.2)   # record start beep
flaps(t_of(S26, 52), t_of(S26, 70), 7.5, 0.5)
add(t_of(S26, 56), whoosh(0.4, 200, 2200), 0.25)
add(t_of(S26, 72), click(700, 0.06), 0.4)               # lands
add(t_of(S26, 76), (bandnoise(int(SR * 0.12), 300, 3000) * env(int(SR * 0.12), 0.01, 0.06)), 0.25)  # steals the headphones
for f in range(78, 121, 8):                             # pecks
    add(t_of(S26, f + 3), click(1200, 0.025, 0.5), 0.45)
add(t_of(S26, 104), (sine(660, int(SR * 0.1)) * env(int(SR * 0.1), 0.002, 0.07)), 0.2)         # record stop beep

# ------------------------------------------------------------------ 2050 (11-16 s)
S50 = 11.0
for f in range(4, 38, 4):                               # frantic button taps
    add(t_of(S50, f), click(1500, 0.03, 0.7), 0.45)
add(t_of(S50, 30), sweep(180, 1300, int(SR * 0.6)) * env(int(SR * 0.6), 0.1, 2.0, 0.5), 0.12)   # charge-up whine
# rumble that builds with the camera shake and fades
n = int(SR * 4.9)
t = np.arange(n) / SR
rum = bandnoise(n, 25, 140) * np.interp(t, [0, 0.3, 1.0, 2.0, 3.5, 4.9], [0, 0.2, 0.7, 1.0, 0.5, 0.15])
add(t_of(S50, 36), rum, 0.55)
add(t_of(S50, 50), scream(1.4, 600, 1100), 0.5)
# popcorn: pops erupt from frame 46 (dense) and thin out
for tpop in np.linspace(t_of(S50, 46), t_of(S50, 150), 2600) ** 1.0:
    pass
t = t_of(S50, 46)
while t < 16.0:
    dens = np.interp(t, [t_of(S50, 46), t_of(S50, 80), t_of(S50, 120), 16.0], [260, 200, 90, 25])
    add(t, pop(rng.uniform(0.2, 0.7)), 0.45)
    t += rng.exponential(1.0 / dens)

# ------------------------------------------------------------------ ENDING (16-20 s)
SE = 16.0
add(SE, (sine(1568, int(SR * 1.2)) + 0.6 * sine(2349, int(SR * 1.2)) + 0.4 * sine(3136, int(SR * 1.2))) * env(int(SR * 1.2), 0.02, 0.6), 0.1)
tb = t_of(SE, 44)
add(tb, bandnoise(int(SR * 0.9), 25, 160) * env(int(SR * 0.9), 0.003, 0.25), 0.9)   # wall blast
add(tb, bandnoise(int(SR * 0.5), 600, 6000) * env(int(SR * 0.5), 0.002, 0.12), 0.45)
flaps(t_of(SE, 46), t_of(SE, 82), 7.5, 0.6, mech=True)                               # mechanical flap
add(t_of(SE, 62), sine(1760, int(SR * 0.35)) * env(int(SR * 0.35), 0.001, 0.12), 0.25)  # snatch ping
add(t_of(SE, 62), click(900, 0.05), 0.4)
add(t_of(SE, 66), whoosh(0.5, 300, 3000), 0.25)
# then silence (the brief ends on a quiet stare)

# ---------------------------------------------------------------- master
out = np.tanh(out * 1.4)
out *= 0.8 / max(1e-6, np.max(np.abs(out)))
pcm = (out * 32767).astype(np.int16)
with wave.open(sys.argv[1] if len(sys.argv) > 1 else "audio.wav", "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("wrote", sys.argv[1] if len(sys.argv) > 1 else "audio.wav", round(DUR, 1), "s; peak", round(float(np.max(np.abs(out))), 2))
