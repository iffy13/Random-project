"""Shared animation helpers for the One Last Kernel segments."""
import math
import os
import random

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

import build_scene as bs

FPS = 30


# ------------------------------------------------------------- scene setup
def era_scene(era, w=540, h=960, samples=12, frames=150, fps=30):
    """Fresh scene with render settings and a colour grade per era ('2000', '2026', '2050')."""
    bs.reset()
    sc = bs.setup_render(w, h, samples=samples)
    sc.frame_start, sc.frame_end = 1, frames
    sc.render.fps = fps
    sc.cycles.max_bounces = 3
    sc.cycles.use_adaptive_sampling = True
    bs.setup_world_and_lights()
    key = bpy.data.lights["key"]
    fill = bpy.data.lights["fill"]
    bg = sc.world.node_tree.nodes["Background"].inputs["Color"]
    if era == "2000":
        key.color, fill.color = (1.0, 0.86, 0.62), (0.95, 0.85, 0.7)
        bg.default_value = (0.7, 0.62, 0.45, 1)
    elif era == "2026":
        key.color, fill.color = (1.0, 0.97, 0.92), (0.85, 0.92, 1.0)
        bg.default_value = (0.62, 0.72, 0.85, 1)
    else:
        key.color, fill.color = (0.75, 0.9, 1.0), (1.0, 0.7, 1.0)
        bg.default_value = (0.25, 0.4, 0.6, 1)
    return sc


def key_cam(cam, frame, loc, target, lens=None):
    cam.location = loc
    d = Vector(target) - Vector(loc)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.keyframe_insert("location", frame=frame)
    cam.keyframe_insert("rotation_euler", frame=frame)
    if lens:
        cam.data.lens = lens
        cam.data.keyframe_insert("lens", frame=frame)


def make_noise(seed, hz_scale=1.0):
    """Smooth low-frequency noise: fn(channel, frame) in about [-1, 1] (sum of a few slow sines)."""
    r = random.Random(seed)
    comps = {ch: [(hz * hz_scale, r.uniform(0, 6.28), a) for hz, a in ((0.6, 1.0), (1.1, 0.6), (1.9, 0.3))] for ch in range(4)}

    def fn(ch, f):
        tot = sum(a for _, _, a in comps[ch])
        return sum(a * math.sin(2 * math.pi * hz * f / FPS + ph) for hz, ph, a in comps[ch]) / tot

    return fn


def shake_cam(cam, f0, f1, amp, seed=1, rot=0.012, hz_scale=1.0):
    """Add smooth handheld shake to the already-keyed camera over [f0, f1].

    amp is a number or fn(frame); keep it ~0 for calm shots and large only for impacts.
    """
    noise = make_noise(seed, hz_scale)
    base = {}
    for f in range(f0, f1 + 1):  # sample the clean camera path first
        bpy.context.scene.frame_set(f)
        base[f] = (Vector(cam.location), list(cam.rotation_euler))
    for f in range(f0, f1 + 1):
        a = amp(f) if callable(amp) else amp
        loc, r_ = base[f]
        cam.location = loc + Vector((noise(0, f) * 0.5 * a, 0, noise(1, f) * 0.5 * a))
        cam.rotation_euler = (r_[0] + noise(2, f) * rot * a, r_[1], r_[2] + noise(3, f) * rot * a)
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_euler", frame=f)


def const(obj_or_data):
    ad = obj_or_data.animation_data
    if ad and ad.action:
        for fc in bs.fcurves(ad.action):
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"


def kloc(o, f, loc):
    o.location = loc
    o.keyframe_insert("location", frame=f)


def krot(o, f, rot):
    o.rotation_euler = rot
    o.keyframe_insert("rotation_euler", frame=f)


def kscale(o, f, s):
    o.scale = s if hasattr(s, "__len__") else (s, s, s)
    o.keyframe_insert("scale", frame=f)


def kvis(o, f, visible):
    o.hide_render = not visible
    o.keyframe_insert("hide_render", frame=f)
    o.hide_viewport = not visible
    o.keyframe_insert("hide_viewport", frame=f)


def kvis_tree(root, f, visible):
    """Keyframe render visibility for an object and all its descendants."""
    for o in [root] + list(root.children_recursive):
        if o.type in {"MESH", "CURVE", "EMPTY"}:
            kvis(o, f, visible)
            const(o)


# ------------------------------------------------------------------- hero
# Measured on the supplied hand mesh (hand-bone local frame): where a ~0.3-scale kernel sits just touching the
# hand's concave side (cupped, no clipping), and the direction that spot opens toward.
HAND_SEAT = {"R": Vector((0.12, 0.04, -0.186)), "L": Vector((-0.27, 0.15, -0.07))}
HAND_OPEN = {"R": Vector((0.40, 0.0, -0.92)).normalized(), "L": Vector((-0.77, 0.15, -0.62)).normalized()}


class Hero:
    """Wrapper around the imported rig with side-aware pose keyframing."""

    def __init__(self, loc=(0, 0, 0), rot_z=0.0, arms_down=24):
        self.root = bs.build_hero_glb(arms_down=arms_down)
        self.arm = bpy.data.objects[self.root["armature"]]
        self.root.location = loc
        self.root.rotation_euler = (0, 0, rot_z)
        bpy.context.view_layer.update()
        # static matrices: IK/FK must not read the live (animated) transform
        self.rel = self.root.matrix_world.inverted() @ self.arm.matrix_world      # rig relative to the hero root
        self.M_stop = self.root.matrix_world.copy() @ self.rel                      # rig in world, at the stop pose
        self.arms_down = arms_down
        self._phi_prev = {}
        self._pole_prev = {}
        self._tw_u = {}
        self._tw_f = {}
        self._stop_yaw = rot_z
        self.bones = {}
        import re
        cx = (self.arm.matrix_world @ next(b for b in self.arm.pose.bones if "Hips" in b.name).head).x
        for b in self.arm.pose.bones:
            n = b.name
            side = "R" if (self.arm.matrix_world @ b.head).x > cx else "L"  # R = screen-right facing camera
            for key, pat in (("Hips", r":Hips_"), ("Spine", r":Spine_"), ("Spine1", r":Spine1_"), ("Spine2", r":Spine2_"),
                             ("Neck", r":Neck_"), ("Head", r":Head_")):
                if re.search(pat, n):
                    self.bones[key] = n
            for part in ("ForeArm", "Arm", "Hand", "UpLeg", "Leg", "Foot"):
                if re.search(rf":(Left|Right){part}_", n):
                    self.bones[side + part] = n
        self.sd = {"R": 1, "L": -1}

    def pose(self, frame, **chains):
        """pose(f, RArm=[(axis,deg),...], RForeArm=[...], LArm=..., Head=..., Spine=...) keyframes those bones.

        Any bone not mentioned keeps its previous key. Empty list = rest.
        """
        for key, rots in chains.items():
            name = self.bones[key]
            pb = bs.rot_bone_multi(self.arm, name, rots)
            pb.keyframe_insert("rotation_quaternion", frame=frame)

    def arm_down(self, side):
        return [((0, 1, 0), self.sd[side] * self.arms_down)]

    def arm_fwd(self, side, deg):  # raise the arm forward (toward camera) by deg
        return self.arm_down(side) + [((1, 0, 0), -deg)]

    def arm_up(self, side, deg=165, out=0):
        return [((0, 1, 0), self.sd[side] * (self.arms_down + out)), ((1, 0, 0), -deg)]

    def fk(self, frame, chain, deltas):
        """FK pose a parent->child bone chain. chain: keys like ['RUpLeg','RLeg','RFoot'];
        deltas: per bone a list of (world_axis, degrees), applied on top of the parent's POSED orientation.
        """
        arm = self.arm
        rot_w = self.rel.to_quaternion().to_matrix()    # hero-local frame (axes are hero-local, yaw-free)
        prev_posed = prev_rest = None
        for key, dl in zip(chain, deltas):
            pb = next(b for b in arm.pose.bones if b.name == self.bones[key])
            Cr = rot_w @ pb.bone.matrix_local.to_3x3().normalized()
            if prev_posed is None:
                P = rot_w @ pb.parent.bone.matrix_local.to_3x3().normalized()   # parent assumed at rest
                Pp, Pr = P, P
            else:
                Pp, Pr = prev_posed, prev_rest
            Rd = Matrix.Identity(3)
            for axis, deg in dl:
                Rd = Matrix.Rotation(math.radians(deg), 3, Vector(axis)) @ Rd
            Rrel = Pr.inverted() @ Cr
            Cd = Rd @ Pp @ Rrel
            B = Rrel.inverted() @ Pp.inverted() @ Cd
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = B.to_quaternion()
            pb.keyframe_insert("rotation_quaternion", frame=frame)
            prev_posed, prev_rest = Cd, Cr

    def scale_key(self, frame, key, sc):
        """Keyframe a pose-bone scale (bone-local axes; Y runs along the bone) for squash & stretch."""
        pb = next(b for b in self.arm.pose.bones if b.name == self.bones[key])
        pb.scale = sc
        pb.keyframe_insert("scale", frame=frame)

    def _root_matrix(self, root):
        """World matrix of the rig for a given hero root pose root=(loc, yaw) (None = stop pose)."""
        if root is None:
            return self.M_stop
        loc, yaw = root
        return Matrix.Translation(Vector(loc)) @ Euler((0, 0, yaw)).to_matrix().to_4x4() @ self.rel

    def _yaw_of(self, root):
        return root[1] if root is not None else self._stop_yaw

    def _twist_continuous(self, store, key, B):
        """Choose the twist about the bone's own Y axis that keeps this key closest to the previous one."""
        prev = store.get(key)
        if prev is None:
            store[key] = B.to_quaternion()
            return B
        best, tau = None, 0
        for k in range(-180, 181, 5):
            Bt = B @ Matrix.Rotation(math.radians(k), 3, Vector((0, 1, 0)))
            ang = abs(Bt.to_quaternion().dot(prev))
            sc_ = ang - 0.0004 * abs(k)
            if best is None or sc_ > best:
                best, tau = sc_, k
        Bt = B @ Matrix.Rotation(math.radians(tau), 3, Vector((0, 1, 0)))
        store[key] = Bt.to_quaternion()
        return Bt

    def _solve(self, side, target, pole=(0, 0.25, -1.0), root=None, open_dir=None, open_local=(0, 0, -1)):
        """Two-bone IK solve for the wrist at `target` (world). Each bone is swung via a forward pivot direction (no
        flip near the antipode of its rest direction) and twisted to stay continuous with the previous key. If open_dir
        is given, the forearm twist makes the hand pocket's opening (hand-local `open_local`) point along it.
        Returns (quat_upper, quat_fore, R_hand_world, wrist_target_used)."""
        arm = self.arm
        up = next(b for b in arm.pose.bones if b.name == self.bones[side + "Arm"])
        fo = next(b for b in arm.pose.bones if b.name == self.bones[side + "ForeArm"])
        hd = next(b for b in arm.pose.bones if b.name == self.bones[side + "Hand"])
        mw = self._root_matrix(root)
        rot_w = mw.to_quaternion().to_matrix()
        yaw = self._yaw_of(root)
        fwd = Vector((math.sin(yaw), -math.cos(yaw), 0.0))

        def swing(rest_dir, target_dir):
            r1 = Vector(rest_dir).rotation_difference(fwd).to_matrix()
            r2 = fwd.rotation_difference(Vector(target_dir)).to_matrix()
            return r2 @ r1

        S = mw @ up.bone.head_local
        E0 = mw @ up.bone.tail_local
        W0 = mw @ fo.bone.tail_local
        L1, L2 = (E0 - S).length, (W0 - E0).length
        T = Vector(target)
        d = (T - S).length
        dmax = (L1 + L2) * 0.97
        if d > dmax:
            T = S + (T - S) * (dmax / d)
            d = dmax
        u = (T - S).normalized()
        a = (L1 * L1 - L2 * L2 + d * d) / (2 * d)
        h = math.sqrt(max(L1 * L1 - a * a, 1e-6))
        p = Vector(pole)
        p = p - u * p.dot(u)
        p = p.normalized() if p.length > 1e-6 else Vector((0, 0, -1))
        E = S + u * a + p * h
        # upper arm
        Cr_u = rot_w @ up.bone.matrix_local.to_3x3().normalized()
        Cd_u = swing(Cr_u @ Vector((0, 1, 0)), (E - S).normalized()) @ Cr_u
        B_u = self._twist_continuous(self._tw_u, side, Cr_u.inverted() @ Cd_u)
        Cd_u = Cr_u @ B_u
        # forearm
        Cr_f = rot_w @ fo.bone.matrix_local.to_3x3().normalized()
        Rrel = Cr_u.inverted() @ Cr_f
        Cd_f = swing(Cr_f @ Vector((0, 1, 0)), (T - E).normalized()) @ Cr_f
        Cr_h = rot_w @ hd.bone.matrix_local.to_3x3().normalized()
        base_hand = Cr_f.inverted() @ Cr_h
        phi = 0.0
        if open_dir is not None:
            od = Vector(open_dir).normalized()
            ol = Vector(open_local)
            scores = []
            for k in range(0, 360, 3):
                ry = Matrix.Rotation(math.radians(k), 3, Vector((0, 1, 0)))
                scores.append((((Cd_f @ ry @ base_hand) @ ol).dot(od), k))
            top = max(sc_ for sc_, _ in scores)
            prev = self._phi_prev.get(side)
            if prev is None:
                phi = max(scores)[1]
            else:   # among near-best twists, take the one closest to the previous key's twist (no 360 spins)
                near = [k for sc_, k in scores if sc_ >= top - 0.03]
                phi = min(near, key=lambda k: min(abs(k - prev), 360 - abs(k - prev)))
            self._phi_prev[side] = phi
            Cd_f = Cd_f @ Matrix.Rotation(math.radians(phi), 3, Vector((0, 1, 0)))
        B_f = Rrel.inverted() @ Cd_u.inverted() @ Cd_f
        if open_dir is None:
            B_f = self._twist_continuous(self._tw_f, side, B_f)
            Cd_f = Cd_u @ Rrel @ B_f
        R_hand = Cd_f @ base_hand
        return B_u.to_quaternion(), B_f.to_quaternion(), R_hand, T

    def _key_arm(self, frame, side, qu, qf):
        for key, q in ((side + "Arm", qu), (side + "ForeArm", qf)):
            pb = next(b for b in self.arm.pose.bones if b.name == self.bones[key])
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = q
            pb.keyframe_insert("rotation_quaternion", frame=frame)

    def reach(self, frame, side, target, pole=(0, 0.25, -1.0), root=None, open_dir=None):
        """Keyframe a 2-bone IK reach: the wrist goes to world `target` (clamped to arm length)."""
        qu, qf, _, _ = self._solve(side, target, pole, root, open_dir)
        self._key_arm(frame, side, qu, qf)

    def _body_cache(self):
        if getattr(self, "_bc", None):
            return self._bc
        arm_mesh = {}
        for side in "RL":
            name = self.bones[side + "Hand"]
            best, bn = None, 0
            for o in bpy.data.objects:
                if o.type != "MESH" or name not in o.vertex_groups:
                    continue
                gi = o.vertex_groups[name].index
                c = sum(1 for v in o.data.vertices if any(g.group == gi and g.weight > 0.6 for g in v.groups))
                if c > bn:
                    best, bn = o, c
            arm_mesh[side] = best
        self._bc = {"torso": bpy.data.objects["Object_49"], "head": bpy.data.objects["Object_64"], "arm": arm_mesh}
        return self._bc

    def pen_score(self, side, thr=0.25):
        """How far (total) the arm mesh pokes into his own torso/head beyond the ~0.21 the sleeve naturally overlaps."""
        from mathutils.bvhtree import BVHTree
        bc = self._body_cache()
        dg = bpy.context.evaluated_depsgraph_get()
        trees = []
        for key in ("torso", "head"):
            e = bc[key].evaluated_get(dg)
            me = e.to_mesh()
            trees.append(BVHTree.FromPolygons([e.matrix_world @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons]))
            e.to_mesh_clear()
        e = bc["arm"][side].evaluated_get(dg)
        me = e.to_mesh()
        W = [e.matrix_world @ v.co for v in me.vertices]
        e.to_mesh_clear()
        score = 0.0
        for p in W:
            for tr in trees:
                loc, nrm, idx, dist = tr.find_nearest(p)
                if loc is not None and (p - loc).dot(nrm) < 0 and dist > thr:
                    score += dist - thr
        return score

    def pick_pole(self, frame, side, base_pole, apply_fn, axis=None, step=6):
        """Swing the elbow about the shoulder-wrist axis until the arm stops cutting into the body, but never jump
        more than +-12 degrees from the previous key's elbow angle (a flip would sweep the arm through him)."""
        sc = bpy.context.scene
        prev = self._pole_prev.get(side, 0)
        best = None
        for d in (0, step, -step, 2 * step, -2 * step):
            a = prev + d
            p = Vector(base_pole)
            if a and axis is not None:
                p = Matrix.Rotation(math.radians(a), 3, Vector(axis)) @ p
            apply_fn(p)
            sc.frame_set(frame)
            sc_ = self.pen_score(side)
            if best is None or sc_ < best[0] - 1e-6:
                best = (sc_, Vector(p), a)
            if sc_ < 0.02:
                break
        apply_fn(best[1])
        self._pole_prev[side] = best[2]
        return best

    def _shoulder_axis(self, side, T, root=None):
        up = next(b for b in self.arm.pose.bones if b.name == self.bones[side + "Arm"])
        S = self._root_matrix(root) @ up.bone.head_local
        return (Vector(T) - S).normalized()

    def reach_cl(self, frame, side, target, pole, probe, its=2, root=None, avoid=True):
        """Closed-loop reach: key the arm, evaluate the real scene (torso lean etc.), correct the wrist target until
        the hand `probe` empty lands on `target`, and (avoid=True) swing the elbow so the arm doesn't cut into the body."""
        T0 = Vector(target)
        sc = bpy.context.scene

        def apply(p):
            T = Vector(T0)
            for _ in range(its):
                self.reach(frame, side, T, p, root)
                sc.frame_set(frame)
                T = T + (T0 - Vector(probe.matrix_world.translation))
            self.reach(frame, side, T, p, root)

        if avoid:
            self.pick_pole(frame, side, pole, apply, self._shoulder_axis(side, T0, root))
        else:
            apply(pole)

    def grip_cl(self, frame, side, G, local_pt, open_dir, gpt, pole, root=None, open_local=(0, 0, -1), its=2, avoid=True):
        """Closed-loop grip: grip point -> G, pocket along open_dir, elbow swung clear of his body."""
        G = Vector(G)
        sc = bpy.context.scene

        def apply(p):
            Gt = Vector(G)
            for _ in range(its):
                self.grip(frame, side, Gt, local_pt, open_dir, pole=p, root=root, open_local=open_local)
                sc.frame_set(frame)
                Gt = Gt + (G - Vector(gpt.matrix_world.translation))
            self.grip(frame, side, Gt, local_pt, open_dir, pole=p, root=root, open_local=open_local)

        if avoid:
            self.pick_pole(frame, side, pole, apply, self._shoulder_axis(side, G, root))
        else:
            apply(pole)

    def grip(self, frame, side, grip_target, local_pt, open_dir, pole=(0, 0.25, -1.0), root=None, open_local=(0, 0, -1)):
        """Place the hand so its grip point (hand-local `local_pt`, just outside the pocket mouth) lands on
        `grip_target` with the pocket opening along `open_dir`. Iterates because the wrist depends on the orientation."""
        G = Vector(grip_target)
        T = G - Vector((0, 0, 0.3))
        for _ in range(6):
            qu, qf, R_hand, T_used = self._solve(side, T, pole, root, open_dir, open_local)
            T = G - R_hand @ Vector(local_pt)
        qu, qf, R_hand, T_used = self._solve(side, T, pole, root, open_dir, open_local)
        self._key_arm(frame, side, qu, qf)
        return T_used + R_hand @ Vector(local_pt)      # where the grip point actually ended up

    def grip_point(self, side, local_pt, name="grip"):
        """Empty that rides on the hand at hand-local `local_pt`; also returns the hand frame empty."""
        base = bs.empty(f"{name}_{side}_frame")
        c = base.constraints.new("COPY_TRANSFORMS")
        c.target = self.arm
        c.subtarget = self.bones[side + "Hand"]
        pt = bs.empty(f"{name}_{side}_pt", tuple(local_pt))
        pt.parent = base
        return pt, base

    def probe(self, side, head_tail=0.8):
        """Empty that rides on the hand bone; read .matrix_world after frame_set to get the hand position."""
        e = bs.empty("probe_" + side)
        c = e.constraints.new("COPY_LOCATION")
        c.target = self.arm
        c.subtarget = self.bones[side + "Hand"]
        c.head_tail = head_tail
        return e

    def hand_attach(self, obj, side, head_tail=0.75):
        """Make obj follow the hand bone (Copy Location). Returns the constraint (animate .influence)."""
        c = obj.constraints.new("COPY_LOCATION")
        c.target = self.arm
        c.subtarget = self.bones[side + "Hand"]
        c.head_tail = head_tail
        return c

    def face(self, frame, name):
        bs.key_face(frame, name)


# ----------------------------------------------------------------- pigeon
class Pigeon:
    def __init__(self, robot=False, height=1.75, kernel=False, scale=1.0):
        self.root = bs.build_pigeon_fbx(height=height * scale, with_kernel=kernel, robot=robot)
        self.model = bpy.data.objects["PigeonModel"]
        self.hinge = {s: bpy.data.objects[f"wing_hinge_{s}"] for s in ("L", "R")}
        self.tip = bpy.data.objects["beak_tip"]

    def flap(self, f0, f1, period=5, lift=65, mech=False):
        """Wing flap between frames. mech=True gives stepped robotic flapping."""
        f = f0
        up = True
        while f <= f1:
            ang = -lift if up else 12
            self.hinge["R"].rotation_euler = (0, math.radians(ang), 0)
            self.hinge["L"].rotation_euler = (0, math.radians(-ang), 0)
            for h in self.hinge.values():
                h.keyframe_insert("rotation_euler", frame=f)
            up = not up
            f += max(1, period // 2)
        if mech:
            for h in self.hinge.values():
                const(h)

    def fold(self, f):
        for h in self.hinge.values():
            h.rotation_euler = (0, 0, 0)
            h.keyframe_insert("rotation_euler", frame=f)


# ------------------------------------------------------------------ props
def popcorn_mesh(name, seed, mat_, sub=1):
    rnd = random.Random(seed)
    bm = bmesh.new()
    blobs = [((0, 0, 0), 0.5), ((0.36, 0.08, 0.14), 0.37), ((-0.32, 0.18, 0.1), 0.36), ((0.04, -0.3, 0.24), 0.33), ((0.0, 0.26, -0.26), 0.31)]
    for off, r in blobs:
        bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r, matrix=Matrix.Translation(off))
    for v in bm.verts:
        v.co += Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * 0.035
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat_)
    return me


def popcorn_mats():
    return (bs.mat("popcorn_a", (1.0, 0.93, 0.70), 0.75), bs.mat("popcorn_b", (0.98, 0.78, 0.30), 0.75))


def kernel(name, scale=0.4, sub=2, mat_idx=0, loc=(0, 0, 0)):
    mats = popcorn_mats()
    o = bpy.data.objects.new(name, popcorn_mesh(name, 5, mats[mat_idx], sub))
    bpy.context.scene.collection.objects.link(o)
    o.scale = (scale,) * 3
    o.location = loc
    return o


def emissive(name, color, strength):
    m = bs.mat(name, color, 0.3)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value = (*color, 1)
    b.inputs["Emission Strength"].default_value = strength
    return m, b.inputs["Emission Strength"]


def make_phone():
    body = bs.mat("phone", (0.05, 0.05, 0.07), 0.25, 0.3)
    p = bs.box("phone", (0.85, 0.09, 1.55), (0, 0, 0), body, 0.07)
    scr, _ = emissive("phone_screen", (0.15, 0.4, 0.9), 0.35)
    s = bs.box("phone_screen", (0.72, 0.02, 1.38), (0, -0.05, 0), scr, 0.04)
    s.parent = p
    s.location = (0, -0.05, 0)
    return p


def make_bowl(n_kernels=55, seed=3, loc=(0, 0, 0), radius=1.15):
    """Bowl on a surface at loc (bottom centre). Returns (bowl, [kernels]) with kernels heaped above the rim."""
    rnd = random.Random(seed)
    u = radius / 1.15  # everything scales with the bowl radius
    bm_ = bs.mat("bowl", (0.9, 0.12, 0.15), 0.25)
    bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=radius * 0.6, radius2=radius, depth=0.95 * u)
    b = bpy.context.object
    b.name = "bowl"
    bs._finish(b, bm_)
    b.location = (loc[0], loc[1], loc[2] + 0.475 * u)
    # dark interior disc so the bowl reads hollow
    inner = bs.mat("bowl_in", (0.55, 0.05, 0.08), 0.3)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=radius * 0.93, depth=0.05)
    d = bpy.context.object
    d.name = "bowl_inner"
    bs._finish(d, inner)
    d.location = (loc[0], loc[1], loc[2] + 0.93 * u)
    ks = []
    mats = popcorn_mats()
    for i in range(n_kernels):
        r = radius * 0.85 * math.sqrt(rnd.random())
        a = rnd.uniform(0, 6.28)
        top = (1.0 + 0.45 * (1 - (r / (radius * 0.85)) ** 2)) * u
        k = bpy.data.objects.new(f"bk{i}", popcorn_mesh(f"bk{i}", i, mats[i % 2], 1))
        bpy.context.scene.collection.objects.link(k)
        s = rnd.uniform(0.32, 0.42) * u
        k.scale = (s, s, s)
        k.rotation_euler = (rnd.uniform(0, 6.28), rnd.uniform(0, 6.28), rnd.uniform(0, 6.28))
        k.location = (loc[0] + math.cos(a) * r, loc[1] + math.sin(a) * r, loc[2] + top - rnd.uniform(0, 0.3) * u)
        ks.append(k)
    return b, ks


def make_headphones(parent):
    """Over-ear headphones sized to the pigeon head (model-local units: head centre ~(0,-0.021,0.075)).
    A padded headband ARC (top half only) ending in sliders, and two ear-cups: dark shell + pink cushion."""
    import bmesh
    m = bs.mat("hp_band", (0.08, 0.08, 0.1), 0.3, 0.2)
    pad = bs.mat("hp_pad", (0.95, 0.15, 0.6), 0.45)
    shell = bs.mat("hp_shell", (0.12, 0.12, 0.14), 0.25, 0.3)
    cy, cz = -0.0205, 0.0745
    R_ = 0.0114
    parts = []
    bpy.ops.mesh.primitive_torus_add(major_radius=R_, minor_radius=0.0015, major_segments=64, minor_segments=12)
    band = bpy.context.object
    band.name = "hp_band"
    bm = bmesh.new()
    bm.from_mesh(band.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.y < -0.0006], context="VERTS")   # keep the top arc
    bm.to_mesh(band.data)
    bm.free()
    bs._finish(band, m)
    band.parent = parent
    band.location = (0, cy, cz)
    band.rotation_euler = (math.radians(90), 0, 0)   # arch over the head, ear to ear
    parts.append(band)
    # pink padding strip along the top of the band
    bpy.ops.mesh.primitive_torus_add(major_radius=R_ - 0.0012, minor_radius=0.0011, major_segments=48, minor_segments=8)
    cush = bpy.context.object
    cush.name = "hp_bandpad"
    bm = bmesh.new()
    bm.from_mesh(cush.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.y < 0.0045], context="VERTS")
    bm.to_mesh(cush.data)
    bm.free()
    bs._finish(cush, pad)
    cush.parent = parent
    cush.location = (0, cy, cz)
    cush.rotation_euler = (math.radians(90), 0, 0)
    parts.append(cush)
    for sx in (-1, 1):
        # slider from the band end down to the cup
        bpy.ops.mesh.primitive_cube_add(size=1)
        sl = bpy.context.object
        sl.name = f"hp_slider{sx}"
        sl.scale = (0.0012, 0.0016, 0.0042)
        bs._finish(sl, m)
        sl.parent = parent
        sl.location = (sx * R_, cy, cz - 0.0012)
        parts.append(sl)
        # ear-cup: dark rounded shell with a pink cushion facing inward
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.0054, depth=0.0030)
        c = bpy.context.object
        c.name = f"hp_cup{sx}"
        bs._finish(c, shell)
        bev = c.modifiers.new("bev", "BEVEL")
        bev.width = 0.0009
        bev.segments = 3
        c.parent = parent
        c.location = (sx * (R_ + 0.0004), cy, cz - 0.0048)
        c.rotation_euler = (0, math.radians(90), 0)
        parts.append(c)
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.0046, depth=0.0020)
        cu = bpy.context.object
        cu.name = f"hp_cushion{sx}"
        bs._finish(cu, pad)
        bev = cu.modifiers.new("bev", "BEVEL")
        bev.width = 0.0008
        bev.segments = 3
        cu.parent = parent
        cu.location = (sx * (R_ - 0.0019), cy, cz - 0.0048)
        cu.rotation_euler = (0, math.radians(90), 0)
        parts.append(cu)
    return parts


make_headphones_on = make_headphones


def rig_microwave():
    """Hinge the microwave door; returns (hinge, glass_emission_socket)."""
    door = bpy.data.objects["mw_door"]
    h = bs.empty("mw_hinge", (-3.7, 2.67, 4.15))
    bpy.context.view_layer.update()
    mw = door.matrix_world.copy()
    door.parent = h
    door.matrix_parent_inverse = Matrix.Identity(4)
    door.matrix_world = mw
    # dark cavity behind the door so the open microwave has an inside
    cav_m = bs.mat("mw_cavity", (0.05, 0.05, 0.06), 0.4)
    cb = cav_m.node_tree.nodes["Principled BSDF"]
    cb.inputs["Emission Color"].default_value = (1.0, 0.85, 0.5, 1)
    cb.inputs["Emission Strength"].default_value = 0.0
    bs.box("mw_cavity", (1.9, 0.03, 1.5), (-2.75, 2.685, 4.15), cav_m, 0.0)
    plate = bs.mat("mw_plate", (0.8, 0.85, 0.9), 0.2)
    bs.box("mw_plate", (1.5, 0.7, 0.05), (-2.75, 2.45, 3.45), plate, 0.02)
    glass = bpy.data.materials["mw_glass"].node_tree.nodes["Principled BSDF"]
    glass.inputs["Emission Color"].default_value = (1.0, 0.82, 0.45, 1)
    glass.inputs["Emission Strength"].default_value = 0.0
    return h, glass.inputs["Emission Strength"], cb.inputs["Emission Strength"]


def fix_rotation_keys(arm, max_step_deg=10.0, linear_bones=("Arm_", "ForeArm_", "Hand_")):
    """Make every pose-bone quaternion curve well-behaved: consistent sign in time order (no flips that make a
    limb spin the long way) and extra keys along the shortest rotation path wherever two keys are far apart."""
    from mathutils import Quaternion
    act = arm.animation_data.action
    curves = {}
    for fc in bs.fcurves(act):
        if fc.data_path.endswith(".rotation_quaternion"):
            curves.setdefault(fc.data_path.split('"')[1], {})[fc.array_index] = fc
    fixed = 0
    for name, d in curves.items():
        if len(d) < 4:
            continue
        vals = {}
        for idx in range(4):
            for kp in d[idx].keyframe_points:
                vals.setdefault(int(round(kp.co[0])), [0.0] * 4)[idx] = kp.co[1]
        seq, prev = [], None
        for f in sorted(vals):
            q = Quaternion(vals[f])
            q.normalize()
            if prev is not None and q.dot(prev) < 0:
                q = Quaternion((-q.w, -q.x, -q.y, -q.z))
                fixed += 1
            seq.append((f, q))
            prev = q
        res = {seq[0][0]: seq[0][1]}
        for (fa, qa), (fb, qb) in zip(seq, seq[1:]):
            ang = math.degrees(2 * math.acos(min(1.0, abs(qa.dot(qb)))))
            n = min(int(math.ceil(ang / max_step_deg)) - 1, fb - fa - 1)
            for i in range(1, n + 1):
                u = i / (n + 1)
                res[int(round(fa + (fb - fa) * u))] = qa.slerp(qb, u)
            res[fb] = qb
        lin = any(k in name for k in linear_bones)
        for idx in range(4):
            fc = d[idx]
            fc.keyframe_points.clear()
            for f in sorted(res):
                q = res[f]
                kp = fc.keyframe_points.insert(f, (q.w, q.x, q.y, q.z)[idx], options={"FAST"})
                kp.interpolation = "LINEAR" if lin else "BEZIER"
            fc.update()
    return fixed


def limit_arm_speed(arm, max_deg=7.0, iters=200, bones=("Arm_", "ForeArm_", "Hand_"), skip=()):
    """Safety net: resample the arm bones every frame and diffuse any step faster than max_deg per frame into its
    neighbours (a spike becomes a short smooth sweep instead of a snap). `skip` = (frame_a, frame_b) ranges left
    untouched where the hand must track something tightly."""
    from mathutils import Quaternion
    act = arm.animation_data.action
    curves = {}
    for fc in bs.fcurves(act):
        if fc.data_path.endswith(".rotation_quaternion"):
            nm = fc.data_path.split('"')[1]
            if any(k in nm for k in bones) and "Index" not in nm:
                curves.setdefault(nm, {})[fc.array_index] = fc
    total = 0
    for nm, d in curves.items():
        if len(d) < 4:
            continue
        f0 = int(min(kp.co[0] for kp in d[0].keyframe_points))
        f1 = int(max(kp.co[0] for kp in d[0].keyframe_points))
        qs, prev = [], None
        for f in range(f0, f1 + 1):
            q = Quaternion([d[i].evaluate(f) for i in range(4)])
            q.normalize()
            if prev is not None and q.dot(prev) < 0:
                q = Quaternion((-q.w, -q.x, -q.y, -q.z))
            qs.append(q)
            prev = q

        def step(i):
            return math.degrees(2 * math.acos(min(1.0, abs(qs[i].dot(qs[i + 1])))))

        for _ in range(iters):
            worst = [i for i in range(len(qs) - 1) if step(i) > max_deg]
            if not worst:
                break
            new = list(qs)
            for i in worst:
                for j in (i, i + 1):
                    if 0 < j < len(qs) - 1 and not any(a <= f0 + j <= b for a, b in skip):
                        new[j] = qs[j - 1].slerp(qs[j + 1], 0.5)
            qs = new
            total += 1
        for idx in range(4):
            fc = d[idx]
            fc.keyframe_points.clear()
            for k, f in enumerate(range(f0, f1 + 1)):
                kp = fc.keyframe_points.insert(f, (qs[k].w, qs[k].x, qs[k].y, qs[k].z)[idx], options={"FAST"})
                kp.interpolation = "LINEAR"
            fc.update()
    return total
