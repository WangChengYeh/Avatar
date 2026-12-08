"""The lit GLB (an app with lamps of its own), from the unlit one: python glb_lit.py unlit.glb lit.glb

The photos already hold the light, and the head's surface is bumpy by a fraction of a millimetre: a lamp on the model's own
normals drew both again, as wrinkles and grey patches on the cheeks (the person, 2026-12-08, ChatGPT avatar_001 in Yoga2:
「臉整個壞掉」). Only how it takes light is changed, never a point or a texture:
  - the head's normals are those of the head made smooth (ROUNDS of averaging, about 1 cm), eased into the body's at the neck;
  - GLOW of the colour is its own, whatever the lamps (emissive), and the lamps light the rest."""
import json
import struct
import sys

import numpy as np

ROUNDS, GLOW, ROUGH = 80, 0.35, 1.0


def smooth_normals(P, faces, head, rounds=ROUNDS):
    """P (n, 3), faces, head (n,) bool: the normals, per point. Points at one place (a seam of the texture) share one"""
    from scipy.sparse import coo_matrix, diags
    _, first, inv = np.unique(np.round(P * 1e5).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel(); X = P[first].astype(float); m = len(X); T = inv[faces]
    e = np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); e = e[e[:, 0] != e[:, 1]]
    A = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(m, m)).tocsr(); A.data[:] = 1
    L = diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    w = np.zeros(m); w[inv[head]] = 1
    for _ in range(30):
        w = .5 * w + .5 * (L @ w)
    w = (w * w * (3 - 2 * w))[:, None]
    Z = X.copy()
    for _ in range(rounds):
        Z = .5 * Z + .5 * (L @ Z)

    def normals(Y):
        f = np.cross(Y[T[:, 1]] - Y[T[:, 0]], Y[T[:, 2]] - Y[T[:, 0]]); N = np.zeros((m, 3))
        for k in range(3):
            np.add.at(N, T[:, k], f)
        return N / np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None]
    N = normals(X) * (1 - w) + normals(Z) * w
    N /= np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None]
    return N[inv], w[inv, 0]


def make(src, dst):
    data = open(src, 'rb').read()
    n = struct.unpack('<I', data[12:16])[0]; gl = json.loads(data[20:20 + n]); rest = bytearray(data[20 + n:])     # rest: the BIN chunk, its header too
    kind = {5121: 'u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}

    def where(i):
        a = gl['accessors'][i]; v = gl['bufferViews'][a['bufferView']]; w = {'SCALAR': 1, 'VEC3': 3}[a['type']]
        if v.get('byteStride') not in (None, w * np.dtype(kind[a['componentType']]).itemsize):
            raise RuntimeError('glb_lit: interleaved GLB')
        return a, 8 + v.get('byteOffset', 0) + a.get('byteOffset', 0), w

    def read(i):
        a, at, w = where(i)
        return np.frombuffer(bytes(rest), kind[a['componentType']], a['count'] * w, at).reshape(-1, w)
    prims = [p for m in gl['meshes'] for p in m['primitives']]
    P = [read(p['attributes']['POSITION']) for p in prims]; off = np.cumsum([0] + [len(x) for x in P])
    faces = np.vstack([read(p['indices']).reshape(-1, 3).astype(int) + o for p, o in zip(prims, off)])
    head = np.concatenate([np.full(len(x), gl['materials'][p['material']].get('name') == 'Head') for p, x in zip(prims, P)])
    N, w = smooth_normals(np.vstack(P), faces, head)
    for p, a0, a1 in zip(prims, off, off[1:]):
        old = read(p['attributes']['NORMAL']); k = w[a0:a1, None] > 1e-3          # the body keeps its own
        new = np.where(k, N[a0:a1], old).astype('<f4').tobytes()
        at = where(p['attributes']['NORMAL'])[1]; rest[at:at + len(new)] = new
    for m in gl['materials']:
        (m.get('extensions') or {}).pop('KHR_materials_unlit', None)
        if not m.get('extensions'):
            m.pop('extensions', None)
        pbr = m['pbrMetallicRoughness']; pbr.update(metallicFactor=0.0, roughnessFactor=ROUGH, baseColorFactor=[1 - GLOW] * 3 + [1.0])
        m['emissiveTexture'] = dict(pbr['baseColorTexture']); m['emissiveFactor'] = [GLOW] * 3
    used = [x for x in gl.get('extensionsUsed', []) if x != 'KHR_materials_unlit']
    if used:
        gl['extensionsUsed'] = used
    else:
        gl.pop('extensionsUsed', None)
    js = json.dumps(gl, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4)
    open(dst, 'wb').write(struct.pack('<4sII', b'glTF', 2, 20 + len(js) + len(rest)) + struct.pack('<I4s', len(js), b'JSON') + js + bytes(rest))


if __name__ == '__main__':
    make(*sys.argv[1:3]); print('lit: smooth head normals, glow', GLOW)
