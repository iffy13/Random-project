"""'Real Life vs GTA 6' test short, with our bacon-hair hero. 100 fps, built one situation (gag) at a time.

  python3 scene/gta_short.py build  <gag> <out_dir>          gag = taxi | shop | roof | traffic
  python3 scene/gta_short.py render <gag> <out_dir> <start> <end> [W H samples]

Each gag is 4 s: 0-2 s "Situations in Real Life", 2-4 s "Situations in GTA 6" (captions are added in the edit).
Sound cues go to <out_dir>/events_<gag>.json for make_audio_gta.py.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Euler, Matrix, Vector

import anim as an
import build_scene as bs
import gta_kit as gk

FPS = 100
R = math.radians
LAT, FWD, UP = (1, 0, 0), (0, 1, 0), (0, 0, 1)
EVENTS = []
CTX = {}                                                  # each gag's locals, for its aftermath beats
T_HALF, T_END = 2.0, 4.0
NF = int(T_END * FPS)


def F(t):
    return int(round(t * FPS)) + 1


def ev(name, t, **kw):
    EVENTS.append({"name": name, "t": round(float(t), 3), **kw})


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def lerp(a, b, u):
    return a + (b - a) * u


REST_OUT = -10
HEAD_TURN = float(os.environ.get("HEAD_TURN", -28))
BR_UP = float(os.environ.get("BR_UP", 100)); BR_IN = float(os.environ.get("BR_IN", 10)); BR_EL = float(os.environ.get("BR_EL", -70))
GUN_ROLL = [((0, 1, 0), -140)]                     # forearm roll that turns the fist's hole downward
AIM_UP = float(os.environ.get("AIM_UP", 88)); AIM_IN = float(os.environ.get("AIM_IN", 0))   # arm level, swung in toward the cashier


def arm(h, side, raise_fwd=0.0, out=0.0):
    """Upper-arm pose: raise_fwd degrees forward/up, out = more (-) or less (+) away from the body."""
    return [(FWD, h.sd[side] * (h.arms_down + REST_OUT + out)), (LAT, -raise_fwd)]


def rest_arms(h, f, el=-8):
    for s in "RL":
        h.fk(f, [s + "Arm", s + "ForeArm"], [arm(h, s), [(LAT, el)]])


def sit(h, f):
    """Seated: thighs forward, shins down."""
    for s in "RL":
        h.fk(f, [s + "UpLeg", s + "Leg", s + "Foot"], [[(LAT, -88)], [(LAT, 85)], [(LAT, 0)]])


def stand_legs(h, f):
    for s in "RL":
        h.fk(f, [s + "UpLeg", s + "Leg", s + "Foot"], [[], [], []])


# ------------------------------------------------------------------ acting layer (all gags)
FACE_LOG = []                                             # (frame, name) of every expression change
HEROES = []
_orig_face = an.Hero.face


def _logged_face(self, frame, name):
    FACE_LOG.append((frame, name))
    if self not in HEROES:
        HEROES.append(self)
    return _orig_face(self, frame, name)


an.Hero.face = _logged_face
BLINK_OF = {"smile": "blink", "deadpan": "blinkdp", "sad": "blinkdp", "worried": "blinkdp", "angry": "blinkdp",
            "smirk": "blinkdp"}


def finish_acting():
    """Natural blinks every ~1-1.6 s on open-eyed faces, and a slow breath in the upper spine."""
    import random as _r
    if not HEROES:
        return
    h = HEROES[0]
    log = sorted(FACE_LOG)
    rnd = _r.Random(3)

    def face_at(f):
        cur = None
        for fr, n in log:
            if fr <= f:
                cur = n
        return cur

    changes = [fr for fr, _ in log]
    t = 0.55
    while t < T_END - 0.2:
        f = F(t)
        cur = face_at(f)
        if cur in BLINK_OF and all(abs(f - c) > 14 for c in changes):
            _orig_face(h, f, BLINK_OF[cur])
            _orig_face(h, f + 9, cur)
            t += rnd.uniform(1.0, 1.6)
        else:
            t += 0.1
    t = 0.0
    while t <= T_END:                                     # breathing: a gentle rise/fall of the chest
        h.fk(F(t), ["Spine1"], [[(LAT, 1.6 * math.sin(2 * math.pi * t / 1.15))]])
        t += 0.1


def shots(cam, plan):
    """plan: list of (t0, t1, loc0, tgt0, loc1, tgt1, lens). Hard cuts between shots, smooth moves inside."""
    for t0, t1, l0, g0, l1, g1, lens in plan:
        an.key_cam(cam, F(t0), l0, g0, lens=lens)
        an.key_cam(cam, F(t1) - 1, l1, g1, lens=lens)
    ends = {F(t1) - 1 for _, t1, *_ in plan}
    for fc in bs.fcurves(cam.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT" if int(round(kp.co[0])) in ends else "BEZIER"
    if cam.data.animation_data and cam.data.animation_data.action:
        for fc in bs.fcurves(cam.data.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT" if int(round(kp.co[0])) in ends else "BEZIER"


def key_obj(o, f, loc, rot):
    o.location = loc
    o.rotation_euler = rot
    o.keyframe_insert("location", frame=f)
    o.keyframe_insert("rotation_euler", frame=f)


def base_scene(w, h_, samples, seed=3, x_len=60):
    sc = an.era_scene("2026", w, h_, samples, frames=NF, fps=FPS)
    gk.daylight(sc)
    gk.city_street(seed=seed, x_len=x_len)
    return sc


# =============================================================== gag 1: the taxi
def gag_taxi(w=270, h_=480, samples=6):
    sc = base_scene(w, h_, samples)
    HERO = Vector((0.0, -1.1, 0.25))
    LANE_Y = 2.6
    taxi = gk.car("taxi", "taxi", "taxi", door=True)
    T = taxi["root"]
    yaw_c = R(180)                                          # drives toward -x (screen left)
    drv = gk.noob("driver", shirt=(0.95, 0.95, 0.95), pants=(0.15, 0.15, 0.2), skin=(0.85, 0.62, 0.42),
                  faces=("smile", "shock", "scared", "dazed", "angry"))
    h = an.Hero(loc=tuple(HERO), rot_z=0, arms_down=24)
    sc.render.fps, sc.render.fps_base = FPS, 1.0
    for s in "RL":
        h.fk(1, [s + "Arm", s + "ForeArm"], [arm(h, s), [(LAT, -8)]])

    def car_at(t):
        """Taxi path. RL: cruises past without slowing. GTA: pulls up beside him, waits, then floors it."""
        if t < T_HALF:
            x = lerp(26.0, -30.0, (t - 0.0) / 2.0)
            return Vector((x, LANE_Y, 0)), 0.0
        STOP = 2.2
        if t < 2.55:                                        # brakes to a stop in front of him (squash forward)
            u = smooth((t - T_HALF) / 0.55)
            x = lerp(14.0, STOP, 1 - (1 - u) ** 2)
            return Vector((x, LANE_Y, 0)), R(-3) * math.sin(math.pi * u)
        if t < 3.50:
            return Vector((STOP, LANE_Y, 0)), 0.0
        u = (t - 3.50) / 0.50                               # wheel-spin start, then gone
        x = STOP - 30.0 * u ** 1.8
        return Vector((x, LANE_Y, 0)), R(4) * math.sin(math.pi * min(1, u * 2))

    seat_local = taxi["seat"].location.copy() * T.scale[0]
    hop_x = None
    f = 1
    while f <= NF:
        t = (f - 1) / FPS
        p, pitch = car_at(t)
        key_obj(T, f, p, (0, pitch, yaw_c))
        seat_w = p + Euler((0, pitch, yaw_c)).to_matrix() @ seat_local
        # the driver sits in it until he is pulled out at 3.02
        if t < 3.02:
            key_obj(drv["root"], f, seat_w + Vector((0, 0, -2.0 * 0.92 + 0.35)), (0, 0, yaw_c + R(90)))
        f += 1
    # driver seated pose (and steering), then the yank: out through the open door, then a flop onto the road
    for k in ("hipL", "hipR"):
        gk.key_joint(drv, 1, k, rx=-90)
    for k in ("shL", "shR"):
        gk.key_joint(drv, 1, k, rx=-60)
    gk.set_noob_face(drv, 1, "smile")
    gk.set_noob_face(drv, F(2.9), "shock")
    p_stop, _ = car_at(3.0)
    Mc = Euler((0, 0, yaw_c)).to_matrix()
    seat_stop = p_stop + Mc @ seat_local + Vector((0, 0, -2.0 * 0.92 + 0.35))
    sc.frame_set(F(3.0))
    hinge_w = taxi["door_hinge"].matrix_world.translation.copy()
    door_mid = hinge_w + Mc @ Vector((-0.62 * T.scale[0], 0, 0))           # centre of the door opening
    out_pt = Vector((door_mid.x - 1.0, door_mid.y - 1.0, seat_stop.z + 0.3))   # just outside the door, already heading left
    land = Vector((door_mid.x - 5.0, -0.9, 0.25))                          # on the sidewalk, well to camera-left (clear of him)
    for k in range(0, 13):                                                  # dragged out sideways
        u = smooth(k / 12)
        key_obj(drv["root"], F(3.02 + 0.12 * k / 12), seat_stop.lerp(out_pt, u), (R(-15) * u, 0, yaw_c + R(90) + R(25) * u))
    for k in range(1, 19):                                                  # flung, tumbling, onto his back
        u = k / 18
        P = out_pt.lerp(land + Vector((0, 0, 0.45)), u) + Vector((0, 0, 2.2 * 4 * u * (1 - u)))
        key_obj(drv["root"], F(3.14 + 0.20 * k / 18), P, (R(-15) + R(-75) * u, R(20) * u, yaw_c - R(65) + R(155) * u))
    key_obj(drv["root"], F(3.40), land + Vector((0, 0, 0.62)), (R(-90), 0, R(90)))   # bounce, lying along the curb
    key_obj(drv["root"], F(3.47), land + Vector((0, 0, 0.45)), (R(-90), 0, R(90)))
    key_obj(drv["root"], F(4.0), land + Vector((0, 0, 0.45)), (R(-90), 0, R(90)))
    for k, rx in (("hipL", -20), ("hipR", 10), ("shL", -150), ("shR", -120)):
        gk.key_joint(drv, F(3.30), k, rx=rx)
    gk.set_noob_face(drv, F(3.36), "dazed")
    ev("yank", 3.02)
    ev("thud", 3.34)
    ev("dizzy", 3.48)

    # ---------------- hero, real life: hopeful wave, taxi zooms by, arm sinks, sad
    h.face(1, "worried")
    for k, t in enumerate([0.12 + 0.13 * i for i in range(12)]):
        h.fk(F(t), ["RArm", "RForeArm"], [arm(h, "R", 165, -8), [(LAT, -10 + (22 if k % 2 else -22))]])
    h.fk(F(1.72), ["RArm", "RForeArm"], [arm(h, "R", 165, -8), [(LAT, -10)]])
    h.fk(F(1.95), ["RArm", "RForeArm"], [arm(h, "R", 20), [(LAT, -8)]])
    h.face(F(1.55), "sad")
    h.fk(F(1.6), ["Head"], [[(UP, 0)]])
    h.fk(F(1.9), ["Head"], [[(UP, 30), (LAT, 4)]])        # turns to watch it go
    # he turns three-quarters to watch the street, leans out hopefully, his head follows the taxi past him
    for fr in (1, F(1.95)):
        an.krot(h.root, fr, (0, 0, R(55)))
    an.krot(h.root, F(T_HALF), (0, 0, 0))
    for fc in bs.fcurves(h.root.animation_data.action):
        for kp in fc.keyframe_points:
            if abs(kp.co[0] - F(1.95)) < 0.5:
                kp.interpolation = "CONSTANT"
    for t, look, lean in ((0.0, -10, 4), (0.5, -15, 8), (0.9, -10, 10), (1.15, 25, 8), (1.4, 60, 2), (1.62, 70, 0)):
        h.fk(F(t), ["Head"], [[(UP, look), (LAT, 4)]])
        h.fk(F(t), ["Spine"], [[(LAT, lean)]])
    # ...and when it's gone: a deflated sigh - shoulders drop, head hangs
    h.fk(F(1.70), ["Spine"], [[(LAT, -3)]])                 # breath in
    h.fk(F(1.85), ["Spine"], [[(LAT, 14)]])                 # slump
    h.fk(F(1.85), ["Head"], [[(UP, 40), (LAT, 22)]])
    h.scale_key(F(1.70), "Spine", (0.98, 1.03, 0.98))
    h.scale_key(F(1.88), "Spine", (1.03, 0.96, 1.03))
    ev("sigh", 1.72)
    ev("honk_far", 0.30)
    ev("car_pass", 0.85, t1=1.45)
    ev("sad", 1.62)
    # ---------------- hero, GTA: evil smirk + knuckle crack, yanks the door, pulls him out, hops in, drives off
    rest_arms(h, F(T_HALF))
    h.fk(F(T_HALF), ["Head"], [[]])
    h.face(F(T_HALF), "smirk")
    for t, a in ((2.05, 0), (2.22, 1), (2.34, 0), (2.46, 1)):
        for s, sg in (("R", 1), ("L", -1)):
            h.fk(F(t), [s + "Arm", s + "ForeArm"], [arm(h, s, 55 + 6 * a, 18), [(LAT, -70 - 8 * a)]])
    for t, roll in ((2.05, 0), (2.22, 6), (2.34, -4), (2.46, 6)):       # shoulders roll with each knuckle crack
        h.fk(F(t), ["Spine"], [[(FWD, roll), (LAT, 6)]])
    h.fk(F(2.05), ["Head"], [[(LAT, 10)]])                               # chin down, glaring up
    ev("evil", 2.02)
    ev("crack", 2.24)
    ev("crack", 2.46)
    ev("brake", 2.30)
    # walks over to the driver's door (now on the sidewalk side), yanks it open
    door_w = Vector((door_mid.x + 2.6, door_mid.y - 1.75, 0.25))     # beside the opening, out of the driver's way
    an.kloc(h.root, F(2.55), tuple(HERO))
    an.krot(h.root, F(2.55), (0, 0, 0))
    an.kloc(h.root, F(2.80), tuple(door_w))
    an.krot(h.root, F(2.80), (0, 0, R(180)))               # faces the car
    for st in legs_walk(h, 2.55, 2.80, period=0.26, A=34, K=50):        # real steps over to the door
        ev("step", st + 0.02)
    h.fk(F(2.55), ["Spine"], [[(LAT, 6)]])
    h.fk(F(2.92), ["Spine"], [[(LAT, 12)]])                              # leans in to grab him (anticipation)
    h.fk(F(3.08), ["Spine"], [[(LAT, -16)]])                             # throws his weight back: the yank
    h.fk(F(3.20), ["Spine"], [[(LAT, 0)]])
    hg = taxi["door_hinge"]
    an.krot(hg, F(2.82), (0, 0, 0))
    an.krot(hg, F(2.95), (0, 0, R(-80)))                   # door flung open toward him
    ev("door", 2.84)
    h.fk(F(2.80), ["RArm", "RForeArm"], [arm(h, "R", 80), [(LAT, -20)]])
    h.fk(F(2.98), ["RArm", "RForeArm"], [arm(h, "R", 85), [(LAT, -10)]])        # grabs him
    h.fk(F(3.10), ["RArm", "RForeArm"], [arm(h, "R", 110, 25), [(LAT, -60)]])   # big pull over the shoulder
    h.scale_key(F(2.98), "Spine", (1.0, 1.0, 1.0))
    h.scale_key(F(3.05), "Spine", (1.04, 0.95, 1.04))
    h.scale_key(F(3.15), "Spine", (1.0, 1.0, 1.0))
    # hops into the seat and sits; then rides with the car
    seat_hero = p_stop + Euler((0, 0, yaw_c)).to_matrix() @ seat_local + Vector((0, 0, -2.0 + 0.1))
    an.kloc(h.root, F(3.18), tuple(door_w))
    an.kloc(h.root, F(3.24), (door_mid.x, door_mid.y - 1.5, 0.35))      # steps into the doorway
    an.kloc(h.root, F(3.30), tuple(seat_hero + Vector((0, -1.6, -0.5))))  # ducks in through the door
    an.krot(h.root, F(3.30), (0, 0, yaw_c + R(90)))
    rest_arms(h, F(3.22))
    stand_legs(h, F(3.20))
    sit(h, F(3.36))
    h.face(F(3.30), "cool")
    an.krot(hg, F(3.38), (0, 0, R(-80)))
    an.krot(hg, F(3.46), (0, 0, 0))                        # slams the door
    ev("door_slam", 3.46)
    ev("rev", 3.48)
    ev("screech", 3.52, t1=3.95)
    f = F(3.36)
    while f <= NF:
        t = (f - 1) / FPS
        p, pitch = car_at(t)
        sw = p + Euler((0, pitch, yaw_c)).to_matrix() @ seat_local + Vector((0, 0, -2.0 + 0.1))
        key_obj(h.root, f, sw, (0, pitch, yaw_c + R(90)))
        f += 1
    for s in "RL":                                          # hands on the wheel
        h.fk(F(3.40), [s + "Arm", s + "ForeArm"], [arm(h, s, 70, 10), [(LAT, -45)]])

    # ---------------- camera
    cam = bs.add_camera((0, 0, 0), (0, 0, 1), lens=35)
    shots(cam, [
        (0.00, 0.95, (0.8, -9.5, 4.0), (0.0, 0.0, 3.6), (0.6, -8.6, 4.0), (0.0, 0.2, 3.6), 36),       # him waving, taxi coming
        (0.95, 2.00, (9.0, -12.0, 11.0), (0.0, 1.5, 1.0), (8.5, -11.5, 10.5), (-1.0, 1.5, 1.0), 30),  # high wide: it drives past
        (2.00, 2.55, (0.4, -6.5, 4.6), (0.0, -1.0, 4.4), (0.3, -5.9, 4.6), (0.0, -1.0, 4.4), 42),     # close: evil smirk
        (2.55, 3.45, (9.5, -9.5, 5.6), (1.0, 0.8, 2.6), (9.0, -9.0, 5.6), (0.4, 0.8, 2.5), 30),      # front-right: the yank, driver flies off to the left
        (3.45, 4.00, (1.0, -12.0, 6.5), (-1.0, 1.0, 1.5), (0.0, -12.0, 6.5), (-3.0, 1.0, 1.5), 30),  # wide: speeds off, driver dazed on the road
    ])
    an.FPS = FPS
    an.shake_cam(cam, F(3.0), F(3.45), 0.04, seed=11)
    print("quaternion sign flips repaired:", an.fix_rotation_keys(h.arm), "| speed-limit passes:", an.limit_arm_speed(h.arm, max_deg=6.0, iters=300))
    CTX.update(locals())
    return sc


# =============================================================== shared: interior store set + props
def store_set():
    """Bright supermarket: tiled floor, two shelf rows forming an aisle (x = +-2.6, y 0..16), a checkout
    counter at x = 12 with a till, ceiling light panels, a glass front with daylight."""
    import random as _r
    rnd = _r.Random(8)
    tile = gk._tex_mat("tiles", _tile_tex(), 0.35)
    bpy.ops.mesh.primitive_plane_add(size=1)
    fl = bpy.context.object
    fl.name = "floor"
    fl.scale = (60, 60, 1)
    bpy.ops.object.transform_apply(scale=True)
    fl.data.materials.append(tile)
    for p in fl.data.polygons:
        for li in p.loop_indices:
            uv = fl.data.uv_layers.active.data[li].uv
            uv.x *= 20
            uv.y *= 20
    wall = bs.mat("store_wall", (0.93, 0.93, 0.90), 0.8)
    bs.box("store_back", (60, 0.3, 9), (0, 18, 4.5), wall, 0.0)
    bs.box("store_left", (0.3, 60, 9), (-9, 0, 4.5), wall, 0.0)
    bs.box("store_ceiling", (60, 60, 0.3), (0, 0, 9.0), wall, 0.0)
    panel = an.emissive("ceiling_panel", (1.0, 0.98, 0.94), 2.2)[0]
    for x in (-4, 0, 4, 8, 12, 16):
        for y in (-4, 2, 8, 14):
            bs.box(f"panel{x}_{y}", (2.6, 0.9, 0.05), (x, y, 8.82), panel, 0.0)
    metal = bs.mat("shelf_metal", (0.80, 0.82, 0.85), 0.35, 0.4)
    prod_cols = [(0.9, 0.2, 0.2), (0.15, 0.45, 0.9), (0.95, 0.75, 0.1), (0.2, 0.7, 0.3), (0.95, 0.5, 0.1),
                 (0.7, 0.2, 0.7), (0.95, 0.95, 0.95), (0.3, 0.8, 0.85)]
    pmats = [bs.mat(f"prod{i}", c, 0.5) for i, c in enumerate(prod_cols)]
    for side in (-1, 1):
        x0 = side * 3.3
        bs.box(f"shelf_back{side}", (0.15, 16, 6.2), (x0 + side * 0.55, 8, 3.1), metal, 0.02)
        for lvl in range(5):
            z = 0.4 + lvl * 1.35
            bs.box(f"shelf{side}_{lvl}", (1.2, 16, 0.1), (x0, 8, z), metal, 0.02)
            y = 0.2
            while y < 15.8:
                wdt = rnd.uniform(0.35, 0.7)
                ht = rnd.uniform(0.55, 1.05)
                bs.box(f"p{side}_{lvl}_{y:.1f}", (0.75, wdt - 0.05, ht), (x0, y + wdt / 2, z + 0.05 + ht / 2),
                       rnd.choice(pmats), 0.03)
                y += wdt
    # checkout counter + till + conveyor
    ctr = bs.mat("counter_m", (0.85, 0.86, 0.88), 0.4)
    belt = bs.mat("belt", (0.08, 0.08, 0.09), 0.7)
    bs.box("checkout", (2.2, 5.0, 2.2), (12, 0.5, 1.1), ctr, 0.06)
    bs.box("belt", (1.6, 4.2, 0.08), (11.9, 0.3, 2.24), belt, 0.0)
    bs.box("till", (0.9, 0.8, 0.7), (12.6, 2.4, 2.55), bs.mat("till_m", (0.15, 0.15, 0.17), 0.4), 0.05)
    bs.box("till_screen", (0.06, 0.6, 0.4), (12.15, 2.4, 2.75), an.emissive("till_scr", (0.3, 0.8, 1.0), 2.0)[0], 0.02)
    # glass shop front with daylight behind
    sky = an.emissive("shop_sky", (0.62, 0.78, 0.95), 0.45)[0]
    bs.box("shopfront", (0.2, 40, 9), (22, 0, 4.5), sky, 0.0)
    bs.box("exit_door", (0.25, 4, 6.5), (21.8, -6, 3.25), bs.mat("door_glass", (0.6, 0.8, 0.9), 0.05), 0.0)


def _tile_tex():
    import os as _o
    from PIL import Image, ImageDraw
    path = _o.path.join(gk.ASSETS, "tiles.png")
    im = Image.new("RGB", (256, 256), (236, 236, 232))
    d = ImageDraw.Draw(im)
    for k in range(0, 257, 128):
        d.line([(k, 0), (k, 256)], fill=(205, 205, 200), width=4)
        d.line([(0, k), (256, k)], fill=(205, 205, 200), width=4)
    im.save(path)
    return path


def cart(name):
    """Shopping cart (root at floor, handle toward -y). Returns root and the two handle grip points (local)."""
    root = bs.empty(name, (0, 0, 0))
    wire = bs.mat("cart_wire", (0.78, 0.80, 0.84), 0.3, 0.8)
    red = bs.mat("cart_red", (0.85, 0.1, 0.1), 0.4)
    blk = bs.mat("cart_wheel", (0.06, 0.06, 0.06), 0.7)
    L, W, z0, H = 2.6, 1.9, 1.6, 1.4
    for sx in (-1, 1):                                       # basket frame (open wire look)
        bs.box(f"{name}_side{sx}", (0.06, L, H), (sx * W / 2, 0, z0 + H / 2), wire, 0.0, parent=root)
    bs.box(f"{name}_front", (W, 0.06, H), (0, L / 2, z0 + H / 2), wire, 0.0, parent=root)
    bs.box(f"{name}_back", (W, 0.06, H), (0, -L / 2, z0 + H / 2), wire, 0.0, parent=root)
    bs.box(f"{name}_floor", (W, L, 0.06), (0, 0, z0), wire, 0.0, parent=root)
    for i in range(1, 6):
        bs.box(f"{name}_slat{i}", (0.03, L, 0.03), (-W / 2 + i * W / 6, 0, z0 + H - 0.02), wire, 0.0, parent=root)
    bs.box(f"{name}_handle", (W + 0.3, 0.14, 0.14), (0, -L / 2 - 0.45, z0 + H + 0.1), red, 0.04, parent=root)
    for sx in (-1, 1):
        bs.box(f"{name}_strut{sx}", (0.06, 0.5, 0.06), (sx * W / 2, -L / 2 - 0.22, z0 + H + 0.05), wire, 0.0, parent=root)
        for sy in (-1, 1):
            bs.box(f"{name}_leg{sx}{sy}", (0.06, 0.06, z0), (sx * (W / 2 - 0.1), sy * (L / 2 - 0.2), z0 / 2), wire, 0.0, parent=root)
            bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.14, depth=0.1)
            wh = bpy.context.object
            wh.name = f"{name}_wheel{sx}{sy}"
            bs._finish(wh, blk)
            wh.rotation_euler = (0, R(90), 0)
            wh.location = (sx * (W / 2 - 0.1), sy * (L / 2 - 0.2), 0.14)
            wh.parent = root
    cols = [(0.9, 0.2, 0.2), (0.2, 0.6, 0.95), (0.95, 0.8, 0.1), (0.3, 0.75, 0.3)]
    for i, (dx, dy, c) in enumerate(((-0.4, 0.5, 0), (0.35, 0.3, 1), (0.0, -0.4, 2), (-0.35, -0.6, 3))):
        bs.box(f"{name}_item{i}", (0.6, 0.55, 0.8), (dx, dy, z0 + 0.45), bs.mat(f"item{i}", cols[c], 0.5), 0.05, parent=root)
    grips = {"R": Vector((0.55, -L / 2 - 0.45, z0 + H + 0.1)), "L": Vector((-0.55, -L / 2 - 0.45, z0 + H + 0.1))}
    return root, grips


def attach_to_bone(obj, h, side, offset=(0, 0, 0), rot=(0, 0, 0)):
    """Rigidly attach obj to a hand bone: obj's own location/rotation become an offset in the bone's frame."""
    c = obj.constraints.new("CHILD_OF")
    c.target = h.arm
    c.subtarget = h.bones[side + "Hand"]
    c.inverse_matrix = Matrix.Identity(4)
    obj.location = offset
    obj.rotation_euler = rot
    return c


def pistol(name):
    root = bs.empty(name, (0, 0, 0))
    root.scale = (1.35, 1.35, 1.35)
    gm = bs.mat("gun", (0.10, 0.10, 0.11), 0.35, 0.3)
    bs.box(f"{name}_slide", (0.22, 1.05, 0.28), (0, 0.42, 0.12), gm, 0.03, parent=root)
    bs.box(f"{name}_grip", (0.2, 0.3, 0.6), (0, 0.0, -0.18), gm, 0.03, parent=root)
    bs.box(f"{name}_guard", (0.06, 0.3, 0.06), (0, 0.18, -0.08), gm, 0.0, parent=root)
    return root


def duffel(name):
    root = bs.empty(name, (0, 0, 0))
    bm = bs.mat("duffel", (0.12, 0.13, 0.16), 0.6)
    bs.box(f"{name}_body", (0.9, 1.9, 0.9), (0, 0, -0.75), bm, 0.35, parent=root)
    bs.box(f"{name}_strap", (0.08, 0.9, 0.5), (0, 0, -0.1), bm, 0.03, parent=root)
    bs.box(f"{name}_zip", (0.05, 1.7, 0.05), (0.0, 0, -0.29), bs.mat("zip", (0.7, 0.7, 0.72), 0.3, 0.8), 0.0, parent=root)
    return root


def legs_walk(h, t0, t1, period=0.42, A=30.0, K=45.0):
    """Legs-only bouncy walk (arms are free for props); returns footstep times."""
    steps = []
    t = t0
    while t <= t1 + 1e-6:
        ph = (t - t0) / period
        f = F(t)
        for side, off in (("R", 0.0), ("L", 0.5)):
            phi = (ph + off) % 1.0
            th = -A * math.sin(2 * math.pi * phi)
            pp = (phi - 0.75) % 1.0
            knee = K * math.sin(math.pi * pp / 0.5) if pp < 0.5 else 0.0
            h.fk(f, [side + "UpLeg", side + "Leg", side + "Foot"], [[(LAT, th)], [(LAT, knee)], [(LAT, -(th + knee) * 0.75)]])
        sq = math.cos(4 * math.pi * ph)
        h.scale_key(f, "Spine", (1 + 0.025 * sq, 1 - 0.04 * sq, 1 + 0.025 * sq))
        t += period / 16
    k = t0
    while k < t1:
        steps.append(k)
        k += period / 2
    return steps


# =============================================================== gag 2: the shop
def gag_shop(w=270, h_=480, samples=6):
    sc = an.era_scene("2026", w, h_, samples, frames=NF, fps=FPS)
    gk.daylight(sc)
    sun = bpy.data.objects.get("sun")
    if sun:
        sun.data.energy = 1.2
    sc.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6
    store_set()
    fill = bpy.data.lights.new("store_fill", "AREA")
    fill.energy = 700
    fill.size = 20
    fo = bpy.data.objects.new("store_fill", fill)
    fo.location = (6, -4, 8.6)
    sc.collection.objects.link(fo)

    h = an.Hero(loc=(0, 6, 0), rot_z=0, arms_down=24)
    sc.render.fps, sc.render.fps_base = FPS, 1.0
    cashier = gk.noob("cashier", loc=(13.9, 0.6, 0), rot_z=R(-90), shirt=(0.15, 0.55, 0.25), pants=(0.2, 0.2, 0.25),
                      skin=(0.78, 0.55, 0.38))
    cr, grips = cart("cart")
    gun = pistol("gun")
    bag = duffel("bag")
    an.kvis_tree(gun, 1, False)
    an.kvis_tree(gun, F(T_HALF), True)
    an.kvis_tree(bag, 1, False)
    an.kvis_tree(bag, F(T_HALF), True)

    # ---------------- real life 1: pushes the cart down the aisle toward the camera, happy
    h.face(1, "smile")
    yaw0 = 0.0
    for f in range(1, F(1.0) + 1):
        t = (f - 1) / FPS
        y = lerp(6.0, 1.0, t / 1.0)
        bob = 0.08 * abs(math.cos(2 * math.pi * t / 0.42))
        key_obj(h.root, f, (0, y, bob), (0, 0, yaw0))
        key_obj(cr, f, (0, y - 2.1, 0), (0, 0, 0))
        if f % 2 == 1:
            for s in "RL":
                g = Vector(cr.location) + grips[s]
                h.reach(f, s, g, pole=((0.9 if s == "R" else -0.9), 0.6, -1.0), root=((0, y, bob), yaw0))
    for st in legs_walk(h, 0.0, 1.0):
        ev("step", st + 0.03)
    ev("cart", 0.0, t1=1.0)
    for k_, t in enumerate([0.05 + 0.21 * n for n in range(5)]):         # happy little head-bob to the shop music
        h.fk(F(t), ["Head"], [[(FWD, 6 if k_ % 2 else -6), (LAT, -3)]])
    ev("hum", 0.1, t1=0.95)
    # ---------------- real life 2: at the checkout, pays the cashier, both happy
    HC = Vector((10.0, 0.3, 0.0))                          # hero at the counter, facing +x (the cashier)
    yawc = R(90)
    key_obj(h.root, F(1.0), tuple(HC), (0, 0, yawc))
    key_obj(h.root, F(2.0) - 1, tuple(HC), (0, 0, yawc))
    key_obj(cr, F(1.0), (8.0, 0.3, 0), (0, 0, R(90)))       # cart parked behind him
    stand_legs(h, F(1.0))
    rest_arms(h, F(1.0))
    bills = bs.box("bills_pay", (0.06, 0.55, 0.3), (0, 0, 0), bs.mat("cash", (0.35, 0.7, 0.35), 0.6), 0.02)
    attach_to_bone(bills, h, "L", offset=(0, 0.35, 0))
    an.kvis(bills, 1, False)
    an.kvis(bills, F(1.05), True)
    an.kvis(bills, F(1.62), False)
    give = Vector((11.9, -0.2, 2.9))
    rootc = (tuple(HC), yawc)
    h.reach(F(1.10), "L", HC + Vector((0.9, -0.9, 3.0)), pole=(0, -1, -1), root=rootc)
    h.reach(F(1.40), "L", give, pole=(0, -1, -1), root=rootc)
    h.reach(F(1.62), "L", give, pole=(0, -1, -1), root=rootc)
    h.reach(F(1.85), "L", HC + Vector((0.9, -0.9, 3.0)), pole=(0, -1, -1), root=rootc)
    h.face(F(1.55), "closed")
    h.fk(F(1.50), ["Head"], [[(LAT, 0)]])
    h.fk(F(1.62), ["Head"], [[(LAT, 14)]])                               # a polite little nod: "thank you"
    h.fk(F(1.78), ["Head"], [[(LAT, 0)]])
    gk.set_noob_face(cashier, 1, "smile")
    for t, rx in ((1.0, 0), (1.45, -60), (1.62, -70), (1.80, -150), (1.88, -170), (1.95, -150)):   # takes it, waves
        gk.key_joint(cashier, F(t), "shL", rx=rx, ry=(0 if t < 1.75 else (10 if int(t * 40) % 2 else -10)))
    ev("beep", 1.20)
    ev("beep", 1.32)
    ev("cash", 1.62)
    ev("ding", 1.72)

    # ---------------- GTA: angry, gun up, bag in the other hand; cashier freezes, hands up; stuffs the bag; he runs
    h.face(F(T_HALF), "angry")
    # handle runs down through the hole of his C-shaped fist (measured on the mesh), barrel along the forearm;
    # the wrist is rolled 140 deg so that hole points down while he aims (see GUN_ROLL)
    attach_to_bone(gun, h, "L", offset=(-0.056, 0.037, -0.074), rot=(R(90), R(172.8), 0))
    attach_to_bone(bag, h, "R", offset=(0, 0.55, 0), rot=(0, 0, R(90)))
    rest_arms(h, F(T_HALF))
    hb = h.arm.pose.bones[h.bones["LHand"]]                # hand straight (no roll) until he draws the gun
    hb.rotation_mode = "QUATERNION"
    for fr in (1, F(T_HALF) - 1):
        hb.rotation_quaternion = (1, 0, 0, 0)
        hb.keyframe_insert("rotation_quaternion", frame=fr)
    h.fk(F(T_HALF), ["LArm", "LForeArm", "LHand"], [arm(h, "L", 15), [(LAT, -20)], GUN_ROLL])
    h.fk(F(2.05), ["LArm", "LForeArm", "LHand"], [arm(h, "L", 40), [(LAT, -30)], GUN_ROLL])
    h.fk(F(2.22), ["LArm", "LForeArm", "LHand"], [arm(h, "L", AIM_UP, AIM_IN), [(LAT, 0)], GUN_ROLL])   # snaps the gun up: straight arm, level aim
    for t, wob in ((2.3, 2), (2.45, -2), (2.6, 1), (2.8, -1), (3.0, 1)):
        h.fk(F(t), ["LArm", "LForeArm", "LHand"], [arm(h, "L", AIM_UP + wob, AIM_IN), [(LAT, 0)], GUN_ROLL])
    h.fk(F(2.10), ["Head"], [[(UP, HEAD_TURN), (LAT, -6)]])          # glares half toward us
    h.fk(F(2.55), ["Head"], [[(UP, HEAD_TURN), (LAT, -6)]])
    h.fk(F(2.62), ["Head"], [[]])
    h.scale_key(F(2.18), "Spine", (1.0, 1.0, 1.0))
    h.scale_key(F(2.24), "Spine", (0.97, 1.05, 0.97))
    h.scale_key(F(2.34), "Spine", (1.0, 1.0, 1.0))
    for t, lean in ((2.10, 4), (2.24, 12), (2.6, 10), (3.1, 12), (3.4, 6)):   # leans in on the counter, menacing
        h.fk(F(t), ["Spine"], [[(LAT, lean)]])
    ev("gun_cock", 2.20)
    ev("sting", 2.22)
    # bag swings up onto the counter (still in his hand) at 2.9
    h.fk(F(2.70), ["RArm", "RForeArm"], [arm(h, "R"), [(LAT, -10)]])
    h.fk(F(2.92), ["RArm", "RForeArm"], [arm(h, "R", 85, 20), [(LAT, -10)]])
    ev("thump", 2.95)
    gk.set_noob_face(cashier, F(2.25), "scared")
    for t in (2.28, 2.36, 2.44, 2.52, 2.60, 2.70, 2.80, 2.90, 3.0, 3.1, 3.2):   # hands up, shaking
        sg = 1 if int(t * 50) % 2 else -1
        gk.key_joint(cashier, F(t), "shL", rx=-172 + 3 * sg, ry=4 * sg)
        gk.key_joint(cashier, F(t), "shR", rx=-172 - 3 * sg, ry=-4 * sg)
    # cashier stuffs cash: bills fly from the till into the bag
    import random as _r
    rnd = _r.Random(4)
    cash_m = an.emissive("cash2", (0.25, 0.85, 0.35), 0.6)[0]                 # bright money green
    for i in range(22):
        b = bs.box(f"bill{i}", (0.06, 0.85, 0.45), (0, 0, 0), cash_m, 0.0)    # big, readable bills
        t0 = 3.21 + 0.014 * i
        an.kvis(b, 1, False)
        an.kvis(b, F(t0), True)
        p0 = Vector((12.6, 2.2, 3.0))
        p1 = Vector((11.0 + rnd.uniform(-0.3, 0.3), 0.6 + rnd.uniform(-0.4, 0.4), 3.3))
        for k in range(9):
            u = k / 8
            P = p0.lerp(p1, u) + Vector((0, 0, 1.0 * 4 * u * (1 - u)))
            key_obj(b, F(t0 + 0.16 * u), P, (rnd.uniform(0, 6) * u, rnd.uniform(0, 6) * u, rnd.uniform(0, 6) * u))
        an.kvis(b, F(t0 + 0.17), False)
    for t in (3.22, 3.30, 3.38, 3.46):
        gk.key_joint(cashier, F(t), "shL", rx=-80 if int(t * 25) % 2 else -40)
        gk.key_joint(cashier, F(t), "shR", rx=-40 if int(t * 25) % 2 else -80)
    ev("cash", 3.24, t1=3.55)
    # he grabs it and runs for the door (screen left = -y)... a few flying bills trail him
    run0, run1 = 3.55, 4.0
    for f in range(F(run0), F(run1) + 1):
        t = (f - 1) / FPS
        u = (t - run0) / (run1 - run0)
        p = HC + Vector((-1.0 * u, -9.0 * u ** 1.4, 0.10 * abs(math.sin(math.pi * t / 0.15))))
        key_obj(h.root, f, tuple(p), (0, 0, yawc + (R(-90) * smooth(u / 0.25))))
    rest_arms(h, F(run0))
    for st in legs_walk(h, run0, run1, period=0.30, A=42, K=60):
        ev("step", st + 0.02)
    h.fk(F(run0), ["LArm", "LForeArm", "LHand"], [arm(h, "L", 70, 0), [(LAT, -10)], GUN_ROLL])   # runs with the gun held out
    h.fk(F(run0), ["RArm", "RForeArm"], [arm(h, "R", 30, 0), [(LAT, -20)]])
    h.face(F(run0), "smirk")
    ev("alarm", 3.40, t1=4.0)
    alarm = bpy.data.lights.new("alarm", "POINT")
    alarm.color = (1.0, 0.05, 0.05)
    ao = bpy.data.objects.new("alarm", alarm)
    ao.location = (12.0, 0.0, 7.5)
    sc.collection.objects.link(ao)
    t = 0.0
    while t <= T_END:
        alarm.energy = 0.0 if t < 3.40 else (1500.0 if int((t - 3.40) / 0.12) % 2 == 0 else 0.0)
        alarm.keyframe_insert("energy", frame=F(t))
        t += 0.06

    # ---------------- camera
    cam = bs.add_camera((0, 0, 0), (0, 0, 1), lens=35)
    shots(cam, [
        (0.00, 1.00, (0.6, -6.5, 4.8), (0.0, 3.0, 3.0), (0.6, -9.0, 4.8), (0.0, 0.5, 3.0), 32),        # aisle: he pushes the cart at us
        (1.00, 2.00, (9.0, -11.5, 5.4), (11.8, 0.6, 3.2), (9.4, -11.0, 5.4), (11.8, 0.6, 3.2), 30),     # checkout, front-left
        (2.00, 2.55, (12.3, -8.6, 4.5), (12.3, 0.4, 4.0), (12.3, -8.0, 4.5), (12.3, 0.4, 4.0), 30),    # profile two-shot: arm straight out, gun pointed at the cashier
        (2.55, 3.20, (6.0, -3.6, 6.3), (13.6, 0.7, 4.0), (6.3, -3.3, 6.2), (13.6, 0.7, 4.0), 34),       # over his shoulder: hands up
        (3.20, 3.55, (13.2, -7.0, 4.6), (11.6, 0.8, 3.4), (13.1, -6.7, 4.6), (11.6, 0.8, 3.4), 32),     # low, front: cash flies into the bag
        (3.55, 4.00, (4.0, -14.5, 6.0), (10.0, -2.5, 3.0), (3.0, -15.5, 6.0), (8.5, -5.0, 3.0), 30),   # wide: he runs
    ])
    an.FPS = FPS
    an.shake_cam(cam, F(2.2), F(2.5), 0.03, seed=21)
    print("quaternion sign flips repaired:", an.fix_rotation_keys(h.arm), "| speed-limit passes:", an.limit_arm_speed(h.arm, max_deg=7.0, iters=300))
    CTX.update(locals())
    return sc


# =============================================================== gag 3: the roof
def attach_bone(obj, h, key, offset=(0, 0, 0), rot=(0, 0, 0)):
    """Attach obj to any hero bone key ('Head', 'LLeg', 'RForeArm', 'Spine1', ...) with a bone-frame offset."""
    c = obj.constraints.new("CHILD_OF")
    c.target = h.arm
    c.subtarget = h.bones[key]
    c.inverse_matrix = Matrix.Identity(4)
    obj.location = offset
    obj.rotation_euler = rot
    return c


def _sign_tex():
    from PIL import Image, ImageDraw, ImageFont
    path = os.path.join(gk.ASSETS, "hospital.png")
    W, H = 1024, 576                                     # same 16:9 as the wall
    im = Image.new("RGB", (W, H), (236, 242, 240))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 440, W, 470], fill=(70, 170, 120))
    d.rectangle([0, 0, W, 150], fill=(255, 255, 255))
    cx, cy = 250, 75                                    # green cross + HOSPITAL lettering high on the wall
    d.rectangle([cx - 20, cy - 58, cx + 20, cy + 58], fill=(50, 170, 100))
    d.rectangle([cx - 58, cy - 20, cx + 58, cy + 20], fill=(50, 170, 100))
    f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 84)
    d.text((330, 75), "HOSPITAL", font=f, fill=(40, 120, 85), anchor="lm")
    for k in range(3):                                   # a couple of windows
        d.rectangle([120 + k * 320, 230, 300 + k * 320, 380], fill=(150, 195, 220))
    im.save(path)
    return path


def roof_set():
    grass = bs.mat("lawn", (0.33, 0.66, 0.27), 0.9)
    bs.box("lawn", (80, 60, 0.2), (0, 0, -0.1), grass, 0.0)
    path_m = bs.mat("path", (0.75, 0.73, 0.70), 0.8)
    bs.box("path", (2.4, 10, 0.06), (3.0, -4.0, 0.03), path_m, 0.0)
    wall = bs.mat("house_wall", (0.95, 0.93, 0.88), 0.8)
    trim = bs.mat("house_trim", (0.45, 0.30, 0.22), 0.6)
    glass = bs.mat("house_glass", (0.45, 0.65, 0.85), 0.1)
    bs.box("house", (12, 7, 6.0), (0, 4.5, 3.0), wall, 0.05)
    bs.box("parapet", (12.4, 7.4, 0.35), (0, 4.5, 6.17), bs.mat("parapet", (0.55, 0.55, 0.58), 0.7), 0.03)
    bs.box("door", (1.8, 0.12, 3.2), (3.0, 0.95, 1.6), trim, 0.03)
    for wx in (-3.5, 0.0):
        for wz in (1.9, 4.4):
            bs.box(f"win{wx}_{wz}", (1.8, 0.1, 1.4), (wx, 0.95, wz), glass, 0.02)
            bs.box(f"winf{wx}_{wz}", (2.0, 0.08, 1.6), (wx, 0.99, wz), trim, 0.02)
    bs.box("win_r", (1.8, 0.1, 1.4), (3.0, 0.95, 4.4), glass, 0.02)
    leaf = bs.mat("bush", (0.22, 0.52, 0.20), 0.8)
    for i, bx in enumerate((-5.2, -1.6, 5.2)):
        bs.ell(f"bush{i}", (1.1, 0.8, 0.8), (bx, 0.4, 0.6), leaf, seg=12)
    bs.box("fence", (40, 0.15, 1.2), (0, 9.5, 0.6), bs.mat("fence", (0.9, 0.9, 0.88), 0.7), 0.02)
    for k, tx in enumerate((-12, -9, 10, 13)):
        bs.box(f"rtrunk{k}", (0.4, 0.4, 3.0), (tx, 8, 1.5), bs.mat("trunk2", (0.4, 0.27, 0.16), 0.8), 0.03)
        bs.ell(f"rcan{k}", (1.8, 1.8, 1.7), (tx, 8, 4.0), leaf, seg=12)
    # hospital front (somewhere else: x = 60)
    hosp = gk._tex_mat("hospital_m", _sign_tex(), 0.8)
    bs.box("hospital", (16, 0.3, 9), (60, 3.1, 4.5), bs.mat("hosp_wall", (0.92, 0.95, 0.94), 0.8), 0.0)
    bpy.ops.mesh.primitive_plane_add(size=1)             # the sign/facade as a flat panel with clean UVs
    pl = bpy.context.object
    pl.name = "hospital_face"
    pl.scale = (16, 9, 1)
    bpy.ops.object.transform_apply(scale=True)
    pl.data.materials.append(hosp)
    pl.rotation_euler = (R(90), 0, 0)
    pl.location = (60, 2.94, 4.5)
    bs.box("hosp_floor", (20, 12, 0.1), (60, -2, 0.0), bs.mat("hosp_floor", (0.78, 0.78, 0.76), 0.8), 0.0)


def gag_roof(w=270, h_=480, samples=6):
    sc = base_scene_open(w, h_, samples)
    roof_set()
    h = an.Hero(loc=(0, 1.6, 6.35), rot_z=0, arms_down=24)
    sc.render.fps, sc.render.fps_base = FPS, 1.0
    EDGE = Vector((0.0, 1.6, 6.35))
    LAND = Vector((0.0, -2.6, 0.0))

    def fall(t0, t1, t_land, wobble, lie):
        """Off the roof edge: optional wobble, then an arc down onto the lawn, landing lying (lie='back'|'front')."""
        f = F(t0)
        while f <= F(t_land):
            t = (f - 1) / FPS
            if t < t1:                                      # teeter on the edge
                u = (t - t0) / max(1e-3, t1 - t0)
                rx = (R(9) * math.sin(2 * math.pi * 2.5 * u) * wobble) - R(6) * u
                key_obj(h.root, f, tuple(EDGE + Vector((0, -0.15 * u, 0))), (rx, 0, 0))
            else:
                u = (t - t1) / (t_land - t1)
                p = EDGE.lerp(LAND, u)
                p.z = EDGE.z * (1 - u * u) + 0.75 * u          # gravity: slow off the edge, fast at the bottom
                p.z = max(p.z, 0.75)
                tilt = (R(-90) if lie == "back" else R(90)) * smooth(u)
                key_obj(h.root, f, tuple(p), (tilt, 0, R(10) * u))
            f += 1
        key_obj(h.root, F(t_land) + 3, tuple(LAND + Vector((0, 0, 0.62))), ((R(-90) if lie == "back" else R(90)), 0, R(10)))
        key_obj(h.root, F(t_land) + 7, tuple(LAND + Vector((0, 0, 0.75))), ((R(-90) if lie == "back" else R(90)), 0, R(10)))

    def flail(t0, t1, big=1.0):
        k, t = 0, t0
        while t <= t1 + 1e-6:
            for s, sg in (("R", 1), ("L", -1)):
                a = 150 + sg * 28 * math.sin(k * 2.1)
                h.fk(F(t), [s + "Arm", s + "ForeArm"], [arm(h, s, a * big, -20 + 15 * math.cos(k * 1.7)), [(LAT, -25 - 15 * math.sin(k))]])
            for s, sg in (("R", 1), ("L", -1)):
                h.fk(F(t), [s + "UpLeg", s + "Leg", s + "Foot"], [[(LAT, -25 * math.sin(k * 1.8 + sg))], [(LAT, 30)], []])
            t += 0.07
            k += 1

    def spread(f):
        for s, sg in (("R", 1), ("L", -1)):
            h.fk(f, [s + "Arm", s + "ForeArm"], [arm(h, s, 0, -60), [(LAT, -5)]])
            h.fk(f, [s + "UpLeg", s + "Leg", s + "Foot"], [[(FWD, sg * 18)], [], []])

    dust_m = bs.mat("dust", (0.85, 0.80, 0.70), 0.9)

    def dust(t, n=7):
        import random as _r
        rnd = _r.Random(int(t * 100))
        for i in range(n):
            o = bs.ell(f"dust{t:.2f}_{i}", (0.5, 0.5, 0.4), (0, 0, 0), dust_m, seg=10)
            a = 2 * math.pi * i / n
            p0 = LAND + Vector((math.cos(a) * 1.2, math.sin(a) * 1.8, 0.3))
            an.kvis(o, 1, False)
            an.kvis(o, F(t), True)
            for k, (u, sc_) in enumerate(((0, 0.3), (0.5, 1.2), (1, 1.6))):
                o.location = p0 + Vector((math.cos(a), math.sin(a), 0.6)) * u * 1.4
                o.scale = (sc_,) * 3
                o.keyframe_insert("location", frame=F(t + 0.35 * u))
                o.keyframe_insert("scale", frame=F(t + 0.35 * u))
            an.kvis(o, F(t + 0.36), False)

    # ---------------- real life: wobble, flail, fall, THUD, pain ... then the hospital, in casts on crutches
    h.face(1, "worried")
    rest_arms(h, 1)
    fall(0.05, 0.45, 0.80, 1.0, "back")
    flail(0.15, 0.78)
    h.face(F(0.38), "scream")
    spread(F(0.82))
    h.face(F(0.82), "pain")
    dust(0.80)
    ev("wobble", 0.10)
    ev("scream", 0.40)
    ev("whoosh_fall", 0.45)
    ev("thud", 0.80)
    ev("crack", 0.82)
    # hospital: casts, bandages, crutches
    HOSP = Vector((60.0, -1.0, 0.0))
    key_obj(h.root, F(0.95) - 1, tuple(LAND + Vector((0, 0, 0.75))), (R(-90), 0, R(10)))   # stays on the lawn until the cut
    key_obj(h.root, F(0.95), tuple(HOSP), (0, 0, 0))
    stand_legs(h, F(0.95))
    white = bs.mat("cast", (0.97, 0.97, 0.95), 0.7)
    gauze = bs.mat("gauze", (0.96, 0.95, 0.90), 0.9)
    casts = []
    bpy.ops.mesh.primitive_torus_add(major_radius=0.74, minor_radius=0.13, major_segments=40, minor_segments=10)
    hb_ = bpy.context.object
    hb_.name = "head_bandage"
    bs._finish(hb_, gauze)
    attach_bone(hb_, h, "Head", offset=(0, 1.22, 0), rot=(R(90), 0, 0))           # forehead, above the eyes
    casts.append(hb_)
    for key, rad, ln, off in (("RForeArm", 0.46, 0.95, 0.45), ("LLeg", 0.55, 1.05, 0.5), ("RLeg", 0.55, 0.6, 0.3)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=rad, depth=ln)
        c_ = bpy.context.object
        c_.name = f"cast_{key}"
        bs._finish(c_, white)
        attach_bone(c_, h, key, offset=(0, off, 0), rot=(R(90), 0, 0))
        casts.append(c_)
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.62, depth=0.42)   # neck brace
    wrap = bpy.context.object
    wrap.name = "neck_brace"
    bs._finish(wrap, white)
    attach_bone(wrap, h, "Neck", offset=(0, 0.12, 0), rot=(R(90), 0, 0))
    casts.append(wrap)
    for o in casts:
        an.kvis(o, 1, False)
        an.kvis(o, F(0.95), True)
        an.kvis(o, F(T_HALF), False)
    wood = bs.mat("crutch", (0.55, 0.45, 0.35), 0.5, 0.2)
    pad = bs.mat("crutch_pad", (0.15, 0.15, 0.16), 0.7)
    crutch = {}
    for s, sx in (("R", 1), ("L", -1)):
        cr_ = bs.empty(f"crutch{s}", (0, 0, 0))
        bs.box(f"crutch{s}_pole", (0.14, 0.14, 4.1), (0, 0, 2.05), wood, 0.02, parent=cr_)
        bs.box(f"crutch{s}_pad", (0.35, 0.8, 0.22), (0, 0, 4.1), pad, 0.06, parent=cr_)
        bs.box(f"crutch{s}_grip", (0.12, 0.55, 0.12), (0, -0.1, 2.5), pad, 0.03, parent=cr_)
        crutch[s] = cr_
        an.kvis_tree(cr_, 1, False)
        an.kvis_tree(cr_, F(0.95), True)
        an.kvis_tree(cr_, F(T_HALF), False)
    f = F(0.95)
    while f < F(T_HALF):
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
    h.fk(F(0.95), ["LUpLeg", "LLeg", "LFoot"], [[(LAT, -25)], [(LAT, 50)], []])   # the cast leg held up
    h.fk(F(1.95), ["LUpLeg", "LLeg", "LFoot"], [[(LAT, -25)], [(LAT, 50)], []])
    h.face(F(0.95), "pain")
    h.face(F(1.55), "sad")
    h.fk(F(0.95), ["Head"], [[(LAT, 8)]])
    for t, sh_ in ((1.05, 0), (1.25, -12), (1.42, 12), (1.58, -8), (1.75, 0)):   # winces, shakes his head
        h.fk(F(t), ["Head"], [[(UP, sh_), (LAT, 10)]])
    h.fk(F(1.80), ["Spine"], [[(LAT, 10)]])                                   # sags on the crutches
    ev("crutch", 1.05)
    ev("crutch", 1.45)
    ev("groan", 1.0)
    ev("sad", 1.55)

    # ---------------- GTA: steps off like nothing, splat, then springs straight back up, dusts off, cool
    key_obj(h.root, F(T_HALF), tuple(EDGE), (0, 0, 0))
    stand_legs(h, F(T_HALF))
    rest_arms(h, F(T_HALF))
    h.face(F(T_HALF), "smirk")
    f = F(T_HALF)
    while f <= F(2.25):
        key_obj(h.root, f, tuple(EDGE), (0, 0, 0))
        f += 1
    fall(2.25, 2.30, 2.62, 0.0, "front")
    flail(2.30, 2.60, big=0.8)
    h.face(F(2.30), "scream")
    spread(F(2.64))
    h.face(F(2.64), "pain")
    dust(2.62)
    ev("whoosh_fall", 2.28)
    ev("thud", 2.62)
    # lies there a moment ... then pops up in one bouncy move
    up0, up1 = 3.10, 3.32
    key_obj(h.root, F(up0), tuple(LAND + Vector((0, 0, 0.75))), (R(90), 0, R(10)))
    key_obj(h.root, F(up0 + 0.10), tuple(LAND + Vector((0, 0.3, 1.6))), (R(20), 0, R(5)))
    key_obj(h.root, F(up1), tuple(LAND + Vector((0, 0.6, 0.0))), (0, 0, 0))
    h.scale_key(F(up1), "Spine", (1.08, 0.9, 1.08))
    h.scale_key(F(up1 + 0.08), "Spine", (0.96, 1.05, 0.96))
    h.scale_key(F(up1 + 0.16), "Spine", (1.0, 1.0, 1.0))
    stand_legs(h, F(up0 + 0.10))
    rest_arms(h, F(up1))
    h.face(F(up0 + 0.05), "smirk")
    ev("boing", up0 + 0.02)
    ev("land", up1)
    # dusts his shoulders off, puts on the shades, strolls away
    for t, k in ((3.46, 0), (3.56, 1), (3.66, 0)):
        h.fk(F(t), ["RArm", "RForeArm"], [arm(h, "R", BR_UP + 8 * k, BR_IN), [(LAT, BR_EL)]])
    ev("brush", 3.42)
    ev("brush", 3.55)
    h.face(F(3.66), "cool")
    h.fk(F(3.66), ["Head"], [[(LAT, -10)]])                                   # chin up, cool
    h.fk(F(3.66), ["Spine"], [[(LAT, -5)]])                                   # chest out
    ev("cool", 3.66)
    rest_arms(h, F(3.86))
    stroll0 = 3.72
    for f in range(F(stroll0), NF + 1):
        t = (f - 1) / FPS
        u = (t - stroll0) / (T_END - stroll0)
        key_obj(h.root, f, tuple(LAND + Vector((0.6 + 3.2 * u, 0.6, 0.06 * abs(math.sin(math.pi * t / 0.22))))), (0, 0, R(-90) * smooth(u / 0.6)))
    for st in legs_walk(h, stroll0, T_END, period=0.44, A=26, K=40):
        ev("step", st + 0.03)

    # ---------------- camera
    cam = bs.add_camera((0, 0, 0), (0, 0, 1), lens=35)
    shots(cam, [
        (0.00, 0.95, (7.0, -19.0, 7.0), (0.0, 0.5, 4.2), (6.5, -18.0, 6.0), (0.0, 0.0, 3.0), 30),      # house + lawn: the fall
        (0.95, 2.00, (61.2, -13.0, 5.2), (60.0, -0.8, 4.2), (61.0, -12.2, 5.2), (60.0, -0.8, 4.2), 30),  # hospital: casts and crutches, sign above
        (2.00, 3.00, (7.0, -19.0, 7.0), (0.0, 0.5, 4.2), (6.5, -18.0, 6.0), (0.0, 0.0, 3.0), 30),      # same angle: he just steps off
        (3.00, 4.00, (2.0, -12.5, 4.6), (0.4, -2.4, 1.8), (5.0, -11.5, 4.2), (2.8, -2.0, 2.6), 30),     # close: lying, pops up, dusts off, strolls
    ])
    an.FPS = FPS
    an.shake_cam(cam, F(0.80), F(0.92), 0.08, seed=31)
    an.shake_cam(cam, F(2.62), F(2.75), 0.08, seed=32)
    print("quaternion sign flips repaired:", an.fix_rotation_keys(h.arm), "| speed-limit passes:", an.limit_arm_speed(h.arm, max_deg=9.0, iters=200))
    CTX.update(locals())
    return sc


def base_scene_open(w, h_, samples):
    sc = an.era_scene("2026", w, h_, samples, frames=NF, fps=FPS)
    gk.daylight(sc)
    return sc


# =============================================================== gag 4: traffic
def z_letter(name, size=0.9):
    bpy.ops.object.text_add()
    t = bpy.context.object
    t.name = name
    t.data.body = "Z"
    t.data.size = size
    t.data.extrude = 0.06
    t.data.align_x = "CENTER"
    t.data.materials.append(an.emissive("zz", (1.0, 1.0, 1.0), 1.5)[0])
    t.rotation_euler = (R(90), 0, R(-90))                  # faces the camera in front of the car
    return t


def gag_traffic(w=270, h_=480, samples=6):
    import random as _r
    sc = base_scene(w, h_, samples, seed=5, x_len=170)
    for o in [o for o in bpy.data.objects if o.name.startswith("bench")]:
        bpy.data.objects.remove(o)
    rnd = _r.Random(12)
    red = gk.car("redcar", "red", "sport", side=-1)
    RC = red["root"]
    yaw_r = R(180)                                          # points toward -x (screen left)
    LANES = (2.0, 6.0)                                      # cars are 4.2 wide: one per side of the road
    PARK = Vector((2.0, 2.0, 0.0))                         # stuck in the jam in real life
    SIDE_Y = -1.9                                          # GTA: swerves onto the sidewalk and blasts past the jam
    WP = [(2.00, PARK), (2.45, PARK), (2.62, Vector((-5.0, 0.8, 0))), (2.80, Vector((-12.0, SIDE_Y, 0))),
          (3.60, Vector((-52.0, SIDE_Y, 0))), (4.00, Vector((-78.0, SIDE_Y, 0)))]

    def weave(t):
        for (ta, Pa), (tb, Pb) in zip(WP, WP[1:]):
            if ta <= t <= tb:
                u = (t - ta) / (tb - ta)
                p = Pa.lerp(Pb, u)
                p.y = lerp(Pa.y, Pb.y, smooth(u))
                steer = math.atan2((Pb.y - Pa.y) * 1.5 * 6 * u * (1 - u), max(1e-3, abs(Pb.x - Pa.x)))
                return p, yaw_r + steer
        return WP[-1][1], yaw_r

    cols = [c for c in gk.CAR_COLORS if c not in ("red", "taxi")]
    traffic = []
    k = 0
    for ly in LANES:
        x = -85.0 + rnd.uniform(0, 3)
        while x < 45:
            pos = Vector((x, ly, 0))
            if not (ly == PARK.y and abs(x - PARK.x) < 6.0):
                kind = rnd.choice(["sedan", "sedan", "suv"])
                c = gk.car(f"tcar{k}", rnd.choice(cols), kind)
                c["root"].location = pos
                c["root"].rotation_euler = (0, 0, yaw_r if ly < 4 else 0)
                traffic.append(c)
                k += 1
            x += 10.2 + rnd.uniform(0, 1.2)
    # street furniture on his sidewalk gets knocked flying as he passes
    for o in [o for o in bpy.data.objects if o.name.startswith(("lamp", "bench"))]:
        pass
    # hero in the driver's seat (rides with the car)
    h = an.Hero(loc=(0, -20, 0), rot_z=0, arms_down=24)
    sc.render.fps, sc.render.fps_base = FPS, 1.0
    seat_local = red["seat"].location.copy() * RC.scale[0]
    sit(h, 1)
    for s in "RL":
        h.fk(1, [s + "Arm", s + "ForeArm"], [arm(h, s, 55, 12), [(LAT, -40)]])

    f = 1
    while f <= NF:
        t = (f - 1) / FPS
        if t < 2.45:
            idle = 0.02 * math.sin(2 * math.pi * 9 * t) if t >= 2.0 else 0.0     # engine shake when he revs
            p, hd = PARK + Vector((0, 0, abs(idle))), yaw_r
            pitch = R(-2.5) * smooth((t - 2.25) / 0.2) if t >= 2.25 else 0.0      # squats back as he floors it
        else:
            p, hd = weave(t)
            pitch = R(-2.5) * (1 - smooth((t - 2.45) / 0.3))
        rot = (0, pitch, hd)
        key_obj(RC, f, tuple(p), rot)
        sw = p + Euler(rot).to_matrix() @ seat_local + Vector((0, 0, -2.0 + 0.35))
        key_obj(h.root, f, tuple(sw), (0, pitch, hd + R(90)))
        f += 1

    for o in [o for o in bpy.data.objects if o.name.startswith("lamp") and not o.name.startswith("lamphead")]:
        k_ = o.name[4:]
        head = bpy.data.objects.get("lamphead" + k_)
        pivot = bs.empty(f"lamp_pivot{k_}", (o.location.x, o.location.y, 0.25))
        for part in (o, head):
            if part:
                mw = part.matrix_world.copy()
                part.parent = pivot
                part.matrix_parent_inverse = pivot.matrix_world.inverted()
        t_hit = None
        for i in range(201):
            tt = 2.45 + 1.55 * i / 200
            if weave(tt)[0].x <= o.location.x + 4.6:
                t_hit = tt
                break
        if t_hit:
            an.krot(pivot, F(t_hit) - 1, (0, 0, 0))
            an.krot(pivot, F(t_hit + 0.18), (R(-85), R(10), R(-30)))      # snapped flat onto the sidewalk
            ev("crash", t_hit)

    # ---------------- real life: bored -> sleepy -> nods off, Zzz
    h.face(1, "deadpan")
    h.face(F(0.95), "sleepy")
    h.face(F(1.42), "deadpan")
    h.face(F(1.48), "closed")
    h.face(F(1.62), "blinkdp")
    h.face(F(1.70), "closed")
    for t, nod in ((1.42, 0), (1.5, 20), (1.62, 4), (1.8, 28), (1.98, 30)):
        h.fk(F(t), ["Head"], [[(LAT, nod)]])
    for t, a, el in ((0.95, 55, -40), (1.05, 150, -20), (1.30, 165, -10), (1.42, 55, -40), (1.6, 40, -25), (1.98, 35, -20)):
        for s in "RL":                                                      # big stretching yawn, then back to the wheel
            h.fk(F(t), [s + "Arm", s + "ForeArm"], [arm(h, s, a, 12 if a < 100 else -15), [(LAT, el)]])
    h.fk(F(1.05), ["Head"], [[(LAT, -18)]])                                 # head back for the yawn
    h.fk(F(1.30), ["Head"], [[(LAT, -22)]])
    ev("traffic_amb", 0.0, t1=2.0)
    ev("honk_far", 0.35)
    ev("honk_far", 1.15)
    ev("yawn", 1.0)
    ev("snore", 1.55, t1=2.0)
    sc.frame_set(F(1.5))
    head_w = h.arm.matrix_world @ h.arm.pose.bones[h.bones["Head"]].head
    for i, t0 in enumerate((1.50, 1.68, 1.84)):
        zl = z_letter(f"z{i}", 0.55 + 0.15 * i)
        an.kvis(zl, 1, False)
        an.kvis(zl, F(t0), True)
        an.kvis(zl, F(T_HALF), False)
        for k_, u in enumerate((0.0, 1.0)):
            zl.location = head_w + Vector((0.6 + 0.6 * u, -0.5, 1.6 + 1.3 * u + 0.3 * i))
            zl.keyframe_insert("location", frame=F(t0 + 0.45 * u))
    # ---------------- GTA: sunglasses, rev, floors it through the jam
    h.fk(F(T_HALF), ["Head"], [[]])
    h.face(F(T_HALF), "cool")
    for s in "RL":
        h.fk(F(T_HALF), [s + "Arm", s + "ForeArm"], [arm(h, s, 62, 14), [(LAT, -35)]])
    for t, lean in ((2.25, 0), (2.45, -12), (2.7, 4), (2.95, -4), (3.2, 4), (3.45, -4)):
        h.fk(F(t), ["Spine"], [[(FWD, lean * 0.5), (LAT, -4 if t >= 2.45 else 0)]])
    ev("rev", 2.10)
    ev("rev", 2.28)
    ev("screech", 2.45, t1=2.75)
    ev("engine", 2.45, t1=4.0)
    for t in (2.70, 2.90, 3.10, 3.30, 3.50):
        ev("honk", t)
    ev("curb", 2.70)

    # ---------------- camera
    cam = bs.add_camera((0, 0, 0), (0, 0, 1), lens=35)
    shots(cam, [
        (0.00, 0.95, (26.0, -6.0, 18.0), (-8.0, 4.0, 0.0), (24.0, -6.0, 17.0), (-8.0, 4.0, 0.0), 30),      # aerial down the road: the jam
        (0.95, 2.00, (-5.6, 0.6, 5.0), (2.0, 2.4, 3.7), (-5.2, 0.7, 4.9), (2.0, 2.4, 3.7), 34),          # in front of his car: sleepy driver
        (2.00, 2.45, (-4.6, 0.9, 4.7), (2.0, 2.4, 3.8), (-4.2, 1.0, 4.6), (2.0, 2.4, 3.8), 38),          # closer: shades on, revs
        (2.45, 4.00, (14.0, -10.0, 17.0), (-6.0, 1.0, 0.0), (-34.0, -10.0, 17.0), (-54.0, 1.0, 0.0), 30), # aerial chase down the sidewalk
    ])
    an.FPS = FPS
    an.shake_cam(cam, F(2.05), F(2.45), 0.02, seed=41)
    print("quaternion sign flips repaired:", an.fix_rotation_keys(h.arm), "| speed-limit passes:", an.limit_arm_speed(h.arm, max_deg=9.0, iters=200))
    CTX.update(locals())
    return sc


GAGS = {"taxi": gag_taxi, "shop": gag_shop, "roof": gag_roof, "traffic": gag_traffic}


def main():
    mode, gag, out = sys.argv[1], sys.argv[2], sys.argv[3]
    os.makedirs(out, exist_ok=True)
    blend = os.path.join(out, f"gta_{gag}.blend")
    if mode == "build":
        w, h_, s = (int(x) for x in sys.argv[4:7]) if len(sys.argv) >= 7 else (270, 480, 6)
        GAGS[gag](w, h_, s)
        finish_acting()
        if os.environ.get("GTA_SHORT_CUT") != "1":        # default: the long cut with aftermaths (9 s per gag)
            import gta_after
            gta_after.extend(sys.modules[__name__], gag)
        with open(os.path.join(out, f"events_{gag}.json"), "w") as fh:
            json.dump(sorted(EVENTS, key=lambda e: e["t"]), fh, indent=1)
        bpy.ops.wm.save_as_mainfile(filepath=blend)
        print("saved", blend, "frames", bpy.context.scene.frame_end, "events", len(EVENTS))
    else:
        a, b = int(sys.argv[4]), int(sys.argv[5])
        w, h_, s = (int(x) for x in sys.argv[6:9]) if len(sys.argv) >= 9 else (270, 480, 6)
        step = int(sys.argv[9]) if len(sys.argv) >= 10 else 1
        bpy.ops.wm.open_mainfile(filepath=blend)
        sc = bpy.context.scene
        sc.render.fps, sc.render.fps_base = FPS, 1.0
        sc.render.resolution_x, sc.render.resolution_y = w, h_
        sc.cycles.samples = s
        sc.frame_start, sc.frame_end = a, b
        sc.frame_step = step                       # step 2 = 50 fps output from the 100 fps animation
        sc.render.filepath = os.path.join(out, "f_")
        sc.render.use_overwrite = False
        sc.render.use_placeholder = True
        bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
