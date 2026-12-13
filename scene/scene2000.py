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

FPS = 90
T_END = 6.7
NF = int(T_END * FPS)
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
T_TURN1 = 1.25                        # settles facing the camera
T_MW_ON, T_DING = 1.35, 2.45          # microwave runs, dings
T_HANDLE = 2.50                       # hand reaches the handle
T_DOOR0, T_DOOR1 = 2.68, 3.20         # door swings open
T_BAG_REACH, T_GRAB = 3.10, 3.38      # hand goes in, grabs the bag
T_OUT = 3.80                          # bag carried at his side
T_FACE0, T_FACE1 = 3.65, 4.05         # he turns to face the bag; the kernel shows on its mouth
T_PRE = 4.15                          # right hand starts its approach
T_GRIP = 4.85                         # kernel seated in the hand's pocket
T_LIFT = 5.45                         # kernel presented palm-up in front of him
T_SNATCH = 5.78                       # pigeon plucks it upward
T_SAD = 5.90

# --------------------------------------------------------------- geometry
HERO_STOP = Vector((-0.85, 2.15, 0.0))
HINGE = Vector((-3.68, 2.62, 4.15))
DOOR_W = 1.78
HANDLE_R = DOOR_W - 0.08
PLATE_C = Vector((-2.78, 3.42, 3.43))   # top centre of the turntable


def handle_pos(theta):
    """World position of the door handle when the door is rotated by theta (radians, negative = open)."""
    return HINGE + Euler((0, 0, theta)).to_matrix() @ Vector((HANDLE_R, -0.13, 0))


def YAW(t):
    """Hero yaw while stationary: faces the camera-left, turns to face the bag, eases back toward the camera."""
    if t < T_FACE0:
        return R(-10)
    if t < T_FACE1:
        return lerp(R(-10), R(-38), smooth((t - T_FACE0) / (T_FACE1 - T_FACE0)))
    t_hold = T_GRIP + 0.1
    if t < t_hold:
        return R(-38)
    if t < T_LIFT:
        return lerp(R(-38), R(-18), smooth((t - t_hold) / (T_LIFT - t_hold)))
    return R(-18)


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
    bag = bs.box("bag", (0.9, 0.34, 1.0), (PLATE_C.x, PLATE_C.y - 0.1, PLATE_C.z + 0.2), bag_m, 0.07)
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


def walk(h, t0, t1, yaw_key=None, period=0.42, A=40.0, K=62.0, Aa=52.0, lean=11.0):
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
            out = 22 + 10 * abs(math.sin(2 * math.pi * pa))                     # arms fling outward as they swing
            sd = h.sd[side]
            elbow = -(30 + 24 * max(0.0, math.sin(2 * math.pi * (pa + 0.25))))
            h.fk(f, [side + "Arm", side + "ForeArm"], [[(FWD, sd * (h.arms_down + out)), (LAT, -sw)], [(LAT, elbow)]])
        # torso: lean, roll toward the planted foot, yaw against the legs; head counter-rotates and bobs
        roll = 8.0 * math.sin(2 * math.pi * ph)
        yaw = 12.0 * math.sin(2 * math.pi * ph + 0.3)
        bob = abs(math.cos(2 * math.pi * ph))
        h.fk(f, ["Spine"], [[(LAT, lean), (FWD, roll), (UP, yaw)]])
        h.fk(f, ["Spine2"], [[(LAT, 3.0), (FWD, -roll * 0.5), (UP, -yaw * 0.5)]])
        h.fk(f, ["Head"], [[(UP, -yaw * 0.9 - 26 * 0), (FWD, -roll * 0.8), (LAT, -lean * 0.6 + 7 * (1 - bob))]])
        # squash on contact (ph near 0 and 0.5), stretch while airborne/passing
        sq = math.cos(4 * math.pi * ph)            # +1 at contact, -1 at the passing apex
        h.scale_key(f, "Spine", (1 + 0.07 * sq, 1 - 0.10 * sq, 1 + 0.07 * sq))
    t = t0
    while t < t1:
        contacts.append(t)
        t += period / 2
    return contacts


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
    for tt, k_ in ((T_WALK1 + 0.04, 0.88), (T_WALK1 + 0.11, 1.05), (T_WALK1 + 0.2, 1.0)):
        h.scale_key(F(tt), "Spine", (2 - k_, k_, 2 - k_))
    for tt in (T_WALK1 + 0.2,):
        h.fk(F(tt), ["Spine"], [[]])
        h.fk(F(tt), ["Spine2"], [[]])
    # legs and arms back to a relaxed stance
    for s in "RL":
        h.fk(F(T_WALK1 + 0.2), [s + "UpLeg", s + "Leg", s + "Foot"], [[], [], []])
        h.fk(F(T_WALK1 + 0.2), [s + "Arm", s + "ForeArm"], [ARMD[s], [(LAT, -8)]])
    # ---------------- root: walks in from the right facing -x with a springy bob and side sway
    x0 = HERO_STOP.x + 3.8
    root = h.root
    keys = []
    nstep = 160
    for i in range(nstep + 1):
        t = T_WALK0 + (T_WALK1 - T_WALK0) * i / nstep
        u = smooth(i / nstep) * 0.35 + (i / nstep) * 0.65   # eases to a stop
        ph = (t - T_WALK0) / 0.42
        bob = 0.20 * abs(math.cos(2 * math.pi * ph)) * (1 - smooth((t - (T_WALK1 - 0.25)) / 0.25))
        sway = 0.10 * math.sin(2 * math.pi * ph) * (1 - smooth((t - (T_WALK1 - 0.25)) / 0.25))
        keys.append((t, (lerp(x0, HERO_STOP.x, u), HERO_STOP.y + sway, bob), R(-90) + R(6) * math.sin(2 * math.pi * ph)))
    for t, loc, yaw in keys:
        an.kloc(root, F(t), loc)
        an.krot(root, F(t), (0, 0, yaw))
    # turn to face the camera / microwave while waiting
    for i in range(1, 9):
        t = T_WALK1 + (T_TURN1 - T_WALK1) * i / 8
        an.kloc(root, F(t), (HERO_STOP.x, HERO_STOP.y, 0.0))
        an.krot(root, F(t), (0, 0, lerp(R(-90), R(-10), smooth(i / 8))))
    # weight shifts while waiting
    for t, dx, yaw in ((1.7, 0.04, R(-12)), (2.1, -0.03, R(-8)), (2.45, 0.0, R(-10))):
        an.kloc(root, F(t), (HERO_STOP.x + dx, HERO_STOP.y, 0.0))
        an.krot(root, F(t), (0, 0, yaw))

    # ---------------- waiting: head glances, breathing, hand to chin
    h.fk(F(T_TURN1), ["Head"], [[(UP, -26)]])
    for t, ang in ((1.75, -26), (1.95, -4), (2.2, -4), (2.4, -28)):
        h.fk(F(t), ["Head"], [[(UP, ang)]])
    for t in (0.0, T_TURN1):
        h.fk(F(t), ["Head"], [[(UP, 0 if t == 0 else -26)]])
    for i, t in enumerate([x * 0.4 for x in range(0, 14)]):
        h.fk(F(t + 0.2), ["Spine2"], [[(LAT, 0.7 if i % 2 == 0 else -0.5)]])
    # right hand to the chin and a couple of impatient taps (frames key each tap)
    chin = Vector((-0.55, 1.5, 4.25))
    h.reach(F(1.35), "R", Vector((-0.45, 1.8, 3.0)), pole=(0.4, 0.2, -1))
    h.reach(F(1.6), "R", chin, pole=(0.5, -0.1, -1))
    for k in range(4):
        h.reach(F(1.72 + 0.17 * k), "R", chin + Vector((0, 0, -0.09)), pole=(0.5, -0.1, -1))
        h.reach(F(1.80 + 0.17 * k), "R", chin, pole=(0.5, -0.1, -1))
    h.reach(F(2.4), "R", chin, pole=(0.5, -0.1, -1))
    h.reach(F(T_DING + 0.2), "R", Vector((-0.45, 1.7, 3.0)), pole=(0.4, 0.2, -1))
    # blinks
    for t in (1.1, 1.95, 2.9):
        blink(h, t, "deadpan")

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
    bag_base_y = PLATE_C.y - 0.1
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

    # ---------------- ding, then the hand takes the door handle and pulls
    ev("ding", T_DING)
    h.reach(F(T_DING + 0.05), "L", Vector((-2.2, 1.6, 3.2)), pole=(-0.5, 0.2, -1))
    hp_closed = handle_pos(0.0)
    off = Vector((0.2, -0.22, 0.0))        # wrist sits a little in front of the handle
    h.reach(F(T_HANDLE), "L", hp_closed + off, pole=(-0.5, 0.0, -1))
    ev("handle", T_HANDLE + 0.05)
    th_open = R(-102)
    t = T_DOOR0
    last_hand_t = T_DOOR0 + 0.34
    while t <= T_DOOR1 + 0.001:
        u = smooth((t - T_DOOR0) / (T_DOOR1 - T_DOOR0))
        th = th_open * u
        hinge.rotation_euler = (0, 0, th)
        hinge.keyframe_insert("rotation_euler", frame=F(t))
        if t <= last_hand_t:
            hp = handle_pos(th)
            h.reach(F(t), "L", hp + off, pole=(-0.5, 0.0, -1))
        t += 1.0 / 30
    hinge.rotation_euler = (0, 0, th_open * 1.02)
    hinge.keyframe_insert("rotation_euler", frame=F(T_DOOR1 + 0.1))
    hinge.rotation_euler = (0, 0, th_open)
    hinge.keyframe_insert("rotation_euler", frame=F(T_DOOR1 + 0.22))
    ev("door", T_DOOR0, t1=T_DOOR1)
    ev("door_stop", T_DOOR1 + 0.08)

    # ---------------- reach in, grab the bag, bring it out
    bag_grab = bag_center_rest + Vector((0.05, -0.3, 0.0))
    h.reach(F(T_BAG_REACH), "L", bag_grab + Vector((0.55, -0.55, 0.05)), pole=(-0.5, 0.0, -1))
    h.reach(F(T_GRAB), "L", bag_grab + Vector((0.12, -0.30, 0.0)), pole=(-0.5, 0.0, -1))
    ev("grab", T_GRAB)
    carry = Vector((-1.5, 1.3, 3.05))
    h.reach(F(T_GRAB + 0.12), "L", bag_grab + Vector((0.12, -0.30, 0.0)), pole=(-0.3, 0.0, -1))
    h.reach(F((T_GRAB + T_OUT) / 2), "L", Vector((-1.9, 1.7, 3.8)), pole=(-0.3, 0.1, -1))
    # carry the bag steadily while he turns to face it (world target, hero root pose per key)
    t = T_OUT
    while t <= T_SNATCH + 0.02:
        h.reach(F(t), "L", carry, pole=(-0.2, 0.1, -1), root=(HERO_STOP, YAW(t)))
        t += 0.04
    lower = Vector((-1.6, 1.55, 2.5))
    t = T_SNATCH + 0.06
    while t <= T_SNATCH + 0.55:
        u = smooth((t - T_SNATCH - 0.02) / 0.5)
        h.reach(F(t), "L", carry + (lower - carry) * u, pole=(-0.4, 0.1, -1), root=(HERO_STOP, YAW(t)))
        t += 0.04
    # the bag follows the hand from the grab frame on
    probe_L = h.probe("L", 0.85)
    c = bag.constraints.new("COPY_LOCATION")
    c.target = probe_L
    c.use_offset = True
    sc.frame_set(F(T_GRAB))
    hp = Vector(probe_L.matrix_world.translation)
    c.influence = 0.0
    c.keyframe_insert("influence", frame=F(T_GRAB) - 1)
    c.influence = 1.0
    c.keyframe_insert("influence", frame=F(T_GRAB))
    bag.location = bag_center_rest
    bag.keyframe_insert("location", frame=F(T_GRAB) - 1)
    bag.location = bag_center_rest - hp
    bag.keyframe_insert("location", frame=F(T_GRAB))
    an.const(bag)
    for fc in bs.fcurves(bag.animation_data.action):
        if fc.data_path == "scale":
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
    ev("rustle", T_GRAB, t1=T_OUT)

    # ---------------- root: turn to face the bag, then ease back toward the camera
    t = 2.5
    while t <= T_END + 0.001:
        an.kloc(root, F(t), (HERO_STOP.x, HERO_STOP.y, 0.0))
        an.krot(root, F(t), (0, 0, YAW(t)))
        t += 0.05

    # ---------------- the bag opens: kernel sits on its mouth
    an.krot(flap, F(T_FACE1 - 0.25), (0, 0, 0))
    an.krot(flap, F(T_FACE1 - 0.02), (R(-125), 0, 0))
    k = an.kernel("kernel", scale=0.30, sub=2, mat_idx=0)
    k.location = (0, 0, 0.84)                       # resting on the bag mouth (bag centre + offset)
    cA = k.constraints.new("COPY_LOCATION")
    cA.target = bag
    cA.use_offset = True
    an.kvis(k, 1, False)
    an.kvis(k, F(T_FACE1), True)
    an.kscale(k, F(T_FACE1), 0.05)
    an.kscale(k, F(T_FACE1 + 0.14), 0.33)
    an.kscale(k, F(T_FACE1 + 0.24), 0.30)
    ev("kernel_pop", T_FACE1)
    seat, hopen = an.HAND_SEAT["R"], an.HAND_OPEN["R"]
    gpt, gbase = h.grip_point("R", seat)
    cB = k.constraints.new("COPY_LOCATION")
    cB.target = gpt
    cB.influence = 0.0
    cB.keyframe_insert("influence", frame=F(T_GRIP) - 1)
    cB.influence = 1.0
    cB.keyframe_insert("influence", frame=F(T_GRIP))

    # ---------------- he faces the popcorn; right hand comes in along the pocket opening and cups it
    sc.frame_set(F(T_GRIP))
    K0 = Vector(bag.matrix_world.translation) + Vector((0, 0, 0.84))
    d = Vector((0.0, -0.10, -1.0)).normalized()     # pocket faces DOWN onto the kernel: the hand comes from above
    rf = lambda tt: (HERO_STOP, YAW(tt))
    h.reach(F(T_OUT - 0.12), "R", Vector((-0.45, 1.7, 3.0)), pole=(0.4, 0.2, -1))
    Gs = K0 + Vector((0.55, 0.15, 0.85))             # starts above and to the right of the kernel
    W1 = K0 + Vector((0.0, 0.0, 0.50))               # hovers directly above it, then descends onto it
    n = int((T_GRIP - T_PRE) * FPS / 2)
    for i in range(n + 1):
        u = i / n
        s1 = smooth(min(1.0, u / 0.62))
        s2 = smooth(max(0.0, (u - 0.55) / 0.45))
        G = Gs + (W1 - Gs) * s1
        G = G + (K0 - W1) * s2 if u > 0.55 else G
        tt = T_PRE + (T_GRIP - T_PRE) * u
        h.grip(F(tt), "R", G, seat, d, pole=(0.5, 0.0, -1), root=rf(tt), open_local=hopen)
    ev("grip", T_GRIP)
    # brief settle, then lift it into a palm-up presentation in front of him (pocket faces up)
    G_hold = Vector((-0.55, 0.95, 4.55))
    d_up = Vector((0.15, -0.10, 1.0)).normalized()
    t0 = T_GRIP + 0.07
    h.grip(F(t0), "R", K0, seat, d, pole=(0.5, 0.0, -1), root=rf(t0), open_local=hopen)
    nl = int((T_LIFT - t0) * FPS / 2)
    for i in range(1, nl + 1):
        u = i / nl
        sm = u * u * (3 - 2 * u)
        tt = t0 + (T_LIFT - t0) * u
        od = (d * (1 - sm) + d_up * sm).normalized()
        h.grip(F(tt), "R", K0 + (G_hold - K0) * sm, seat, od, pole=(0.5, 0.0, -1), root=rf(tt), open_local=hopen)
    for tt in (T_SNATCH - 0.1, T_SNATCH + 0.02):
        h.grip(F(tt), "R", G_hold, seat, d_up, pole=(0.5, 0.0, -1), root=rf(tt), open_local=hopen)
    h.reach(F(T_SNATCH + 0.6), "R", Vector((-0.45, 1.75, 3.0)), pole=(0.4, 0.2, -1), root=rf(T_SNATCH + 0.6))

    # ---------------- head and face: looks at the bag, then at the kernel; savours it; then sad
    for t, ang, pit in ((2.55, -26, 0), (3.2, -22, 4), (3.65, -8, 8), (4.05, 0, 17), (4.7, 0, 16), (T_LIFT - 0.1, 0, -9), (T_SNATCH - 0.05, 0, -12)):
        h.fk(F(t), ["Head"], [[(UP, ang), (LAT, pit)]])
    h.face(F(T_LIFT - 0.1), "closed")
    for t in (3.3, 4.4):
        blink(h, t, "deadpan")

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
    an.key_cam(cam, 1, (-1.6, -4.3, 2.2), (0.9, 2.2, 3.1), lens=24)
    an.key_cam(cam, F(T_WALK1), (-2.4, -4.6, 2.5), (-0.6, 2.2, 3.4), lens=26)
    an.key_cam(cam, F(T_TURN1 + 0.3), (-4.6, -8.3, 4.9), (-1.9, 2.4, 3.9), lens=32)
    an.key_cam(cam, F(T_FACE0), (-4.3, -7.8, 4.9), (-1.8, 2.3, 3.95), lens=32)
    an.key_cam(cam, F(T_PRE), (-3.7, -5.4, 4.7), (-1.35, 1.4, 4.0), lens=40)
    an.key_cam(cam, F(T_LIFT), (-3.5, -5.2, 4.8), (-1.2, 1.2, 4.4), lens=40)
    an.key_cam(cam, F(T_SNATCH - 0.15), (-3.4, -6.0, 5.1), (-0.5, 1.2, 5.0), lens=30)
    an.key_cam(cam, F(T_END), (-3.8, -7.4, 5.2), (-1.5, 1.8, 5.2), lens=32)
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
