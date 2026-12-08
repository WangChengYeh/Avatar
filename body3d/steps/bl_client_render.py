"""Blender: render the finished GLB with the spec cameras of the input photos, for the client report.
    blender -b --python bl_client_render.py -- MODEL.glb OUT_DIR [SIZE [TOP BOTTOM]]
TOP BOTTOM: the rows of the figure's top and feet in the front photo (of SIZE). Given, the full-body views use the
photos' own scale and place (the photos are drawn on the model picture, which can be a few % larger than the spec
frame); without them the spec frame. The person, 2026-12-06, on the comparison sheets: 「ChatGPT 還有一堆大小不一樣的問題」
Writes OUT_DIR/main_{000..315}.png (full body, level ring) and head_{000..315}.png (head close-ups).
Spec cameras (docs/Workflow-and-Validation.md, check_turnaround.py section 10d / 10e): orthographic; full-body views
1.95 m wide (scaled by the model height / 1.65 m), aimed at the body centre (half the height); head close-ups 4x
zoom, aimed half a head below the head top (12.8 cm at 1.65 m). Phi: camera toward her left = +. Flat shading with the
texture colours (Standard view transform, white background), so the render compares with the photos directly."""
import math
import os
import sys

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
glb, out = args[0], args[1]
size = int(args[2]) if len(args) > 2 else 1024
rows = (float(args[3]), float(args[4])) if len(args) > 4 else None
SPEC_HEIGHT, BODY_FRAME, HEAD_ZOOM, HEAD_DROP = 1.65, 1.95, 4.0, 0.128

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
# the importer adds an Icosphere as the bone display shape: not part of the model
shapes = {pb.custom_shape for o in bpy.context.scene.objects if o.type == 'ARMATURE' for pb in o.pose.bones if pb.custom_shape}
for o in shapes:
    o.hide_render = True
meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o not in shapes]
for o in meshes:                                    # Workbench draws the see-through eyelashes as solid black cards
    cards = [i for i, m in enumerate(o.data.materials) if m and m.name.startswith('Lashes')]
    if cards:
        import bmesh
        bm = bmesh.new(); bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in cards], context='FACES'); bm.to_mesh(o.data); bm.free()
dg = bpy.context.evaluated_depsgraph_get()          # deformed vertices: a skinned mesh's bound_box is not reliable
pts = [ev.matrix_world @ v.co for o in meshes for ev in [o.evaluated_get(dg)] for v in ev.to_mesh().vertices]
zs = [p.z for p in pts]
z0, z1 = min(zs), max(zs)


def middle(ps):
    """the middle of the box around these points, across the floor: the photos are drawn on the model picture, which
    puts the box's middle (not the origin) on the turning axis; the side views showed it 4 cm off"""
    xs, ys = [p.x for p in ps], [p.y for p in ps]
    return Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, 0))
k = (z1 - z0) / SPEC_HEIGHT

sc = bpy.context.scene
sc.render.engine = 'BLENDER_WORKBENCH'
sc.display.shading.light = 'FLAT'
sc.display.shading.color_type = 'TEXTURE'
sc.view_settings.view_transform = 'Standard'
sc.world = bpy.data.worlds.new('white')
sc.world.color = (1, 1, 1)
sc.render.resolution_x = sc.render.resolution_y = size
sc.render.image_settings.file_format = 'PNG'
cam = bpy.data.cameras.new('spec')
cam.type = 'ORTHO'
co = bpy.data.objects.new('spec', cam)
sc.collection.objects.link(co)
sc.camera = co
os.makedirs(out, exist_ok=True)
main = (BODY_FRAME * k, (z0 + z1) / 2)
if rows and rows[1] - rows[0] > size / 4:
    ppm = (rows[1] - rows[0]) / (z1 - z0)                 # pixels per metre in the photos
    main = (size / ppm, z0 + (rows[1] - size / 2) / ppm)   # feet on the photo's feet row
head_mid = middle(pts) if rows else Vector((0, 0, 0))
views = [('main',) + main + ((middle(pts) if rows else Vector((0, 0, 0))),),
         ('head', main[0] / HEAD_ZOOM, z1 - HEAD_DROP * k, head_mid)]
for kind, width, cz, mid in views:
    cam.ortho_scale = width
    for phi in range(0, 360, 45):
        a = math.radians(phi)
        d = Vector((math.sin(a), -math.cos(a), 0))        # glTF +Z (her front) is Blender -Y; +phi toward her left (+X)
        co.location = mid + Vector((0, 0, cz)) + d * 5
        co.rotation_euler = (math.pi / 2, 0, a)
        cam.clip_end = 20
        sc.render.filepath = os.path.join(out, f'{kind}_{phi:03d}.png')
        bpy.ops.render.render(write_still=True)
print('bl_client_render: model height %.3f m, %d views' % (z1 - z0, 16))
