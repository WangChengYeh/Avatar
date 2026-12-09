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
LONGEST, SHORTEST, WHOLE = 0.0068, 0.1, 0.4  # m: a lash, 5-6 mm in the side close-ups; by the nose this share of it, all of it from WHOLE of the lid on
RISE = (-5.0, 42.0)                        # deg up from straight forward at the root and at the tip
FAN = (-8.0, 30.0)                         # deg outward from straight forward by the nose and at the outer corner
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


def forward(root, t, rows, side):
    """(rows, columns, 3): lashes from `root` straight forward, curling up at the tip, fanned out towards the outer corner, as in
    the side close-ups (the person, 2026-12-09: 「睫毛有方向，照片是往前」; the asset's own stand up, 45 deg).
    t: 0 by the nose to 1 at the outer corner; side: +1 or -1, which way is outward"""
    long = LONGEST * (SHORTEST + (1 - SHORTEST) * np.clip(t / WHOLE, 0, 1)); fan = np.radians(FAN[0] + (FAN[1] - FAN[0]) * t)
    P = [root]
    for k in range(1, rows):
        up = np.radians(RISE[0] + (RISE[1] - RISE[0]) * (k - 1) / max(1, rows - 2))
        P.append(P[-1] + (long / (rows - 1))[:, None] * np.c_[side * np.sin(fan) * np.cos(up), np.full(len(t), np.sin(up)), np.cos(fan) * np.cos(up)])
    return np.array(P)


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
        out[s] = forward(root, t, len(s), np.sign(root[:, 0].mean() - mid))
    return out


# the brow's upper and lower edge, from the nose outward (MediaPipe)
BROWS = (((336, 296, 334, 293, 300), (285, 295, 282, 283, 276)), ((107, 66, 105, 63, 70), (55, 65, 52, 53, 46)))
BROW, BROW_DARK, BROW_TAIL, BROW_OFF = 'eyebrow001', 0.6, 0.003, 0.0005      # how opaque; m: on past the last landmark; m off the skin


def brows(skin, faces, px, hexcolour):
    """MakeHuman's eyebrows on her own (the person, 2026-12-09: 「所以要用眉毛套件」): [(points, normals, uv, faces)] and the picture
    (PNG, her colour). A strip over each brow of the front close-up, on the skin, drawn out BROW_TAIL at the tail: seen from the
    side the painted one ends 5 mm short. The picture's brow is laid along the strip by its own middle line and width"""
    import cv2
    from scipy.interpolate import LinearNDInterpolator
    im = cv2.imread(os.path.join(model_wear.FOLDER, 'brows', BROW, BROW + '.png'), cv2.IMREAD_UNCHANGED); al = im[..., 3].astype(float)
    rows = np.flatnonzero((al > 40).any(1)); cut = rows[np.argmax(np.diff(rows)) + 1]; one = al.copy(); one[cut:] = 0      # the upper of the two: the nose at the left
    cols = np.flatnonzero((one > 40).any(0)); top = np.array([np.flatnonzero(one[:, c] > 25)[0] for c in cols]); low = np.array([np.flatnonzero(one[:, c] > 25)[-1] for c in cols])
    deg = lambda y: np.polyval(np.polyfit(np.linspace(0, 1, len(y)), y, 5), np.linspace(0, 1, 60)); top, low, col = deg(top) - 4, deg(low) + 4, np.linspace(cols[0] - 2, cols[-1] + 2, 60)
    out = []; N = np.zeros_like(skin); t = skin[faces]; fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    for k in range(3):
        np.add.at(N, faces[:, k], fn)
    N /= np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None]
    for up, lo in BROWS:
        up, lo = px[list(up)], px[list(lo)]; tail = (up[-1] + lo[-1]) / 2; way = tail - (up[-2] + lo[-2]) / 2; end = tail + BROW_TAIL * way / np.linalg.norm(way)
        u0 = np.r_[0, np.cumsum(np.linalg.norm(np.diff(up, axis=0), axis=1))]; u0 = np.r_[u0 / u0[-1] * 0.93, 1]; u = np.linspace(0, 1, 60)
        A, B = (np.c_[[np.interp(u, u0, np.r_[e[:, j], end[j]]) for j in (0, 1)]].T for e in (up, lo)); v = np.linspace(-0.15, 1.15, 9)
        xy = A[:, None] + (B - A)[:, None] * v[None, :, None]; P2 = xy.reshape(-1, 2)
        near = (skin[:, 0] > P2[:, 0].min() - 0.01) & (skin[:, 0] < P2[:, 0].max() + 0.01) & (skin[:, 1] > P2[:, 1].min() - 0.01) & (skin[:, 1] < P2[:, 1].max() + 0.01) & (N[:, 2] > 0.1) & (skin[:, 2] > 0)
        q = LinearNDInterpolator(skin[near][:, :2], np.c_[skin[near][:, 2], N[near]])(P2)
        ok = np.isfinite(q).all(1); n = q[:, 1:] / np.maximum(np.linalg.norm(q[:, 1:], axis=1), 1e-9)[:, None]; P = np.c_[P2, q[:, 0]] + BROW_OFF * n
        uv = np.stack([np.repeat(col[:, None], 9, 1), top[:, None] + (low - top)[:, None] * v[None]], -1).reshape(-1, 2) / [im.shape[1], im.shape[0]]
        g = np.arange(540).reshape(60, 9); F = np.vstack([np.c_[g[:-1, :-1].ravel(), g[1:, :-1].ravel(), g[1:, 1:].ravel()], np.c_[g[:-1, :-1].ravel(), g[1:, 1:].ravel(), g[:-1, 1:].ravel()]])
        F = F[ok[F].all(1)]; used, idx = np.unique(F, return_inverse=True); out.append((P[used], n[used], uv[used], idx.reshape(-1, 3)))
    bgr = [int(hexcolour[i:i + 2], 16) for i in (4, 2, 0)]; pic = np.dstack([np.full(one.shape, c, np.uint8) for c in bgr] + [one.astype(np.uint8)])
    return out, cv2.imencode('.png', pic)[1].tobytes()


def fit(gl, data):
    """the pictures within what Yoga2 takes (vg.PIXELS): the body's, the first, is made smaller by what the others are over, in place"""
    import cv2
    n = vg.pixels(gl, data); over = sum(n) - vg.PIXELS
    if over <= 0:
        return
    im = vg.picture(gl, data, 0); k = (1 - over / n[0]) ** 0.5; im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA); im = im[:, :, :3]
    while im.shape[0] * im.shape[1] > n[0] - over:                       # the rounding of its sides
        im = cv2.resize(im, (im.shape[1] - 1, im.shape[0] - 1), interpolation=cv2.INTER_AREA)
    v = gl['bufferViews'][gl['images'][0]['bufferView']]
    for q in range(95, 60, -3):
        raw = cv2.imencode('.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, q])[1].tobytes()
        if len(raw) <= v['byteLength']:
            o = v.get('byteOffset', 0); data[o:o + len(raw)] = raw; v['byteLength'] = len(raw); gl['images'][0]['mimeType'] = 'image/jpeg'
            return
    raise ValueError('lashes: the pictures are over the limit')


def add(path, head_v, px, name=NAME, brow='5f4838'):
    gl, bin_ = vg.load_glb(path)
    if any(m.get('name') == MATERIAL for m in gl['materials']):
        return None
    h = model_wear.load('lashes', name); v = model_wear.lay(h, head_v)
    mesh = gl['meshes'][next(n['mesh'] for n in gl['nodes'] if 'mesh' in n and 'skin' in n)]
    parts = [vg.accessor(gl, bin_, p['attributes']['POSITION']).astype(float) for p in mesh['primitives']]; skin = np.vstack(parts); off = np.cumsum([0] + [len(x) for x in parts])
    tris = np.vstack([vg.accessor(gl, bin_, p['indices']).reshape(-1, 3).astype(int) + o for p, o in zip(mesh['primitives'], off)])
    v = on_lids(v, columns(h['faces']), skin, px); keep = np.isfinite(v[h['faces']]).all((1, 2)); faces, faces_vt = h['faces'][keep], h['faces_vt'][keep]
    corner = np.c_[faces.ravel(), faces_vt.ravel()]; key, idx = np.unique(corner, axis=0, return_inverse=True)      # a point for each corner's place in the picture
    joints = gl['skins'][0]['joints']; head = next(k for k, j in enumerate(joints) if gl['nodes'][j].get('name') == 'Head')
    data = bytearray(bin_); unlit = all('KHR_materials_unlit' in m.get('extensions', {}) for m in gl['materials'])

    def view(raw, **more):
        data.extend(b'\0' * (-len(data) % 4))
        gl['bufferViews'].append(dict(buffer=0, byteOffset=len(data), byteLength=len(raw), **more)); data.extend(raw)
        return len(gl['bufferViews']) - 1

    def acc(a, kind, ct, target, **more):
        gl['accessors'].append(dict(bufferView=view(a.tobytes(), target=target), componentType=ct, count=a.size if kind == 'SCALAR' else len(a), type=kind, **more))
        return len(gl['accessors']) - 1

    def card(material, png, dark, P, N, uv, F):
        P, N, uv = (np.asarray(a).astype('<f4') for a in (P, N, uv)); J = np.zeros((len(P), 4), 'u1'); J[:, 0] = head; W = np.zeros((len(P), 4), '<f4'); W[:, 0] = 1
        at = dict(POSITION=acc(P, 'VEC3', 5126, 34962, min=P.min(0).tolist(), max=P.max(0).tolist()), NORMAL=acc(N, 'VEC3', 5126, 34962),
                  TEXCOORD_0=acc(uv, 'VEC2', 5126, 34962), JOINTS_0=acc(J, 'VEC4', 5121, 34962), WEIGHTS_0=acc(W, 'VEC4', 5126, 34962))
        ind = acc(np.asarray(F).ravel().astype('<u2'), 'SCALAR', 5123, 34963)
        gl['images'].append(dict(bufferView=view(png), mimeType='image/png', name=material)); tex = dict(source=len(gl['images']) - 1)
        if gl.get('samplers'):
            tex['sampler'] = 0
        gl['textures'].append(tex)
        gl['materials'].append(dict(name=material, alphaMode='BLEND', doubleSided=True, pbrMetallicRoughness=dict(
            baseColorTexture=dict(index=len(gl['textures']) - 1), metallicFactor=0.0, roughnessFactor=1.0, baseColorFactor=[1.0, 1.0, 1.0, dark]),
            **(dict(extensions=dict(KHR_materials_unlit={})) if unlit else {})))
        mesh['primitives'].append(dict(attributes=at, indices=ind, material=len(gl['materials']) - 1))
    png = open(os.path.join(model_wear.FOLDER, 'lashes', name, name + '.png'), 'rb').read()
    card(MATERIAL, png, DARK, v[key[:, 0]], np.tile([0., 0, 1], (len(key), 1)), np.c_[h['vt'][key[:, 1], 0], 1 - h['vt'][key[:, 1], 1]], idx)
    strips, png = brows(skin, tris, px, brow); n = np.cumsum([0] + [len(x[0]) for x in strips])
    card(MATERIAL + 'Brows', png, BROW_DARK, *(np.vstack([x[k] for x in strips]) for k in range(3)), np.vstack([x[3] + o for x, o in zip(strips, n)]))
    fit(gl, data)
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
