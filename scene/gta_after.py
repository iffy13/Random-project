"""Longer cut of the 'Real Life vs GTA 6' test: every half gets a 2.5 s aftermath ("what happened next").

New timeline per situation (9 s):  0-2 real life | 2-4.5 real-life aftermath | 4.5-6.5 GTA | 6.5-9 GTA aftermath.
The original 4 s animation is built first, then every key after the 2 s cut moves 2.5 s later. Curves are split
exactly (de Casteljau) at the cut and held there, so the original frames evaluate exactly as before and the
already-rendered frames can be reused (old 1-200 -> new 1-200, old 201-400 -> new 451-650).
"""
import math
import random

import bpy
from mathutils import Euler, Vector

import anim as an
import build_scene as bs
import gta_kit as gk

S = None                      # the gta_short module (set by extend)
FPS = 100
R = math.radians
LAT, FWD, UP = (1, 0, 0), (0, 1, 0), (0, 0, 1)
SHIFT = 250                   # frames
CUT = 200                     # last real-life frame of the original cut
RA = (2.0, 4.5)               # real-life aftermath (s)
GA = (6.5, 9.0)               # GTA aftermath (s)
NF = 900
SAFE = [(1, CUT), (CUT + SHIFT + 1, 650)]      # frames whose evaluation must not change (already rendered)


def F(t):
    return int(round(t * FPS)) + 1


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def lerp(a, b, u):
    return a + (b - a) * u


# ------------------------------------------------------------------ exact curve surgery
def all_fcurves():
    out = []
    for act in bpy.data.actions:
        out += bs.fcurves(act)
    return out


def fkey(fc):
    return (fc.id_data.name, fc.data_path, fc.array_index)


def _at(fc, x):
    for kp in fc.keyframe_points:
        if abs(kp.co[0] - x) < 1e-3:
            return kp
    return None


def split_at(fc, x, hold=False):
    """Insert a key at frame x that leaves the curve's shape unchanged (exact Bezier subdivision)."""
    kps = fc.keyframe_points
    k = _at(fc, x)
    if k is None:
        before = [kp for kp in kps if kp.co[0] < x]
        after = [kp for kp in kps if kp.co[0] > x]
        hl = hr = None
        fa = fb = None
        if not before:
            v, it = after[0].co[1], "CONSTANT"
        elif not after:
            v, it = before[-1].co[1], "CONSTANT"
        else:
            kA, kB = before[-1], after[0]
            fa, fb = kA.co[0], kB.co[0]
            it = kA.interpolation
            if it == "BEZIER":
                P0, P1, P2, P3 = (Vector(kA.co), Vector(kA.handle_right), Vector(kB.handle_left), Vector(kB.co))
                lo, hi = 0.0, 1.0
                for _ in range(80):
                    u = (lo + hi) / 2
                    X = ((1 - u) ** 3 * P0.x + 3 * (1 - u) ** 2 * u * P1.x + 3 * (1 - u) * u * u * P2.x + u ** 3 * P3.x)
                    if X < x:
                        lo = u
                    else:
                        hi = u
                u = (lo + hi) / 2
                Q0, Q1, Q2 = P0.lerp(P1, u), P1.lerp(P2, u), P2.lerp(P3, u)
                R0, R1 = Q0.lerp(Q1, u), Q1.lerp(Q2, u)
                Sx = R0.lerp(R1, u)
                v = Sx.y
                hl, hr = R0, R1
                newA_r, newB_l = Q0, Q2
            elif it == "LINEAR":
                v = lerp(kA.co[1], kB.co[1], (x - fa) / (fb - fa))
            elif it == "CONSTANT":
                v = kA.co[1]
            else:
                v = fc.evaluate(x)
        k = kps.insert(x, v, options={"FAST"})
        k = _at(fc, x)
        k.handle_left_type = k.handle_right_type = "FREE"
        k.interpolation = it if it in ("BEZIER", "LINEAR", "CONSTANT") else "LINEAR"
        if hl is not None:
            k.handle_left, k.handle_right = hl, hr
            _at(fc, fa).handle_right = newA_r
            _at(fc, fb).handle_left = newB_l
        else:
            k.handle_left = (x - 1, v)
            k.handle_right = (x + 1, v)
    if hold:
        k.interpolation = "CONSTANT"
    return k


def freeze_handles():
    for fc in all_fcurves():
        for kp in fc.keyframe_points:
            kp.handle_left_type = kp.handle_right_type = "FREE"


def snapshot(frames):
    return {fkey(fc): [fc.evaluate(f) for f in frames] for fc in all_fcurves()}


def shift_timeline():
    """Move everything after the 2 s cut 2.5 s later and hold the cut pose in between."""
    freeze_handles()
    for fc in all_fcurves():
        kps = fc.keyframe_points
        if not len(kps):
            continue
        last = max(kp.co[0] for kp in kps)
        split_at(fc, CUT)
        if last > CUT + 0.5:
            split_at(fc, CUT + 1)
        _at(fc, CUT).interpolation = "CONSTANT"
        if last > CUT + 0.5:
            for kp in kps:
                if kp.co[0] > CUT + 0.5:
                    kp.co.x += SHIFT
                    kp.handle_left.x += SHIFT
                    kp.handle_right.x += SHIFT
        split_at(fc, 650, hold=True)
        fc.update()
    for e in S.EVENTS:
        if e["t"] >= 2.0 - 1e-6:
            e["t"] = round(e["t"] + SHIFT / FPS, 3)
            if "t1" in e:
                e["t1"] = round(e["t1"] + SHIFT / FPS, 3)
    S.FACE_LOG[:] = [(f + SHIFT if f > CUT else f, n) for f, n in S.FACE_LOG]


def smooth_new_keys():
    """New keys copy the interpolation of the key before them (often a CONSTANT hold): make motion keys smooth."""
    n = 0
    for fc in all_fcurves():
        if fc.id_data.name.startswith("Camera") or not any(fc.data_path.endswith(p) for p in
                                                            ("location", "rotation_euler", "rotation_quaternion", "scale")):
            continue
        for kp in fc.keyframe_points:
            f = kp.co[0]
            if (F(RA[0]) <= f <= F(RA[1]) - 1 or F(GA[0]) <= f <= F(GA[1]) - 1) and kp.interpolation == "CONSTANT":
                kp.interpolation = "BEZIER"
                kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
                n += 1
        fc.update()
    return n


def seal_windows(pre_keys):
    """After the aftermath is keyed: whatever changed inside a window snaps back at the window's end."""
    for fc in all_fcurves():
        kps = fc.keyframe_points
        if not len(kps):
            continue
        a, b = CUT + 1, CUT + SHIFT
        inside = [kp for kp in kps if a - 1e-3 <= kp.co[0] <= b + 1e-3]
        if not inside:
            continue
        later = [kp for kp in kps if kp.co[0] > b + 1e-3]
        lastk = max(inside, key=lambda kp: kp.co[0])
        if not later:
            v200 = fc.evaluate(CUT)
            fr = lastk.co[0]
            lastk.interpolation = "CONSTANT"
            k = kps.insert(b + 1, v200, options={"FAST"})
            k = _at(fc, b + 1)
            k.interpolation = "CONSTANT"
            k.handle_left_type = k.handle_right_type = "FREE"
        else:
            lastk.interpolation = "CONSTANT"
            if _at(fc, b + 1) is None and pre_keys and fkey(fc) in pre_keys:
                k = kps.insert(b + 1, pre_keys[fkey(fc)], options={"FAST"})     # original value resumes exactly
                k = _at(fc, b + 1)
                k.interpolation = "CONSTANT"
                k.handle_left_type = k.handle_right_type = "FREE"
        fc.update()


def fix_quat_signs(arm, windows):
    """Keep quaternion keys inside the new windows on the same hemisphere as the key before them."""
    from mathutils import Quaternion
    curves = {}
    for fc in bs.fcurves(arm.animation_data.action):
        if fc.data_path.endswith(".rotation_quaternion"):
            curves.setdefault(fc.data_path, {})[fc.array_index] = fc
    n = 0
    for d in curves.values():
        if len(d) < 4:
            continue
        frames = sorted({round(kp.co[0], 3) for kp in d[0].keyframe_points})
        prev = None
        for fr in frames:
            ks = [_at(d[i], fr) for i in range(4)]
            if any(k is None for k in ks):
                continue
            q = Quaternion([k.co[1] for k in ks])
            inwin = any(F(a) <= fr <= F(b) - 1 for a, b in windows)
            if prev is not None and inwin and q.dot(prev) < 0:
                for k in ks:
                    k.co.y = -k.co.y
                    k.handle_left.y = -k.handle_left.y
                    k.handle_right.y = -k.handle_right.y
                q = -q
                n += 1
            prev = q
        for fc in d.values():
            fc.update()
    return n


# ------------------------------------------------------------------ small helpers
def key_obj(o, f, loc, rot):
    o.location = loc
    o.rotation_euler = rot
    o.keyframe_insert("location", frame=f)
    o.keyframe_insert("rotation_euler", frame=f)


def only_in(objs, t0, t1):
    """Visible only from t0 to t1 (and hidden in every original frame)."""
    for o in objs:
        for ob in [o] + list(o.children_recursive):
            if ob.type in {"MESH", "CURVE", "EMPTY", "FONT"}:
                an.kvis(ob, 1, False)
                an.kvis(ob, F(t0), True)
                an.kvis(ob, F(t1), False)
                an.const(ob)


def shots(cam, plan):
    for t0, t1, l0, g0, l1, g1, lens in plan:
        an.key_cam(cam, F(t0), l0, g0, lens=lens)
        an.key_cam(cam, F(t1) - 1, l1, g1, lens=lens)
        for act in [cam.animation_data.action] + ([cam.data.animation_data.action] if cam.data.animation_data else []):
            for fc in bs.fcurves(act):
                for fr, it in ((F(t0), "BEZIER"), (F(t1) - 1, "CONSTANT")):
                    k = _at(fc, fr)
                    if k:
                        k.interpolation = it


def cam_obj():
    return next(o for o in bpy.data.objects if o.type == "CAMERA")


def acting(h, windows):
    """Blinks + breathing inside the new windows (same rules as the original acting layer)."""
    log = sorted(S.FACE_LOG)
    rnd = random.Random(7)

    def face_at(f):
        cur = None
        for fr, n in log:
            if fr <= f:
                cur = n
        return cur

    changes = [fr for fr, _ in log]
    for a, b in windows:
        t = a + 0.35
        while t < b - 0.2:
            f = F(t)
            cur = face_at(f)
            if cur in S.BLINK_OF and all(abs(f - c) > 14 for c in changes):
                S._orig_face(h, f, S.BLINK_OF[cur])
                S._orig_face(h, f + 9, cur)
                t += rnd.uniform(1.0, 1.6)
            else:
                t += 0.1
        t = a
        while t <= b - 0.01:
            h.fk(F(t), ["Spine1"], [[(LAT, 1.6 * math.sin(2 * math.pi * t / 1.15))]])
            t += 0.1


def paper_tex(name, lines, size=(600, 800), bg=(250, 250, 246)):
    from PIL import Image, ImageDraw, ImageFont
    import os
    path = os.path.join(gk.ASSETS, f"{name}.png")
    im = Image.new("RGB", size, bg)
    d = ImageDraw.Draw(im)
    y = 40
    for txt, fs, col in lines:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", fs)
        d.text((size[0] // 2, y), txt, font=f, fill=col, anchor="mt")
        y += int(fs * 1.35)
    im.save(path)
    return path


def plane(name, w, h, mat, loc, rot):
    bpy.ops.mesh.primitive_plane_add(size=1)
    pl = bpy.context.object
    pl.name = name
    pl.scale = (w, h, 1)
    bpy.ops.object.transform_apply(scale=True)
    pl.data.materials.append(mat)
    pl.location = loc
    pl.rotation_euler = rot
    return pl


def arm(h, side, raise_fwd=0.0, out=0.0):
    return S.arm(h, side, raise_fwd, out)


# =================================================================== taxi
def after_taxi():
    C = S.CTX
    h, T, drv, car_at = C["h"], C["T"], C["drv"], C["car_at"]
    HERO, LANE_Y, yaw_c, seat_local, land = C["HERO"], C["LANE_Y"], C["yaw_c"], C["seat_local"], C["land"]
    ev = S.ev
    # ---- real life: a second taxi slows down for him ... and pulls away just as he reaches the door
    STOP = 2.2

    def taxi2(t):
        if t < 2.55:
            return Vector((40.0, LANE_Y, 0)), 0.0
        if t < 3.05:
            u = (t - 2.55) / 0.5
            return Vector((lerp(30.0, STOP, 1 - (1 - u) ** 2), LANE_Y, 0)), R(-2.5) * math.sin(math.pi * u)
        if t < 3.42:
            return Vector((STOP, LANE_Y, 0)), 0.0
        u = (t - 3.42) / 0.6
        return Vector((STOP - 34.0 * u ** 1.7, LANE_Y, 0)), R(3) * math.sin(math.pi * min(1, u * 2))

    for f in range(F(2.0), F(4.5)):
        t = (f - 1) / FPS
        p, pitch = taxi2(t)
        key_obj(T, f, p, (0, pitch, yaw_c))
        seat_w = p + Euler((0, pitch, yaw_c)).to_matrix() @ seat_local
        key_obj(drv["root"], f, seat_w + Vector((0, 0, -2.0 * 0.92 + 0.35)), (0, 0, yaw_c + R(90)))
    gk.set_noob_face(drv, F(2.0), "smile")
    for t, rx in ((2.0, -60), (3.30, -60), (3.40, -150), (3.6, -150), (3.7, -60)):   # waves bye-bye as he leaves
        gk.key_joint(drv, F(t), "shL", rx=rx, ry=(0 if rx > -100 else 15 * (1 if int(t * 20) % 2 else -1)))
    gk.key_joint(drv, F(3.5), "shL", rx=-150, ry=-15)
    ev("honk_far", 2.42)
    ev("brake", 2.80)
    ev("car_pass", 3.42, t1=3.9)
    ev("laugh", 3.42)

    # hero: deflated ... hears the honk, hope! waves with both arms, steps to the door ... it leaves
    h.face(F(2.0), "sad")
    h.fk(F(2.0), ["Spine"], [[(LAT, 14)]])
    h.fk(F(2.0), ["Head"], [[(UP, 40), (LAT, 22)]])
    for s in "RL":
        h.fk(F(2.0), [s + "Arm", s + "ForeArm"], [arm(h, s), [(LAT, -8)]])
    key_obj(h.root, F(2.0), tuple(HERO), (0, 0, R(55)))
    ev("sigh", 2.10)
    h.fk(F(2.30), ["Spine"], [[(LAT, 16)]])
    h.fk(F(2.42), ["Spine"], [[(LAT, 16)]])
    h.fk(F(2.42), ["Head"], [[(UP, 40), (LAT, 22)]])
    h.fk(F(2.52), ["Head"], [[(UP, 10), (LAT, -4)]])         # perks up at the honk
    h.fk(F(2.55), ["Spine"], [[(LAT, -4)]])
    h.face(F(2.52), "smile")
    for k, t in enumerate([2.58 + 0.12 * i for i in range(4)]):
        for s in "RL":
            h.fk(F(t), [s + "Arm", s + "ForeArm"], [arm(h, s, 160, -10), [(LAT, -10 + (25 if (k % 2) == (s == "R") else -25))]])
    an.kloc(h.root, F(2.58), tuple(HERO))
    an.kloc(h.root, F(2.70), tuple(HERO + Vector((0, 0, 0.35))))   # little hops of excitement
    an.kloc(h.root, F(2.82), tuple(HERO))
    an.kloc(h.root, F(2.94), tuple(HERO + Vector((0, 0, 0.3))))
    an.kloc(h.root, F(3.06), tuple(HERO))
    # walks to the stopped taxi's door, reaches for the handle
    DOOR = Vector((C["door_mid"].x + 1.2, -0.55, 0.25))
    an.krot(h.root, F(3.06), (0, 0, R(55)))
    an.krot(h.root, F(3.18), (0, 0, R(180)))
    an.kloc(h.root, F(3.30), tuple(DOOR))
    for st in S.legs_walk(h, 3.06, 3.30, period=0.26, A=30, K=45):
        ev("step", st + 0.02)
    S.stand_legs(h, F(3.34))
    for s in "RL":
        h.fk(F(3.12), [s + "Arm", s + "ForeArm"], [arm(h, s, 15), [(LAT, -10)]])
    h.fk(F(3.30), ["RArm", "RForeArm"], [arm(h, "R", 70), [(LAT, -20)]])
    h.fk(F(3.42), ["RArm", "RForeArm"], [arm(h, "R", 82), [(LAT, -8)]])       # fingers almost on the handle...
    h.fk(F(3.42), ["Spine"], [[(LAT, 10)]])
    h.face(F(3.30), "smile")
    h.face(F(3.50), "worried")                                                   # ...and it's gone
    h.fk(F(3.55), ["RArm", "RForeArm"], [arm(h, "R", 82), [(LAT, -8)]])
    h.fk(F(3.55), ["Spine"], [[(LAT, 18)]])                                     # stumbles after it
    h.fk(F(3.55), ["Head"], [[(UP, -40), (LAT, 0)]])                             # watches it go
    an.kloc(h.root, F(3.42), tuple(DOOR))
    an.kloc(h.root, F(3.58), tuple(DOOR + Vector((-0.4, 0.15, 0))))
    h.face(F(3.70), "sad")
    h.fk(F(3.75), ["RArm", "RForeArm"], [arm(h, "R"), [(LAT, -8)]])
    h.fk(F(3.75), ["Spine"], [[(LAT, 6)]])
    ev("sad", 3.66)
    # trudges away down the sidewalk, head hanging
    h.fk(F(3.85), ["Head"], [[(UP, 0), (LAT, 26)]])
    h.fk(F(3.85), ["Spine"], [[(LAT, 16)]])
    an.krot(h.root, F(3.78), (0, 0, R(180)))
    an.krot(h.root, F(3.98), (0, 0, R(270)))
    P0 = DOOR + Vector((-0.4, 0.15, 0))
    an.kloc(h.root, F(3.85), tuple(P0))
    an.kloc(h.root, F(4.49), tuple(P0 + Vector((-3.2, -0.6, 0))))
    S.rest_arms(h, F(3.9))
    for st in S.legs_walk(h, 3.85, 4.49, period=0.5, A=20, K=30):
        ev("step", st + 0.02)
    cam = cam_obj()
    shots(cam, [
        (2.00, 2.95, (0.8, -9.5, 4.0), (0.0, 0.0, 3.6), (0.7, -9.0, 4.0), (0.3, 0.2, 3.6), 36),      # sigh ... honk ... waves
        (2.95, 3.80, (9.5, -9.5, 5.6), (1.0, 0.8, 2.6), (9.2, -9.3, 5.6), (0.0, 0.6, 2.5), 30),      # it stops ... and pulls away
        (3.80, 4.50, tuple(P0 + Vector((-8.0, -8.5, 4.2))), tuple(P0 + Vector((-1.2, -0.4, 3.0))),
         tuple(P0 + Vector((-8.6, -8.2, 4.2))), tuple(P0 + Vector((-3.0, -0.6, 3.0))), 32),                   # trudges off
    ])

    # ---- GTA: the driver gets up, furious ... and the hero cruises past him again, honking
    L0 = land + Vector((0, 0, 0.45))
    key_obj(drv["root"], F(6.5), L0, (R(-90), 0, R(90)))
    gk.set_noob_face(drv, F(6.5), "dazed")
    key_obj(drv["root"], F(6.62), L0, (R(-90), 0, R(90)))
    gk.key_joint(drv, F(6.62), "hipL", rx=-20)
    gk.key_joint(drv, F(6.62), "hipR", rx=10)
    seat = Vector((land.x, land.y, -1.35))
    key_obj(drv["root"], F(6.90), seat, (0, 0, R(90)))                       # sits up, still seeing stars
    for k in ("hipL", "hipR"):
        gk.key_joint(drv, F(6.90), k, rx=-90)
    gk.key_joint(drv, F(6.90), "shL", rx=-20)
    gk.key_joint(drv, F(6.90), "shR", rx=-20)
    gk.key_joint(drv, F(6.90), "neck", rz=0)
    for t, rz in ((6.98, 18), (7.08, -18), (7.18, 14), (7.26, 0)):           # shakes his head clear
        gk.key_joint(drv, F(t), "neck", rz=rz)
    ev("dizzy", 6.6)
    gk.set_noob_face(drv, F(7.26), "angry")
    key_obj(drv["root"], F(7.30), seat, (0, 0, R(90)))
    key_obj(drv["root"], F(7.48), Vector((land.x, land.y, 0.25)), (0, 0, R(20)))   # jumps to his feet, turns to us
    for k in ("hipL", "hipR"):
        gk.key_joint(drv, F(7.30), k, rx=-90)
        gk.key_joint(drv, F(7.48), k, rx=0)
    ev("land", 7.48)
    ev("angry", 7.52)
    STAND = Vector((land.x, land.y, 0.25))
    for i, t in enumerate([7.52 + 0.07 * j for j in range(8)]):              # shakes his fist after the taxi
        gk.key_joint(drv, F(t), "shR", rx=-165, ry=(18 if i % 2 else -18))
        gk.key_joint(drv, F(t), "shL", rx=-20)
    key_obj(drv["root"], F(7.60), STAND, (0, 0, R(-35)))
    key_obj(drv["root"], F(8.20), STAND, (0, 0, R(-35)))
    key_obj(drv["root"], F(8.34), STAND, (0, 0, R(25)))                     # spins round at the honk
    for i, t in enumerate((7.62, 7.72, 7.82, 7.92)):                          # stomps
        gk.key_joint(drv, F(t), "hipL", rx=(-30 if i % 2 == 0 else 0))
        gk.key_joint(drv, F(t), "hipR", rx=(0 if i % 2 == 0 else -30))
        ev("stomp", t + 0.05)
    # the taxi comes back the other way past him, the hero honking and leaning out cool
    def taxi3(t):
        u = (t - 7.95) / 1.05
        return Vector((lerp(30.0, -30.0, u), LANE_Y, 0))

    for f in range(F(6.5), F(9.0)):
        t = (f - 1) / FPS
        p = taxi3(t) if t >= 7.95 else Vector((60.0, LANE_Y, 0))
        key_obj(T, f, p, (0, 0, yaw_c))
        sw = p + Euler((0, 0, yaw_c)).to_matrix() @ seat_local + Vector((0, 0, -2.0 + 0.1))
        key_obj(h.root, f, sw, (0, 0, yaw_c + R(90)))
    for t in (8.30, 8.48):
        ev("honk", t)
    ev("car_pass", 8.05, t1=8.95)
    ev("laugh", 8.4)
    h.face(F(6.5), "cool")
    for t, look in ((6.5, 0), (8.2, 0), (8.35, -35), (8.8, -35)):
        h.fk(F(t), ["Head"], [[(UP, look), (LAT, -4)]])
    h.fk(F(8.25), ["LArm", "LForeArm"], [arm(h, "L", 70, 10), [(LAT, -45)]])
    for k, t in enumerate((8.36, 8.48, 8.60, 8.72)):                          # waves at him, mocking
        h.fk(F(t), ["LArm", "LForeArm"], [arm(h, "L", 150, -15), [(LAT, -15 + (25 if k % 2 else -25))]])
    h.face(F(8.36), "smirk")
    for t in (8.40, 8.55, 8.70):                                              # the driver hops in rage
        key_obj(drv["root"], F(t), STAND + Vector((0, 0, 0.5)), (0, 0, R(25)))
        key_obj(drv["root"], F(t + 0.07), STAND, (0, 0, R(25)))
    for i, t in enumerate([8.40 + 0.07 * j for j in range(8)]):
        gk.key_joint(drv, F(t), "shL", rx=-165, ry=(18 if i % 2 else -18))
    shots(cam, [
        (6.50, 7.95, (land.x + 2.5, -13.5, 4.2), (land.x, -0.9, 1.8), (land.x + 2.2, -12.8, 4.2), (land.x, -0.9, 2.4), 30),
        (7.95, 9.00, (land.x + 5.0, -11.5, 4.5), (land.x + 1.0, 0.8, 2.4), (land.x + 4.5, -11.5, 4.5), (land.x - 0.5, 0.8, 2.4), 28),
    ])
    an.shake_cam(cam, F(7.48), F(7.58), 0.04, seed=12)


# =================================================================== shop
def after_shop():
    C = S.CTX
    h, HC, yawc, cashier, bag, gun = C["h"], C["HC"], C["yawc"], C["cashier"], C["bag"], C["gun"]
    ev = S.ev
    rootc = (tuple(HC), yawc)
    # ---- real life: the receipt keeps printing ... down the counter, onto the floor
    paper = gk._tex_mat("receipt_m", paper_tex("receipt", [("SUPERMART", 40, (30, 30, 30))] +
                                              [("item ......... $%d.%02d" % (3 + (i * 7) % 19, (i * 37) % 100), 26, (70, 70, 70))
                                               for i in range(22)], size=(300, 1400), bg=(255, 246, 215)), 0.6)
    segs = []
    RY = -1.75                                                                      # near end of the counter (camera side)
    for name, size, loc in (("rc_a", (1.3, 0.6, 0.02), (11.5, RY, 2.23)),          # along the counter top (grows -x)
                            ("rc_b", (0.02, 0.6, 2.2), (10.86, RY, 1.1)),           # down the front (grows -z)
                            ("rc_c", (0.8, 4.5, 0.02), (10.5, RY, 0.02))):          # unrolling across the floor toward us
        o = bs.box(name, size, (0, 0, 0), paper, 0.0)
        o.location = loc
        segs.append(o)
    # each segment grows from its start edge: animate scale on the growing axis around a moved origin
    printer = bs.box("receipt_printer", (0.7, 0.8, 0.45), (12.4, RY, 2.42), bs.mat("till_m", (0.15, 0.15, 0.17), 0.4), 0.05)
    only_in([printer], 2.0, 4.5)
    for o, axis, t0, t1, anchor in ((segs[0], 0, 2.15, 2.45, (12.1, RY, 2.23)),
                                    (segs[1], 2, 2.45, 2.75, (10.86, RY, 2.22)),
                                    (segs[2], 1, 2.75, 3.05, (10.5, RY + 0.3, 0.03))):
        full = list(o.dimensions)
        o.location = anchor
        me = o.data
        sgn = -1
        for v in me.vertices:                                    # mesh hangs off the anchor toward -x / -z
            co = list(v.co)
            co[axis] = co[axis] - full[axis] / 2 * (1 if axis == 0 else 1)
            v.co = co
        for f, u in ((F(t0) - 1, 0.001), (F(t0), 0.001), (F(t1), 1.0)):
            sc_ = [1.0, 1.0, 1.0]
            sc_[axis] = u
            o.scale = sc_
            o.keyframe_insert("scale", frame=f)
    only_in(segs, 2.0, 4.5)
    ev("printer", 2.15, t1=3.05)
    groc = bs.box("groceries", (0.9, 0.7, 1.0), (11.3, -0.9, 2.7), bs.mat("paperbag", (0.62, 0.45, 0.28), 0.8), 0.04)
    for i, (dx, col) in enumerate(((-0.2, (0.2, 0.6, 0.2)), (0.15, (0.95, 0.8, 0.2)))):
        bs.ell(f"groc_top{i}", (0.25, 0.25, 0.45), (dx, 0, 0.6), bs.mat(f"groc{i}", col, 0.6), seg=10, parent=groc)
    only_in([groc], 2.0, 3.32)
    groc_h = bs.box("groceries_h", (0.9, 0.7, 1.0), (0, 0, 0), bs.mat("paperbag", (0.62, 0.45, 0.28), 0.8), 0.04)
    for i, (dx, col) in enumerate(((-0.2, (0.2, 0.6, 0.2)), (0.15, (0.95, 0.8, 0.2)))):
        bs.ell(f"groch_top{i}", (0.25, 0.25, 0.45), (dx, 0, 0.6), bs.mat(f"groc{i}", col, 0.6), seg=10, parent=groc_h)
    S.attach_to_bone(groc_h, h, "R", offset=(0, 0.75, -0.2), rot=(0, 0, R(90)))
    only_in([groc_h], 3.32, 4.5)

    h.face(F(2.0), "smile")
    S.stand_legs(h, F(2.0))
    S.rest_arms(h, F(2.0))
    key_obj(h.root, F(2.0), tuple(HC), (0, 0, yawc))
    h.fk(F(2.0), ["Head"], [[(LAT, 0)]])
    gk.set_noob_face(cashier, F(2.0), "smile")
    gk.key_joint(cashier, F(2.0), "shL", rx=-60)
    gk.key_joint(cashier, F(2.0), "shR", rx=0)
    # eyes follow the receipt down to the floor
    for t, look, lean in ((2.15, 0, 0), (2.45, 18, 4), (2.75, 34, 10), (3.05, 40, 12)):
        h.fk(F(t), ["Head"], [[(UP, -12 * smooth((t - 2.15) / 0.9)), (LAT, look)]])
        h.fk(F(t), ["Spine"], [[(LAT, lean)]])
    h.face(F(2.40), "worried")
    h.face(F(2.78), "scream")
    ev("gasp", 2.78)
    h.face(F(3.0), "deadpan")
    h.fk(F(3.12), ["Head"], [[(UP, 0), (LAT, 0)]])
    h.fk(F(3.12), ["Spine"], [[(LAT, -3)]])
    h.fk(F(3.24), ["Spine"], [[(LAT, 14)]])                                    # big sigh, shoulders drop
    h.scale_key(F(3.12), "Spine", (0.98, 1.03, 0.98))
    h.scale_key(F(3.26), "Spine", (1.03, 0.96, 1.03))
    h.scale_key(F(3.40), "Spine", (1.0, 1.0, 1.0))
    ev("sigh", 3.10)
    h.face(F(3.20), "sad")
    # picks up his groceries
    h.reach(F(3.20), "R", Vector((11.0, -0.9, 3.3)), pole=(0.9, -0.6, -1.0), root=rootc)
    h.reach(F(3.32), "R", Vector((11.25, -0.9, 3.1)), pole=(0.9, -0.6, -1.0), root=rootc)
    h.fk(F(3.50), ["RArm", "RForeArm"], [arm(h, "R", 20), [(LAT, -30)]])
    for t in (2.2, 2.5, 2.8, 3.1):                                              # cashier: smiles and nods along
        gk.key_joint(cashier, F(t), "neck", rx=(8 if int(t * 10) % 2 else -4))
    # trudges out toward the door, bag in hand
    key_obj(h.root, F(3.50), tuple(HC), (0, 0, yawc))
    key_obj(h.root, F(3.70), tuple(HC + Vector((-0.4, -0.8, 0))), (0, 0, 0))
    key_obj(h.root, F(4.49), tuple(HC + Vector((-0.4, -5.2, 0))), (0, 0, 0))
    for st in S.legs_walk(h, 3.55, 4.49, period=0.46, A=24, K=36):
        ev("step", st + 0.03)
    h.fk(F(3.70), ["Head"], [[(LAT, 16)]])
    gk.key_joint(cashier, F(3.6), "shL", rx=-150)
    for t in (3.7, 3.82, 3.94, 4.06, 4.18):
        gk.key_joint(cashier, F(t), "shL", rx=-155, ry=(12 if int(t * 50) % 2 else -12))
    cam = cam_obj()
    shots(cam, [
        (2.00, 3.06, (15.0, -10.0, 5.8), (10.9, -0.6, 2.8), (14.6, -10.4, 5.4), (10.6, -0.8, 2.0), 30),  # the receipt, all the way down
        (3.06, 3.55, (12.6, -5.0, 4.5), (10.0, 0.3, 4.0), (12.5, -4.8, 4.5), (10.0, 0.3, 4.0), 36),       # his face: sigh
        (3.55, 4.50, (9.2, -13.5, 4.8), (10.2, -2.0, 3.2), (9.6, -13.0, 4.8), (9.8, -3.5, 3.0), 30),    # walks out, cashier waving
    ])

    # ---- GTA: the cashier faints ... police lights, he sprints down the aisle, cash flying
    gk.set_noob_face(cashier, F(6.5), "scared")
    for t in (6.5, 6.62, 6.74):
        sg = 1 if int(t * 50) % 2 else -1
        gk.key_joint(cashier, F(t), "shL", rx=-172 + 3 * sg, ry=4 * sg)
        gk.key_joint(cashier, F(t), "shR", rx=-172 - 3 * sg, ry=-4 * sg)
    gk.key_joint(cashier, F(6.95), "shL", rx=-90)
    gk.key_joint(cashier, F(6.95), "shR", rx=-90)
    gk.set_noob_face(cashier, F(6.95), "shock")
    CR = cashier["root"]
    key_obj(CR, F(7.0), (13.9, 0.6, 0), (0, 0, R(-90)))
    key_obj(CR, F(7.08), (13.9, 0.6, 0), (R(8), 0, R(-90)))                   # sways ...
    key_obj(CR, F(7.38), (14.1, 0.6, 0.4), (R(-88), 0, R(-90)))                # ... and goes down stiff as a board
    key_obj(CR, F(7.44), (14.1, 0.6, 0.62), (R(-86), 0, R(-90)))
    key_obj(CR, F(7.50), (14.1, 0.6, 0.45), (R(-88), 0, R(-90)))
    gk.set_noob_face(cashier, F(7.38), "dazed")
    gk.key_joint(cashier, F(7.38), "shL", rx=-170)
    gk.key_joint(cashier, F(7.38), "shR", rx=-170)
    ev("whoosh_fall", 7.08)
    ev("thud", 7.38)
    # police lights through the store + siren
    lights = []
    for name, col, loc in (("cop_red", (1.0, 0.05, 0.05), (-1.5, -3.0, 7.0)), ("cop_blue", (0.05, 0.2, 1.0), (1.5, -3.0, 7.0))):
        L = bpy.data.lights.new(name, "POINT")
        L.color = col
        L.shadow_soft_size = 1.0
        o = bpy.data.objects.new(name, L)
        o.location = loc
        bpy.context.scene.collection.objects.link(o)
        lights.append((L, name))
    for L, name in lights:
        L.energy = 0.0
        L.keyframe_insert("energy", frame=1)
        L.keyframe_insert("energy", frame=F(7.5) - 1)
        t = 7.5
        while t < 9.0:
            on = (int((t - 7.5) / 0.15) % 2 == 0) == (name == "cop_red")
            L.energy = 2600.0 if on else 0.0
            L.keyframe_insert("energy", frame=F(t))
            t += 0.05
        for fc in bs.fcurves(L.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"
    ev("siren", 7.3, t1=9.0)
    alarm = bpy.data.lights.get("alarm")
    if alarm:
        t = 6.5
        while t <= 9.0:
            alarm.energy = 1500.0 if int((t - 6.5) / 0.12) % 2 == 0 else 0.0
            alarm.keyframe_insert("energy", frame=F(t))
            t += 0.06
    ev("alarm", 6.5, t1=9.0)
    # the hero tears down the aisle toward us, bag and gun, bills spilling behind him
    y0, y1, ta, tb = 15.0, -3.5, 7.5, 8.75
    for f in range(F(ta), F(9.0)):
        t = (f - 1) / FPS
        u = min(1.0, (t - ta) / (tb - ta))
        y = lerp(y0, y1, u)
        bob = 0.12 * abs(math.sin(math.pi * t / 0.15))
        if t > tb:                                                   # skids to a stop, grins into the lens
            y = y1
            bob = 0.0
        key_obj(h.root, f, (0.0, y, bob), (0, 0, 0))
    S.rest_arms(h, F(ta))
    for st in S.legs_walk(h, ta, tb, period=0.30, A=42, K=60):
        ev("step", st + 0.02)
    S.stand_legs(h, F(tb + 0.06))
    h.fk(F(ta), ["LArm", "LForeArm", "LHand"], [arm(h, "L", 70, 0), [(LAT, -10)], S.GUN_ROLL])
    h.fk(F(ta), ["RArm", "RForeArm"], [arm(h, "R", 30, 0), [(LAT, -20)]])
    h.fk(F(ta), ["Spine"], [[(LAT, 12)]])
    h.face(F(ta), "smirk")
    h.fk(F(tb + 0.05), ["Spine"], [[(LAT, -6)]])
    h.fk(F(tb + 0.05), ["LArm", "LForeArm", "LHand"], [arm(h, "L", 150, -10), [(LAT, -40)], S.GUN_ROLL])   # gun up in triumph
    h.fk(F(tb + 0.05), ["RArm", "RForeArm"], [arm(h, "R", 40, 0), [(LAT, -20)]])
    h.face(F(tb + 0.05), "cool")
    ev("cool", tb + 0.05)
    ev("brake", tb - 0.02)
    cash_m = bpy.data.materials.get("cash2")
    rnd = random.Random(9)
    bills = []
    for i in range(26):
        b = bs.box(f"tbill{i}", (0.06, 0.85, 0.45), (0, 0, 0), cash_m, 0.0)
        t0 = ta + 0.05 + 0.045 * i
        if t0 > tb:
            break
        u0 = (t0 - ta) / (tb - ta)
        p0 = Vector((rnd.uniform(-1.4, 1.4), lerp(y0, y1, u0) + 0.6, 3.2 + rnd.uniform(-0.3, 0.4)))
        for k in range(7):
            u = k / 6
            P = p0 + Vector((rnd.uniform(-0.2, 0.2) * u, 1.5 * u, 1.2 * u - 3.0 * u * u))
            P.z = max(P.z, 0.05)
            key_obj(b, F(t0 + 0.6 * u), P, (rnd.uniform(0, 6) * u, rnd.uniform(0, 6) * u, rnd.uniform(0, 6) * u))
        bills.append((b, t0))
    for b, t0 in bills:
        an.kvis(b, 1, False)
        an.kvis(b, F(t0), True)
    ev("cash", 7.6, t1=8.6)
    shots(cam, [
        (6.50, 7.50, (8.0, -7.5, 5.2), (13.8, 0.6, 3.2), (8.3, -7.1, 5.0), (14.6, 0.6, 2.2), 30),     # the cashier faints
        (7.50, 9.00, (0.6, -10.5, 4.6), (0.0, 4.0, 3.2), (0.6, -11.2, 4.4), (0.0, 0.0, 3.4), 30),      # down the aisle at us
    ])
    an.shake_cam(cam, F(7.38), F(7.48), 0.04, seed=22)


# =================================================================== roof
def after_roof():
    C = S.CTX
    h, HOSP, crutch, casts = C["h"], C["HOSP"], C["crutch"], C["casts"]
    LAND, EDGE, dust, spread = C["LAND"], C["EDGE"], C["dust"], C["spread"]
    ev = S.ev
    # ---- real life: the nurse brings the bill. He faints.
    nurse = gk.noob("nurse", loc=(67.0, -1.3, 0), rot_z=R(90), shirt=(0.55, 0.85, 0.85), pants=(0.55, 0.85, 0.85),
                    skin=(0.85, 0.62, 0.45), faces=("smile", "shock", "scared", "dazed"))
    only_in([nurse["root"]], 2.0, 4.5)
    gk.set_noob_face(nurse, F(2.0), "smile")
    clip = bs.box("bill_clip", (0.9, 0.06, 1.2), (0, -0.55, -1.6), bs.mat("bill_paper", (0.98, 0.98, 0.96), 0.6), 0.02,
                  parent=nurse["J"]["shR"])
    only_in([clip], 2.0, 4.5)
    for t, x in ((2.0, 65.5), (2.6, 62.5)):
        key_obj(nurse["root"], F(t), (x, -1.3, 0), (0, 0, R(90)))
    for i, t in enumerate([2.0 + 0.1 * j for j in range(7)]):
        gk.key_joint(nurse, F(t), "hipL", rx=(25 if i % 2 else -25))
        gk.key_joint(nurse, F(t), "hipR", rx=(-25 if i % 2 else 25))
    gk.key_joint(nurse, F(2.62), "hipL", rx=0)
    gk.key_joint(nurse, F(2.62), "hipR", rx=0)
    gk.key_joint(nurse, F(2.0), "shR", rx=-30)
    gk.key_joint(nurse, F(2.72), "shR", rx=-30)
    gk.key_joint(nurse, F(2.88), "shR", rx=-95)                                # holds the bill out to him
    gk.key_joint(nurse, F(3.5), "shR", rx=-95)
    gk.key_joint(nurse, F(3.62), "shR", rx=-40)
    gk.set_noob_face(nurse, F(3.62), "shock")
    for t in (2.1, 2.3, 2.5):
        ev("step", t)
    ev("paper", 2.86)
    # the bill itself (insert shot)
    bill_m = gk._tex_mat("bill_m", paper_tex("hospital_bill", [
        ("CITY HOSPITAL", 54, (40, 120, 85)), ("", 20, (0, 0, 0)), ("Patient: fell off roof", 30, (60, 60, 60)),
        ("X-rays .......... $2,300", 30, (60, 60, 60)), ("Casts x3 ........ $6,900", 30, (60, 60, 60)),
        ("Crutches ......... $480", 30, (60, 60, 60)), ("Neck brace ..... $1,250", 30, (60, 60, 60)),
        ("Stay, 3 nights .. $73,570", 30, (60, 60, 60)), ("", 20, (0, 0, 0)), ("TOTAL DUE", 46, (30, 30, 30)),
        ("$84,500.00", 76, (200, 30, 30))]), 0.7)
    bill = plane("bill_insert", 3.0, 4.0, bill_m, (80.0, -1.0, 4.0), (R(90), 0, 0))
    only_in([bill], 3.0, 3.42)
    ev("sting_sad", 3.02)
    # hero: sways on the crutches as before, then sees it
    f = F(2.0)
    while f < F(3.55):
        t = (f - 1) / FPS
        sway = math.sin(2 * math.pi * 1.6 * (t - 0.95))
        root_p = HOSP + Vector((0.12 * sway, 0, 0))
        key_obj(h.root, f, tuple(root_p), (0, R(3) * sway, 0))
        for s, sx in (("R", 1), ("L", -1)):
            base = HOSP + Vector((sx * 1.85 + 0.12 * sway, -0.35, 0))
            key_obj(crutch[s], f, tuple(base), (0, R(-sx * 6) + R(3) * sway, 0))
            if f % 2 == 1:
                grip = base + Vector((-sx * 0.25, -0.1, 2.5))
                h.reach(f, s, grip, pole=(sx * 1.0, 0.4, -1.0), root=(tuple(root_p), 0.0))
        f += 1
    only_in(list(casts), 2.0, 4.5)
    for s in "RL":
        only_in([crutch[s]], 2.0, 4.5)
    h.face(F(2.0), "sad")
    h.fk(F(2.0), ["Spine"], [[(LAT, 10)]])
    h.fk(F(2.0), ["LUpLeg", "LLeg", "LFoot"], [[(LAT, -25)], [(LAT, 50)], []])
    h.fk(F(4.49), ["LUpLeg", "LLeg", "LFoot"], [[(LAT, -25)], [(LAT, 50)], []])
    h.fk(F(2.0), ["Head"], [[(UP, 0), (LAT, 10)]])
    h.fk(F(2.5), ["Head"], [[(UP, 30), (LAT, 6)]])                            # looks at the nurse
    h.face(F(2.55), "worried")
    h.fk(F(2.95), ["Head"], [[(UP, 30), (LAT, 18)]])                          # reads the bill
    h.face(F(3.42), "scream")
    h.fk(F(3.42), ["Head"], [[(UP, 0), (LAT, -14)]])
    h.fk(F(3.42), ["Spine"], [[(LAT, -8)]])
    ev("gasp", 3.42)
    # ... and keels over sideways, stiff, crutches clattering down
    P = HOSP.copy()
    key_obj(h.root, F(3.55), tuple(P), (0, 0, 0))
    key_obj(h.root, F(3.86), tuple(P + Vector((-0.2, 0, 0.75))), (0, R(-90), 0))
    key_obj(h.root, F(3.92), tuple(P + Vector((-0.2, 0, 0.95))), (0, R(-88), 0))
    key_obj(h.root, F(3.98), tuple(P + Vector((-0.2, 0, 0.75))), (0, R(-90), 0))
    h.face(F(3.70), "closed")
    for s, sx in (("R", 1), ("L", -1)):
        base = HOSP + Vector((sx * 1.85, -0.35, 0))
        key_obj(crutch[s], F(3.55), tuple(base), (0, R(-sx * 6), 0))
        key_obj(crutch[s], F(3.85 + 0.05 * (sx > 0)), tuple(base + Vector((0, -0.6, 0.07))), (R(88), 0, R(sx * 20)))
    for s in "RL":
        h.fk(F(3.62), [s + "Arm", s + "ForeArm"], [arm(h, s, 0, -60), [(LAT, -5)]])
    ev("whoosh_fall", 3.58)
    ev("thud", 3.86)
    ev("crutch", 3.88)
    ev("crutch", 3.95)
    ev("sad", 4.0)
    cam = cam_obj()
    shots(cam, [
        (2.00, 3.00, (61.2, -16.5, 5.0), (61.2, -0.8, 3.6), (61.3, -16.0, 5.0), (61.3, -0.8, 3.6), 30),   # nurse walks in with the bill
        (3.00, 3.42, (80.0, -6.2, 4.0), (80.0, -1.0, 4.0), (80.0, -5.9, 4.0), (80.0, -1.0, 4.0), 30),     # insert: the bill
        (3.42, 4.50, (60.0, -12.5, 4.6), (59.5, -0.8, 3.4), (59.8, -12.0, 4.2), (58.8, -0.8, 2.4), 30),    # he keels over
    ])
    an.shake_cam(cam, F(3.86), F(3.98), 0.06, seed=33)

    # ---- GTA: looks back up at the roof ... respawns up there and backflips off it, superhero landing
    for o in list(casts) + [crutch["R"], crutch["L"]]:
        for ob in [o] + list(o.children_recursive):
            an.kvis(ob, F(6.5), False)
    STR = LAND + Vector((3.8, 0.6, 0))
    key_obj(h.root, F(6.5), tuple(STR), (0, 0, R(-90)))
    key_obj(h.root, F(6.62), tuple(STR + Vector((0.3, 0, 0))), (0, 0, R(-90)))
    for st in S.legs_walk(h, 6.5, 6.62, period=0.44, A=26, K=40):
        ev("step", st + 0.03)
    S.stand_legs(h, F(6.68))
    key_obj(h.root, F(6.80), tuple(STR + Vector((0.3, 0, 0))), (0, 0, R(-20)))     # stops, turns back
    h.face(F(6.5), "cool")
    h.fk(F(6.80), ["Head"], [[(UP, 0), (LAT, 0)]])
    h.fk(F(7.0), ["Head"], [[(UP, 10), (LAT, -30)]])                           # looks up at the roof
    h.fk(F(7.0), ["Spine"], [[(LAT, -6)]])
    h.face(F(7.05), "smirk")
    ev("evil", 7.05)
    S.rest_arms(h, F(6.6))
    # respawn on the roof edge, facing the house: crouch, spring, a full backflip, land in a crouch
    hc = 2.4                                                                   # flip around the hips, not the feet
    E = Vector(EDGE)
    key_obj(h.root, F(7.25) - 1, tuple(STR + Vector((0.3, 0, 0))), (0, 0, R(-20)))
    key_obj(h.root, F(7.25), tuple(E), (0, 0, R(180)))                         # respawned up there (on the cut)
    key_obj(h.root, F(7.30), tuple(E), (0, 0, R(180)))
    h.fk(F(7.30), ["Head"], [[]])
    h.fk(F(7.30), ["Spine"], [[(LAT, 0)]])
    S.stand_legs(h, F(7.30))
    h.face(F(7.30), "cool")
    for s in "RL":
        h.fk(F(7.30), [s + "Arm", s + "ForeArm"], [arm(h, s), [(LAT, -8)]])
        h.fk(F(7.52), [s + "Arm", s + "ForeArm"], [arm(h, s, -40, 10), [(LAT, -10)]])       # arms swing back
        h.fk(F(7.60), [s + "Arm", s + "ForeArm"], [arm(h, s, 170, -5), [(LAT, -10)]])      # ... and up
        h.fk(F(7.52), [s + "UpLeg", s + "Leg", s + "Foot"], [[(LAT, -50)], [(LAT, 90)], [(LAT, -40)]])
        h.fk(F(7.62), [s + "UpLeg", s + "Leg", s + "Foot"], [[], [], []])
    key_obj(h.root, F(7.52), tuple(E + Vector((0, 0, -0.9))), (0, 0, R(180)))
    t0, t1 = 7.60, 8.30
    Hs = E + Vector((0, 0, hc))
    He = LAND + Vector((0, 0, hc))
    f = F(t0)
    while f <= F(t1):
        t = (f - 1) / FPS
        u = (t - t0) / (t1 - t0)
        hip = Hs.lerp(He, u) + Vector((0, 0, 3.2 * 4 * u * (1 - u) - 1.0 * u * u))
        hip.z = max(hip.z, He.z)
        ang = -2 * math.pi * smooth(min(1, u / 0.85))
        rot = Euler((ang, 0, R(180)))
        root = hip - rot.to_matrix() @ Vector((0, 0, hc))
        key_obj(h.root, f, tuple(root), tuple(rot))
        f += 1
    for s in "RL":                                                             # tuck through the flip
        h.fk(F(7.80), [s + "UpLeg", s + "Leg", s + "Foot"], [[(LAT, -95)], [(LAT, 120)], [(LAT, -20)]])
        h.fk(F(7.80), [s + "Arm", s + "ForeArm"], [arm(h, s, 60, 10), [(LAT, -80)]])
        h.fk(F(8.10), [s + "UpLeg", s + "Leg", s + "Foot"], [[(LAT, -20)], [(LAT, 30)], []])
        h.fk(F(8.10), [s + "Arm", s + "ForeArm"], [arm(h, s, 90, -40), [(LAT, -10)]])
    h.face(F(7.62), "smirk")
    ev("whoosh_fall", 7.62)
    ev("whoosh_fall", 7.95)
    # superhero landing: one knee down, fist on the ground
    key_obj(h.root, F(t1) + 1, tuple(LAND + Vector((0, 0, -0.9))), (R(-15), 0, R(180)))
    key_obj(h.root, F(8.55), tuple(LAND + Vector((0, 0, -0.9))), (R(-15), 0, R(180)))
    h.fk(F(8.33), ["RUpLeg", "RLeg", "RFoot"], [[(LAT, -90)], [(LAT, 95)], [(LAT, 0)]])
    h.fk(F(8.33), ["LUpLeg", "LLeg", "LFoot"], [[(LAT, -10)], [(LAT, 100)], [(LAT, -40)]])
    h.fk(F(8.33), ["RArm", "RForeArm"], [arm(h, "R", 20, -5), [(LAT, -10)]])
    h.fk(F(8.33), ["LArm", "LForeArm"], [arm(h, "L", 60, -40), [(LAT, -20)]])
    h.fk(F(8.33), ["Spine"], [[(LAT, 18)]])
    h.fk(F(8.33), ["Head"], [[(LAT, -20)]])
    dust(8.30)
    ev("thud", 8.30)
    ev("crack", 8.32)
    # stands, turns to us: shades, thumbs up
    key_obj(h.root, F(8.66), tuple(LAND), (0, 0, R(180)))
    key_obj(h.root, F(8.86), tuple(LAND), (0, 0, R(360)))
    S.stand_legs(h, F(8.68))
    h.fk(F(8.68), ["Spine"], [[(LAT, -4)]])
    h.fk(F(8.68), ["Head"], [[(LAT, -8)]])
    h.fk(F(8.68), ["LArm", "LForeArm"], [arm(h, "L"), [(LAT, -8)]])
    h.fk(F(8.70), ["RArm", "RForeArm"], [arm(h, "R"), [(LAT, -8)]])
    h.fk(F(8.84), ["RArm", "RForeArm"], [arm(h, "R", 60, 10), [(LAT, -95)]])   # thumbs up
    h.face(F(8.80), "cool")
    ev("cool", 8.82)
    cam = cam_obj()
    shots(cam, [
        (6.50, 7.25, (5.0, -11.5, 4.2), (3.6, -2.0, 3.0), (5.4, -11.0, 3.6), (4.0, -2.0, 4.0), 30),      # turns, looks up at the roof
        (7.25, 8.62, (7.0, -19.0, 7.0), (0.0, 0.0, 4.4), (6.5, -18.0, 5.0), (0.0, -1.5, 2.4), 30),       # the backflip
        (8.62, 9.00, (0.4, -9.8, 3.8), (0.0, -2.6, 3.4), (0.3, -9.2, 3.8), (0.0, -2.6, 3.4), 34),         # cool, thumbs up
    ])
    an.shake_cam(cam, F(8.30), F(8.45), 0.08, seed=34)


# =================================================================== traffic
def after_traffic():
    C = S.CTX
    h, RC, PARK, yaw_r, seat_local, weave = C["h"], C["RC"], C["PARK"], C["yaw_r"], C["seat_local"], C["weave"]
    ev = S.ev
    # ---- real life: a honk wakes him ... nothing has moved. Forehead onto the wheel: HOOONK.
    zs = [bpy.data.objects.get(f"z{i}") for i in range(3)]
    zs = [z for z in zs if z]
    for i, zl in enumerate(zs):                         # the Zzz keep floating until he wakes
        an.kvis(zl, F(2.0), True)
        p = Vector(zl.location)
        for k_, t in enumerate((2.0, 2.5)):
            zl.location = p + Vector((0.3 * k_, 0, 0.5 * k_))
            zl.keyframe_insert("location", frame=F(t))
        an.kvis(zl, F(2.5), False)
    ev("snore", 2.0, t1=2.48)
    ev("traffic_amb", 2.0, t1=4.5)
    h.face(F(2.0), "closed")
    h.fk(F(2.0), ["Head"], [[(LAT, 30)]])
    for s in "RL":
        h.fk(F(2.0), [s + "Arm", s + "ForeArm"], [arm(h, s, 35, 12), [(LAT, -20)]])
    ev("honk", 2.50)
    ev("honk", 2.62)
    h.face(F(2.52), "scream")                                                  # jolts awake
    h.fk(F(2.56), ["Head"], [[(LAT, -12)]])
    h.fk(F(2.56), ["Spine"], [[(LAT, -10)]])
    for s in "RL":
        h.fk(F(2.56), [s + "Arm", s + "ForeArm"], [arm(h, s, 95, -20), [(LAT, -30)]])
        h.fk(F(2.80), [s + "Arm", s + "ForeArm"], [arm(h, s, 55, 12), [(LAT, -40)]])
    ev("gasp", 2.52)
    h.face(F(2.75), "worried")
    for t, look in ((2.80, 0), (2.95, 35), (3.10, -35), (3.25, 0)):           # looks around ... the jam hasn't moved
        h.fk(F(t), ["Head"], [[(UP, look), (LAT, 0)]])
    h.fk(F(2.80), ["Spine"], [[(LAT, 0)]])
    h.face(F(3.25), "deadpan")
    h.fk(F(3.50), ["Spine"], [[(LAT, 0)]])
    h.fk(F(3.50), ["Head"], [[(LAT, -6)]])
    h.fk(F(3.66), ["Spine"], [[(LAT, 22)]])                                    # forehead onto the wheel
    h.fk(F(3.66), ["Head"], [[(LAT, 38)]])
    h.face(F(3.62), "closed")
    ev("honk_long", 3.68, t1=4.5)
    ev("sad", 3.9)
    for f in range(F(2.0), F(4.5)):
        t = (f - 1) / FPS
        jolt = 0.12 * math.exp(-((t - 2.55) / 0.05) ** 2)
        p = PARK + Vector((0, 0, jolt))
        key_obj(RC, f, tuple(p), (0, 0, yaw_r))
        sw = p + Euler((0, 0, yaw_r)).to_matrix() @ seat_local + Vector((0, 0, -2.0 + 0.35))
        key_obj(h.root, f, tuple(sw), (0, 0, yaw_r + R(90)))
    cam = cam_obj()
    shots(cam, [
        (2.00, 3.40, (-5.6, 0.6, 5.0), (2.0, 2.4, 3.7), (-5.3, 0.7, 4.9), (2.0, 2.4, 3.7), 34),           # sleeping ... HONK ... looks around
        (3.40, 3.80, (-4.6, 0.9, 4.7), (2.0, 2.4, 3.6), (-4.4, 1.0, 4.6), (2.0, 2.4, 3.5), 38),           # closer: deadpan ... thunk
        (3.80, 4.50, (8.0, -6.0, 14.0), (0.0, 3.0, 0.0), (14.0, -8.0, 24.0), (-4.0, 4.0, 0.0), 30),       # rise up over the endless jam
    ])
    an.shake_cam(cam, F(2.50), F(2.62), 0.03, seed=42)

    # ---- GTA: handbrake drift to a stop, a wave to the jam, then gone (sirens coming)
    x0 = -78.0
    SIDE = Vector((x0, -1.9, 0))
    STOPP = Vector((-82.0, -7.5, 0))                   # spins out onto the open plaza, clear of the jam

    def car(t):
        if t < 7.2:
            u = smooth((t - 6.5) / 0.7)
            p = SIDE.lerp(STOPP, 1 - (1 - u) ** 2)
            return p, yaw_r + R(-180) * u, R(4) * math.sin(math.pi * u)        # handbrake: swings round 180 deg
        if t < 8.30:
            return STOPP, yaw_r + R(-180), 0.0
        u = (t - 8.30) / 0.7
        p = STOPP + Vector((30.0 * u ** 1.8, 0, 0))                               # floors it back up the plaza
        return p, yaw_r + R(-180), R(-3) * math.sin(math.pi * min(1, u * 2))

    for f in range(F(6.5), F(9.0)):
        t = (f - 1) / FPS
        p, hd, roll = car(t)
        rot = (roll, 0, hd)
        key_obj(RC, f, tuple(p), rot)
        sw = p + Euler(rot).to_matrix() @ seat_local + Vector((0, 0, -2.0 + 0.35))
        key_obj(h.root, f, tuple(sw), (roll, 0, hd + R(90)))
    ev("screech", 6.5, t1=7.2)
    ev("engine", 6.5, t1=7.0)
    ev("rev", 8.15)
    ev("rev", 8.30)
    ev("screech", 8.32, t1=8.7)
    ev("engine", 8.3, t1=9.0)
    ev("siren", 7.4, t1=9.0)
    h.face(F(6.5), "cool")
    for s in "RL":
        h.fk(F(6.5), [s + "Arm", s + "ForeArm"], [arm(h, s, 62, 14), [(LAT, -35)]])
    h.fk(F(6.5), ["Spine"], [[(FWD, -6), (LAT, -4)]])
    h.fk(F(7.0), ["Spine"], [[(FWD, 8), (LAT, -4)]])
    h.fk(F(7.25), ["Spine"], [[(FWD, 0), (LAT, -4)]])
    h.fk(F(7.40), ["Head"], [[(UP, -40), (LAT, 0)]])                           # looks back at the jam
    h.face(F(7.45), "smirk")
    for k, t in enumerate((7.50, 7.62, 7.74, 7.86, 7.98)):                     # a cheeky wave
        h.fk(F(t), ["LArm", "LForeArm"], [arm(h, "L", 150, -15), [(LAT, -15 + (25 if k % 2 else -25))]])
    h.fk(F(8.12), ["LArm", "LForeArm"], [arm(h, "L", 62, 14), [(LAT, -35)]])
    h.fk(F(8.12), ["Head"], [[(UP, 0), (LAT, 0)]])
    h.face(F(8.15), "cool")
    h.fk(F(8.30), ["Spine"], [[(FWD, -8), (LAT, -4)]])
    shots(cam, [
        (6.50, 7.30, (-68.0, -19.0, 6.0), (-80.0, -5.0, 1.6), (-68.5, -18.5, 6.0), (-81.5, -6.5, 1.6), 30),   # the drift
        (7.30, 8.25, (-73.0, -10.2, 4.8), (-82.3, -8.0, 3.5), (-73.3, -10.0, 4.8), (-82.3, -8.0, 3.5), 34),   # the wave
        (8.25, 9.00, (-66.0, -18.0, 6.0), (-80.0, -7.0, 1.6), (-66.0, -18.0, 6.0), (-62.0, -7.0, 1.6), 30),   # gone
    ])
    an.shake_cam(cam, F(6.5), F(7.2), 0.02, seed=43)


AFTER = {"taxi": after_taxi, "shop": after_shop, "roof": after_roof, "traffic": after_traffic}


def extend(mod, gag):
    global S
    S = mod
    sc = bpy.context.scene
    old = snapshot(range(1, 401))
    shift_timeline()
    # exactness check: the original frames must evaluate exactly as before
    worst = 0.0
    for fc in all_fcurves():
        key = fkey(fc)
        if key not in old:
            continue
        for i, f in enumerate(range(1, 401)):
            nf = f if f <= CUT else f + SHIFT
            worst = max(worst, abs(fc.evaluate(nf) - old[key][i]))
    print("timeline shift: worst deviation on original frames", worst)
    bad = []
    for fc in all_fcurves():
        key = fkey(fc)
        if key not in old:
            continue
        for i, f in enumerate(range(1, 401)):
            nf = f if f <= CUT else f + SHIFT
            dv = abs(fc.evaluate(nf) - old[key][i])
            if dv > 1e-4:
                bad.append((dv, key, f, [ (round(k.co[0]), k.interpolation) for k in fc.keyframe_points if abs(k.co[0]-nf) < 12]))
                break
    bad.sort(key=lambda b: -b[0])
    for b_ in bad[:12]:
        print("  DEV", b_)
    print("  deviating curves:", len(bad))
    v451 = {fkey(fc): fc.evaluate(CUT + SHIFT + 1) for fc in all_fcurves()}
    sc.frame_set(CUT)
    AFTER[gag]()
    h = S.HEROES[0] if S.HEROES else None
    if h:
        acting(h, [RA, GA])
    print("smoothed new keys:", smooth_new_keys())
    seal_windows(v451)
    if h:
        print("aftermath sign flips:", fix_quat_signs(h.arm, [RA, GA]),
              "| speed passes:", an.limit_arm_speed(h.arm, max_deg=9.0, iters=200, skip=[(1, CUT + 3), (CUT + SHIFT - 3, 653)]))
    # final check again (the speed limiter and sealing must leave the original frames alone)
    worst = 0.0
    for fc in all_fcurves():
        key = fkey(fc)
        if key not in old or ".rotation_quaternion" in fc.data_path:
            continue                                   # quaternions: checked as rotations below
        for i, f in enumerate(range(1, 401)):
            nf = f if f <= CUT else f + SHIFT
            worst = max(worst, abs(fc.evaluate(nf) - old[key][i]))
    qworst = 0.0
    from mathutils import Quaternion
    groups = {}
    for fc in all_fcurves():
        if fc.data_path.endswith(".rotation_quaternion") and fkey(fc) in old:
            groups.setdefault((fc.id_data.name, fc.data_path), {})[fc.array_index] = fc
    for (nm, dp), d in groups.items():
        if len(d) < 4:
            continue
        for i, f in enumerate(range(1, 401)):
            nf = f if f <= CUT else f + SHIFT
            qa = Quaternion([old[(nm, dp, j)][i] for j in range(4)]).normalized()
            qb = Quaternion([d[j].evaluate(nf) for j in range(4)]).normalized()
            qworst = max(qworst, math.degrees(2 * math.acos(min(1.0, abs(qa.dot(qb))))))
    for fc in all_fcurves():
        key = fkey(fc)
        if key not in old or ".rotation_quaternion" in fc.data_path:
            continue
        for i, f in enumerate(range(1, 401)):
            nf = f if f <= CUT else f + SHIFT
            if abs(fc.evaluate(nf) - old[key][i]) > 1e-3:
                print("  POSTDEV", key, "frame", nf, old[key][i], fc.evaluate(nf))
                break
    print("after aftermath: worst deviation on original frames", worst, "| worst bone rotation deviation (deg)", qworst)
    print("after aftermath: worst deviation on original frames", worst)
    sc.frame_start, sc.frame_end = 1, NF
