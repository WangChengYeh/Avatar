"""Blender: the pictures compare.py asks for.   blender -b --python bl_compare.py -- JOBS.json
JOBS.json: {"size": px, "lit": bool, "views": [{"glb", "out", "centre": [x, y, z], "axes": [right, up, toward the camera], "half": metres}]}, in
the GLB's own axes. Orthographic, see-through behind. EEVEE, not Workbench: it draws the see-through eyelashes"""
import json
import sys

import bpy
from mathutils import Matrix, Vector

job = json.load(open(sys.argv[sys.argv.index('--') + 1], encoding='utf-8'))
to = lambda p: Vector((p[0], -p[2], p[1]))                       # glTF's axes -> Blender's
loaded = None
for v in job['views']:
    if v['glb'] != loaded:
        bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=v['glb']); loaded = v['glb']
        sc = bpy.context.scene; sc.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in {e.identifier for e in sc.render.bl_rna.properties['engine'].enum_items} else 'BLENDER_EEVEE_NEXT'
        sc.view_settings.view_transform = 'Standard'; sc.render.film_transparent = True
        sc.render.resolution_x = sc.render.resolution_y = job['size']; sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'
        for o in sc.objects:                                     # the importer's bone shape is not part of the model
            if o.type == 'ARMATURE':
                for b in o.pose.bones:
                    if b.custom_shape: b.custom_shape.hide_render = True
        if job.get('lit'):                                       # one lamp from her upper left front, a soft fill: the same for every result
            sc.world = bpy.data.worlds.new('fill'); sc.world.color = (.35, .35, .35)
            sun = bpy.data.lights.new('key', 'SUN'); sun.energy = 2.2; sun.angle = .15; so = bpy.data.objects.new('key', sun); sc.collection.objects.link(so)
            so.rotation_euler = Vector((.5, -.7, .75)).to_track_quat('Z', 'Y').to_euler()
        cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.clip_end = 20; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
    r, u, f = (to(a) for a in v['axes']); cam.ortho_scale = 2 * v['half']
    m = Matrix((r, u, f)).transposed().to_4x4(); m.translation = to(v['centre']) + 5 * f; co.matrix_world = m
    sc.render.filepath = v['out']; bpy.ops.render.render(write_still=True)
