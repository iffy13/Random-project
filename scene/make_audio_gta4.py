"""Sound v4: the sound effects cut out of the buyer's two sample videos (scene/assets/sfx_ref, see library.json),
placed on our expression changes, plus quiet foley for the actions and a quiet, percussion-free melody bed.

  python3 scene/make_audio_gta4.py <work_dir> <out.wav> [per_gag_s] [split_s] [melody A|B|C]
  python3 scene/make_audio_gta4.py --melody-only <out.wav> <A|B|C> [seconds]
"""
import json
import os
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sfxlib as L
from sfxlib import SR, add, band, env, adsr, tt, lp, modal

rng = np.random.default_rng(11)


def hz(note):
    names = {"C": 0, "C#": 1, "D": 2, "Eb": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "Ab": 8, "A": 9, "Bb": 10, "B": 11}
    return 440.0 * 2 ** ((names[note[:-1]] + 12 * (int(note[-1]) + 1) - 69) / 12)


# ------------------------------------------------------------------ quiet melody beds (no drums, no ticking)
def epiano(f, d):
    """Soft electric piano (2-op FM), warm and round."""
    n = int(d * SR)
    t = tt(n)
    mod = 1.2 * np.exp(-t / 0.4) * np.sin(2 * np.pi * f * t)
    s = np.sin(2 * np.pi * f * t + mod) * np.exp(-t / 1.6)
    s += 0.15 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t / 0.5)
    a = int(0.006 * SR)
    s[:a] *= np.linspace(0, 1, a)
    return s


def musicbox(f, d):
    return modal((f, 2.0 * f, 3.0 * f, 4.2 * f), (0.9, 0.4, 0.2, 0.1), (1, 0.3, 0.12, 0.05), d)


def guitar(f, d):
    n = int(d * SR)
    p = max(2, int(SR / f))
    buf = lp(rng.uniform(-1, 1, p), 3)
    out = np.zeros(n)
    for i in range(n):
        out[i] = buf[i % p]
        buf[i % p] = 0.997 * 0.5 * (buf[i % p] + buf[(i + 1) % p])
    return out / (np.max(np.abs(out)) + 1e-9)


PROG = [("C4", "E4", "G4", "B4"), ("A3", "C4", "E4", "G4"), ("F3", "A3", "C4", "E4"), ("G3", "B3", "D4", "F4")]


def melody(kind, total, gain=1.0):
    """A: soft lo-fi e-piano chords; B: music-box lullaby; C: warm fingerpicked guitar. ~70 bpm, very gentle."""
    beat = 60 / 70
    bar = 4 * beat
    t, k = 0.0, 0
    tune = ["E5", "G5", "A5", "G5", "E5", "D5", "C5", "D5", "E5", "D5", "C5", "A4", "G4", "A4", "C5", "D5"]
    while t < total:
        ch = PROG[k % 4]
        if kind == "A":
            for j, nt in enumerate(ch):                              # gently rolled chord, held
                add(t + 0.03 * j, epiano(hz(nt), bar + 0.5), 0.10 * gain, "music")
            add(t + 2 * beat, epiano(hz(ch[0]) / 2, bar / 2 + 0.3), 0.08 * gain, "music")
            for j in range(2):                                       # two soft melody notes per bar
                nt = tune[(2 * k + j) % len(tune)]
                add(t + j * 2 * beat + beat, epiano(hz(nt), 1.6), 0.06 * gain, "music")
        elif kind == "B":
            for j in range(4):
                nt = tune[(4 * k + j) % len(tune)]
                add(t + j * beat, musicbox(hz(nt), 1.4), 0.09 * gain, "music")
            add(t, musicbox(hz(ch[0]), 2.5), 0.05 * gain, "music")
        else:
            pattern = [0, 2, 1, 3, 2, 1, 3, 2]                       # fingerpicking 8ths
            for j, idx in enumerate(pattern):
                f = hz(ch[idx]) / (2 if idx == 0 else 1)
                add(t + j * beat / 2, guitar(f, 1.2), 0.08 * gain, "music")
        t += bar
        k += 1


def write(path, x):
    x = x - np.convolve(x, np.ones(900) / 900, mode="same")         # no rumble
    x = np.tanh(x / (np.max(np.abs(x)) + 1e-9) * 1.3) * 0.9
    f = int(0.3 * SR)
    x[-f:] *= np.linspace(1, 0, f)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


if sys.argv[1] == "--melody-only":
    secs = float(sys.argv[4]) if len(sys.argv) > 4 else 20.0
    L.setup(secs)
    melody(sys.argv[3], secs)
    write(sys.argv[2], L.bus["music"])
    print("wrote melody", sys.argv[3], sys.argv[2])
    sys.exit(0)

WORK, OUTP = sys.argv[1], sys.argv[2]
SEG = float(sys.argv[3]) if len(sys.argv) > 3 else 9.0
SPLIT = float(sys.argv[4]) if len(sys.argv) > 4 else 4.5
MEL = sys.argv[5] if len(sys.argv) > 5 else "A"
GAGS = ["taxi", "shop", "roof", "traffic"]
TOTAL = SEG * len(GAGS)
L.setup(TOTAL)

# ------------------------------------------------------------------ the sample's sound effects
LIB = json.load(open(os.path.join(HERE, "assets", "sfx_ref", "library.json")))
CLIPS = {}
for k, paths in LIB.items():
    CLIPS[k] = []
    for p in paths:
        w = wave.open(os.path.join(os.path.dirname(HERE), p))
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float) / 32768
        x = x / (np.sqrt(np.mean(x ** 2)) + 1e-9) * 0.12                 # same loudness for every clip
        CLIPS[k].append(x)
use_count = {}


def clip(k):
    i = use_count.get(k, 0)
    use_count[k] = i + 1
    lst = CLIPS[k]
    return lst[i % len(lst)]


HERO = {"worried": "curious", "sad": "disgust", "smile": "happy", "scream": "shock", "pain": "annoyed",
        "smirk": "smug", "cool": "laugh", "angry": "angry", "deadpan": "suspicious", "sleepy": "bliss", "closed": "bliss"}
NPC = {"shock": "shock", "scared": "shock", "dazed": "annoyed", "angry": "angry"}
EVENT_CLIP = {"laugh": "laugh", "gasp": "shock", "angry": "angry", "scream": "shock", "crack": "crunch",
              "sigh": "disgust", "evil": "smug"}

# ------------------------------------------------------------------ quiet foley for the actions (cars, doors ...)
FOLEY = {
    "step": lambda e: (L.fx_step(int(e["t"] * 1000)), 0.35),
    "honk_far": lambda e: (L.fx_honk(0.3, far=True), 0.12),
    "honk": lambda e: (L.fx_honk(0.25), 0.22),
    "honk_long": lambda e: (L.fx_honk(e["t1"] - e["t"]), 0.22),
    "car_pass": lambda e: (L.fx_car_pass(e["t1"] - e["t"] + 0.4), 0.3),
    "brake": lambda e: (L.fx_brake(), 0.18),
    "door": lambda e: (L.fx_door(), 0.45),
    "door_slam": lambda e: (L.fx_slam(), 0.45),
    "yank": lambda e: (L.fx_swoosh(0.25), 0.35),
    "whoosh_fall": lambda e: (L.fx_whoosh_soft(0.4), 0.35),
    "thud": lambda e: (L.fx_thud(), 0.45),
    "thump": lambda e: (L.fx_thud(), 0.3),
    "land": lambda e: (L.fx_thud(), 0.3),
    "curb": lambda e: (L.fx_thud(), 0.25),
    "stomp": lambda e: (L.fx_thud(), 0.22),
    "dizzy": lambda e: (L.fx_dizzy(), 0.3),
    "rev": lambda e: (L.fx_rev(), 0.3),
    "screech": lambda e: (L.fx_screech(e["t1"] - e["t"]), 0.18),
    "engine": lambda e: (L.fx_engine(e["t1"] - e["t"]), 0.22),
    "beep": lambda e: (L.fx_beep(), 0.15),
    "cash": lambda e: (L.fx_cash(), 0.3),
    "ding": lambda e: (L.fx_ding(), 0.2),
    "gun_cock": lambda e: (L.fx_cock(), 0.5),
    "alarm": lambda e: (L.fx_alarm(e["t1"] - e["t"]), 0.05),
    "siren": lambda e: (L.fx_siren(e["t1"] - e["t"]), 0.15),
    "crutch": lambda e: (L.fx_crutch(), 0.4),
    "boing": lambda e: (L.fx_boing(), 0.35),
    "cool": lambda e: (L.fx_sparkle(), 0.25),
    "brush": lambda e: (L.fx_brush(), 0.25),
    "crash": lambda e: (L.fx_crash(), 0.25),
    "cart": lambda e: (L.fx_cart(e["t1"] - e["t"]), 0.25),
    "printer": lambda e: (L.fx_printer(e["t1"] - e["t"]), 0.25),
    "paper": lambda e: (L.fx_paper(), 0.3),
    "traffic_amb": lambda e: (lp(L.fx_rumble(e["t1"] - e["t"]), 6) * 0.5, 0.2),
}

placed = 0
for gi, gag in enumerate(GAGS):
    off = gi * SEG
    D = os.path.join(WORK, gag)
    events = json.load(open(os.path.join(D, f"events_{gag}.json")))
    fp = os.path.join(D, f"faces_{gag}.json")
    faces = json.load(open(fp)) if os.path.exists(fp) else {"hero": [], "npc": []}
    taken = []
    for e in events:
        e.setdefault("t1", e["t"] + 0.3)
        if e["name"] in FOLEY:
            sig, g = FOLEY[e["name"]](e)
            add(off + e["t"], sig, g, "fx")
        if e["name"] in EVENT_CLIP and not any(abs(e["t"] - x) < 0.3 for x in taken):
            add(off + e["t"], clip(EVENT_CLIP[e["name"]]), 1.0, "voice")
            taken.append(e["t"])
            placed += 1
    add(off + SPLIT - 0.25, L.fx_swoosh(0.28, up=True), 0.25, "fx")          # light swoosh into the GTA half
    prev, last = None, -9
    for t, face in faces["hero"]:
        if face.startswith("blink") or face == prev:
            continue
        prev = face
        if t < 0.05 or t - last < 0.4 or any(abs(t - x) < 0.35 for x in taken):
            continue
        k = HERO.get(face)
        if k:
            add(off + t, clip(k), 1.0, "voice")
            placed += 1
            last = t
            taken.append(t)
    seen = {}
    for t, who, face in faces["npc"]:
        if seen.get(who) == face:
            continue
        seen[who] = face
        if t < 0.05 or any(abs(t - x) < 0.3 for x in taken):
            continue
        k = NPC.get(face)
        if k:
            add(off + t, clip(k), 0.85, "voice")
            placed += 1
            taken.append(t)

melody(MEL, TOTAL)

# ------------------------------------------------------------------ mix: effects up front, melody quiet underneath
mus, fx, vo = L.bus["music"], L.bus["fx"], L.bus["voice"]
mus = mus / (np.max(np.abs(mus)) + 1e-9)
front = 0.9 * vo + 0.55 * fx / (np.max(np.abs(fx)) + 1e-9) * np.max(np.abs(vo))
mix = front / (np.max(np.abs(front)) + 1e-9) + 0.16 * mus          # melody about 16 dB under the effects
write(OUTP, mix)
print("wrote", OUTP, TOTAL, "s |", placed, "sample sound effects placed | melody", MEL)
