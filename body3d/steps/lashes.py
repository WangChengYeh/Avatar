"""MakeHuman's eyelashes on the finished GLBs (the person, 2026-12-09: 「缺睫毛」): python lashes.py WORK_DIR GLB [GLB ...]

Eyelashes are cards with a see-through picture: the head is one solid skin (headfuse), which cannot hold them. So they are
added last, a primitive of their own in the body's mesh, hung on the head's bone. They are laid on the model as its hair is
(model_wear), on the model's head as it lies in the finished one (model_head.npz), and the upper
ones' roots are put on her own eyelids' edges"""
import json
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
import model_wear                          # noqa: E402
import verify_glb as vg                    # noqa: E402

NAME, MATERIAL = 'eyelashes01', 'Lashes'
LONG = 0.6                                 # of the asset's own length: hers are short in the photos
DARK = 0.8                                 # how opaque
NEAR = 0.0025                              # m: the skin a lash stands on is looked for this far to each side
OUT = 0.0002                               # m: the root stands this far before the skin
# the upper eyelid's edge, from the corner by the nose outward (MediaPipe)
LIDS = ((362, 398, 384, 385, 386, 387, 388, 466, 263), (133, 173, 157, 158, 159, 160, 161, 246, 33))


def columns(faces):
    """the strips of cards, each (rows, columns) of vertices: a strip is a grid of quads (two triangles each)"""
    quads = [list(dict.fromkeys(np.r_[a, b].tolist())) for a, b in zip(faces[::2], faces[1::2])]; left = set(range(len(quads)))
    out = []
    while left:
        mine, todo = [], [left.pop()]
        while todo:
            q = todo.pop(); mine.append(q); near = [k for k in left if set(quads[k]) & set(quads[q])]; left -= set(near); todo += near
        ids, n = np.unique([quads[q] for q in mine], return_counts=True); corner = set(ids[n == 1].tolist()); next_ = {}
        for q in mine:
            c = np.array(faces[2 * q].tolist() + faces[2 * q + 1].tolist()); c = list(dict.fromkeys(c.tolist()))
            for k in range(4):
                for j in (c[k - 1], c[(k + 1) % 4]):
                    next_.setdefault(c[k], set()).add(j)
        if len(corner) != 4:
            raise ValueError('lashes: not a grid')
        rim = {i for i in next_ if len(next_[i]) < 4}

        def walk(i, j):                              # along the rim to the next corner
            path = [i, j]
            while path[-1] not in corner:
                path.append(next(x for x in next_[path[-1]] if x in rim and x not in path))
            return path
        start = min(corner); a, b = (walk(start, j) for j in sorted(next_[start]))
        long, short = (a, b) if len(a) > len(b) else (b, a); rows, used = [long], set(long)
        for i in short[1:]:
            row = []
            for up in rows[-1]:
                row.append(i if not row else next(x for x in next_[up] if x not in used and x in next_[row[-1]]))
                used.add(row[-1])
            rows.append(row)
        out.append(np.array(rows))
    return out


def on_lids(v, strips, skin, px):
    """the upper strips with their roots on her own eyelids' edges (px: the front close-up's landmarks, x and y in metres,
    where the photo's eyes are painted) and on the skin; the vertices of the other strips are nan"""
    from scipy.ndimage import gaussian_filter1d
    from scipy.spatial import cKDTree
    out = np.full_like(v, np.nan); mid = px[168, 0]; front = skin[(np.abs(skin[:, 0] - mid) < 0.08) & (skin[:, 2] > v[:, 2].min() - 0.03)]
    tree = cKDTree(front[:, :2]); high = np.mean([v[s.ravel(), 1].mean() for s in strips])
    for s in strips:
        if v[s.ravel(), 1].mean() < high:
            continue
        lid = px[list(min(LIDS, key=lambda k: abs(px[list(k), 0].mean() - v[s.ravel(), 0].mean()))), :2]
        z = [v[r][:, 2].mean() for r in (s[0], s[-1])]
        if z[0] > z[1]:                              # the root is the edge farther back
            s = s[::-1]
        if abs(v[s[0, 0], 0] - mid) > abs(v[s[0, -1], 0] - mid):
            s = s[:, ::-1]
        run = lambda p: np.r_[0, np.cumsum(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1))]
        t = run(v[s[0]]); t = t / t[-1]; u = run(lid); u = u / u[-1]; xy = np.c_[np.interp(t, u, lid[:, 0]), np.interp(t, u, lid[:, 1])]
        depth = []
        for p in xy:
            i = tree.query_ball_point(p, NEAR) or [tree.query(p)[1]]
            depth.append(np.median(front[i, 2]) + OUT)
        root = np.c_[xy, gaussian_filter1d(depth, 1.0, mode='nearest')]
        out[s] = root[None] + LONG * (v[s] - v[s[0]][None])
    return out


def add(path, head_v, px, name=NAME):
    gl, bin_ = vg.load_glb(path)
    if any(m.get('name') == MATERIAL for m in gl['materials']):
        return None
    h = model_wear.load('lashes', name); v = model_wear.lay(h, head_v)
    mesh = gl['meshes'][next(n['mesh'] for n in gl['nodes'] if 'mesh' in n and 'skin' in n)]
    skin = np.vstack([vg.accessor(gl, bin_, p['attributes']['POSITION']) for p in mesh['primitives']]).astype(float)
    v = on_lids(v, columns(h['faces']), skin, px); keep = np.isfinite(v[h['faces']]).all((1, 2)); faces, faces_vt = h['faces'][keep], h['faces_vt'][keep]
    # a point for each corner's place in the picture
    corner = np.c_[faces.ravel(), faces_vt.ravel()]; key, idx = np.unique(corner, axis=0, return_inverse=True)
    P = v[key[:, 0]].astype('<f4'); uv = np.c_[h['vt'][key[:, 1], 0], 1 - h['vt'][key[:, 1], 1]].astype('<f4')
    N = np.tile(np.array([0, 0, 1], '<f4'), (len(P), 1))       # lit as the face behind them is
    joints = gl['skins'][0]['joints']; head = next(k for k, j in enumerate(joints) if gl['nodes'][j].get('name') == 'Head')
    J = np.zeros((len(P), 4), 'u1'); J[:, 0] = head; W = np.zeros((len(P), 4), '<f4'); W[:, 0] = 1
    png = open(os.path.join(model_wear.FOLDER, 'lashes', name, name + '.png'), 'rb').read()
    data = bytearray(bin_)

    def view(raw, **more):
        data.extend(b'\0' * (-len(data) % 4))
        gl['bufferViews'].append(dict(buffer=0, byteOffset=len(data), byteLength=len(raw), **more)); data.extend(raw)
        return len(gl['bufferViews']) - 1

    def acc(a, kind, ct, target, **more):
        gl['accessors'].append(dict(bufferView=view(a.tobytes(), target=target), componentType=ct, count=a.size if kind == 'SCALAR' else len(a), type=kind, **more))
        return len(gl['accessors']) - 1
    at = dict(POSITION=acc(P, 'VEC3', 5126, 34962, min=P.min(0).tolist(), max=P.max(0).tolist()), NORMAL=acc(N, 'VEC3', 5126, 34962),
              TEXCOORD_0=acc(uv, 'VEC2', 5126, 34962), JOINTS_0=acc(J, 'VEC4', 5121, 34962), WEIGHTS_0=acc(W, 'VEC4', 5126, 34962))
    ind = acc(idx.ravel().astype('<u2'), 'SCALAR', 5123, 34963)
    gl['images'].append(dict(bufferView=view(png), mimeType='image/png', name=name)); tex = dict(source=len(gl['images']) - 1)
    if gl.get('samplers'):
        tex['sampler'] = 0
    gl['textures'].append(tex)
    unlit = all('KHR_materials_unlit' in m.get('extensions', {}) for m in gl['materials'])
    gl['materials'].append(dict(name=MATERIAL, alphaMode='BLEND', doubleSided=True, pbrMetallicRoughness=dict(
        baseColorTexture=dict(index=len(gl['textures']) - 1), metallicFactor=0.0, roughnessFactor=1.0, baseColorFactor=[1.0, 1.0, 1.0, DARK]), **(dict(extensions=dict(KHR_materials_unlit={})) if unlit else {})))
    mesh['primitives'].append(dict(attributes=at, indices=ind, material=len(gl['materials']) - 1))
    data.extend(b'\0' * (-len(data) % 4)); gl['buffers'][0]['byteLength'] = len(data)
    js = json.dumps(gl, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4)
    body = struct.pack('<I4s', len(js), b'JSON') + js + struct.pack('<I4s', len(data), b'BIN\0') + bytes(data)
    open(path, 'wb').write(struct.pack('<4sII', b'glTF', 2, 12 + len(body)) + body)
    return len(faces)


if __name__ == '__main__':
    W = sys.argv[1]; f = os.path.join(W, 'model_head.npz'); V = np.load(f)['head_v'].astype(float) if os.path.exists(f) else np.zeros((0, 3))
    if len(V) > 19000:
        lm = np.load(os.path.join(W, 'face_lm33.npy')); c = json.load(open(os.path.join(W, 'cams33.json')))['head_000deg']
        px = np.c_[(lm[:, 0] - c['cu']) / c['s'], (c['cv'] - lm[:, 1]) / c['s']]
        for g in sys.argv[2:]:
            print('lashes:', os.path.basename(g), add(g, V, px), 'triangles')
    else:
        print('lashes: no model head to lay them on')
