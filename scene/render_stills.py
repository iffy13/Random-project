"""Render approval stills.  python3 scene/render_stills.py [char|hook] [outdir]"""
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_scene as bs

which = sys.argv[1] if len(sys.argv) > 1 else "char"
out = sys.argv[2] if len(sys.argv) > 2 else "/tmp"
t0 = time.time()

bs.reset()
sc = bs.setup_render(540, 960, samples=48)
bs.setup_world_and_lights()
bs.build_room(table=(which != "char"))

if which == "char":
    hero = bs.build_hero_glb()
    hero.location = (0, -1.0, 0)
    hero.rotation_euler = (0, 0, math.radians(-25))  # 3/4 turn like the reference
    pig = bs.build_pigeon_fbx(with_kernel=False)
    pig.location = (1.9, -4.2, 0)
    pig.rotation_euler = (0, 0, math.radians(20))
    bs.add_camera((0.4, -12.0, 4.4), (0.2, -1.5, 2.9), lens=42)
else:  # hook frame: pigeon close with kernel, hero screaming behind it
    hero = bs.build_hero_glb()
    bs.set_face(hero, 1.0)
    hero.location = (1.2, 2.0, 0)
    hero.rotation_euler = (0, 0, math.radians(8))
    pig = bs.build_pigeon_fbx(with_kernel=True)
    pig.location = (0.1, -3.6, 2.52)
    pig.rotation_euler = (0, 0, math.radians(-22))
    bs.add_camera((0.0, -7.0, 4.3), (0.55, -1.0, 3.5), lens=34)

bs.render_still(os.path.join(out, f"still_{which}.png"))
print("done", which, round(time.time() - t0, 1), "s")
