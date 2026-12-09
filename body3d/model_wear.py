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
    python body3d/model_wear.py --two-buns NAME            # the bun hair with two round buns high on the sides instead of its own
    python body3d/model_wear.py --tight KIND NAME LOW HIGH [WIDE] # make a skin-tight garment from the model itself (shares of her height)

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


def colours(build):
    """{kind: (b, g, r)} of the colours a build gives what its model wears ({'colours': {'hair': '#50392b', ...}}): her
    own hair colour and the colours of her clothes, so the model picture shows them. The kinds it does not name keep
    the model's plain tints. Gemini avatar_001 v118, 2026-12-03: the model's hair was drawn dark grey and the front
    photo made from that picture came out with greyer, darker hair than hers"""
    out = {}
    for k, v in ((build or {}).get('colours') or {}).items():
        v = str(v).lstrip('#')
        if k in KINDS and len(v) == 6:
            try:
                out[k] = (int(v[4:6], 16), int(v[2:4], 16), int(v[0:2], 16))
            except ValueError:
                pass
    return out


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


BUN_FROM = 25.0                                        # mm: hair this far from the body is the bun (or what stands off)


def fitted(build):
    """how a build's hair is made to lie on her photos ({'scale', 'shift_mm', 'bun_mm', 'bun_scale'}), or None"""
    f = (build or {}).get('hair_fit')
    return dict(f) if isinstance(f, dict) and f else None


def adjust(v, V, fit):
    """the model's hair made to lie on her photos' (the person, decision 20: the model's hair to her photos'). Gemini
    avatar_001 v144: her head with its hair was 7 % wider than the model's, and her bun low against the back of the head
    where the model's stood up and off it. The whole hair is scaled about the middle of the head under it and moved
    (scale, shift_mm); the part farther than BUN_FROM from the body, the bun, is scaled about its own middle and moved
    (bun_scale, bun_mm); with hold_mm [a, b] the scale and the move fade in from a to b mm above the hair's lowest
    point. v: the hair laid on the model, V: the model (both the pipeline's frame, metres)"""
    if not fit:
        return v
    from scipy.spatial import cKDTree
    v, V = np.asarray(v, float), np.asarray(V, float)
    under = V[V[:, 1] >= v[:, 1].min()]
    c = under.mean(0) if len(under) else v.mean(0)
    out = (v - c) * (np.asarray(fit.get('scale', 1.0), float) * np.ones(3)) + c + np.asarray(fit.get('shift_mm', (0, 0, 0)), float) / 1000
    hold = fit.get('hold_mm')
    if hold:
        # the hair low on the head (the nape, behind the ears) stays on the skin: no scale or shift up to hold[0] mm
        # above the hair's lowest point, all of it from hold[1] up (v144: scaled 10 % the hair's lower edge stood off
        # the neck and a dark band showed behind the ears)
        lo_, hi_ = float(hold[0]) / 1000, max(float(hold[1]), float(hold[0]) + 1) / 1000
        w = np.clip((v[:, 1] - v[:, 1].min() - lo_) / (hi_ - lo_), 0, 1)[:, None]
        out = v + (out - v) * w
    d = cKDTree(V).query(v)[0]
    bun = d > float(fit.get('bun_from_mm', BUN_FROM)) / 1000
    soft = fit.get('bun_soft_mm')
    turn = float(fit.get('bun_turn_deg', 0.0))
    if turn:
        # the bun carried down the back of her head (turned about the head's left-right axis through the middle of
        # the head under the hair), its root sliding over the scalp with it. Moved straight down, the part of the bun
        # nearer the scalp than BUN_FROM stayed where it was and the bun was drawn out into a hanging tail (Gemini
        # avatar_001, decision 22 B: 50 mm down, its side views a long lump where the photos have a round bun)
        # only the bun and what is within 2 cm of it turns (the hair over the crown turned too and opened a seam on top);
        # the layer lying on the scalp under it stays, so no bare patch is left where the bun was
        core = v[bun] if bun.any() else v[d >= np.percentile(d, 90)]
        w = np.clip(1 - cKDTree(core).query(v)[0] / 0.02, 0, 1) * np.clip((d - 0.004) / 0.006, 0, 1)
        a = np.radians(turn) * w; ca, sa = np.cos(a), np.sin(a)
        y, z = out[:, 1] - c[1], out[:, 2] - c[2]
        out = out.copy()
        out[:, 1], out[:, 2] = c[1] + ca * y + sa * z, c[2] - sa * y + ca * z
    if bun.any():
        b = out[bun].mean(0)
        depth = float(fit.get('bun_depth', 1.0))
        if depth != 1.0:
            # the bun thickened away from the head: this hair's bun is a flat ring, round from behind and a flap from the
            # side, where her photos have a ball (Gemini avatar_001 v163). Along the line from the middle of the head
            # to the bun, the bun is made `depth` times as deep about its own middle
            ax = (b - c) / max(np.linalg.norm(b - c), 1e-9); q = out[bun] - b; along = q @ ax
            moved = out.copy(); moved[bun] = b + q + np.outer(along * (depth - 1.0), ax)
        else:
            moved = out.copy()
        moved[bun] = (moved[bun] - b) * float(fit.get('bun_scale', 1.0)) + b + np.asarray(fit.get('bun_mm', (0, 0, 0)), float) / 1000
        if soft:
            # the bun's change faded in from soft[0] to soft[1] mm off the skin, all of it beyond: cut at BUN_FROM, the
            # hair nearer the skin stayed where it was while the bun moved, and its edge tore off into a hanging tail on
            # the side views (ChatGPT avatar_001 v173: bun_mm 13.5 mm down)
            lo_, hi_ = float(soft[0]) / 1000, max(float(soft[1]), float(soft[0]) + 1) / 1000
            if depth != 1.0:
                q_ = out - b; moved_all = b + q_ + np.outer((q_ @ ax) * (depth - 1.0), ax)
            else:
                moved_all = out.copy()
            moved_all = (moved_all - b) * float(fit.get('bun_scale', 1.0)) + b + np.asarray(fit.get('bun_mm', (0, 0, 0)), float) / 1000
            # only the bun and the hair within 2 cm of it: farther out, the crown's outer layer is as far off the skin,
            # and pulled with the bun it stood up in spikes
            w = (np.clip((d - lo_) / (hi_ - lo_), 0, 1) * np.clip(1 - cKDTree(out[bun]).query(out)[0] / (float(fit.get('bun_near_mm', 20)) / 1000), 0, 1))[:, None]
            return out + (moved_all - out) * w
        return moved
    return out


def on(kind, name, V, fit=None):
    """an asset of the repository laid on a model: (vertices (n, 3), faces (m, 3)); see lay. fit: the hair's adjust"""
    h = load(kind, name)
    v = lay(h, V)
    return (adjust(v, V, fit) if kind == 'hair' and fit else v), h['faces']


def install(kind, name, source):
    """copy an asset of a MakeHuman data folder into the repository (the fitting and the mesh; not its textures)"""
    import shutil
    h = read(source); out = os.path.join(FOLDER, kind, name); os.makedirs(out, exist_ok=True)
    shutil.copy(os.path.join(source, h['mhclo']), os.path.join(out, name + '.mhclo')); shutil.copy(os.path.join(source, h['obj']), os.path.join(out, h['obj']))
    rec = dict(kind=kind, name=name, author=h['head'].get('author', ''), license=h['head'].get('license', ''), source='MakeHuman Community asset packs (static.makehumancommunity.org/assets/assetpacks.html)')
    json.dump(rec, open(os.path.join(out, 'asset.build'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return rec


def tight(kind, name, low, high, lift=0.003, template=None, wide=None):
    """a skin-tight garment made from the model itself: the skin of the body between two heights (shares of her
    height from the floor), lifted `lift` m off it. The person, 2026-12-03: 「瑜伽緊身褲」; the nearest garment among
    MakeHuman's was a straight-legged trouser, and leggings are the shape of the legs. Written as an asset like any
    other (each vertex is vertices of the base mesh, weights and an offset), so it follows every build and every
    fitted template, and it lists the skin under it to hide.
    The two ends are cut level through the triangles they cross: taken as whole triangles, the waistband and the hems
    followed the mesh's own edges, a step of 2 cm at the middle of her waist that the guides drew as her waistband"""
    d = np.load(template or os.path.join(HERE, 'data', 'mh_template.npz')); p = d['posed'].astype(float)
    V = np.c_[p[:, 0], p[:, 2], -p[:, 1]]; f4, n4 = d['faces'], d['nfv']
    F = np.vstack([f4[n4 == 3][:, :3], f4[n4 == 4][:, [0, 1, 2]], f4[n4 == 4][:, [0, 2, 3]]]); F = F[d['body'][F].all(1)]
    body = np.unique(F); floor = V[body, 1].min(); h = np.ptp(V[body, 1]); y = (V[:, 1] - floor) / h
    if wide:                                             # sleeves end this far from her middle (a share of her height)
        x = np.abs(V[:, 0]) / h; y = np.where((x > 0.12) & (y > 0.6), np.maximum(y, high + x - wide), y)
    # the body's own normals, outward (the garment is lifted along them)
    tri = V[F]; fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); bn = np.zeros((len(V), 3))
    for k in range(3):
        np.add.at(bn, F[:, k], fn)
    bn /= np.maximum(np.linalg.norm(bn, axis=1, keepdims=True), 1e-12)
    leg = body[(y[body] > 0.15) & (y[body] < 0.40)]      # a leg is a tube about its own axis: its normals point away from that axis
    axis = np.where(V[leg, 0] > 0, 1.0, -1.0) * np.abs(V[leg, 0]).mean()
    if (np.einsum('ij,ij->i', bn[leg][:, [0, 2]], np.c_[V[leg, 0] - axis, V[leg, 2] - V[leg, 2].mean()]) > 0).mean() < 0.5:
        bn = -bn
    verts, key = [], {}                                  # (three base vertices, three weights)
    def vert(a, b=None, t=0.0):
        k_ = (a,) if b is None else (min(a, b), max(a, b), round(float(t if a < b else 1 - t), 6))
        if k_ not in key:
            key[k_] = len(verts); verts.append(((a, a, a), (1.0, 0.0, 0.0)) if b is None else ((a, b, b), (1.0 - t, t, 0.0)))
        return key[k_]
    def clip(poly, level, keep_above):
        out = []
        for i in range(len(poly)):
            (a, ya), (b, yb) = poly[i], poly[(i + 1) % len(poly)]
            ina, inb = (ya >= level) == keep_above or ya == level, (yb >= level) == keep_above or yb == level
            if ina:
                out.append((a, ya))
            if ina != inb:
                t = (level - ya) / (yb - ya); out.append(((a, b, t), level))
        return out
    G = []
    for f in F:
        poly = [(int(v), float(y[v])) for v in f]
        if all(low <= yy <= high for _, yy in poly):
            ids = [vert(v) for v, _ in poly]
        elif all(yy < low for _, yy in poly) or all(yy > high for _, yy in poly):
            continue
        else:
            poly = clip(clip(poly, low, True), high, False)
            if len(poly) < 3:
                continue
            ids = []
            for v, _ in poly:
                if isinstance(v, tuple):
                    (pa, pb, t) = v
                    # an end of an edge may itself be a cut point of the first cut: its base vertices are those two
                    if isinstance(pa, tuple) or isinstance(pb, tuple):
                        ids = []; break
                    ids.append(vert(pa, pb, t))
                else:
                    ids.append(vert(v))
            if len(ids) < 3:
                continue
        G += [[ids[0], ids[i], ids[i + 1]] for i in range(1, len(ids) - 1)]
    G = np.array([g for g in G if len(set(g)) == 3], np.int64)
    if len(G) < 50:
        raise ValueError('nothing of the body lies between these heights')
    ref = np.array([r for r, _ in verts], np.int64); w = np.array([x for _, x in verts])
    P = (w[:, :, None] * V[ref]).sum(1); N = (w[:, :, None] * bn[ref]).sum(1); N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    # the scale lines make one unit of offset one metre on this model; on a larger model the lift grows with it
    far = lambda k: (int(body[np.argmin(V[body, k])]), int(body[np.argmax(V[body, k])]))
    scale = {k: far(i) + (float(np.ptp(V[body, i])),) for i, k in enumerate('xyz')}
    # the skin to hide: the vertices all of whose triangles are whole inside the garment (the skin ends under the cloth)
    whole = np.zeros(len(V), bool); whole[body] = (y[body] >= low) & (y[body] <= high)
    part = np.zeros(len(V), bool); part[np.unique(F[~whole[F].all(1)])] = True
    hide = np.flatnonzero(whole & ~part)
    out = os.path.join(FOLDER, kind, name); os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, name + '.mhclo'), 'w', encoding='utf-8') as f:
        f.write(f'# made by body3d/model_wear.py tight: the skin of the MakeHuman base mesh between {low:g} and {high:g} of her height, lifted {1000 * lift:g} mm\n')
        f.write('# author Avatar project (from the MakeHuman base mesh)\n# license CC0\n')
        f.write(f'basemesh hm08\nname {name}\nobj_file {name}.obj\n')
        for k in 'xyz':
            f.write(f'{k}_scale {scale[k][0]} {scale[k][1]} {scale[k][2]:.6f}\n')
        f.write('verts 0\n')
        for r, ww, n_ in zip(ref, w, N):
            o = n_ * lift
            f.write(f'{r[0]} {r[1]} {r[2]} {ww[0]:.5f} {ww[1]:.5f} {ww[2]:.5f} {o[0]:.6f} {o[1]:.6f} {o[2]:.6f}\n')
        f.write('delete_verts\n')
        for i in range(0, len(hide), 16):
            f.write(' '.join(str(int(v)) for v in hide[i:i + 16]) + '\n')
    with open(os.path.join(out, name + '.obj'), 'w', encoding='utf-8') as f:
        f.write('# made by body3d/model_wear.py tight\n')
        for q in P + N * lift:
            f.write(f'v {q[0]:.4f} {q[1]:.4f} {q[2]:.4f}\n')
        for t in G + 1:
            f.write(f'f {t[0]} {t[1]} {t[2]}\n')
    rec = dict(kind=kind, name=name, author='Avatar project (from the MakeHuman base mesh)', license='CC0', source=f'body3d/model_wear.py --tight {kind} {name} {low:g} {high:g}')
    json.dump(rec, open(os.path.join(out, 'asset.build'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    _ASSETS.pop((kind, name), None)
    return rec


def two_buns(name, radius=0.040, out=0.078, down=0.022, back=0.035, source='rehmanpolanski_hair_bun_brown'):
    """the bun hair without its bun, and a round bun high on each side of the head (metres on the template: how far out, under the top
    of the head, behind its middle). ChatGPT avatar_002, 2026-12-09: no hair of MakeHuman's has two"""
    from scipy.spatial import cKDTree
    src = os.path.join(FOLDER, 'hair', source); h = read(src, source + '.mhclo')
    d = np.load(os.path.join(HERE, 'data', 'mh_template.npz')); p = d['posed'].astype(float); V = np.c_[p[:, 0], p[:, 2], -p[:, 1]]
    body = np.flatnonzero(d['body']); v = lay(h, V); far = cKDTree(V[body]).query(v)[0] > .022; keep = h['faces'][~far[h['faces']].any(1)]
    s = np.array([abs(V[h['scale'][k][0], i] - V[h['scale'][k][1], i]) / h['scale'][k][2] for i, k in enumerate('xyz')])
    tall = np.ptp(V[body, 1]); k = tall / 1.65; top = V[body, 1].max(); head = V[body][V[body, 1] > top - .10 * k]; mid = (head[:, 2].min() + head[:, 2].max()) / 2
    a, b = np.linspace(0, np.pi, 15), np.arange(24) * np.pi / 12
    ball = np.array([[np.sin(x) * np.cos(y), np.cos(x), np.sin(x) * np.sin(y)] for x in a for y in b])
    quad = [(i * 24 + j, i * 24 + (j + 1) % 24, (i + 1) * 24 + (j + 1) % 24, (i + 1) * 24 + j) for i in range(14) for j in range(24)]
    tri = np.array([t for q0, q1, q2, q3 in quad for t in ((q0, q1, q2), (q0, q2, q3))])
    rows, faces, n = [], [keep], len(v); pts = [v]
    for side in (1, -1):
        c = np.array([side * out * k, top - down * k, mid - back * k]); r = int(body[np.argmin(((V[body] - c) ** 2).sum(1))]); q = c + ball * radius * k
        rows += [(r, (x - V[r]) / s) for x in q]; faces.append(tri + n); n += len(q); pts.append(q)
    P, G = np.vstack(pts), np.vstack(faces); to = os.path.join(FOLDER, 'hair', name); os.makedirs(to, exist_ok=True)
    lines, put, seen = [], False, False
    for l in open(os.path.join(src, source + '.mhclo'), encoding='utf-8', errors='replace'):
        t = l.split()
        if t[:1] == ['obj_file']: l = f'obj_file {name}.obj\n'
        if t[:1] == ['verts']: seen = True
        elif seen and not put and t and len(t) not in (1, 9):
            put = True; lines += [f'{r} {r} {r} 1 0 0 {o[0]:.5f} {o[1]:.5f} {o[2]:.5f}\n' for r, o in rows]
        lines.append(l)
    if not put: lines += [f'{r} {r} {r} 1 0 0 {o[0]:.5f} {o[1]:.5f} {o[2]:.5f}\n' for r, o in rows]
    open(os.path.join(to, name + '.mhclo'), 'w', encoding='utf-8').writelines(lines)
    with open(os.path.join(to, name + '.obj'), 'w') as f:
        f.writelines(f'v {x[0]:.4f} {x[1]:.4f} {x[2]:.4f}\n' for x in P); f.writelines(f'f {t[0]} {t[1]} {t[2]}\n' for t in G + 1)
    rec = dict(json.load(open(os.path.join(src, 'asset.build'), encoding='utf-8')), name=name); rec['source'] = f"{rec.get('source', '')}; changed by body3d/model_wear.py --two-buns {name}"
    json.dump(rec, open(os.path.join(to, 'asset.build'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1); _ASSETS.pop(('hair', name), None)
    return rec


if __name__ == '__main__':
    if len(sys.argv) in (6, 7) and sys.argv[1] == '--tight':
        print(json.dumps(tight(sys.argv[2], sys.argv[3], float(sys.argv[4]), float(sys.argv[5]), wide=float(sys.argv[6]) if len(sys.argv) == 7 else None), ensure_ascii=False))
    elif len(sys.argv) == 3 and sys.argv[1] == '--two-buns':
        print(json.dumps(two_buns(sys.argv[2]), ensure_ascii=False))
    elif len(sys.argv) == 4:
        print(json.dumps(install(sys.argv[1], sys.argv[2], sys.argv[3]), ensure_ascii=False))
    else:
        for k in KINDS:
            for n in names(k):
                h = load(k, n); print(k, n, len(h['ref']), 'vertices', len(h['faces']), 'triangles', h['record'])
