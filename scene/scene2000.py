"""Scene 2000 rebuilt for realism at 90 fps (one scene at a time, so it can be corrected).

  python3 scene/scene2000.py build  <out_dir>
  python3 scene/scene2000.py render <out_dir> <start> <end> [W H samples]

Everything is keyed in SECONDS (F(t)) so action, sound and camera stay in sync; the sound cues are
written to <out_dir>/events_2000.json and used by make_audio_2000.py.
Staging: camera at the left-front sees past the hero into the open microwave. He walks in, waits (blinks,
weight shifts, hand to chin), the microwave runs with the popcorn bag inflating, it dings, he pulls the
door open by the handle, takes the bag out, pulls the kernel out and raises it, and the pigeon snatches it.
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

FPS = 100                       # 5 s = 500 frames
T_END = 6.55
NF = int(round(T_END * FPS))
R = math.radians
EVENTS = []


def F(t):
    return int(round(t * FPS)) + 1


def ev(name, t, **kw):
    EVENTS.append({"name": name, "t": round(float(t), 3), **kw})


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def lerp(a, b, u):
    return a + (b - a) * u


# ------------------------------------------------------------ timeline (s)
T_WALK0, T_WALK1 = 0.0, 0.85          # walks in
T_TURN1 = 1.25                        # settles, faces the camera
T_MW_ON, T_DING = 1.35, 2.45          # microwave runs, dings
T_TURNM0, T_TURNM1 = 2.05, 2.50       # turns his body to face the microwave
T_HANDLE = 2.55                       # hand takes the door handle
T_DOOR0, T_DOOR1 = 2.70, 3.22         # door swings open
T_KSHOW, T_KLAND = 2.95, 3.35         # the bag opens: one kernel pops out and lands on the plate
T_LEAN = 3.30                         # leans in over the counter
T_PRE = 3.50                          # hand starts its approach from above
T_GRIP = 4.15                         # kernel seated in the hand's pocket
T_BACK0, T_BACK1 = 4.30, 5.05         # turns back to the camera holding it
T_LIFT = 5.30                         # presents it palm-up
T_SNATCH = 5.62                       # pigeon plucks it upward
T_SAD = 5.74

# --------------------------------------------------------------- geometry
HERO_STOP = Vector((-1.55, 2.20, 0.0))
HINGE = Vector((-3.68, 2.62, 4.15))
DOOR_W = 1.78
HANDLE_R = DOOR_W - 0.08
PLATE_C = Vector((-2.78, 3.45, 3.43))   # top centre of the turntable
BAG_Y = PLATE_C.y + 0.30                # the bag sits at the back of the plate; the kernel lands in front of it
YAW_MW = R(-150)                        # facing the microwave (back mostly to the camera)


def handle_pos(theta):
    """World position of the door handle when the door is rotated by theta (radians, negative = open)."""
    return HINGE + Euler((0, 0, theta)).to_matrix() @ Vector((HANDLE_R, -0.13, 0))


def YAW(t):
    """Hero yaw once he has stopped: faces the camera, turns to the microwave, then back to the camera."""
    if t < T_TURN1:
        return lerp(R(-90), R(-10), smooth((t - T_WALK1) / (T_TURN1 - T_WALK1)))
    if t < T_TURNM0:
        return R(-10) + R(2.0) * math.sin(2 * math.pi * (t - T_TURN1) / 1.2)
    if t < T_TURNM1:
        return lerp(R(-10), YAW_MW, smooth((t - T_TURNM0) / (T_TURNM1 - T_TURNM0)))
    if t < T_BACK0:
        return YAW_MW
    if t < T_BACK1:
        return lerp(YAW_MW, R(-15), smooth((t - T_BACK0) / (T_BACK1 - T_BACK0)))
    return R(-15)


def pole_R(yaw):
    """Elbow of his left (screen-right) arm points out to his left and down, whatever way he faces."""
    return (math.cos(yaw), math.sin(yaw), -1.2)


# ------------------------------------------------------------- microwave
def build_microwave():
    for n in ("mw_body", "mw_door", "mw_panel", "mw_btn0", "mw_btn1", "mw_btn2", "mw_led"):
        o = bpy.data.objects.get(n)
        if o:
            bpy.data.objects.remove(o, do_unlink=True)
    shell = bs.mat("mw_shell", (0.88, 0.84, 0.72), 0.42)
    silver = bs.mat("mw_silver", (0.78, 0.8, 0.84), 0.3, 0.6)
    dark = bs.mat("mw_dark", (0.07, 0.07, 0.08), 0.4)
    cx, cy, cz = -2.3, 3.7, 4.15
    bs.box("mw_top", (3.0, 2.0, 0.12), (cx, cy, 5.09), shell, 0.03)
    bs.box("mw_bottom", (3.0, 2.0, 0.12), (cx, cy, 3.26), shell, 0.03)
    bs.box("mw_back", (3.0, 0.12, 1.9), (cx, 4.64, cz), shell, 0.0)
    bs.box("mw_left", (0.12, 2.0, 1.9), (-3.74, cy, cz), shell, 0.03)
    bs.box("mw_divider", (0.12, 2.0, 1.9), (-1.86, cy, cz), shell, 0.0)
    bs.box("mw_housing", (1.06, 2.0, 1.9), (-1.33, cy, cz), shell, 0.04)
    # silver liner inside the cavity
    bs.box("mw_liner_back", (1.76, 0.03, 1.6), (-2.8, 4.55, cz), silver, 0.0)
    bs.box("mw_liner_left", (0.03, 1.9, 1.6), (-3.67, 3.6, cz), silver, 0.0)
    bs.box("mw_liner_right", (0.03, 1.9, 1.6), (-1.93, 3.6, cz), silver, 0.0)
    bs.box("mw_liner_top", (1.76, 1.9, 0.03), (-2.8, 3.6, 4.92), silver, 0.0)
    bs.box("mw_liner_floor", (1.76, 1.9, 0.03), (-2.8, 3.6, 3.35), silver, 0.0)
    # control panel with buttons and a countdown bar
    bs.box("mw_panel", (0.92, 0.04, 1.7), (-1.33, 2.68, cz), dark, 0.03)
    for i, z in enumerate((4.3, 3.95, 3.6)):
        bs.box(f"mw_btn{i}", (0.5, 0.05, 0.18), (-1.33, 2.65, z), shell, 0.03)
    led_m, led_e = an.emissive("mw_led", (0.2, 1.0, 0.35), 0.0)
    led = bs.box("mw_led", (0.7, 0.03, 0.1), (-1.33, 2.655, 4.62), led_m, 0.0)
    # door on a hinge: frame, see-through window, handle
    hinge = bs.empty("mw_hinge", tuple(HINGE))
    # door = four frame bars around a see-through window (so the bag is visible while it cooks)
    cxd, cyd, czd = HINGE.x + DOOR_W / 2, HINGE.y, HINGE.z
    bars = [
        bs.box("mw_door_l", (0.22, 0.08, 1.6), (HINGE.x + 0.11, cyd, czd), shell, 0.03),
        bs.box("mw_door_r", (0.30, 0.08, 1.6), (HINGE.x + DOOR_W - 0.15, cyd, czd), shell, 0.03),
        bs.box("mw_door_t", (DOOR_W, 0.08, 0.22), (cxd, cyd, czd + 0.69), shell, 0.03),
        bs.box("mw_door_b", (DOOR_W, 0.08, 0.22), (cxd, cyd, czd - 0.69), shell, 0.03),
    ]
    glass = bs.mat("mw_glass2", (0.08, 0.09, 0.1), 0.1)
    gb = glass.node_tree.nodes["Principled BSDF"]
    gb.inputs["Alpha"].default_value = 0.14
    gb.inputs["Emission Color"].default_value = (1.0, 0.85, 0.5, 1)
    gb.inputs["Emission Strength"].default_value = 0.0
    win = bs.box("mw_window", (DOOR_W - 0.52, 0.04, 1.16), (HINGE.x + 0.22 + (DOOR_W - 0.52) / 2, cyd - 0.01, czd), glass, 0.01)
    handle = bs.box("mw_handle", (0.07, 0.13, 1.0), (HINGE.x + HANDLE_R, HINGE.y - 0.1, HINGE.z), silver, 0.03)
    bpy.context.view_layer.update()
    for o in bars + [win, handle]:
        mw = o.matrix_world.copy()
        o.parent = hinge
        o.matrix_parent_inverse = Matrix.Identity(4)
        o.matrix_world = mw
    # turntable plate and bag
    plate = bs.mat("mw_plate", (0.85, 0.9, 0.95), 0.15, 0.1)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.7, depth=0.05)
    pl = bpy.context.object
    pl.name = "mw_plate"
    bs._finish(pl, plate)
    pl.location = (PLATE_C.x, PLATE_C.y, PLATE_C.z - 0.025)
    bag_m = bs.mat("bag", (0.94, 0.9, 0.78), 0.8)
    bag = bs.box("bag", (0.9, 0.34, 1.0), (PLATE_C.x, BAG_Y, PLATE_C.z + 0.2), bag_m, 0.07)
    stripe = bs.box("bag_stripe", (0.92, 0.36, 0.22), (0, 0, 0), bs.mat("bag_stripe", (0.88, 0.2, 0.2), 0.7), 0.03)
    stripe.parent = bag
    stripe.location = (0, 0, -0.1)
    flap = bs.box("bag_flap", (0.9, 0.05, 0.3), (0, 0, 0.5), bs.mat("bag_flap", (0.88, 0.2, 0.2), 0.7), 0.03)
    flap.parent = bag
    # light inside
    ld = bpy.data.lights.new("mw_light", "POINT")
    ld.energy = 0.0
    ld.color = (1.0, 0.9, 0.65)
    ld.shadow_soft_size = 0.2
    lo = bpy.data.objects.new("mw_light", ld)
    lo.location = (-2.8, 3.1, 4.6)
    bpy.context.scene.collection.objects.link(lo)
    return {"hinge": hinge, "glass": gb.inputs["Emission Strength"], "light": ld, "plate": pl, "bag": bag, "flap": flap,
            "led": led_e, "led_obj": led}


# ------------------------------------------------------------------- hero
LAT = (1, 0, 0)     # hero-local lateral axis (yaw is handled by the root)
UP = (0, 0, 1)
FWD = (0, 1, 0)


def walk(h, t0, t1, yaw_key=None, period=0.50, A=27.0, K=40.0, Aa=30.0, lean=5.0):
    """Cartoon 'rubber' walk: big leg and arm swing, forward lean, torso roll/yaw, head counter-motion, and
    squash & stretch on every footfall; arms lag behind the torso (overlap). Returns foot-contact times."""
    contacts = []
    steps_per_cycle = 16
    n = int((t1 - t0) / (period / steps_per_cycle)) + 2
    for i in range(n + 1):
        t = min(t1, t0 + i * period / steps_per_cycle)
        ph = (t - t0) / period
        f = F(t)
        for side, off in (("R", 0.0), ("L", 0.5)):
            phi = (ph + off) % 1.0
            th = -A * math.sin(2 * math.pi * phi)
            pp = (phi - 0.75) % 1.0
            knee = K * math.sin(math.pi * pp / 0.5) if pp < 0.5 else 0.0
            foot = -(th + knee) * 0.75
            h.fk(f, [side + "UpLeg", side + "Leg", side + "Foot"], [[(LAT, th)], [(LAT, knee)], [(LAT, foot)]])
            # arms lag the legs by ~0.1 cycle and overshoot (follow-through)
            pa = (ph + off - 0.10) % 1.0
            sw = Aa * (math.sin(2 * math.pi * pa) + 0.18 * math.sin(4 * math.pi * pa + 0.6)) * (1 if side == "R" else -1)
            out = 18 + 5 * abs(math.sin(2 * math.pi * pa))                     # arms fling outward as they swing
            sd = h.sd[side]
            elbow = -(22 + 14 * max(0.0, math.sin(2 * math.pi * (pa + 0.25))))
            h.fk(f, [side + "Arm", side + "ForeArm"], [[(FWD, sd * (h.arms_down + out)), (LAT, -sw)], [(LAT, elbow)]])
        # torso: lean, roll toward the planted foot, yaw against the legs; head counter-rotates and bobs
        roll = 3.5 * math.sin(2 * math.pi * ph)
        yaw = 6.0 * math.sin(2 * math.pi * ph + 0.3)
        bob = abs(math.cos(2 * math.pi * ph))
        h.fk(f, ["Spine"], [[(LAT, lean), (FWD, roll), (UP, yaw)]])
        h.fk(f, ["Spine2"], [[(LAT, 3.0), (FWD, -roll * 0.5), (UP, -yaw * 0.5)]])
        h.fk(f, ["Head"], [[(UP, -yaw * 0.8), (FWD, -roll * 0.7), (LAT, -lean * 0.6 + 3 * (1 - bob))]])
        # squash on contact (ph near 0 and 0.5), stretch while airborne/passing
        sq = math.cos(4 * math.pi * ph)            # +1 at contact, -1 at the passing apex
        h.scale_key(f, "Spine", (1 + 0.03 * sq, 1 - 0.045 * sq, 1 + 0.03 * sq))
    t = t0
    while t < t1:
        contacts.append(t)
        t += period / 2
    return contacts


def body_acting(h):
    """Soft secondary motion on the torso for every beat: small anticipations, lean-ins, squash at contact,
    stretch on pulls, overshoot and settle. (t, pitch fwd+, roll, yaw -toward-microwave, spine-length scale)."""
    tbl = [
        (1.30, 0.0, 0.0, 0.0, 1.000), (1.62, 0.6, 1.5, -1.5, 1.012), (2.00, 0.2, -1.2, -1.0, 0.994),
        (2.30, 1.0, 0.5, -2.0, 1.008), (2.40, -1.8, 0.0, -1.5, 1.015),
        (T_DING + 0.02, -3.5, 0.0, -1.0, 1.055),           # the ding startles him: quick stretch back
        (T_HANDLE + 0.12, 2.5, 0.0, 0.0, 0.985),           # leans toward the handle
        (T_DOOR0 + 0.14, -1.5, 1.5, 0.0, 1.020),           # leans back as he pulls
        (T_DOOR1 + 0.02, 1.5, -1.0, 0.0, 0.990),           # follow-through as the door arrives
        (T_LEAN, 9.0, 0.0, 0.0, 0.980),                    # leans in over the counter
        (T_PRE + 0.35, 13.0, 0.0, 0.0, 0.975),             # reaches down toward the kernel
        (T_GRIP, 15.0, 0.0, 0.0, 0.965),                   # contact: soft squash
        (T_GRIP + 0.22, 4.0, 0.0, 0.0, 1.025),             # straightens up with it: stretch
        (T_BACK1, 0.0, 0.0, 2.0, 1.010),
        (T_LIFT, -2.0, 0.0, 3.0, 1.025),                   # presents it, leaning back a little proud
        (T_SNATCH - 0.1, -3.0, 0.0, 3.0, 1.030),
        (T_SNATCH + 0.06, 3.5, 0.0, 0.0, 0.970),           # flinches as the pigeon takes it
        (T_SAD + 0.2, 4.5, 0.0, 0.0, 0.970),               # slumps
        (T_END, 3.0, 0.0, 0.0, 0.975),
    ]
    for t, pit, rol, yaw, sl in tbl:
        f = F(t)
        h.fk(f, ["Spine"], [[(LAT, pit), (FWD, rol), (UP, yaw)]])
        h.scale_key(f, "Spine", (1 + (1 - sl) * 0.5, sl, 1 + (1 - sl) * 0.5))


def blink(h, t, base):
    h.face(F(t), "blink" if base == "smile" else "blinkdp")
    h.face(F(t + 0.11), base)


def build(w=270, h_=480, samples=6):
    sc = an.era_scene("2000", w, h_, samples, frames=NF, fps=FPS)
    bs.build_room(table=False)
    mw = build_microwave()
    hero = an.Hero(loc=tuple(HERO_STOP), rot_z=R(-10), arms_down=24)
    h = hero
    h.face(1, "deadpan")
    ARMD = {s: [(FWD, h.sd[s] * h.arms_down)] for s in "RL"}

    # ---------------- walk in (FK) -> contacts for footsteps
    contacts = walk(h, T_WALK0, T_WALK1, None)
    for c in contacts:
        ev("step", c + 0.05)
    # settle with a little bounce (overshoot), then relax everything
    for tt, k_ in ((T_WALK1 + 0.06, 0.95), (T_WALK1 + 0.16, 1.02), (T_WALK1 + 0.3, 1.0)):
        h.scale_key(F(tt), "Spine", (2 - k_, k_, 2 - k_))
    for tt in (T_WALK1 + 0.3,):
        h.fk(F(tt), ["Spine"], [[]])
        h.fk(F(tt), ["Spine2"], [[]])
    # legs and arms back to a relaxed stance
    for s in "RL":
        h.fk(F(T_WALK1 + 0.2), [s + "UpLeg", s + "Leg", s + "Foot"], [[], [], []])
        h.fk(F(T_WALK1 + 0.2), [s + "Arm", s + "ForeArm"], [ARMD[s], [(LAT, -8)]])
    an.FPS = FPS                                    # noise/shake frequencies are in seconds
    # ---------------- root: walks in from the right facing -x with a springy bob and side sway
    x0 = HERO_STOP.x + 3.8
    root = h.root
    nstep = 220
    for i in range(nstep + 1):
        t = T_WALK0 + (T_WALK1 - T_WALK0) * i / nstep
        u = smooth(i / nstep) * 0.35 + (i / nstep) * 0.65   # eases to a stop
        ph = (t - T_WALK0) / 0.50
        fade = 1 - smooth((t - (T_WALK1 - 0.25)) / 0.25)
        bob = 0.09 * abs(math.cos(2 * math.pi * ph)) * fade
        sway = 0.05 * math.sin(2 * math.pi * ph) * fade
        an.kloc(root, F(t), (lerp(x0, HERO_STOP.x, u), HERO_STOP.y + sway, bob))
        an.krot(root, F(t), (0, 0, R(-90) + R(3) * math.sin(2 * math.pi * ph)))
    t = T_WALK1 + 0.03
    while t <= T_END + 0.001:                       # then the yaw schedule (camera -> microwave -> camera)
        an.kloc(root, F(t), (HERO_STOP.x, HERO_STOP.y, 0.0))
        an.krot(root, F(t), (0, 0, YAW(t)))
        t += 0.03

    # ---------------- waiting: breathing, hand to chin with a couple of impatient taps
    for i, t in enumerate([x * 0.4 for x in range(0, 14)]):
        h.fk(F(t + 0.2), ["Spine2"], [[(LAT, 0.7 if i % 2 == 0 else -0.5)]])
    chin = Vector((-0.55, 1.5, 4.25))
    h.reach(F(1.35), "R", Vector((-0.45, 1.8, 3.0)), pole=(0.4, 0.2, -1))
    h.reach(F(1.6), "R", chin, pole=(0.5, -0.1, -1))
    for k_ in range(2):
        h.reach(F(1.70 + 0.17 * k_), "R", chin + Vector((0, 0, -0.09)), pole=(0.5, -0.1, -1))
        h.reach(F(1.78 + 0.17 * k_), "R", chin, pole=(0.5, -0.1, -1))
    h.reach(F(1.98), "R", Vector((-0.45, 1.8, 3.0)), pole=(0.4, 0.2, -1))
    for t in (1.1, 1.95, 3.7):
        blink(h, t, "deadpan")
    body_acting(h)                         # torso keys go in BEFORE any hand placement so the closed-loop solves see them

    # ---------------- microwave cooking: hum, plate, bag puffs with pops
    hinge, bag, flap = mw["hinge"], mw["bag"], mw["flap"]
    ev("hum", T_MW_ON, t1=T_DING)
    pops = []
    t = T_MW_ON + 0.12
    import random
    rr = random.Random(2000)
    while t < T_DING - 0.05:
        pops.append(t)
        t += max(0.035, rr.expovariate(1.0) * 0.16 * (1.6 - (t - T_MW_ON) / (T_DING - T_MW_ON)))
    for t in pops:
        ev("pop", t)
    mw["glass"].default_value = 0.0
    mw["glass"].keyframe_insert("default_value", frame=1)
    for f in range(F(T_MW_ON), F(T_DING), 4):
        v = 0.8 + 0.3 * math.sin(f * 0.9)
        mw["glass"].default_value = v
        mw["glass"].keyframe_insert("default_value", frame=f)
        mw["light"].energy = 40.0 * v
        mw["light"].keyframe_insert("energy", frame=f)
    mw["glass"].default_value = 0.0
    mw["glass"].keyframe_insert("default_value", frame=F(T_DING))
    mw["light"].energy = 0.0
    mw["light"].keyframe_insert("energy", frame=F(T_DING))
    mw["light"].energy = 25.0     # interior lamp stays on once the door is open
    mw["light"].keyframe_insert("energy", frame=F(T_DOOR0))
    mw["led"].default_value = 0.0
    mw["led"].keyframe_insert("default_value", frame=1)
    mw["led"].default_value = 3.0
    mw["led"].keyframe_insert("default_value", frame=F(T_MW_ON))
    mw["led"].default_value = 0.0
    mw["led"].keyframe_insert("default_value", frame=F(T_DING))
    led = mw["led_obj"]
    for f in range(F(T_MW_ON), F(T_DING) + 1, 6):
        u = (f - F(T_MW_ON)) / (F(T_DING) - F(T_MW_ON))
        led.scale = (max(0.04, 1 - u), 1, 1)
        led.keyframe_insert("scale", frame=f)
    plate = mw["plate"]
    plate.rotation_euler = (0, 0, 0)
    plate.keyframe_insert("rotation_euler", frame=F(T_MW_ON))
    plate.rotation_euler = (0, 0, R(-360 * 1.1))
    plate.keyframe_insert("rotation_euler", frame=F(T_DING))
    for fc in bs.fcurves(plate.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    # bag inflation with jitter on each pop
    bag_base_y = BAG_Y
    for f in range(F(T_MW_ON), F(T_DING) + 1, 3):
        t = (f - 1) / FPS
        u = smooth((t - T_MW_ON) / (T_DING - T_MW_ON - 0.1))
        near = max([0.0] + [max(0.0, 1 - abs(t - p) / 0.05) for p in pops])
        sz = lerp(0.35, 1.38, u) * (1 + 0.05 * near)
        sy = lerp(1.0, 1.5, u) * (1 + 0.06 * near)
        bag.scale = (lerp(1.0, 1.08, u), sy, sz)
        bag.location = (PLATE_C.x, bag_base_y, PLATE_C.z + 0.5 * sz)
        bag.keyframe_insert("scale", frame=f)
        bag.keyframe_insert("location", frame=f)
    bag.scale = (1.08, 1.5, 1.38)
    bag.location = (PLATE_C.x, bag_base_y, PLATE_C.z + 0.69)
    bag.keyframe_insert("location", frame=F(T_DING + 0.3))
    bag.keyframe_insert("scale", frame=F(T_DING + 0.3))
    bag_center_rest = Vector(bag.location)

    # ---------------- ding; he takes the door handle with his left hand and pulls it open
    ev("ding", T_DING)
    probe_R = h.probe("R", 0.85)
    rf = lambda tt: (HERO_STOP, YAW(tt))
    hp_closed = handle_pos(0.0)
    hoff = Vector((0.04, -0.12, 0.0))              # hand centre sits just in front of the handle
    h.fk(F(T_DING - 0.1), ["RArm", "RForeArm"], [ARMD["R"], [(LAT, -8)]])
    h.reach_cl(F(T_DING + 0.14), "R", hp_closed + hoff + Vector((0.5, -0.4, 0.15)), pole_R(YAW(T_DING + 0.14)), probe_R, root=rf(T_DING + 0.14))
    h.reach_cl(F(T_HANDLE + 0.08), "R", hp_closed + hoff, pole_R(YAW(T_HANDLE + 0.08)), probe_R, root=rf(T_HANDLE + 0.08))
    ev("handle", T_HANDLE + 0.08)
    th_open = R(-102)
    t = T_DOOR0
    last_hand_t = T_DOOR0 + 0.40
    while t <= T_DOOR1 + 0.001:
        u = smooth((t - T_DOOR0) / (T_DOOR1 - T_DOOR0))
        th = th_open * u
        hinge.rotation_euler = (0, 0, th)
        hinge.keyframe_insert("rotation_euler", frame=F(t))
        if t <= last_hand_t:
            h.reach_cl(F(t), "R", handle_pos(th) + hoff, pole_R(YAW(t)), probe_R, its=1, root=rf(t))
        t += 1.0 / 30
    hinge.rotation_euler = (0, 0, th_open * 1.02)
    hinge.keyframe_insert("rotation_euler", frame=F(T_DOOR1 + 0.1))
    hinge.rotation_euler = (0, 0, th_open)
    hinge.keyframe_insert("rotation_euler", frame=F(T_DOOR1 + 0.22))
    ev("door", T_DOOR0, t1=T_DOOR1)
    ev("door_stop", T_DOOR1 + 0.08)

    # ---------------- the bag bursts open: one kernel pops out and bounces to rest on the plate, in front of the bag
    an.krot(flap, F(T_KSHOW - 0.12), (0, 0, 0))
    an.krot(flap, F(T_KSHOW + 0.08), (R(-125), 0, 0))
    k = an.kernel("kernel", scale=0.30, sub=2, mat_idx=0)
    mouth = Vector((PLATE_C.x, BAG_Y, PLATE_C.z + 1.38 + 0.02))
    K0 = Vector((PLATE_C.x + 0.05, PLATE_C.y - 0.45, PLATE_C.z + 0.16))
    an.kvis(k, 1, False)
    an.kvis(k, F(T_KSHOW), True)
    flight = [
        (T_KSHOW, mouth, 0.05, (0, 0, 0)),
        (T_KSHOW + 0.08, mouth + Vector((0, -0.06, 0.08)), 0.33, (R(40), R(10), 0)),
        (T_KSHOW + 0.20, Vector((PLATE_C.x + 0.02, (BAG_Y + K0.y) / 2, 4.74)), 0.30, (R(130), R(30), R(20))),
        (T_KLAND, K0, 0.30, (R(260), R(50), R(40))),
        (T_KLAND + 0.12, K0 + Vector((0, 0, 0.26)), 0.30, (R(300), R(60), R(50))),
        (T_KLAND + 0.23, K0, 0.30, (R(330), R(70), R(60))),
        (T_KLAND + 0.30, K0 + Vector((0, 0, 0.08)), 0.30, (R(340), R(70), R(60))),
        (T_KLAND + 0.37, K0, 0.30, (R(345), R(70), R(60))),
    ]
    for t, pos, sc_, rot in flight:
        an.kloc(k, F(t), pos)
        an.kscale(k, F(t), sc_)
        an.krot(k, F(t), rot)
    ev("kernel_pop", T_KSHOW)
    for tt in (T_KLAND, T_KLAND + 0.23, T_KLAND + 0.37):
        ev("tick", tt)
    seat, hopen = an.HAND_SEAT["R"], an.HAND_OPEN["R"]
    gpt, gbase = h.grip_point("R", seat)
    cB = k.constraints.new("COPY_LOCATION")
    cB.target = gpt
    cB.influence = 0.0
    cB.keyframe_insert("influence", frame=F(T_GRIP) - 1)
    cB.influence = 1.0
    cB.keyframe_insert("influence", frame=F(T_GRIP))

    # ---------------- he faces the microwave and picks the kernel out: the hand comes down onto it from above
    d = Vector((0.0, -0.10, -1.0)).normalized()     # pocket faces DOWN onto the kernel

    def grip_cl(tt, G, od, its=2):
        """Place the grip point on G using the evaluated scene (accounts for torso lean/squash/turn)."""
        Gt = Vector(G)
        pl = pole_R(YAW(tt))
        for _ in range(its):
            h.grip(F(tt), "R", Gt, seat, od, pole=pl, root=rf(tt), open_local=hopen)
            sc.frame_set(F(tt))
            Gt = Gt + (Vector(G) - Vector(gpt.matrix_world.translation))
        h.grip(F(tt), "R", Gt, seat, od, pole=pl, root=rf(tt), open_local=hopen)

    # pass 1: find the pocket's REAL opening direction at the grip pose (the forearm twist can't point it exactly down)
    grip_cl(T_GRIP, K0, d, its=3)
    sc.frame_set(F(T_GRIP))
    O = (gbase.matrix_world.to_3x3() @ Vector(hopen)).normalized()
    # pass 2: translate the hand straight along that axis for the whole final approach so no rim grazes the kernel
    Wa = K0 - O * 0.60                                # start of the straight run-in
    Gs = Wa + Vector((0.30, -0.55, 0.25))             # comes in from in front of the opening, above and to the right
    n = int((T_GRIP - T_PRE) * FPS / 2)
    for i in range(n + 1):
        u = i / n
        s1 = smooth(min(1.0, u / 0.55))
        s2 = smooth(max(0.0, (u - 0.50) / 0.50))
        G = Gs + (Wa - Gs) * s1
        G = G + (K0 - Wa) * s2 if u > 0.50 else G
        grip_cl(T_PRE + (T_GRIP - T_PRE) * u, G, O)
    ev("grip", T_GRIP)
    # back out along the same axis, then straighten up and turn to the camera; the pocket rolls to face up
    G_hold = Vector((-1.35, 1.10, 4.55))
    d_up = Vector((0.15, -0.10, 1.0)).normalized()
    Wb = K0 - O * 0.55
    P1 = Vector((K0.x + 0.15, 2.35, 4.05))
    t0 = T_GRIP + 0.07
    grip_cl(t0, K0, O)
    nl = int((T_LIFT - t0) * FPS / 2)
    for i in range(1, nl + 1):
        u = i / nl
        sa = smooth(min(1.0, u / 0.25))
        sb = smooth(min(1.0, max(0.0, (u - 0.20) / 0.40)))
        sc2 = smooth(max(0.0, (u - 0.55) / 0.45))
        so = smooth(max(0.0, (u - 0.35) / 0.65))
        G = K0 + (Wb - K0) * sa
        G = G + (P1 - Wb) * sb if u > 0.20 else G
        G = G + (G_hold - P1) * sc2 if u > 0.55 else G
        grip_cl(t0 + (T_LIFT - t0) * u, G, (O * (1 - so) + d_up * so).normalized())
    for tt in (T_SNATCH - 0.1, T_SNATCH + 0.02):
        grip_cl(tt, G_hold, d_up)
    h.fk(F(T_SNATCH + 0.55), ["RArm", "RForeArm"], [ARMD["R"], [(LAT, -8)]])

    # ---------------- head and face: watches the microwave, looks down into it, then at the kernel; savours it; sad
    for t, ang, pit in ((0.0, 0, 0), (T_TURN1, -26, 0), (1.75, -26, 0), (1.95, -4, 0), (2.10, -4, 0), (2.30, -52, 0),
                        (T_TURNM1, 12, 4), (T_DOOR0, 12, 8), (T_LEAN, 6, 16), (T_GRIP, 0, 20), (T_BACK0 + 0.1, 0, 10),
                        (T_BACK1 - 0.2, 0, 0), (T_LIFT - 0.1, 0, -9), (T_SNATCH - 0.05, 0, -12)):
        h.fk(F(t), ["Head"], [[(UP, ang), (LAT, pit)]])
    h.face(F(T_LIFT - 0.1), "closed")

    # ---------------- pigeon swoops in from the right and plucks the kernel upward out of the open palm
    pg = an.Pigeon(kernel=False)
    sc.frame_set(F(T_SNATCH))
    kpos = Vector(k.matrix_world.translation)
    yaw = R(-90)
    tipl = Vector(pg.tip.location)
    pitch_s = R(8)
    S_root = kpos - Euler((pitch_s, 0, yaw)).to_matrix() @ tipl
    pts = [(T_SNATCH - 0.95, Vector((9.5, 3.0, 9.5))), (T_SNATCH - 0.45, S_root + Vector((3.2, 0.6, 2.2))), (T_SNATCH, S_root),
           (T_SNATCH + 0.30, S_root + Vector((-0.9, -0.1, 2.4))), (T_SNATCH + 0.65, Vector((-4.8, -0.8, 9.6))), (T_SNATCH + 0.95, Vector((-11.5, -1.6, 12.5)))]
    tans = []
    for i, (t, p) in enumerate(pts):
        if i == 0:
            tans.append((pts[1][1] - p) / (pts[1][0] - t))
        elif i == len(pts) - 1:
            tans.append((p - pts[i - 1][1]) / (t - pts[i - 1][0]))
        else:
            tn = (pts[i + 1][1] - pts[i - 1][1]) / (pts[i + 1][0] - pts[i - 1][0])
            tans.append(tn * (0.15 if t == T_SNATCH else 1.0))

    def pos_at(t):
        for i in range(len(pts) - 1):
            t0_, p0 = pts[i]
            t1_, p1 = pts[i + 1]
            if t0_ <= t <= t1_:
                u = (t - t0_) / (t1_ - t0_)
                m0, m1 = tans[i] * (t1_ - t0_), tans[i + 1] * (t1_ - t0_)
                h00, h10, h01, h11 = 2 * u ** 3 - 3 * u ** 2 + 1, u ** 3 - 2 * u ** 2 + u, -2 * u ** 3 + 3 * u ** 2, u ** 3 - u ** 2
                return h00 * p0 + h10 * m0 + h01 * p1 + h11 * m1
        return pts[-1][1]

    t0p, t1p = pts[0][0], pts[-1][0]
    an.kvis_tree(pg.root, 1, False)
    an.kvis_tree(pg.root, F(t0p) - 1, True)
    for f in range(F(t0p), F(t1p) + 1):
        t = (f - 1) / FPS
        p = pos_at(t)
        v = (pos_at(t + 0.02) - pos_at(t - 0.02)) / 0.04
        pitch = max(-0.45, min(0.45, -v.z * 0.03)) if abs(t - T_SNATCH) > 0.12 else pitch_s
        roll = max(-0.35, min(0.35, -v.x * 0.02))
        pg.root.location = p
        pg.root.rotation_euler = (pitch, roll, yaw)
        pg.root.keyframe_insert("location", frame=f)
        pg.root.keyframe_insert("rotation_euler", frame=f)
        fl = 8.0 if abs(t - T_SNATCH) < 0.25 else 6.5
        ang = -32 - 34 * math.sin(2 * math.pi * fl * t)
        pg.hinge["R"].rotation_euler = (0, R(ang), 0)
        pg.hinge["L"].rotation_euler = (0, R(-ang), 0)
        pg.hinge["R"].keyframe_insert("rotation_euler", frame=f)
        pg.hinge["L"].keyframe_insert("rotation_euler", frame=f)
    ev("flap", t0p, t1=t1p, rate=6.8)
    ev("swoop", t0p + 0.25)
    ev("snatch", T_SNATCH)
    # the kernel passes from the open palm to the beak at the snatch frame
    cT = k.constraints.new("COPY_LOCATION")
    cT.target = pg.tip
    cT.influence = 0.0
    cT.keyframe_insert("influence", frame=F(T_SNATCH) - 1)
    cT.influence = 1.0
    cT.keyframe_insert("influence", frame=F(T_SNATCH))
    an.const(k)

    # ---------------- reaction: eyes follow the pigeon up and away, then the sad face
    h.fk(F(T_SNATCH + 0.12), ["Head"], [[(UP, 10), (LAT, -20)]])
    h.fk(F(T_SNATCH + 0.55), ["Head"], [[(UP, 14), (LAT, -16)]])
    h.fk(F(T_SNATCH + 0.95), ["Head"], [[(UP, 0), (LAT, 8)]])
    h.face(F(T_SAD), "sad")
    ev("sad", T_SAD)

    # ---------------- camera: slow dolly, calm
    cam = bs.add_camera((0, 0, 0), (0, 0, 1), lens=32)
    an.key_cam(cam, 1, (-2.2, -5.6, 3.0), (0.9, 2.2, 3.4), lens=28)
    an.key_cam(cam, F(T_WALK1), (-2.9, -6.0, 3.4), (-0.7, 2.2, 3.6), lens=29)
    an.key_cam(cam, F(T_TURN1 + 0.5), (-4.6, -8.3, 4.9), (-1.9, 2.4, 3.9), lens=32)
    an.key_cam(cam, F(T_TURNM1), (-4.6, -8.3, 4.9), (-1.9, 2.4, 3.9), lens=32)
    an.key_cam(cam, F(T_DOOR1), (-6.1, -6.4, 5.8), (-2.5, 2.9, 3.9), lens=34)
    an.key_cam(cam, F(T_PRE), (-6.2, -5.0, 6.1), (-2.55, 3.0, 3.8), lens=38)
    an.key_cam(cam, F(T_GRIP + 0.12), (-6.2, -5.0, 6.1), (-2.55, 3.0, 3.8), lens=38)
    an.key_cam(cam, F(T_BACK1), (-4.4, -5.4, 4.7), (-1.7, 1.6, 4.1), lens=38)
    an.key_cam(cam, F(T_LIFT), (-3.4, -5.4, 4.8), (-1.5, 1.3, 4.3), lens=38)
    an.key_cam(cam, F(T_SNATCH - 0.15), (-3.4, -6.0, 5.1), (-0.5, 1.2, 5.0), lens=30)
    an.key_cam(cam, F(T_END), (-3.8, -7.4, 5.2), (-1.5, 1.8, 5.2), lens=32)
    an.shake_cam(cam, 1, NF, 0.03, seed=11, hz_scale=0.45)   # barely-there handheld drift
    sc.render.fps, sc.render.fps_base = FPS, 1.0     # the glTF/FBX importers reset the scene to 24 fps
    sc.frame_start, sc.frame_end = 1, NF
    return sc


def main():
    mode, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    blend = os.path.join(out, "scene2000.blend")
    if mode == "build":
        w, h_, s = (int(x) for x in sys.argv[3:6]) if len(sys.argv) >= 6 else (270, 480, 6)
        build(w, h_, s)
        with open(os.path.join(out, "events_2000.json"), "w") as fh:
            json.dump(sorted(EVENTS, key=lambda e: e["t"]), fh, indent=1)
        bpy.ops.wm.save_as_mainfile(filepath=blend)
        print("saved", blend, "frames", NF, "events", len(EVENTS))
    else:
        a, b = int(sys.argv[3]), int(sys.argv[4])
        w, h_, s = (int(x) for x in sys.argv[5:8]) if len(sys.argv) >= 8 else (270, 480, 6)
        bpy.ops.wm.open_mainfile(filepath=blend)
        sc = bpy.context.scene
        sc.render.fps, sc.render.fps_base = FPS, 1.0
        sc.render.resolution_x, sc.render.resolution_y = w, h_
        sc.cycles.samples = s
        sc.frame_start, sc.frame_end = a, b
        sc.render.filepath = os.path.join(out, "f_")
        sc.render.use_overwrite = False
        sc.render.use_placeholder = True
        import time
        t = time.time()
        bpy.ops.render.render(animation=True)
        print("rendered", b - a + 1, "frames in", round(time.time() - t, 1), "s")


if __name__ == "__main__":
    main()
