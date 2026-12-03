#!/usr/bin/env python3
"""model_wear.py — what a figure's model wears: MakeHuman assets (a hair, a top, a bottom) laid on the model.

The person, 2026-12-03: 「那個人體模型有辦法加頭髮嗎？」「這整個 flow 改成 AI 生圖的時候、要 align 模型的頭髮」
「改用模型的頭髮」「MakeHuman 擴充裝髮型素材」「把衣服也找到」「所以整個重新做」. The model was bald and bare: the guides
showed a grey head and nothing said where her hair is, so each photo's hair was the image tool's own (Gemini
avatar_001 v114: the bun at the back of her head in two diagonal photos, at her nape in the other two), and her
clothes were found again from pictures. Now the model wears a hair and clothes, and every guide is that one model
seen from its camera.

A MakeHuman asset is a mesh (.obj) and a fitting (.mhclo): each of its vertices is three vertices of the base mesh,
three weights and an offset in units of the model's own size. So it is laid on any model with a few lines of numpy,
with no Blender (the same numbers as the MakeHuman extension gives, to 0.0 mm): the same hair and clothes follow the
build of the figure and the template fitted to its photos.

    python body3d/model_wear.py                            # what is in the repository
    python body3d/model_wear.py KIND NAME FOLDER           # copy an asset of this machine's MakeHuman extension into it

An asset has no sliders: a figure picks each by name ("hair", "top", "bottom" in the build of its model, beside cup,
kg and cm). KIND is one of those three words.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.join(HERE, 'data', 'wear')          # <kind>/<name>/: <name>.mhclo, the .obj it names, asset.build
KINDS = ('hair', 'top', 'bottom')                    # what a model can wear, in the order it is put on
_ASSETS = {}


def names(kind):
    d = os.path.join(FOLDER, kind)
    return sorted(n for n in (os.listdir(d) if os.path.isdir(d) else []) if os.path.isfile(os.path.join(d, n, n + '.mhclo')))


def worn(build):
    """{kind: name} of what a build names ({'hair': ..., 'top': ..., 'bottom': ...}); the kinds it does not name are left out"""
    return {k: str((build or {})[k]) for k in KINDS if (build or {}).get(k)}


def read(folder, mhclo=None):
    """the fitting and the mesh of a MakeHuman asset in a folder (a hair, a garment): {'ref' (n, 3) base-mesh
    vertices, 'w' (n, 3) weights, 'd' (n, 3) offsets, 'scale': {'x' | 'y' | 'z': (vertex, vertex, denominator)},
    'faces' (m, 3), 'head': its comment lines as {key: value} (author, license), 'delete': the vertices of the base
    mesh the asset hides (the body under a garment: MakeHuman takes them away so the skin does not show through),
    'vt' (k, 2) and 'faces_vt' (m, 3): where each corner lies in the asset's texture}"""
    mhclo = mhclo or next(f for f in sorted(os.listdir(folder)) if f.endswith('.mhclo'))
    ref, w, d, scale, obj, on, head, gone, hide = [], [], [], {}, None, False, {}, False, []
    for line in open(os.path.join(folder, mhclo), encoding='utf-8', errors='replace'):
        t = line.split()
        if not t:
            continue
        if t[0].startswith('#'):
            if len(t) > 2:
                head[t[1].rstrip(':').lower()] = ' '.join(t[2:])
            continue
        if t[0] in ('x_scale', 'y_scale', 'z_scale'):
            scale[t[0][0]] = (int(t[1]), int(t[2]), float(t[3]))
        elif t[0] == 'obj_file':
            obj = t[1]
        elif t[0] == 'verts':
            on = True; gone = False
        elif t[0] == 'delete_verts':
            on = False; gone = True
        elif t[0] in ('weights', 'faces', 'obj_data'):  # the sections after the vertices
            on = False; gone = False
        elif gone:
            if not all(v == '-' or v.isdigit() for v in t):
                gone = False
                continue
            i = 0
            while i < len(t):                          # numbers, and runs written "a - b"
                if i + 2 < len(t) and t[i + 1] == '-':
                    hide += range(int(t[i]), int(t[i + 2]) + 1); i += 3
                else:
                    hide.append(int(t[i])); i += 1
        elif on and len(t) == 9:
            try:
                row = [int(v) for v in t[:3]], [float(v) for v in t[3:6]], [float(v) for v in t[6:9]]
            except ValueError:
                continue                               # a setting written between the vertices (material ...)
            ref.append(row[0]); w.append(row[1]); d.append(row[2])
        elif on and len(t) == 1 and t[0].lstrip('-').isdigit():      # a vertex that is a vertex of the base mesh
            ref.append([int(t[0])] * 3); w.append([1.0, 0.0, 0.0]); d.append([0.0, 0.0, 0.0])
    faces, vt, faces_vt = [], [], []
    for line in open(os.path.join(folder, obj), encoding='utf-8', errors='replace'):
        if line.startswith('vt '):
            vt.append([float(v) for v in line.split()[1:3]])
        elif line.startswith('f '):
            c = [p.split('/') for p in line.split()[1:]]; i = [int(p[0]) - 1 for p in c]
            j = [int(p[1]) - 1 if len(p) > 1 and p[1] else 0 for p in c]
            faces += [[i[0], i[k], i[k + 1]] for k in range(1, len(i) - 1)]; faces_vt += [[j[0], j[k], j[k + 1]] for k in range(1, len(j) - 1)]
    h = dict(ref=np.array(ref, np.int64), w=np.array(w), d=np.array(d), scale=scale, faces=np.array(faces, np.int64), head=head, obj=obj, mhclo=mhclo,
             delete=np.unique(np.array(hide, np.int64)), vt=np.array(vt) if vt else np.zeros((1, 2)), faces_vt=np.array(faces_vt, np.int64))
    if len(h['ref']) == 0 or len(h['faces']) == 0 or h['faces'].max() >= len(h['ref']):
        raise ValueError(f'{folder}: the fitting and the mesh do not belong together')
    return h


def load(kind, name):
    """an asset of the repository (read, with 'record': its asset.build)"""
    if (kind, name) in _ASSETS:
        return _ASSETS[kind, name]
    folder = os.path.join(FOLDER, kind, name); h = read(folder, name + '.mhclo')
    rec = os.path.join(folder, 'asset.build')
    h['record'] = json.load(open(rec, encoding='utf-8')) if os.path.exists(rec) else {}
    _ASSETS[kind, name] = h
    return h


def lay(h, V):
    """an asset (read) laid on a model: its vertices (n, 3). V: every vertex of the MakeHuman base mesh, helpers
    included, in MakeHuman's own frame (x to her left, y up, z to her front): the pipeline's frame. The offsets are in
    units of the model (the distance between two of its vertices along each axis); an asset without those is in
    MakeHuman's decimetres"""
    V = np.asarray(V, float)
    s = np.array([abs(V[h['scale'][k][0], i] - V[h['scale'][k][1], i]) / h['scale'][k][2] if k in h['scale'] else 0.1 for i, k in enumerate('xyz')])
    return (h['w'][:, :, None] * V[h['ref']]).sum(1) + h['d'] * s


def on(kind, name, V):
    """an asset of the repository laid on a model: (vertices (n, 3), faces (m, 3)); see lay"""
    h = load(kind, name)
    return lay(h, V), h['faces']


def install(kind, name, source):
    """copy an asset of a MakeHuman data folder into the repository (the fitting and the mesh; not its textures)"""
    import shutil
    h = read(source); out = os.path.join(FOLDER, kind, name); os.makedirs(out, exist_ok=True)
    shutil.copy(os.path.join(source, h['mhclo']), os.path.join(out, name + '.mhclo')); shutil.copy(os.path.join(source, h['obj']), os.path.join(out, h['obj']))
    rec = dict(kind=kind, name=name, author=h['head'].get('author', ''), license=h['head'].get('license', ''), source='MakeHuman Community asset packs (static.makehumancommunity.org/assets/assetpacks.html)')
    json.dump(rec, open(os.path.join(out, 'asset.build'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return rec


if __name__ == '__main__':
    if len(sys.argv) == 4:
        print(json.dumps(install(sys.argv[1], sys.argv[2], sys.argv[3]), ensure_ascii=False))
    else:
        for k in KINDS:
            for n in names(k):
                h = load(k, n); print(k, n, len(h['ref']), 'vertices', len(h['faces']), 'triangles', h['record'])
