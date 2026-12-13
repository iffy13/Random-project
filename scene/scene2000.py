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
T_END = 7.30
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
T_HANDLE = 2.62                       # hand takes the door handle
T_DOOR0, T_DOOR1 = 2.74, 3.26         # door swings open
T_KSHOW = 3.02                        # the bag bursts open and collapses; one kernel springs up inside it
T_BAGREACH, T_GRAB = 3.28, 3.52       # he reaches in and takes hold of the whole bag
T_BAGOUT = 4.10                       # bag is out of the microwave and held in front of him
T_BACK0, T_BACK1 = 3.95, 4.45         # turns back to the camera holding the bag
T_PRE, T_GRIP = 4.75, 5.35            # other hand reaches into the bag and picks the one kernel (after the turn is done)
T_LIFT = 6.05                         # presents it palm-up
T_SNATCH = 6.37                       # pigeon plucks it upward
T_SAD = 6.49

# --------------------------------------------------------------- geometry
HERO_STOP = Vector((float(os.environ.get("HERO_X", -0.7)), float(os.environ.get("HERO_Y", 2.15)), 0.0))
HINGE = Vector((-3.68, 2.62, 4.15))
DOOR_W = 1.78
HANDLE_R = DOOR_W - 0.08
PLATE_C = Vector((-2.78, 3.45, 3.43))   # top centre of the turntable
BAG_Y = PLATE_C.y                       # the bag stands in the middle of the plate
YAW_MW = R(float(os.environ.get("YAW_DEG", -165)))   # facing the microwave (back mostly to the camera)
BAG_COLLAPSED = (1.0, 0.95, 0.72)       # bag scale after it bursts and collapses (open-topped)


def handle_pos(theta):
    """World position of the door handle when the door is rotated by theta (radians, negative = open)."""
    return HINGE + Euler((0, 0, theta)).to_matrix() @ Vector((HANDLE_R, -0.13, 0))


def DY(t):
    """How far in front of his stop he is (away from the counter): he walks in clear of it, turns toward the
    camera first and only then steps back to his spot, so the far arm never swings into the counter."""
    d = STAND_DY + (WALK_DY - STAND_DY) * (1 - smooth(max(0.0, (t - (T_WALK1 - 0.20)) / 0.40)))
    d *= 1 - smooth((t - (T_TURNM0 - 0.10)) / (T_TURNM1 - T_TURNM0 + 0.12)) if t > T_WALK1 + 0.3 else 1.0
    # he shuffles half a step away from the counter while he turns round to the microwave (his arm would sweep it)
    u = (t - (T_TURNM0 - 0.10)) / (T_TURNM1 - T_TURNM0 + 0.12)
    if 0.0 < u < 1.0:
        d += TURN_DY * math.sin(math.pi * smooth(u))
    u = (t - (T_BACK0 - 0.10)) / (T_BACK1 - T_BACK0 + 0.20)      # and again when he turns back to the camera
    if 0.0 < u < 1.0:
        d += TURN_DY * math.sin(math.pi * smooth(u))
    return d


def YAW(t):
    """Hero yaw once he has stopped: faces the camera, turns to the microwave, then back to the camera."""
    if t < T_TURN1:
        return lerp(R(-90), R(-10), smooth((t - (T_WALK1 - TURN_LEAD)) / (TURN_LEAD + 0.10)))
    if t < T_TURNM0:
        return R(-10) + R(2.0) * math.sin(2 * math.pi * (t - T_TURN1) / 1.2)
    if t < T_TURNM1:
        return lerp(R(-10), YAW_MW, smooth((t - T_TURNM0) / (T_TURNM1 - T_TURNM0)))
    if t < T_BACK0:
        return YAW_MW
    if t < T_BACK1:
        return lerp(YAW_MW, R(-15), smooth((t - T_BACK0) / (T_BACK1 - T_BACK0)))
    return R(-15)


def _pole(yaw, side_sign):
    """Elbow direction for either arm: down and a little back/outward, in the hero's own frame. (Pointing it straight
    'out to the side' degenerates when the arm swings through that direction and the elbow flips.)"""
    fwd = (math.sin(yaw), -math.cos(yaw))
    left = (math.cos(yaw), math.sin(yaw))
    return (-0.6 * fwd[0] + 0.85 * side_sign * left[0], -0.6 * fwd[1] + 0.85 * side_sign * left[1], -1.0)


def pole_L(yaw):
    """Elbow of his right (screen-left) arm."""
    return _pole(yaw, -1)


def pole_R(yaw):
    """Elbow of his left (screen-right) arm."""
    return _pole(yaw, +1)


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
    stripe_m = bs.mat("bag_stripe", (0.88, 0.2, 0.2), 0.7)
    bag = bs.empty("bag", (PLATE_C.x, BAG_Y, PLATE_C.z + 0.2))

    def wall(name, size, loc, m=bag_m):
        o = bs.box(name, size, loc, m, 0.0)
        o.parent = bag
        o.location = loc
        return o

    wall("bag_front", (0.9, 0.04, 1.0), (0, -0.33, 0))
    wall("bag_back", (0.9, 0.04, 1.0), (0, 0.33, 0))
    wall("bag_left", (0.04, 0.7, 1.0), (-0.43, 0, 0))
    wall("bag_right", (0.04, 0.7, 1.0), (0.43, 0, 0))
    wall("bag_bottom", (0.9, 0.7, 0.04), (0, 0, -0.48))
    pad = wall("bag_pad", (0.84, 0.64, 1.10), (0, 0, 0.05), bs.mat("popcorn_fill", (0.98, 0.93, 0.72), 0.9))  # popped corn up to the rim
    # a heap of popped corn spilling over the rim; the one kernel ends up resting on top of it
    an.kvis(pad, 1, False)
    an.kvis(pad, F(T_KSHOW + 0.08), True)
    import random as _r
    rg = _r.Random(7)
    for i in range(26):
        a = 2 * math.pi * i / 26 * 3 + rg.uniform(-0.2, 0.2)
        rr = 0.12 + 0.24 * ((i * 7) % 5) / 4
        pf = an.kernel(f"bag_puff{i}", scale=0.26 + rg.uniform(-0.03, 0.04), sub=1, mat_idx=i % 2)
        pf.parent = bag
        pf.location = (rr * math.cos(a) * 0.95, rr * math.sin(a) * 0.75, 0.70 + 0.42 * (1 - rr / 0.36) + rg.uniform(-0.03, 0.03))
        pf.rotation_euler = (rg.uniform(0, 6), rg.uniform(0, 6), rg.uniform(0, 6))
        an.kvis(pf, 1, False)
        an.kvis(pf, F(T_KSHOW + 0.08), True)
    wall("bag_stripe", (0.92, 0.02, 0.22), (0, -0.345, -0.12), stripe_m)
    flap = bs.empty("bag_lid_hinge", (0, 0.33, 0.5))                # the lid hinges along the back edge
    flap.parent = bag
    lid = bs.box("bag_lid", (0.9, 0.7, 0.04), (0, 0, 0), stripe_m, 0.0)
    lid.parent = flap
    lid.location = (0, -0.33, 0)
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


CHIN_POLE = tuple(float(x) for x in os.environ.get("CHIN_POLE", "0.5,-0.1,-1").split(","))
KZ = float(os.environ.get("KZ", 0.92))   # kernel rests on top of the popcorn, above the rim
WALK_DY = float(os.environ.get("WALK_DY", 1.3))
TURN_LEAD = float(os.environ.get("TURN_LEAD", 0.45))
WK_A = float(os.environ.get("WK_A", 34)); WK_K = float(os.environ.get("WK_K", 55))
IDLE_SW = float(os.environ.get("IDLE_SW", 30)); IDLE_EL = float(os.environ.get("IDLE_EL", 0))
TURN_DY = float(os.environ.get("TURN_DY", 1.3))
STAND_DY = float(os.environ.get("STAND_DY", 0.35))
WING_S = float(os.environ.get("WING_S", 2.2))
HOLD_OFF = tuple(float(x) for x in os.environ.get("HOLD_OFF", "0.66,-0.05,-0.05").split(","))
REST_OUT = float(os.environ.get("REST_OUT", -10))
WK_OUT = float(os.environ.get("WK_OUT", -10)); WK_OUTA = float(os.environ.get("WK_OUTA", -6))
WK_ELB = float(os.environ.get("WK_ELB", 22)); WK_ELBA = float(os.environ.get("WK_ELBA", 14))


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
            out = WK_OUT + WK_OUTA * abs(math.sin(2 * math.pi * pa))           # arms fling outward as they swing
            sd = h.sd[side]
            elbow = -(WK_ELB + WK_ELBA * max(0.0, math.sin(2 * math.pi * (pa + 0.25))))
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


def push_bag_off_hand(h, bag, f0, f1, margin=0.04, step=1, busy=None):
    """The bag hangs off the holding hand through a constraint offset. The hand mesh is as big as the bag, so
    measure (per frame, on the evaluated mesh) how far the hand's vertices sit inside the bag box and slide the
    bag just clear of them along the bag's horizontal axis the hand is on. Smoothed so the bag never jitters."""
    sc = bpy.context.scene
    ao = bpy.data.objects["Object_61"]
    names = [b.name for b in h.arm.pose.bones if "LeftForeArm_" in b.name or "LeftHand_" in b.name]
    gis = [ao.vertex_groups[n].index for n in names if n in ao.vertex_groups]
    ids = [v.index for v in ao.data.vertices if sum(g.weight for g in v.groups if g.group in gis) > 0.3]
    # the free (kernel) hand counts too, except while it is purposely reaching in for the kernel
    ao2 = bpy.data.objects["Object_55"]
    names2 = [b.name for b in h.arm.pose.bones if "RightForeArm_" in b.name or "RightHand_" in b.name]
    gis2 = [ao2.vertex_groups[n].index for n in names2 if n in ao2.vertex_groups]
    ids2 = [v.index for v in ao2.data.vertices if sum(g.weight for g in v.groups if g.group in gis2) > 0.3]
    busy = busy or (F(T_PRE - 0.35), F(T_SNATCH + 0.15))
    half = (0.45, 0.35, 0.5)
    ztop = 1.45                                 # popcorn heaped above the rim
    frames = list(range(f0, f1 + 1, step))
    base = {}
    for fc in bs.fcurves(bag.animation_data.action):
        if fc.data_path == "location":
            for f in frames:
                base.setdefault(f, [0, 0, 0])[fc.array_index] = fc.evaluate(f)
    need = []
    for f in frames:
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        Mi = bag.matrix_world.inverted()
        e = ao.evaluated_get(dg)
        me = e.to_mesh()
        P = [Mi @ (e.matrix_world @ me.vertices[i].co) for i in ids]
        e.to_mesh_clear()
        if not (busy[0] <= f <= busy[1]):
            e2 = ao2.evaluated_get(dg)
            me2 = e2.to_mesh()
            P += [Mi @ (e2.matrix_world @ me2.vertices[i].co) for i in ids2]
            e2.to_mesh_clear()
        ins = [p for p in P if abs(p.x) < half[0] + margin and abs(p.y) < half[1] + margin and -0.5 < p.z < ztop + margin]
        best = Vector((0, 0, 0))
        if ins:
            c = sum(ins, Vector()) / len(ins)
            opts = []
            for a in (0, 1):
                sg = 1 if c[a] > 0 else -1           # the hand is on this side: move the bag the other way
                req = max(half[a] + margin - sg * p[a] for p in ins)
                v = Vector((0, 0, 0)); v[a] = -sg * req * bag.scale[a]
                opts.append(v)
            best = min(opts, key=lambda v: v.length)
        need.append(best)
    # smooth per axis: signed running max (by size) over +-W frames, then a short average; every value in the
    # averaging window already covers the centre frame's need, so the bag is never pulled back into the hand
    W = 8
    mx = []
    for i in range(len(need)):
        win = need[max(0, i - W):i + W + 1]
        mx.append(Vector([max((v[a] for v in win), key=abs) for a in range(3)]))
    sm = []
    for i in range(len(mx)):
        win = mx[max(0, i - 4):i + 5]
        sm.append(sum(win, Vector()) / len(win))
    for f, v in zip(frames, sm):
        b = base[f]
        bag.location = (b[0] + v.x, b[1] + v.y, b[2] + v.z)
        bag.keyframe_insert("location", frame=f)
    print("bag pushed off the holding hand: max", round(max(v.length for v in sm), 3))


def body_acting(h):
    """Soft secondary motion on the torso for every beat: small anticipations, lean-ins, squash at contact,
    stretch on pulls, overshoot and settle. (t, pitch fwd+, roll, yaw -toward-microwave, spine-length scale)."""
    tbl = [
        (1.30, 0.0, 0.0, 0.0, 1.000), (1.62, 0.6, 1.5, -1.5, 1.012), (2.00, 0.2, -1.2, -1.0, 0.994),
        (2.30, 1.0, 0.5, -2.0, 1.008), (2.40, -1.8, 0.0, -1.5, 1.015),
        (T_DING + 0.02, -3.5, 0.0, -1.0, 1.055),           # the ding startles him: quick stretch back
        (T_HANDLE + 0.12, 4.0, 0.0, 0.0, 0.985),           # leans toward the handle
        (T_DOOR0 + 0.14, -1.5, 1.5, 0.0, 1.020),           # leans back as he pulls
        (T_DOOR1 + 0.02, 2.5, -1.0, 0.0, 0.990),           # follow-through as the door arrives
        (T_KSHOW + 0.10, -3.0, 0.0, 0.0, 1.030),           # flinches back as the bag bursts
        (T_BAGREACH, 10.0, 0.0, 0.0, 0.985),               # leans in to the bag
        (T_GRAB, 14.0, 0.0, 0.0, 0.970),                   # takes hold: soft squash
        (T_GRAB + 0.25, -2.5, 0.0, 0.0, 1.030),            # pulls it out: stretch
        (T_BAGOUT, 1.0, 0.0, 0.0, 1.000),
        (T_BACK1, 0.0, 0.0, 2.0, 1.005),
        (T_PRE + 0.30, 5.0, 0.0, 0.0, 0.985),              # bends a little over the bag to pick the kernel
        (T_GRIP, 7.0, 0.0, 0.0, 0.970),                    # contact: soft squash
        (T_GRIP + 0.22, 3.0, 0.0, 0.0, 1.025),             # straightens up with it: stretch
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
    ARMD = {s: [(FWD, h.sd[s] * (h.arms_down + REST_OUT))] for s in "RL"}

    # ---------------- walk in (FK) -> contacts for footsteps
    contacts = walk(h, T_WALK0, T_WALK1, None, A=WK_A, K=WK_K)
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
        dy = DY(t)                                     # walks in clear of the counter, steps in at the end
        an.kloc(root, F(t), (lerp(x0, HERO_STOP.x, u), HERO_STOP.y - dy + sway, bob))
        an.krot(root, F(t), (0, 0, (YAW(t) if t > T_WALK1 - TURN_LEAD else R(-90)) + R(3) * math.sin(2 * math.pi * ph) * fade))
    t = T_WALK1 + 0.03
    while t <= T_END + 0.001:                       # then the yaw schedule (camera -> microwave -> camera)
        an.kloc(root, F(t), (HERO_STOP.x, HERO_STOP.y - DY(t), 0.0))
        an.krot(root, F(t), (0, 0, YAW(t)))
        t += 0.03

    if os.environ.get("WALK_TEST"):
        bpy.context.scene.frame_end = F(2.0)
        bpy.ops.wm.save_as_mainfile(filepath=os.environ["WALK_TEST"])
        return
    # ---------------- waiting: breathing, hand to chin with a couple of impatient taps
    for i, t in enumerate([x * 0.4 for x in range(0, 14)]):
        h.fk(F(t + 0.2), ["Spine2"], [[(LAT, 0.7 if i % 2 == 0 else -0.5)]])
    chin = Vector((-0.55, 1.5, 4.25))
    h.reach(F(1.35), "R", Vector((-0.45, 1.8, 3.0)), pole=(0.4, 0.2, -1))
    h.reach(F(1.6), "R", chin, pole=CHIN_POLE)
    for k_ in range(2):
        h.reach(F(1.70 + 0.17 * k_), "R", chin + Vector((0, 0, -0.09)), pole=CHIN_POLE)
        h.reach(F(1.78 + 0.17 * k_), "R", chin, pole=CHIN_POLE)
    h.reach(F(2.22), "R", Vector((-0.45, 1.8, 3.0)), pole=(0.4, 0.2, -1))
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
        sy = lerp(1.0, 1.3, u) * (1 + 0.06 * near)
        bag.scale = (lerp(1.0, 1.08, u), sy, sz)
        bag.location = (PLATE_C.x, bag_base_y, PLATE_C.z + 0.5 * sz)
        bag.keyframe_insert("scale", frame=f)
        bag.keyframe_insert("location", frame=f)
    bag.scale = (1.08, 1.3, 1.38)
    bag.location = (PLATE_C.x, bag_base_y, PLATE_C.z + 0.69)
    bag.keyframe_insert("location", frame=F(T_DING + 0.3))
    bag.keyframe_insert("scale", frame=F(T_DING + 0.3))
    bag_center_rest = Vector(bag.location)

    # ---------------- ding; his left hand swings out and takes the door handle, then pulls it open
    ev("ding", T_DING)
    probe_R = h.probe("R", 0.85)
    rf = lambda tt: (HERO_STOP, YAW(tt))
    pR = lambda tt: pole_R(YAW(tt))
    pL = lambda tt: pole_L(YAW(tt))
    hp_closed = handle_pos(0.0)
    hoff = Vector((0.04, -0.12, 0.0))              # hand centre sits just in front of the handle
    h.fk(F(T_DING - 0.1), ["RArm", "RForeArm"], [ARMD["R"], [(LAT, -8)]])
    h.reach_cl(F(T_DING + 0.14), "R", hp_closed + hoff + Vector((0.0, -0.20, -0.75)), pR(T_DING + 0.14), probe_R, root=rf(T_DING + 0.14))
    h.reach_cl(F(T_HANDLE + 0.10), "R", hp_closed + hoff, pR(T_HANDLE + 0.10), probe_R, root=rf(T_HANDLE + 0.10))
    ev("handle", T_HANDLE + 0.10)
    th_open = R(-102)
    t = T_DOOR0
    last_hand_t = T_DOOR0 + 0.40
    while t <= T_DOOR1 + 0.001:
        u = smooth((t - T_DOOR0) / (T_DOOR1 - T_DOOR0))
        th = th_open * u
        hinge.rotation_euler = (0, 0, th)
        hinge.keyframe_insert("rotation_euler", frame=F(t))
        if t <= last_hand_t:
            h.reach_cl(F(t), "R", handle_pos(th) + hoff, pR(t), probe_R, its=1, root=rf(t))
        t += 1.0 / 30
    hinge.rotation_euler = (0, 0, th_open * 1.02)
    hinge.keyframe_insert("rotation_euler", frame=F(T_DOOR1 + 0.1))
    hinge.rotation_euler = (0, 0, th_open)
    hinge.keyframe_insert("rotation_euler", frame=F(T_DOOR1 + 0.22))
    ev("door", T_DOOR0, t1=T_DOOR1)
    ev("door_stop", T_DOOR1 + 0.08)

    # ---------------- the bag bursts open and collapses; one kernel springs up inside it
    an.krot(flap, F(T_KSHOW - 0.10), (0, 0, 0))
    an.krot(flap, F(T_KSHOW + 0.10), (R(-150), 0, 0))
    an.krot(flap, F(T_KSHOW + 0.30), (R(-262), 0, 0))           # flops all the way over and hangs down the back
    ev("swoop", T_KSHOW)
    for tt, sc3 in ((T_KSHOW, (1.08, 1.3, 1.38)), (T_KSHOW + 0.12, (1.04, 1.1, 0.95)), (T_KSHOW + 0.28, BAG_COLLAPSED)):
        bag.scale = sc3
        bag.location = (PLATE_C.x, BAG_Y, PLATE_C.z + 0.5 * sc3[2])
        bag.keyframe_insert("scale", frame=F(tt))
        bag.keyframe_insert("location", frame=F(tt))
    bag_c_rest = Vector((PLATE_C.x, BAG_Y, PLATE_C.z + 0.5 * BAG_COLLAPSED[2]))
    k = an.kernel("kernel", scale=0.30, sub=2, mat_idx=0)
    k.location = (0, 0, 0.10)                        # constraint offset: the kernel rides inside the bag
    cA = k.constraints.new("COPY_LOCATION")
    cA.target = bag
    cA.use_offset = True
    an.kvis(k, 1, False)
    an.kvis(k, F(T_KSHOW + 0.18), True)
    for tt, z, sc_ in ((T_KSHOW + 0.18, 0.30, 0.05), (T_KSHOW + 0.28, 0.75, 0.33), (T_KSHOW + 0.40, KZ, 0.30),
                       (T_KSHOW + 0.48, KZ + 0.07, 0.30), (T_KSHOW + 0.55, KZ, 0.30)):
        an.kloc(k, F(tt), (0, 0, z))
        an.kscale(k, F(tt), sc_)
    ev("kernel_pop", T_KSHOW + 0.22)
    for tt in (T_KSHOW + 0.40, T_KSHOW + 0.55):
        ev("tick", tt)

    # ---------------- he takes hold of the whole bag and pulls it out of the microwave
    hand_on_bag = bag_c_rest + Vector(HOLD_OFF)                    # hand on the bag's outer side, below the popcorn
    h.reach_cl(F(T_BAGREACH), "R", hand_on_bag + Vector((0.55, -0.45, 0.10)), pR(T_BAGREACH), probe_R, root=rf(T_BAGREACH))
    h.reach_cl(F(T_GRAB), "R", hand_on_bag, pR(T_GRAB), probe_R, root=rf(T_GRAB))
    ev("grab", T_GRAB)
    ev("rustle", T_GRAB, t1=T_BAGOUT)
    hv = Vector(hand_on_bag) - bag_c_rest                           # hand relative to the bag centre while holding it
    c = bag.constraints.new("COPY_LOCATION")
    c.target = probe_R
    c.use_offset = True
    sc.frame_set(F(T_GRAB))
    hp = Vector(probe_R.matrix_world.translation)
    c.influence = 0.0
    c.keyframe_insert("influence", frame=F(T_GRAB) - 1)
    c.influence = 1.0
    c.keyframe_insert("influence", frame=F(T_GRAB))
    bag.location = bag_c_rest
    bag.keyframe_insert("location", frame=F(T_GRAB) - 1)
    bag.location = bag_c_rest - hp
    bag.keyframe_insert("location", frame=F(T_GRAB))
    for fc in bs.fcurves(bag.animation_data.action):               # smooth inflation/deflation; hard switch at the grab
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
            if fc.data_path == "location" and abs(kp.co[0] - (F(T_GRAB) - 1)) < 0.5:
                kp.interpolation = "CONSTANT"
    c.influence = 1.0
    carry_c = Vector((-1.45, 1.05, 3.00))
    wps = [(T_GRAB, bag_c_rest), (T_GRAB + 0.20, bag_c_rest + Vector((0.0, -0.12, 0.22))),
           (T_GRAB + 0.40, Vector((-2.15, 2.05, 3.95))), (T_GRAB + 0.58, Vector((-2.35, 1.45, 3.70))), (T_BAGOUT, carry_c)]

    def bag_path(tt):
        for (ta, Pa), (tb, Pb) in zip(wps, wps[1:]):
            if ta <= tt <= tb:
                return Pa + (Pb - Pa) * smooth((tt - ta) / (tb - ta))
        return wps[-1][1]

    t = T_GRAB + 0.04
    while t <= T_BAGOUT + 0.001:
        h.reach_cl(F(t), "R", bag_path(t) + hv - Vector((0, DY(t), 0)), pR(t), probe_R, its=1, root=rf(t))
        t += 0.04
    # he holds it at his chest while turning to the camera and while the other hand picks; lowers it as he presents the kernel
    c_low = Vector((-0.95, 1.20, 2.75))                 # in front of his belly, clear of the free arm
    t = T_BAGOUT + 0.05
    while t <= T_SNATCH + 0.6:
        u = smooth((t - (T_GRIP + 0.25)) / (T_LIFT - T_GRIP - 0.25)) if t > T_GRIP + 0.25 else 0.0
        h.reach_cl(F(t), "R", carry_c + (c_low - carry_c) * u + hv - Vector((0, DY(t), 0)), pR(t), probe_R, its=1, root=rf(t))
        t += 0.05

    push_bag_off_hand(h, bag, F(T_GRAB) - 6, F(T_END))

    # ---------------- other hand: reaches into the bag and picks out the one kernel (cupped from above)
    seat, hopen = an.HAND_SEAT["L"], an.HAND_OPEN["L"]
    gpt, gbase = h.grip_point("L", seat)
    cB = k.constraints.new("COPY_LOCATION")
    cB.target = gpt
    cB.influence = 0.0
    cB.keyframe_insert("influence", frame=F(T_GRIP) - 1)
    cB.influence = 1.0
    cB.keyframe_insert("influence", frame=F(T_GRIP))
    d = Vector((0.0, -0.10, -1.0)).normalized()
    # while he faces the microwave the free arm hangs a little behind him so the hand stays out of the counter
    IDLE_BACK = [(FWD, h.sd["L"] * (h.arms_down + REST_OUT)), (LAT, IDLE_SW)]
    for tt in (T_TURNM1, T_BACK0 + 0.10):
        h.fk(F(tt), ["LArm", "LForeArm"], [IDLE_BACK, [(LAT, IDLE_EL)]])
    h.fk(F(T_PRE - 0.55), ["LArm", "LForeArm"], [ARMD["L"], [(LAT, -8)]])

    def grip_cl(tt, G, od, its=2):
        h.grip_cl(F(tt), "L", G, seat, od, gpt, pL(tt), root=rf(tt), open_local=hopen, its=its)

    sc.frame_set(F(T_GRIP) - 1)
    K0 = Vector(k.matrix_world.translation)
    grip_cl(T_GRIP, K0, d, its=3)                    # pass 1: learn the pocket's real opening direction
    sc.frame_set(F(T_GRIP))
    O = (gbase.matrix_world.to_3x3() @ Vector(hopen)).normalized()
    Wa = K0 - O * 0.60                                # start of the straight run-in along that axis
    Gs = Wa + Vector((-0.30, -0.55, 0.25))
    # swing the hand out to his side at hip height first (outside his body), then in toward the bag
    yaw_f = YAW(T_PRE)
    right = Vector((-math.cos(yaw_f), -math.sin(yaw_f), 0.0))
    fwd_f = Vector((math.sin(yaw_f), -math.cos(yaw_f), 0.0))
    shoulder_L = Vector((HERO_STOP.x, HERO_STOP.y, 3.5)) + right * 0.95
    out_pt = shoulder_L + right * 0.60 + fwd_f * 0.60 + Vector((0, 0, -0.75))
    grip_cl(T_PRE - 0.30, out_pt, O)
    grip_cl(T_PRE - 0.18, Gs + Vector((-0.55, -0.20, -0.10)), O)
    n = int((T_GRIP - T_PRE) * FPS / 2)
    for i in range(n + 1):
        u = i / n
        s1 = smooth(min(1.0, u / 0.55))
        s2 = smooth(max(0.0, (u - 0.50) / 0.50))
        G = Gs + (Wa - Gs) * s1
        G = G + (K0 - Wa) * s2 if u > 0.50 else G
        grip_cl(T_PRE + (T_GRIP - T_PRE) * u, G, O)
    ev("grip", T_GRIP)
    # back out along the same axis, straighten up, and present it palm-up
    G_hold = Vector((-1.60, 1.20, 4.30))
    d_up = Vector((-0.10, -0.10, 1.0)).normalized()
    d_pres = (O + d_up * 1.6).normalized()           # holds it up tipped toward the camera: a ~100 deg turn, not a full flip
    Wb = K0 - O * 0.55
    P1 = Vector((K0.x - 0.10, 1.60, 4.10))
    t0 = T_GRIP + 0.07
    grip_cl(t0, K0, O)
    nl = int((T_LIFT - t0) * FPS / 2)
    for i in range(1, nl + 1):
        u = i / nl
        sa = smooth(min(1.0, u / 0.25))
        sb = smooth(min(1.0, max(0.0, (u - 0.20) / 0.40)))
        sc2 = smooth(max(0.0, (u - 0.55) / 0.45))
        so = smooth(max(0.0, (u - 0.05) / 0.95))      # turns the palm up slowly, over the whole lift
        G = K0 + (Wb - K0) * sa
        G = G + (P1 - Wb) * sb if u > 0.20 else G
        G = G + (G_hold - P1) * sc2 if u > 0.55 else G
        grip_cl(t0 + (T_LIFT - t0) * u, G, (O * (1 - so) + d_pres * so).normalized())
    for tt in (T_SNATCH - 0.1, T_SNATCH + 0.02):
        grip_cl(tt, G_hold, d_pres)
    # after the snatch the empty hand sinks down to his side, outside the bag, the palm turning in gradually
    side_pt = shoulder_L + right * 0.55 + fwd_f * 0.20 + Vector((0, 0, -1.45))
    d_side = (-right * 0.6 + Vector((0, 0, -1.0))).normalized()
    # (the hand keeps the same turn as it sinks: he lowers his empty hand, he doesn't flip it)
    for tt, G, od in ((T_SNATCH + 0.20, G_hold + right * 0.75 + Vector((0, 0.25, -0.25)), d_pres),   # out to his side first
                      (T_SNATCH + 0.50, side_pt + right * 0.15 + Vector((0, 0, 0.35)), d_pres),       # then down, outside the bag
                      (T_SNATCH + 0.75, side_pt, d_pres), (T_END, side_pt + Vector((0, 0, -0.03)), d_pres)):
        grip_cl(tt, G, od)

    # second pass: now the free hand is animated, keep the bag clear of it too (except at the pick itself;
    # after the grip the kernel rides on the hand, so moving the bag no longer moves the kernel)
    # push_bag_off_hand(h, bag, F(T_GRIP) + 2, F(T_END), busy=(F(T_PRE - 0.35), F(T_GRIP) + 1))

    # ---------------- head and face
    for t, ang, pit in ((0.0, 0, 0), (T_TURN1, -26, 0), (1.75, -26, 0), (1.95, -4, 0), (2.10, -4, 0), (2.30, -52, 0),
                        (T_TURNM1, 12, 2), (T_DOOR0, 12, 3), (T_KSHOW + 0.2, 14, 4), (T_GRAB, 10, 6), (T_BAGOUT, -10, 6),
                        (T_BACK1, 0, 8), (T_PRE, 0, 10), (T_GRIP, 0, 14), (T_GRIP + 0.3, 0, 4), (T_LIFT - 0.1, 0, -9),
                        (T_SNATCH - 0.05, 0, -12)):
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
        # wings open out sideways (spread about the hinge's up axis), then beat up and down about the body axis
        fl = 7.0 if abs(t - T_SNATCH) < 0.25 else 5.5
        up = 15 + 60 * math.sin(2 * math.pi * fl * t)          # + = wing tips up
        spread = 88
        pg.hinge["R"].rotation_mode = pg.hinge["L"].rotation_mode = "ZYX"
        for sd_ in "RL":                                     # the model's folded wings are tiny: open them to a real span
            pg.hinge[sd_].scale = (WING_S,) * 3
            pg.hinge[sd_].keyframe_insert("scale", frame=f)
        pg.hinge["R"].rotation_euler = (0, R(-up), R(-spread))
        pg.hinge["L"].rotation_euler = (0, R(up), R(spread))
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
    an.key_cam(cam, F(T_DOOR1), (-6.1, -6.4, 5.8), (-1.9, 2.9, 3.9), lens=31)
    an.key_cam(cam, F(T_GRAB), (-6.0, -5.4, 5.4), (-1.9, 3.0, 3.8), lens=32)
    an.key_cam(cam, F(T_BAGOUT), (-5.0, -6.2, 5.0), (-1.7, 2.0, 3.8), lens=34)
    an.key_cam(cam, F(T_BACK1), (-3.8, -6.4, 4.8), (-1.7, 1.4, 4.0), lens=36)
    an.key_cam(cam, F(T_PRE), (-3.4, -5.2, 4.9), (-1.6, 1.3, 3.9), lens=42)
    an.key_cam(cam, F(T_GRIP + 0.15), (-3.4, -5.2, 4.9), (-1.6, 1.3, 3.9), lens=42)
    an.key_cam(cam, F(T_LIFT), (-3.4, -5.4, 4.8), (-1.6, 1.2, 4.3), lens=38)
    an.key_cam(cam, F(T_SNATCH - 0.15), (-3.4, -6.0, 5.1), (-0.5, 1.2, 5.0), lens=30)
    an.key_cam(cam, F(T_END), (-3.8, -7.4, 5.2), (-1.5, 1.8, 5.2), lens=32)
    print("quaternion sign flips repaired:", an.fix_rotation_keys(h.arm), "| speed-limit passes:", an.limit_arm_speed(h.arm, max_deg=4.0, iters=600, skip=((F(T_DOOR0 + 0.04), F(T_DOOR0 + 0.46)),)))
    # final clearance pass AFTER the arm smoothing (which moves the hands a little): keep the bag clear of both
    # hands, but leave the frames around the pick alone (there the kernel still rides on the bag)
    push_bag_off_hand(h, bag, F(T_GRAB) - 6, F(T_PRE - 0.36), busy=(F(T_PRE - 0.35), F(T_GRIP) + 1))
    push_bag_off_hand(h, bag, F(T_GRIP) + 2, F(T_END), busy=(F(T_PRE - 0.35), F(T_SNATCH + 0.15)))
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
