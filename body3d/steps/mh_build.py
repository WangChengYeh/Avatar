"""MakeHuman template, step 3 (Blender): make the photo T-pose the rest pose, put the fitted body on the mesh, move
the bones to the joints the moved helpers define (rolls kept), remove the helper geometry, replace the head by the hull's (hull_head.npz, bridged at the neck, skin weights
transferred), drop the 'mixamorig:' prefix, split body / head bake groups and
unwrap them like bl_uv33s.py. Writes uvmesh.npz / uvmesh.blend (the bake33.py inputs) and body_mh.ply.
    blender -b --python mh_build.py -- WORK_DIR"""
import importlib, json, os, sys, bpy
import numpy as np
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mh_common
D = sys.argv[sys.argv.index('--') + 1]
pkg = mh_common.enable_mpfb()
RigService = importlib.import_module(pkg + '.services.rigservice').RigService
ExportService = importlib.import_module(pkg + '.services.exportservice').ExportService
bpy.ops.wm.open_mainfile(filepath=os.path.join(D, 'mh_prep.blend'))   # saved in the photo T-pose
h = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith('Human'))
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
bpy.context.view_layer.objects.active = rig
RigService.apply_pose_as_rest_pose(rig)          # the T-pose becomes the rest pose (bone rolls stay MakeHuman's)
# the fitted T-pose body, helpers included (they define the joints), straight onto the mesh
posed = np.load(os.path.join(D, 'mh_fit.npz'))['posed']
assert len(posed) == len(h.data.vertices)
h.data.vertices.foreach_set('co', posed.ravel()); h.data.update()
# joints from the moved helpers, as MPFB defines them (CUBE: centre of a joint cube, MEAN: mean of vertices);
# each bone keeps its roll (z axis) so animation retargeting sees MakeHuman's bone frames
rigdef = json.load(open(os.path.join(os.path.dirname(importlib.import_module(pkg).__file__),
                                     'data', 'rigs', 'standard', 'rig.mixamo.json')))['bones']
gidx = {g.name: g.index for g in h.vertex_groups}
members = {}
for v in h.data.vertices:
    for g in v.groups:
        if g.weight > 0:
            members.setdefault(g.group, []).append(v.index)
co = np.array([v.co[:] for v in h.data.vertices])
M = np.array(h.matrix_world) @ np.linalg.inv(np.array(rig.matrix_world))


def joint(spec):
    ids = members[gidx[spec['cube_name']]] if spec['strategy'] == 'CUBE' else spec['vertex_indices']
    p = co[ids].mean(0)
    return Vector((M @ np.r_[p, 1.0])[:3])


bpy.ops.object.mode_set(mode='EDIT')
for name, spec in rigdef.items():
    eb = rig.data.edit_bones.get(name)
    if eb is None:
        continue
    z = eb.z_axis.copy()
    eb.head, eb.tail = joint(spec['head']), joint(spec['tail'])
    eb.align_roll(z)
bpy.ops.object.mode_set(mode='OBJECT')
ExportService.bake_modifiers_remove_helpers(h, bake_masks=True, remove_helpers=True)
# --- the head from the hull (mh_fit exported it): cut the template at the neck, put the hull's head on, bridge the
# two cut loops and give the new head the template head's skin weights (nearest surface)
import bmesh
HH = np.load(os.path.join(D, 'hull_head.npz'))
zcut = float(HH['cut'])                                     # pipeline y = Blender z
src = h.copy(); src.data = h.data.copy(); bpy.context.collection.objects.link(src)
bm = bmesh.new(); bm.from_mesh(h.data)
# the template's neck is drawn onto the carved neck below the cut (2.48.0): all the way at the cut, not at all one band
# lower, so the two meet in one outline and the bridge is a strip, not a ledge (see mh_fit: neck_r)
moved = 0
NK = np.load(os.path.join(D, 'hull_neck.npz')) if os.path.exists(os.path.join(D, 'hull_neck.npz')) else None
if NK is not None and np.isfinite(NK['neck_r']).all():
    NY, NR, NC = NK['neck_y'], NK['neck_r'], NK['neck_c']; band = float(NY[-1] - NY[0]); nd = NR.shape[1]
    for v in bm.verts:
        z = v.co.z
        if not (NY[0] < z <= NY[-1] + 0.004):
            continue
        t = min(max((z - NY[0]) / band, 0.0), 1.0); k = min(int(t * (len(NY) - 1)), len(NY) - 2); fk = t * (len(NY) - 1) - k
        c = (1 - fk) * NC[k] + fk * NC[k + 1]
        dx, dz = v.co.x - c[0], -v.co.y - c[1]; r = float(np.hypot(dx, dz))
        if r < 1e-4 or r > 0.13:                           # the shoulders are not the neck
            continue
        a = (np.arctan2(dz, dx) + np.pi) / (2 * np.pi) * nd - 0.5; j = int(np.floor(a)) % nd; fj = a - np.floor(a)
        want = (1 - fk) * ((1 - fj) * NR[k, j] + fj * NR[k, (j + 1) % nd]) + fk * ((1 - fj) * NR[k + 1, j] + fj * NR[k + 1, (j + 1) % nd])
        w = t * t * (3 - 2 * t)
        new_r = r + w * float(np.clip(want - r, -0.03, 0.03))
        v.co.x = c[0] + dx * new_r / r; v.co.y = -(c[1] + dz * new_r / r); moved += 1
print('mh_build: neck drawn onto the carved neck: %d vertices' % moved)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z > zcut], context='VERTS')
nb = len(bm.verts)
newv = [bm.verts.new(Vector(p)) for p in HH['v']]
bm.verts.ensure_lookup_table()
for f in HH['f']:
    try:
        bm.faces.new([newv[i] for i in f])
    except ValueError:
        pass
bm.normal_update()
loop = [e for e in bm.edges if e.is_boundary and all(abs(v.co.z - zcut) < 0.03 for v in e.verts)]
r = bmesh.ops.bridge_loops(bm, edges=loop)
# the neck round the cut made even (ChatGPT avatar_001 Release 0.7: small bumps from the neck to the shoulders): Taubin,
# whole within 3 cm below the cut, nothing above the jaw or on the shoulders
bm.verts.ensure_lookup_table(); bm.verts.index_update()
P_ = np.array([v.co[:] for v in bm.verts]); E_ = np.array([[e.verts[0].index, e.verts[1].index] for e in bm.edges])
ramp_ = lambda v: np.clip(v, 0, 1)
cn_ = HH['v'][HH['v'][:, 2] < zcut + 0.005][:, :2].mean(0); rr_ = np.hypot(P_[:, 0] - cn_[0], P_[:, 1] - cn_[1])
wn_ = ramp_((P_[:, 2] - (zcut - 0.07)) / 0.04) * ramp_((zcut + 0.020 - P_[:, 2]) / 0.010) * ramp_((0.15 - rr_) / 0.03)
deg_ = np.maximum(np.bincount(E_.ravel(), minlength=len(P_)), 1)[:, None]
for k_ in range(60):
    for lam_ in (0.5, -0.52):
        S_ = np.zeros_like(P_); np.add.at(S_, E_[:, 0], P_[E_[:, 1]]); np.add.at(S_, E_[:, 1], P_[E_[:, 0]])
        P_ += lam_ * wn_[:, None] * (S_ / deg_ - P_)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import neck_line
P_ = neck_line.even(P_, zcut, cn_)           # and its outline one curve across the cut
for v, p_ in zip(bm.verts, P_):
    v.co = p_
bm.normal_update()
bm.to_mesh(h.data); bm.free(); h.data.update()
g = h.vertex_groups.new(name='hull_head'); g.add(list(range(nb, nb + len(HH['v']))), 1.0, 'REPLACE')
dt = h.modifiers.new('heads', 'DATA_TRANSFER'); dt.object = src
dt.use_vert_data = True; dt.data_types_verts = {'VGROUP_WEIGHTS'}; dt.vert_mapping = 'POLYINTERP_NEAREST'
dt.layers_vgroup_select_src = 'ALL'; dt.layers_vgroup_select_dst = 'NAME'; dt.vertex_group = 'hull_head'
bpy.context.view_layer.objects.active = h
bpy.ops.object.datalayout_transfer(modifier='heads')
bpy.ops.object.modifier_apply(modifier='heads')
h.vertex_groups.remove(h.vertex_groups['hull_head'])
# every vertex hangs on a bone (2.52.0; the user, 2026-12-02: "各種姿勢都要測試，會不會破圖"). The transfer above
# reached the new head but for its first few thousand vertices (both avatar_001: 3900, the right side of the hair);
# a vertex without any weight is hung by the exporter on a bone of its own that never moves ("neutral_bone"), and when
# the spine bends that part of the hair stays where it was, drawn out a metre long (the forward fold, the side bend,
# the backbend). Whatever has no weight takes the weights of the nearest vertex that has
from mathutils import kdtree
bones_ = {b.name for b in rig.data.bones}; deform_ = {g.index for g in h.vertex_groups if g.name in bones_}
have_ = [v.index for v in h.data.vertices if sum(g.weight for g in v.groups if g.group in deform_) > 1e-4]
bare_ = sorted(set(range(len(h.data.vertices))) - set(have_))
if bare_ and have_:
    tree_ = kdtree.KDTree(len(have_))
    for k_, i_ in enumerate(have_):
        tree_.insert(h.data.vertices[i_].co, k_)
    tree_.balance(); far_ = 0.0
    for i_ in bare_:
        _, k_, d_ = tree_.find(h.data.vertices[i_].co); far_ = max(far_, d_)
        for g in h.data.vertices[have_[k_]].groups:
            if g.group in deform_ and g.weight > 0:
                h.vertex_groups[g.group].add([i_], g.weight, 'REPLACE')
    print('mh_build: %d vertices had no bone and took the weights of the nearest vertex that has (at most %.1f mm away)' % (len(bare_), 1000 * far_))
else:
    print('mh_build: every vertex has a bone (%d bones, %d vertices)' % (len(deform_), len(have_)))
bpy.data.objects.remove(src)
print('mh_build: head from the hull: %d vertices above %.3f m, %d bridge faces' % (len(HH['v']), zcut, len(r.get('faces', []))))
for b in rig.data.bones:
    b.name = b.name.replace('mixamorig:', '')
h.name, rig.name = 'Body', 'Armature'
bpy.context.view_layer.objects.active = h
for o in bpy.context.selected_objects:
    o.select_set(False)
h.select_set(True)
h.modifiers.new('tri', 'TRIANGULATE'); bpy.ops.object.modifier_apply(modifier='tri')
me = h.data
for p in me.polygons:
    p.use_smooth = True
co = np.array([v.co[:] for v in me.vertices])
yneck = co[:, 2].min() + 1.40 * (co[:, 2].max() - co[:, 2].min()) / 1.65    # head + upper neck: own texture
cen = np.zeros(len(me.polygons) * 3); me.polygons.foreach_get('center', cen); cen = cen.reshape(-1, 3)
grp = (cen[:, 2] > yneck).astype(np.int64)
me.materials.clear()
me.materials.append(bpy.data.materials.new('BodyMat')); me.materials.append(bpy.data.materials.new('HeadMat'))
me.polygons.foreach_set('material_index', grp.astype(np.int32)); me.update()
while me.uv_layers:                          # MakeHuman's own layout overlaps front and back: unwrap like bl_uv33s
    me.uv_layers.remove(me.uv_layers[0])
me.uv_layers.new(name='UVMap')
for g in (0, 1):
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='DESELECT')
    h.active_material_index = g; bpy.ops.object.material_slot_select()
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.004, area_weight=0.0)
    bpy.ops.object.mode_set(mode='OBJECT')
nv, nf = len(me.vertices), len(me.polygons)
vn = np.zeros(nv * 3); me.vertices.foreach_get('normal', vn); vn = vn.reshape(-1, 3)
lv = np.zeros(nf * 3, np.int64); me.loops.foreach_get('vertex_index', lv)
uv = np.zeros(nf * 3 * 2); me.uv_layers.active.data.foreach_get('uv', uv)
import uv_alone                                  # no two faces on the same texels (2.66.117)
uv = uv.reshape(-1, 3, 2); t3_ = co[lv.reshape(-1, 3)]
for g in (0, 1):
    f_ = np.flatnonzero(grp == g); uv[f_] = uv_alone.spread(uv[f_], t3_[f_])
me.uv_layers.active.data.foreach_set('uv', uv.astype(np.float32).ravel()); me.update()
gl = lambda a: np.c_[a[:, 0], a[:, 2], -a[:, 1]]
np.savez(os.path.join(D, 'uvmesh.npz'), pos=gl(co), nrm=gl(vn), tri=lv.reshape(-1, 3), uv=uv.reshape(-1, 3, 2), grp=grp)
with open(os.path.join(D, 'body_mh.ply'), 'w') as f:      # ASCII PLY, pipeline frame (for fit_report.py)
    f.write(f'ply\nformat ascii 1.0\nelement vertex {nv}\nproperty float x\nproperty float y\nproperty float z\n'
            f'element face {nf}\nproperty list uchar int vertex_indices\nend_header\n')
    np.savetxt(f, gl(co), fmt='%.6f'); np.savetxt(f, np.c_[np.full(nf, 3), lv.reshape(-1, 3)], fmt='%d')
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(D, 'uvmesh.blend'))
print('mh_build: %d vertices, %d triangles, %d bones, height %.3f m' % (nv, nf, len(rig.data.bones), co[:, 2].max() - co[:, 2].min()))
