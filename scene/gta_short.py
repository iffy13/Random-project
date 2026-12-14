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


def base_scene(w, h_, samples, seed=3):
    sc = an.era_scene("2026", w, h_, samples, frames=NF, fps=FPS)
    gk.daylight(sc)
    gk.city_street(seed=seed)
    return sc


# =============================================================== gag 1: the taxi
def gag_taxi(w=270, h_=480, samples=6):
    sc = base_scene(w, h_, samples)
    HERO = Vector((0.0, -1.1, 0.25))
    LANE_Y = 2.6
    taxi = gk.car("taxi", "taxi", "taxi", door=True)
    T = taxi["root"]
    yaw_c = R(180)                                          # drives toward -x (screen left)
    drv = gk.noob("driver", shirt=(0.95, 0.95, 0.95), pants=(0.15, 0.15, 0.2), skin=(0.85, 0.62, 0.42))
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
            key_obj(drv["root"], f, seat_w + Vector((0, 0, -2.0 * 0.92 + 0.35)), (0, 0, yaw_c - R(90)))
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
        key_obj(drv["root"], F(3.02 + 0.12 * k / 12), seat_stop.lerp(out_pt, u), (R(-15) * u, 0, yaw_c - R(90) + R(25) * u))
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
    an.krot(h.root, F(3.30), (0, 0, yaw_c - R(90)))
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
        key_obj(h.root, f, sw, (0, pitch, yaw_c - R(90)))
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
    return sc


GAGS = {"taxi": gag_taxi}


def main():
    mode, gag, out = sys.argv[1], sys.argv[2], sys.argv[3]
    os.makedirs(out, exist_ok=True)
    blend = os.path.join(out, f"gta_{gag}.blend")
    if mode == "build":
        w, h_, s = (int(x) for x in sys.argv[4:7]) if len(sys.argv) >= 7 else (270, 480, 6)
        GAGS[gag](w, h_, s)
        with open(os.path.join(out, f"events_{gag}.json"), "w") as fh:
            json.dump(sorted(EVENTS, key=lambda e: e["t"]), fh, indent=1)
        bpy.ops.wm.save_as_mainfile(filepath=blend)
        print("saved", blend, "frames", NF, "events", len(EVENTS))
    else:
        a, b = int(sys.argv[4]), int(sys.argv[5])
        w, h_, s = (int(x) for x in sys.argv[6:9]) if len(sys.argv) >= 9 else (270, 480, 6)
        bpy.ops.wm.open_mainfile(filepath=blend)
        sc = bpy.context.scene
        sc.render.fps, sc.render.fps_base = FPS, 1.0
        sc.render.resolution_x, sc.render.resolution_y = w, h_
        sc.cycles.samples = s
        sc.frame_start, sc.frame_end = a, b
        sc.render.filepath = os.path.join(out, "f_")
        sc.render.use_overwrite = False
        sc.render.use_placeholder = True
        bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
