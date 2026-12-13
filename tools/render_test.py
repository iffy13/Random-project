import bpy, time, sys
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add()
bpy.ops.object.light_add(type='SUN', location=(3,-3,5))
bpy.ops.object.camera_add(location=(4,-4,3), rotation=(1.1,0,0.8))
bpy.context.scene.camera = bpy.context.object
s = bpy.context.scene
s.render.engine = sys.argv[-1]
s.render.resolution_x, s.render.resolution_y = 540, 960
s.render.filepath = '/tmp/claude-0/s/050506247703/scratchpad/test_%s.png' % sys.argv[-1]
t = time.time()
bpy.ops.render.render(write_still=True)
print('OK', sys.argv[-1], round(time.time()-t,1), 's')
