"""2050 punchline test shot (~5 s): hero taps the snack button, the room erupts with popcorn, he gets buried.

Usage:
  python3 scene/shot_2050.py bake   <out_dir> [N_kernels]     # build, simulate, save .blend with disk cache
  python3 scene/shot_2050.py render <out_dir> <start> <end> [W H samples]   # render frames from the baked .blend
"""
import math
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import bmesh
from mathutils import Matrix, Vector

import build_scene as bs

FPS, F_END = 30, 150
BTN = Vector((1.25, -2.0, 3.05))  # snack button (top of the pedestal)


def kf_const(obj, path, frame, value, idx=-1, data=None):
    """Insert a keyframe and make it constant."""
    tgt = data or obj
    setattr_path = path
    if idx >= 0:
        getattr(tgt, setattr_path)[idx] = value
        tgt.keyframe_insert(setattr_path, index=idx, frame=frame)
    else:
        setattr(tgt, setattr_path, value)
        tgt.keyframe_insert(setattr_path, frame=frame)


def make_constant(action_owner):
    ad = action_owner.animation_data
    if not ad or not ad.action:
        return
    for fc in bs_fcurves(ad.action):
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"


def bs_fcurves(action):
    # Blender 5 layered actions: collect fcurves from every channelbag
    out = []
    try:
        for layer in action.layers:
            for strip in layer.strips:
                for slot in action.slots:
                    cb = strip.channelbag(slot)
                    if cb:
                        out += list(cb.fcurves)
    except AttributeError:
        out = list(action.fcurves)
    return out


# ------------------------------------------------------------------ props
def popcorn_mesh(name, seed, mat_):
    rnd = random.Random(seed)
    bm = bmesh.new()
    blobs = [((0, 0, 0), 0.5), ((0.36, 0.08, 0.14), 0.37), ((-0.32, 0.18, 0.1), 0.36), ((0.04, -0.3, 0.24), 0.33), ((0.0, 0.26, -0.26), 0.31)]
    for off, r in blobs:
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r, matrix=Matrix.Translation(off))
    for v in bm.verts:
        v.co += Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * 0.035
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat_)
    return me


def build_pedestal():
    base = bs.mat("ped", (0.85, 0.88, 0.92), 0.25, 0.1)
    red = bs.mat("btn_red", (0.9, 0.05, 0.05), 0.25)
    # emissive button (strength keyframed later)
    red.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (1.0, 0.1, 0.05, 1)
    red.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.0
    bs.box("pedestal", (1.3, 1.3, 2.5), (BTN.x, BTN.y, 1.25), base, 0.08)
    bs.box("ped_top", (1.7, 1.7, 0.2), (BTN.x, BTN.y, 2.55), base, 0.06)
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.5, depth=0.3)
    b = bpy.context.object
    b.name = "button"
    bs._finish(b, red)
    b.location = (BTN.x, BTN.y, 2.8)
    return b, red


def passive(obj, shape="BOX"):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.rigidbody.object_add(type="PASSIVE")
    obj.rigid_body.collision_shape = shape
    obj.rigid_body.friction = 0.7
    obj.rigid_body.restitution = 0.25
    obj.select_set(False)


def proxy_box(name, size, loc):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    o.location = loc
    o.hide_render = True
    passive(o)
    return o


# ------------------------------------------------------------------- shot
def build(n_kernels=3500, w=540, h=960, samples=12):
    bs.reset()
    sc = bs.setup_render(w, h, samples=samples)
    sc.frame_start, sc.frame_end = 1, F_END
    sc.render.fps = FPS
    sc.cycles.max_bounces = 3
    sc.cycles.use_adaptive_sampling = True
    bs.setup_world_and_lights()
    # 2050 grade: cooler, neon accents
    for l in bpy.data.lights:
        if l.name == "key":
            l.color = (0.75, 0.9, 1.0)
        if l.name == "fill":
            l.color = (1.0, 0.7, 1.0)
    sc.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.25, 0.4, 0.6, 1)
    bs.build_room(table=False)
    neon = bs.mat("neon", (0.2, 0.9, 1.0), 0.3)
    neon.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (0.2, 0.9, 1.0, 1)
    neon.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 3.0
    bs.box("neon_strip", (14, 0.1, 0.18), (0, 4.8, 8.2), neon, 0.02)

    hero = bs.build_hero_glb()
    arm = bpy.data.objects[hero["armature"]]
    hero.location = (0, 0, 0)
    mix_in = bs.set_face(hero, 0.0)
    button, btn_mat = build_pedestal()

    # ---- hero animation: tap the button, then panic
    tap_arm = max((b for b in arm.pose.bones if "RightArm_" in b.name or "LeftArm_" in b.name), key=lambda b: (arm.matrix_world @ b.head).x)
    other_arm = next(b for b in arm.pose.bones if ("RightArm_" in b.name or "LeftArm_" in b.name) and b.name != tap_arm.name)
    tap_fore = next(b for b in arm.pose.bones if ("ForeArm_" in b.name) and ((arm.matrix_world @ b.head).x > 0) == ((arm.matrix_world @ tap_arm.head).x > 0))
    side = 1 if (arm.matrix_world @ tap_arm.head).x > 0 else -1

    def key_arm(f, bone, rots):
        bs.rot_bone_multi(arm, bone.name, rots)
        bone.keyframe_insert("rotation_quaternion", frame=f)

    base_down = [((0, 1, 0), side * 24)]
    fwd = [((0, 1, 0), side * 24), ((1, 0, 0), -62)]
    key_arm(1, tap_arm, base_down)
    key_arm(1, tap_fore, [])
    key_arm(4, tap_arm, fwd)
    for i, f in enumerate(range(4, 38, 2)):  # rapid tapping
        key_arm(f, tap_fore, [((1, 0, 0), -34 if i % 2 else 8)])
    key_arm(38, tap_arm, fwd)
    key_arm(38, tap_fore, [((1, 0, 0), 8)])
    # panic: both arms fly up when the popcorn comes
    up = [((0, 1, 0), side * 24), ((1, 0, 0), -165)]
    key_arm(52, tap_arm, up)
    key_arm(52, tap_fore, [])
    other_up = [((0, 1, 0), -side * 24), ((1, 0, 0), -165)]
    key_arm(1, other_arm, [((0, 1, 0), -side * 24)])
    key_arm(46, other_arm, [((0, 1, 0), -side * 24)])
    key_arm(56, other_arm, other_up)
    for k in range(60, 120, 6):  # flailing
        for bone, rots in ((tap_arm, up), (other_arm, other_up)):
            wob = 14 if (k // 6) % 2 else -14
            key_arm(k, bone, [rots[0], ((1, 0, 0), -165 + wob)])

    # face: smile -> scream as the button stops responding
    mix_in.default_value = 0.0
    mix_in.keyframe_insert("default_value", frame=40)
    mix_in.default_value = 1.0
    mix_in.keyframe_insert("default_value", frame=50)
    # (mix node lives in the material's node tree, so its animation data is on the node tree)
    nt = bpy.data.materials["Scene_-_Root"].node_tree
    if nt.animation_data and nt.animation_data.action:
        for fc in bs_fcurves(nt.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT" if kp.co[0] == 40 else "LINEAR"

    # button glow ramps up after the taps
    em = btn_mat.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    em.default_value = 0.0
    em.keyframe_insert("default_value", frame=30)
    em.default_value = 6.0
    em.keyframe_insert("default_value", frame=44)

    # ---- collision world
    bpy.ops.rigidbody.world_add()
    rbw = sc.rigidbody_world
    rbw.substeps_per_frame = 8
    rbw.solver_iterations = 12
    rbw.point_cache.frame_start, rbw.point_cache.frame_end = 1, F_END
    for nm in ("floor", "wall_back", "wall_left", "wall_right", "counter_base", "counter_top", "mw_body", "pedestal", "ped_top"):
        passive(bpy.data.objects[nm])
    proxy_box("wall_front_proxy", (30, 0.4, 14), (0, -6.2, 7))   # invisible front wall (camera side)
    proxy_box("ceiling_proxy", (30, 30, 0.4), (0, 3, 12.5))
    # hero collision proxies (rest pose, standing at the origin)
    proxy_box("hp_leg_l", (1.0, 1.0, 2.1), (-0.55, 0, 1.05))
    proxy_box("hp_leg_r", (1.0, 1.0, 2.1), (0.55, 0, 1.05))
    proxy_box("hp_torso", (2.0, 1.1, 2.3), (0, 0, 3.2))
    proxy_box("hp_head", (1.5, 1.4, 1.5), (0, 0, 4.85))
    proxy_box("hp_arm_l", (0.9, 0.9, 2.0), (-1.45, 0, 3.0))
    proxy_box("hp_arm_r", (0.9, 0.9, 2.0), (1.45, 0, 3.0))

    # ---- popcorn
    cream = bs.mat("popcorn_a", (1.0, 0.93, 0.70), 0.75)
    yellow = bs.mat("popcorn_b", (0.98, 0.78, 0.30), 0.75)
    meshes = [popcorn_mesh("pc_a", 1, cream), popcorn_mesh("pc_b", 2, yellow), popcorn_mesh("pc_c", 3, cream)]
    rnd = random.Random(2050)
    col = bpy.data.collections.new("popcorn")
    sc.collection.children.link(col)
    kernels = []
    for i in range(n_kernels):
        f = int(46 + i * 50 / n_kernels)  # eruption spans frames 46..96
        o = bpy.data.objects.new(f"kernel{i:03d}", meshes[i % 3])
        col.objects.link(o)
        s = rnd.uniform(0.42, 0.62)
        o.scale = (s, s, s)
        o.rotation_euler = (rnd.uniform(0, 6.28), rnd.uniform(0, 6.28), rnd.uniform(0, 6.28))
        burst = rnd.random() < 0.45
        if burst:  # fired out of the button
            p0 = BTN + Vector((rnd.uniform(-.3, .3), rnd.uniform(-.3, .3), 0.5))
            ang = rnd.uniform(0, 6.28)
            sp = rnd.uniform(0.5, 1.6)
            p1 = p0 + Vector((math.cos(ang) * sp, math.sin(ang) * sp, rnd.uniform(2.5, 5.0)))
            frames = ((f - 3, p0), (f, p1))
        else:  # rains from the ceiling
            p = Vector((max(-6, min(6, rnd.gauss(0.0, 2.6))), max(-6, min(4, rnd.gauss(-0.8, 2.2))), rnd.uniform(8, 12)))
            frames = ((f - 3, p), (f, p))
        o.location = frames[0][1]
        kernels.append((o, f, frames))
        o.location = frames[0][1]
        o.keyframe_insert("location", frame=frames[0][0])
        o.location = frames[1][1]
        o.keyframe_insert("location", frame=frames[1][0])
        o.hide_render = True
        o.keyframe_insert("hide_render", frame=1)
        o.hide_render = False
        o.keyframe_insert("hide_render", frame=max(2, f - 3))
        make_constant(o)
    # make every kernel a rigid body in one go (much faster than one operator call each)
    for o, _, _ in kernels:
        rbw.collection.objects.link(o)
    bpy.context.view_layer.update()
    sc.frame_set(1)
    for o, f, frames in kernels:
        rb = o.rigid_body
        rb.type = "ACTIVE"
        rb.collision_shape = "SPHERE"
        rb.mass = 0.05
        rb.friction = 0.8
        rb.restitution = 0.3
        rb.linear_damping = 0.08
        rb.angular_damping = 0.2
        # kinematic while "launching", free afterwards (inherits the launch velocity)
        rb.kinematic = True
        rb.keyframe_insert("kinematic", frame=1)
        rb.kinematic = False
        rb.keyframe_insert("kinematic", frame=f + 1)
        make_constant(o)

    # ---- camera: wide shot with shake that builds and decays
    cam = bs.add_camera((0.4, -12.5, 5.6), (0.4, 0.0, 3.5), lens=30)
    env = [(1, 0.0), (36, 0.03), (46, 0.5), (70, 1.0), (110, 0.55), (150, 0.15)]

    def amp(f):
        for (f0, a0), (f1, a1) in zip(env, env[1:]):
            if f0 <= f <= f1:
                return a0 + (a1 - a0) * (f - f0) / (f1 - f0)
        return env[-1][1]

    base_loc, base_rot = Vector(cam.location), Vector(cam.rotation_euler)
    srnd = random.Random(7)
    prev = [0.0] * 4
    for f in range(1, F_END + 1):
        a_ = amp(f)
        # smoothed random walk -> handheld-style shake instead of white noise
        cur = [0.6 * p_ + 0.4 * srnd.uniform(-1, 1) for p_ in prev]
        prev = cur
        cam.location = base_loc + Vector((cur[0] * 0.55 * a_, 0, cur[1] * 0.55 * a_))
        cam.rotation_euler = (base_rot.x + cur[2] * 0.013 * a_, base_rot.y, base_rot.z + cur[3] * 0.013 * a_)
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_euler", frame=f)
    return sc


def main():
    mode = sys.argv[1]
    out = sys.argv[2]
    os.makedirs(out, exist_ok=True)
    blend = os.path.join(out, "shot2050.blend")
    if mode == "bake":
        n = int(sys.argv[3]) if len(sys.argv) > 3 else 3500
        t = time.time()
        sc = build(n)
        print("built in", round(time.time() - t, 1), "s")
        rbw = sc.rigidbody_world
        rbw.point_cache.use_disk_cache = True
        bpy.ops.wm.save_as_mainfile(filepath=blend)
        t = time.time()
        # step through the sim (fills the cache), then bake to disk so renders can resume
        for f in range(1, F_END + 1):
            sc.frame_set(f)
        print("simulated in", round(time.time() - t, 1), "s")
        bpy.ops.wm.save_mainfile()
        try:
            override = {"scene": sc, "point_cache": rbw.point_cache}
            with bpy.context.temp_override(**override):
                bpy.ops.ptcache.bake(bake=True)
            print("baked ok")
        except Exception as e:  # noqa
            print("bake op failed:", e)
        bpy.ops.wm.save_mainfile()
    else:
        a, b = int(sys.argv[3]), int(sys.argv[4])
        w, h, s = (int(x) for x in sys.argv[5:8]) if len(sys.argv) >= 8 else (540, 960, 12)
        bpy.ops.wm.open_mainfile(filepath=blend)
        sc = bpy.context.scene
        sc.render.resolution_x, sc.render.resolution_y = w, h
        sc.cycles.samples = s
        sc.frame_start, sc.frame_end = a, b
        sc.render.filepath = os.path.join(out, "f_")
        sc.render.use_overwrite = False
        sc.render.use_placeholder = True
        t = time.time()
        bpy.ops.render.render(animation=True)
        print("rendered", b - a + 1, "frames in", round(time.time() - t, 1), "s")


if __name__ == "__main__":
    main()
