"""Guides from a body shape: the garments of the front and the back photo, carried to the other angles.

Why: the staged guides (guides.py) give the figure's outline and heights. Nothing said where a strap, a neckline or
a hem belongs, so every photo put them a little elsewhere: Gemini avatar_001 v026, the edge of the top 8-21 mm from
the finished model in every level photo (perfect photos 1-8 mm). The user's way (2026-11-29): the front photo and the
back photo are the definition of what the figure wears; put them on a body of the right shape and look at it from the
angle to be drawn.

The body: the MakeHuman template (data/mh_template.npz: the T-posed base mesh as mh_prep.py leaves it for one
figure, CC0), fitted by steps/mh_fit.py to a hull carved from the outlines of the level photos that are drawn and
measured. A hull from three outlines is a box seen from 45 deg (its outline 23-28 % off the photo's); the template
knows a body is round (10-14 % off with three photos, 4-5 % with all eight; perfect photos, 2026-11-29).
It is the template of stage 3 (same base mesh, same mh_fit.py); the copy in data/ was posed for one figure (luna) by
mh_prep.py, where stage 3 poses it for each figure in Blender: with its own copy a figure gets 8.5-11.4 %, with
this one 9.6-13.8 %.

What is carried: only what the front or the back photo sees well (the surface faces that camera by more than
FACING). Measured on perfect photos, template fitted with front + back + left side: the trousers' edge 0.5-2.8 mm
from the photo of that angle, the top's 0.9-8.9 mm, on 50-70 % of the figure.
Needs numpy, scipy, trimesh, scikit-image, OpenCV (as the pipeline does); no Blender."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'steps'))
import camera                     # noqa: E402
import part_compare as pc         # noqa: E402

TEMPLATE = os.path.join(HERE, 'data', 'mh_template.npz')
SIZE = 1024                      # the size the pixel constants below are given at; the work is done at the photos' own size
VOXEL = 0.006                    # m: the hull the template is fitted to
FACING = 0.35                    # cos: a surface the source photo sees more obliquely than this is not carried over
SOURCES = (0, 180)               # the photos that define what the figure wears
FILL = (90, 270)                 # the side photos: what she wears where neither of those sees her (her flanks)
MIN_SIDE = 3                     # fewer level outlines than this: no shape
GARMENT = '衣物'
HEM_MAX = 0.45                   # of the figure's height: trousers that end above it (shorts) get no hem line
FILL_FACING = 0.6                # cos: a side photo labels only what it sees this squarely (the front and back reach 70 degrees round)
RIM = 7                          # px at SIZE: this close to a photo's outline its colours are mixed with the background
TRUNK = 0.45                     # of the figure's height: the side photos fill in what she wears above it only
NECK = 0.855                     # of the figure's height: above it the template has no hair and is not drawn


def spec_camera(angle, tilt, L, kind='main'):
    """the registered-camera form (steps/camera.py) of the spec camera of a photo as large as the front photo.
    L: guides.front_lines of the front photo (px per m, the floor's row, the axis' column)"""
    cv = L['floor']                                   # a level photo: the floor's row is the front photo's
    if tilt:                                          # a tilted one: the body's centre in the middle of the picture
        h = (L['floor'] - L['top']) / L['s']
        cv = L['shape'][0] / 2 + L['s'] * (h / 2) * np.cos(np.radians(tilt))
    return dict(phi=float(angle), th=float(tilt), s=float(L['s']), cu=float(L['cx']), cv=float(cv), kind=kind)


def head_rows(front, side, L, side_angle=90):
    """her head with its hair, row by row from the head top down to NECK: [(height above the floor in m, x0, x1, z0,
    z1)], each row as wide as the front photo shows it and as deep as the side photo does (m, from the axis)"""
    s, cx, floor = L['s'], L['cx'], L['floor']; tall = (floor - L['top']) / s
    back = 1.0 if side_angle == 270 else -1.0          # a column of the left side photo is -z, of the right side +z
    rows = np.arange(int(L['top']), int(floor - NECK * tall * s) + 1); ext = np.full((len(rows), 4), np.nan)
    for i, r in enumerate(rows):
        fx, sz = np.flatnonzero(front[r]), np.flatnonzero(side[r])
        if len(fx) >= 2 and len(sz) >= 2:
            ext[i] = fx[0], fx[-1], sz[0], sz[-1]
    # a row's ends are single pixels of hair: wisps make neighbouring rows differ by a few px and the stack of
    # ellipses trembled. The ends are steadied over about 6 mm of height (a median, then a mean); the top of the
    # head keeps its own rows, where the width really changes fast
    n = 2 * int(round(0.003 * s)) + 1; ok = ~np.isnan(ext[:, 0])
    if ok.sum() > 2 * n:
        from scipy.ndimage import median_filter, uniform_filter1d
        e = ext[ok]; sm = uniform_filter1d(median_filter(e, size=(n, 1), mode='nearest'), n, axis=0, mode='nearest')
        keep = min(len(e), 3 * n); w = np.clip(np.arange(len(e)) / keep, 0, 1)[:, None]      # blend in below the crown
        ext[ok] = (1 - w) * e + w * sm
    out = []
    for (f0, f1, s0, s1), r in zip(ext, rows):
        if np.isnan(f0):
            continue
        z0, z1 = sorted((back * (s0 - cx) / s, back * (s1 - cx) / s))
        out.append(((floor - r) / s, (f0 - cx) / s, (f1 - cx) / s, z0, z1))
    return out


RING = 72                        # points round a row of the head


def _ring(row):
    y, x0, x1, z0, z1 = row
    t = np.linspace(0, 2 * np.pi, RING, endpoint=False)
    return np.c_[(x0 + x1) / 2 + (x1 - x0) / 2 * np.cos(t), np.full(RING, y), (z0 + z1) / 2 + (z1 - z0) / 2 * np.sin(t)]


def head_ring(front, side, L, angle, tilt=0.0, side_angle=90):
    """the outline of the head and hair seen from `angle` (a mask as large as the photos, down to NECK), from the
    front photo and a side photo. The template has no hair and the hull of four photos is a box (seen from 45 deg it
    is 22-25 mm wider than the head of a perfect photo). A head is round: each row is taken as an ellipse as wide as
    the front photo shows it and as deep as the side photo does, and the ellipses are looked at from the angle
    (perfect photos: 3.0-4.6 mm from the photo's own outline; a bun is the least exact part)"""
    s = L['s']; cam = spec_camera(angle, tilt, L); out = np.zeros(front.shape, np.uint8)
    for row in head_rows(front, side, L, side_angle):
        X = _ring(row)
        low = X.copy(); low[:, 1] -= 1.5 / s           # a row has a thickness: it reaches the next one
        col, row_ = camera.project(np.r_[X, low], cam)
        cv2.fillConvexPoly(out, cv2.convexHull(np.c_[col, row_].astype(np.float32)).astype(np.int32), 1)
    return out > 0


def head_solid(front, side, L, side_angle=90):
    """her head with its hair as a surface on the model (vertices, faces; feet on y = 0), or None: the rows of
    head_ring, joined. The person, 2026-12-03: 「那個人體模型有辦法加頭髮嗎？」「這整個 flow 改成 AI 生圖的時候、要 align
    模型的頭髮」. The model is bald, so the guides showed a grey head and nothing said where her hair and her bun are:
    Gemini avatar_001 v114 drew the bun at the back of her head in two diagonals and at her nape in the other two.
    The solid is found once, from the front and the left side photo (as her garments are, figure_garments), and every
    picture of the model after them carries it"""
    rows = head_rows(front, side, L, side_angle)
    if len(rows) < 8:
        return None
    V = np.vstack([_ring(r) for r in rows]); n = len(rows); F = []
    for i in range(n - 1):
        a = i * RING + np.arange(RING); b = a + RING; a2 = np.roll(a, -1); b2 = np.roll(b, -1)
        F += [np.c_[a, b, a2], np.c_[a2, b, b2]]
    top = len(V); bottom = top + 1
    V = np.vstack([V, V[:RING].mean(0), V[-RING:].mean(0)])
    a = np.arange(RING); F.append(np.c_[np.full(RING, top), a, np.roll(a, -1)])
    a = (n - 1) * RING + np.arange(RING); F.append(np.c_[np.full(RING, bottom), np.roll(a, -1), a])
    return V.astype(np.float64), np.vstack(F).astype(np.int64)


def carve(masks, L):
    """the hull of level outlines {angle: mask}: (vertices, faces) of its surface, feet on y = 0"""
    from scipy.ndimage import gaussian_filter
    from skimage import measure
    h = (L['floor'] - L['top']) / L['s']
    gx = np.arange(-0.60 * h, 0.60 * h, VOXEL); gy = np.arange(-0.01, 1.06 * h, VOXEL); gz = np.arange(-0.24 * h, 0.24 * h, VOXEL)
    G = np.meshgrid(gx, gy, gz, indexing='ij'); P = np.c_[G[0].ravel(), G[1].ravel(), G[2].ravel()].astype(np.float32)
    occ = np.ones(len(P), bool)
    for a, m in masks.items():
        H, W = m.shape
        col, row = camera.project(P, spec_camera(a, 0.0, L)); c, r = np.round(col).astype(int), np.round(row).astype(int)
        ok = (c >= 0) & (c < W) & (r >= 0) & (r < H)
        v = np.zeros(len(P), bool); v[ok] = m[r[ok], c[ok]]; occ &= v
    vol = gaussian_filter(occ.reshape(len(gx), len(gy), len(gz)).astype(np.float32), 1.0)
    if vol.max() < 0.5:
        raise ValueError('the outlines carve nothing: are the photos level views of one figure?')
    v, f, _, _ = measure.marching_cubes(vol, 0.5)
    return v * VOXEL + [gx[0], gy[0], gz[0]], f[:, ::-1]


def template_faces(d):
    """triangles of the template's body (its helper geometry left out)"""
    f4, n = d['faces'], d['nfv']
    F = np.vstack([f4[n == 3][:, :3], f4[n == 4][:, [0, 1, 2]], f4[n == 4][:, [0, 2, 3]]])
    return F[d['body'][F].all(1)]


def first_picture(size, share):
    """the model picture the front photo is made from (the user, 2026-11-29: give the picture of the model itself to
    the image AI, no extra outline): model_picture seen from the front, where the spec wants the figure"""
    return model_picture(size, share)


from lighting import LIGHTS, LIGHT_GRID, LIGHT_BIAS, SHADE, all_round_light   # noqa: E402,F401  (the light of every model picture: lighting.py)


DRESSED = {'top': (178, 168, 228), 'bot': (128, 126, 126)}      # BGR: the model's garments, told from its bare grey


def picture_frame(size, share=None, L=None):
    """where model_picture stands the model in a picture `size` large: the lines L of a front photo, or, without
    them, where the spec puts the model (`share` of the frame; the model that follows a front photo: where that
    photo's figure stands). With 's', the figure being 1 unit tall"""
    if L is None:
        top = size * (1 - share) / 2 + hair_rise(share) * size / 2
        L = dict(top=top, floor=top + share * size, cx=size / 2, shape=(size, size))
        if PLACE:                                      # the model that follows a front photo stands where the photo's figure does
            d_ = place_shift(share)                    # ... unless that photo stood too high or too low (place_shift)
            L = dict(top=(PLACE['top'] + d_) * size, floor=(PLACE['floor'] + d_) * size, cx=PLACE['cx'] * size, shape=(size, size))
    return dict(L, s=float(L['floor'] - L['top']))


_RISE = {}


def hair_rise(share):
    """how far the hair the model wears stands above its bare head, as a share of the frame: the spec's frame stands
    the model so that hair and all is in the middle (gate 1 reads the whole outline: 上下對準). The person, 2026-12-06:
    「我当初锁图之前没有检查到这个问题，把这个 check 加上去」: the bare figure stood in the middle, the bun above it,
    and the photos drawn on it stood 7-10 mm high (ChatGPT's main ring 20-25 mm)"""
    if not WEAR.get('hair') or share is None:
        return 0.0
    key = (TEMPLATE, str(sorted(WEAR.items())), str(HAIR_FIT), round(float(share), 4))
    if key not in _RISE:
        _RISE[key] = 0.0                               # while it is measured: the bare frame
        try:
            size = 512; m = model_picture(size, share, 0.0, parts=True)[1]
            rows = np.flatnonzero((m > 0).any(1))
            _RISE[key] = max(0.0, (size * (1 - share) / 2 - rows[0]) / size) if len(rows) else 0.0
        except Exception:
            _RISE[key] = 0.0
    return _RISE[key]


PLACE_CENTRE_MM = 10.0           # guides.ROUND_CENTRE_FAIL: a front photo off the middle by more is not released


def place_shift(share):
    """how far (a share of the frame, down positive) the model that follows a front photo is moved so that it stands,
    hair and all, in the middle of the frame: 0 when its photo stood within PLACE_CENTRE_MM of it. ChatGPT avatar_001,
    2026-12-06: its front photo, released at 25 mm, stood 17.6 mm high, the model fitted to it stood there too, and
    every photo drawn on it after. The person sent the round back (「有被鎖起來的要放開」) and asked for the check
    before the lock: a front photo drawn again on that model would have stood as high and been refused for ever"""
    if not PLACE or share is None:
        return 0.0
    key = ('place', TEMPLATE, str(sorted(WEAR.items())), str(HAIR_FIT), str(PLACE), round(float(share), 4))
    if key not in _RISE:
        _RISE[key] = 0.0                               # while it is measured: where the photo had it
        try:
            size = 512; m = model_picture(size, share, 0.0, parts=True)[1]
            rows = np.flatnonzero((m > 0).any(1))
            if len(rows) > 1:
                off = ((rows[0] + rows[-1]) / 2 - size / 2) / size           # a share of the frame
                mm = 1000 * off * size / ((rows[-1] - rows[0]) / 1.65)
                _RISE[key] = -off if abs(mm) > PLACE_CENTRE_MM else 0.0
        except Exception:
            _RISE[key] = 0.0
    return _RISE[key]


def model_surface(L):
    """the model as model_picture stands it where a photo has the figure: (vertices, faces, the lines L in the model's
    units) so that spec_camera(angle, tilt, L') sees it as that photo's camera does. The figure is 1 unit tall, its
    lowest point at 0, its axis at x = 0, the middle of its trunk's depth at z = 0"""
    d = np.load(TEMPLATE); F = template_faces(d); p = d['posed'].astype(float)
    V = np.c_[p[:, 0], p[:, 2], -p[:, 1]]; body = np.unique(F)
    move = np.array([(V[body, 0].min() + V[body, 0].max()) / 2, V[body, 1].min(), 0]); V = (V - move) / np.ptp(V[body, 1])
    trunk = V[body][np.abs(V[body, 0]) < 0.06][:, 2]; V[:, 2] -= (trunk.min() + trunk.max()) / 2
    return V, F, dict(L, s=float(L['floor'] - L['top']))


def model_picture(size, share=None, angle=0.0, tilt=0.0, L=None, colour=(205, 205, 205), parts=False, dress=None, labels=False):
    """the model picture seen from any camera of the spec: the template in its T-pose, shaded, on white. The user,
    2026-11-29: every guide carries the picture of the model as well, faintly; the front photo has nothing drawn
    before it, so its guide is the model picture alone (first_picture is this at angle 0). L: the front photo's lines
    (the figure stands where that photo has it); without L, where the spec wants it (`share` of the frame).
    parts=True: (the picture, the figure's mask, the template's facial landmarks (468, 2) in the picture or None,
    which of them are on the side of the face this camera sees).
    labels=True: instead of the picture, what each pixel is: 0 nothing, 1 the bare body, then LABEL of what the model
    wears (2 hair, 3 top, 4 bottom)"""
    d = np.load(TEMPLATE); F = template_faces(d); p = d['posed'].astype(float)
    V0 = np.c_[p[:, 0], p[:, 2], -p[:, 1]]; face = face_points(V0) if parts else None
    V, F = finer(*finer(V0, F)); body = np.unique(F)
    L = picture_frame(size, share, L)
    move = np.array([(V[body, 0].min() + V[body, 0].max()) / 2, V[body, 1].min(), 0]); scale = np.ptp(V[body, 1])
    V = (V - move) / scale
    trunk = V[body][np.abs(V[body, 0]) < 0.06][:, 2]; back = (trunk.min() + trunk.max()) / 2; V[:, 2] -= back
    worn = {}
    if dress:                                          # the model with its clothes on (figure_garments): raised, and tinted
        import figure_garments
        V, F, worn = figure_garments.dress(dress, V, F); body = np.unique(F)
    cam = spec_camera(angle, tilt, L); col, row = camera.project(V, cam); r, u, f = camera.axes(cam['phi'], cam['th'])
    tri = V[F]; n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    if (np.einsum('ij,ij->i', n, tri.mean(1) - V[body].mean(0)) > 0).mean() < 0.5:
        n = -n
    shade = all_round_light(V, F, n, body)
    P = np.round(np.stack([col, row], 1)[F] * 4).astype(np.int32); im = np.full((size, size, 3), 255, np.uint8)
    c = np.tile(np.array(colour, float), (len(F), 1)); facing = n @ f
    for kind, on in worn.items():
        c[on] = DRESSED.get(kind, colour)
    fill = c * shade[:, None]; depth = tri.mean(1) @ f; shown = facing > -0.05; what = np.ones(len(F), np.uint8)
    if WEAR:                                           # the skin under a garment is not drawn (it showed through as specks)
        shown &= ~hidden_under((V0 - move) / scale - [0, 0, back], tri.mean(1))
    for kind, hv, hf in worn_meshes(V0):
        # what the model wears (model_wear): meshes of sheets, seen from both sides, each in its own tint
        hv = (hv - move) / scale; hv[:, 2] -= back
        ht = hv[hf]; hn = np.cross(ht[:, 1] - ht[:, 0], ht[:, 2] - ht[:, 0]); hn /= np.maximum(np.linalg.norm(hn, axis=1, keepdims=True), 1e-12)
        hc, hr = camera.project(hv, cam); lit = np.abs(hn @ f) if kind != 'hair' else np.abs(hn[:, 1])
        P = np.r_[P, np.round(np.stack([hc, hr], 1)[hf] * 4).astype(np.int32)]
        fill = np.r_[fill, np.array(TINT.get(kind, WORN[kind]), float)[None] * (0.74 + 0.26 * lit)[:, None]]
        depth = np.r_[depth, ht.mean(1) @ f + 5e-3]; shown = np.r_[shown, np.ones(len(hf), bool)]      # a garment lies on the skin: it is the nearer of the two
        what = np.r_[what, np.full(len(hf), LABEL[kind], np.uint8)]
    if labels:
        lab = np.zeros((size, size), np.uint8)
        for i in np.argsort(depth):
            if shown[i]:
                cv2.fillConvexPoly(lab, P[i], int(what[i]), shift=2)
        # a garment that lies on the skin lets a triangle of skin through here and there: a speck of 'body' inside a
        # garment is the garment (it was drawn as a ring of points on her chest)
        small = (size / 40.0) ** 2
        for v in sorted(set(LABEL.values()) - {LABEL['hair']}):
            g = lab == v
            if not g.any():
                continue
            n_, cc, stats, _ = cv2.connectedComponentsWithStats((~g).astype(np.uint8), connectivity=4)
            for j in range(1, n_):
                if stats[j, cv2.CC_STAT_AREA] < small and (lab[cc == j] > 0).all():
                    lab[cc == j] = v
        return lab
    for i in np.argsort(depth):                        # far to near
        if shown[i]:
            cv2.fillConvexPoly(im, P[i], tuple(int(v) for v in fill[i]), lineType=cv2.LINE_AA, shift=2)
    if not parts:
        return im
    mask = im.max(2) < 250
    if face is None:
        return im, mask, None, None
    pts = (face[0] - move) / scale; pts[:, 2] -= back
    fc, fr = camera.project(pts, cam); head = pts[:, [0, 2]].mean(0)
    near = (pts[:, [0, 2]] - head) @ np.array([f[0], f[2]]) > -0.008        # the half of the face turned to the camera, and its middle
    return im, mask, np.c_[fc, fr], near


SHEET = (('from above', 0.0, 90.0, 0, 1), ('her right side', 270.0, 0.0, 1, 0), ('front', 0.0, 0.0, 1, 1),
         ('her left side', 90.0, 0.0, 1, 2), ('from below', 0.0, -90.0, 2, 1))


def model_sheet(cell=1024, share=0.846, fill=0.98, pad=12):
    """the model seen from every side on one sheet (the user, 2026-11-29: the front model picture in the middle, the
    right view to its right, the left to its left, the view from above over it, from below under it: then the
    information is complete, and a chest larger than the model's is seen). A front view alone says nothing of how
    deep the body is: a bust two cup sizes off moves the front outline 1 cm and the side outline 2.5 cm. Laid out
    as a drawing of a part is: each view lies on the side it is looked at from, so both side views face the middle;
    no back view (the user: no back). A reference to look at, not a picture to draw on.
    One cell x cell picture (the person, 2026-12-06: 「3072 × 3072 這張，要改成1024x1024」, 「除了人太大，其它都很好」):
    each view is cut to the model, all five at one scale, the side views narrow beside the front, the views from
    above and below short over and under it, side by side and level with it; together they fill the sheet (the
    person: 「不需要留外環」; 0.75 with a white margin before). Was nine 1024 cells on 3072 x 3072, each view at the
    photos' scale"""
    views = {name: model_picture(cell, share, angle, tilt) for name, angle, tilt, _, _ in SHEET}

    def box(im):
        m = (im < 235).any(2); ys, xs = np.where(m)
        return (xs.min(), xs.max() + 1, ys.min(), ys.max() + 1) if len(xs) else (0, cell, 0, cell)
    b = {k: box(v) for k, v in views.items()}
    fx0, fx1, fy0, fy1 = b['front']
    right_w, left_w = b['her right side'][1] - b['her right side'][0], b['her left side'][1] - b['her left side'][0]
    above_h, below_h = b['from above'][3] - b['from above'][2], b['from below'][3] - b['from below'][2]
    w = right_w + (fx1 - fx0) + left_w + 2 * pad; h = above_h + (fy1 - fy0) + below_h + 2 * pad
    s = fill * cell / max(w, h)
    im = np.full((cell, cell, 3), 255, np.uint8)
    X = (cell - w * s) / 2; Y = (cell - h * s) / 2
    fX = X + (right_w + pad) * s; fY = Y + (above_h + pad) * s
    place = {'her right side': (b['her right side'][0], b['her right side'][1], fy0, fy1, X, fY),
             'front': (fx0, fx1, fy0, fy1, fX, fY),
             'her left side': (b['her left side'][0], b['her left side'][1], fy0, fy1, fX + (fx1 - fx0 + pad) * s, fY),
             'from above': (fx0, fx1, b['from above'][2], b['from above'][3], fX, Y),
             'from below': (fx0, fx1, b['from below'][2], b['from below'][3], fX, fY + (fy1 - fy0 + pad) * s)}
    for name, (x0, x1, y0, y1, px, py) in place.items():
        part = cv2.resize(views[name][y0:y1, x0:x1], (max(1, round((x1 - x0) * s)), max(1, round((y1 - y0) * s))), interpolation=cv2.INTER_AREA)
        px, py = int(round(px)), int(round(py)); hh, ww = part.shape[:2]
        im[py:py + hh, px:px + ww] = np.minimum(im[py:py + hh, px:px + ww], part)
        cv2.putText(im, name, (px, max(12, py - 6)), cv2.FONT_HERSHEY_SIMPLEX, cell / 2600, (120, 120, 120), 1, cv2.LINE_AA)
    return im


FACE = os.path.join(HERE, 'data', 'mh_face.npz')


PLACE = None                     # where the model stands in the frame when it follows a front photo: {'top', 'floor', 'cx'} as shares of the frame


WEAR = {}                        # what the model wears (model_wear): {'hair' | 'top' | 'bottom': a name}; {}: bald and bare
HAIR_FIT = None                  # how the hair is made to lie on her photos (model_wear.fitted)
# the model's hair and clothes in its picture (BGR): told from its bare grey and from each other
WORN = {'hair': (96, 96, 96), 'top': (178, 168, 228), 'bottom': (128, 126, 126)}
HAIR_GREY = WORN['hair']
LABEL = {'hair': 2, 'top': 3, 'bottom': 4}           # model_picture(labels=True)


TINT = {}                        # the colours of what this figure's model wears (model_wear.colours): {kind: (b, g, r)}


def use_model(template, face=None, place=None, wear=None, colours=None, hair_fit=None):
    """draw on another model than the one in the repository (a figure with its own build: model_build.ensure, or the
    model that follows its front photo: model_build.fit, which also says where it stands in the frame). Its facial
    landmarks are found once and kept beside it. wear: what this figure's model wears (model_wear.worn of its build)"""
    global TEMPLATE, FACE, PLACE, WEAR, TINT, HAIR_FIT
    TEMPLATE = template; FACE = face or os.path.join(os.path.dirname(template), 'mh_face.npz'); PLACE = place; WEAR = dict(wear or {}); HAIR_FIT = hair_fit
    TINT = {k: tuple(v) for k, v in (colours or {}).items()}


def hidden_under(V0, points):
    """which of `points` on the body lie under what the model wears: True where the nearest vertex of the base mesh V0
    is one a garment hides (model_wear 'delete'). The body is not drawn there, so no skin shows through a garment"""
    if not WEAR:
        return np.zeros(len(points), bool)
    import model_wear
    from scipy.spatial import cKDTree
    gone = np.zeros(len(V0), bool)
    for k in model_wear.KINDS:
        if WEAR.get(k):
            d = model_wear.load(k, WEAR[k])['delete']; gone[d[d < len(V0)]] = True
    if not gone.any():
        return np.zeros(len(points), bool)
    return gone[cKDTree(V0).query(points)[1]]


def worn_meshes(V0):
    """[(kind, vertices, faces)] of what the model wears, laid on the base mesh V0 (every vertex, the pipeline's frame)"""
    if not WEAR:
        return []
    import model_wear
    return [(k,) + model_wear.on(k, WEAR[k], V0, fit=HAIR_FIT if k == 'hair' else None) for k in model_wear.KINDS if WEAR.get(k)]
    if not os.path.exists(FACE):
        try:
            build_face(FACE)
        except Exception:                              # no landmark finder: the model without its face points
            pass
FACE_PARTS = ('eye_l', 'eye_r', 'brow_l', 'brow_r', 'nose', 'lips', 'oval')


def build_face(path=FACE, size=1024):
    """find the features of the template's own face and keep where they lie on its surface (run once; needs mediapipe).
    The template has a face: drawn shaded from the front, the face-landmark finder the pipeline already uses reads
    its eyes, brows, nose, lips and the oval of the face with the chin. Each landmark is kept as a triangle of the
    template and three weights, so it moves with the template wherever that is fitted or looked at from"""
    import facemesh
    d = np.load(TEMPLATE); F0 = template_faces(d); p = d['posed'].astype(float); V0 = np.c_[p[:, 0], p[:, 2], -p[:, 1]]
    V, F = finer(*finer(V0, F0)); top = V[:, 1].max(); s = size / 0.34; cx = (V[:, 0].min() + V[:, 0].max()) / 2
    tri = V[F]; n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    if (n[:, 2] * (tri.mean(1)[:, 2] - V[:, 2].mean())).mean() < 0:
        n = -n
    light = np.array([0.25, 0.35, 0.9]); shade = np.clip(n @ (light / np.linalg.norm(light)), 0, 1)
    P = np.round(np.stack([size / 2 + s * (V[:, 0] - cx), 0.06 * size + s * (top - V[:, 1])], 1)[F] * 4).astype(np.int32)
    im = np.full((size, size, 3), 255, np.uint8)
    for i in np.argsort(tri.mean(1)[:, 2]):
        if tri[i, :, 1].mean() > top - 0.30 and n[i, 2] > -0.2:
            cv2.fillConvexPoly(im, P[i], tuple(int(v) for v in np.array([150, 175, 225.0]) * (0.35 + 0.65 * shade[i])), shift=2)
    L = facemesh.find(im, 0.2)
    if L is None:
        raise RuntimeError('no face found on the template')
    xy = np.c_[(L[:, 0] * size - size / 2) / s + cx, top - (L[:, 1] * size - 0.06 * size) / s]
    # each landmark onto the front of the template as it is stored (not the finer copy): triangle + weights
    T = V0[F0]; a, b, c = T[:, 0, :2], T[:, 1, :2], T[:, 2, :2]; v0, v1 = b - a, c - a
    den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]; den = np.where(np.abs(den) < 1e-12, 1e-12, den)
    idx, w = np.zeros(len(xy), np.int64), np.zeros((len(xy), 3))
    for k, q in enumerate(xy):
        v2 = q - a; l1 = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / den; l2 = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / den
        inside = np.flatnonzero((l1 >= -1e-6) & (l2 >= -1e-6) & (l1 + l2 <= 1 + 1e-6) & (T[:, :, 1].mean(1) > top - 0.30))
        if not len(inside):                            # a landmark just outside the head's outline: the nearest corner of it
            head = np.flatnonzero(T[:, :, 1].mean(1) > top - 0.30)
            dist = np.linalg.norm(T[head][:, :, :2] - q, axis=2); j, c = np.unravel_index(np.argmin(dist), dist.shape)
            idx[k] = head[j]; w[k] = np.eye(3)[c]
            continue
        z = (1 - l1[inside] - l2[inside]) * T[inside, 0, 2] + l1[inside] * T[inside, 1, 2] + l2[inside] * T[inside, 2, 2]
        j = inside[np.argmax(z)]; idx[k] = j; w[k] = 1 - l1[j] - l2[j], l1[j], l2[j]
    E = facemesh.EDGES
    sets = dict(eye_l=E['LEFT_EYE'], eye_r=E['RIGHT_EYE'], brow_l=E['LEFT_EYEBROW'], brow_r=E['RIGHT_EYEBROW'], nose=E['NOSE'],
                lips=E['LIPS'], oval=E['FACE_OVAL'])
    np.savez_compressed(path, tri=F0[idx].astype(np.int32), w=w.astype(np.float32),
                        **{k: np.array(sorted(v), np.int16) for k, v in sets.items()})
    return path


def face_points(V):
    """the template's facial landmarks on a template whose vertices are V (as stored: before finer()): (468, 3), and
    {part: (n, 2) pairs of landmarks to join}; None when the face file is not there"""
    if not os.path.exists(FACE):
        return None
    d = np.load(FACE)
    return (V[d['tri']] * d['w'][..., None]).sum(1), {k: d[k] for k in FACE_PARTS}


def first_outline(size, share):
    """the outline the very first photo (the front view) is drawn on, when there is no photo at all: the template in
    its T-pose, as tall as the spec wants the figure (`share` of the frame's height), in the middle of the frame.
    (mask (size, size), the rows of the head top and the floor, the rows of the arms' upper and lower edge)"""
    d = np.load(TEMPLATE); F = template_faces(d); p = d['posed'].astype(float)
    V = np.c_[p[:, 0], p[:, 2], -p[:, 1]]; face = face_points(V)
    V, F = finer(V, F); body = np.unique(F)             # its 2-3 cm triangles drew an outline of straight pieces
    top = size * (1 - share) / 2 + hair_rise(share) * size / 2; floor = top + share * size; mid = size / 2
    if PLACE:
        d_ = place_shift(share)
        top, floor, mid = (PLACE['top'] + d_) * size, (PLACE['floor'] + d_) * size, PLACE['cx'] * size
    s = (floor - top) / np.ptp(V[body, 1])
    x0, y0 = (V[body, 0].min() + V[body, 0].max()) / 2, V[body, 1].min()
    col = mid + s * (V[:, 0] - x0); row = floor - s * (V[:, 1] - y0)
    first_outline.face = None if face is None else (np.c_[mid + s * (face[0][:, 0] - x0), floor - s * (face[0][:, 1] - y0)], face[1])
    m = np.zeros((size, size), np.uint8)
    for t in np.round(np.stack([col, row], 1)[F]).astype(np.int32):
        cv2.fillConvexPoly(m, t, 1)
    arm = m[:, int(size / 2 + 0.40 * (floor - top))]             # a column through the forearm
    rows = np.flatnonzero(arm)
    return m > 0, (top, floor), ((int(rows[0]), int(rows[-1])) if len(rows) else None)


def side_from_front(front, L, angle=90, parts=False):
    """the outline of a side view (90 or 270) when only the front photo is there: the template as it stands, each
    height made as much deeper as the photo's figure is wider than the template's there. A front photo does not
    say how deep a body is or how it stands (against the real side photos of perfect sets this outline is 32-46 %
    off); the user's decision (2026-11-29): the figure is drawn in the template's stance and gets an outline to
    follow. An avatar drawn on the template is measured against it (guides.STANCE_FAIL); photos drawn before that
    are not. parts=True: (the outline, the template's facial landmarks (468, 2) in this picture or None, the
    landmarks on the side the camera sees)"""
    H, W = front.shape; s = L['s']; h = (L['floor'] - L['top']) / s
    d = np.load(TEMPLATE); F = template_faces(d)
    # the stance: the template's own (its rest pose: upright, legs straight under the hips). The posed copy was posed
    # for one figure and leans. Its arms hang in the rest pose; a T-pose arm seen from the side is only a hand end
    # at the shoulder, so the arms are left out (they are the vertices far from the axis in the T-posed copy)
    p = d['rest'].astype(float); V = np.c_[p[:, 0], p[:, 2], -p[:, 1]]; body = np.unique(F); F_all = F
    t = d['posed'].astype(float); arm = np.abs(t[:, 0]) > 0.125 * np.ptp(t[body, 2])
    arm &= t[:, 2] > t[body, 2].min() + 0.70 * np.ptp(t[body, 2])          # Blender: z is up
    F = F[~arm[F].any(1)]
    V = V - [V[body, 0].mean(), V[body, 1].min(), 0]; V *= h / np.ptp(V[body, 1])
    trunk = V[body][np.abs(V[body, 0]) < 0.06 * h][:, 2]; V[:, 2] -= (trunk.min() + trunk.max()) / 2

    def seen(a):
        col, row = camera.project(V, spec_camera(a, 0.0, L)); r = np.zeros((H, W), np.uint8)
        for t in np.round(np.stack([col, row], 1)[F]).astype(np.int32):
            cv2.fillConvexPoly(r, t, 1)
        return r > 0
    t0, ts = seen(0), seen(angle)
    half = int(0.13 * h * s); cx = int(L['cx']); ratio = np.full(H, np.nan)
    for r in range(int(L['top']), int(L['floor'])):      # trunk and legs; the rows the arms fill are bridged
        a, b = front[r, cx - half:cx + half], t0[r, cx - half:cx + half]
        if b.sum() > 4 and a.sum() > 4 and not (a.all() and b.all()):
            ratio[r] = a.sum() / b.sum()
    ok = ~np.isnan(ratio)
    if ok.sum() < 20:
        raise ValueError('the front outline is not a standing figure')
    rows = np.arange(H); ratio = np.interp(rows, rows[ok], ratio[ok])
    ratio = np.clip(cv2.GaussianBlur(ratio.reshape(-1, 1).astype(np.float32), (1, 0), 0.01 * h * s).ravel(), 0.75, 1.35)
    out = np.zeros((H, W), bool)
    for r in range(H):
        xs = np.flatnonzero(ts[r])
        if len(xs):
            out[r, int(round(cx + (xs[0] - cx) * ratio[r])):int(round(cx + (xs[-1] - cx) * ratio[r])) + 1] = True
    if not parts:
        return out
    face = face_points(V)
    if face is None:
        return out, None, None
    pts3 = face[0]; col, row = camera.project(pts3, spec_camera(angle, 0.0, L))
    col = cx + (col - cx) * ratio[np.clip(np.round(row).astype(int), 0, H - 1)]
    _, _, f = camera.axes(float(angle), 0.0)
    near = (pts3 - [0, 0, 0]) @ f > -0.012               # her side of the face that looks at this camera, and the midline
    return out, np.c_[col, row], near


def garment_levels(front_im, front_mask, back_im, back_mask, L):
    """where the garments begin and end, read down the middle of the front and of the back photo (rows of the photos):
    {'上身的衣物': {'front': (top row, hem row), 'back': (...)}, '下身的衣物': {'front': (waistband row,), 'back': (...),
    'hem': lowest row of the trousers}}. A level photo of another angle has the same rows: a hem that is at this row
    in front and that row behind crosses a side view from the one to the other"""
    size = front_mask.shape[0]; small = lambda m: cv2.resize(m.astype(np.uint8), (SIZE, SIZE), interpolation=cv2.INTER_NEAREST) > 0
    shots = [(cv2.resize(i, (SIZE, SIZE), interpolation=cv2.INTER_AREA), small(m)) for i, m in ((front_im, front_mask), (back_im, back_mask))]
    cen, fam = pc.palette(shots); k = size / SIZE
    lab = [label_picture(i, m > 0, cen, fam) for i, m in ((front_im, front_mask), (back_im, back_mask))]
    garments, skin = front_garments(lab[0], L, size)
    lab = [even_edges(x, [skin] + list(garments.values()), k) for x in lab]
    cx, h = L['cx'], L['floor'] - L['top']; out = {}
    for word, v in garments.items():
        out[word] = {}
        for side, x, mid in (('front', lab[0], cx), ('back', lab[1], size - 1 - cx if False else cx)):
            band = x[:, int(mid - 0.012 * h):int(mid + 0.012 * h) + 1]
            rows = np.flatnonzero((band == v).mean(1) > 0.5)
            rows = rows[(rows > L['arm_top'] - 0.02 * h)] if len(rows) else rows
            if len(rows) > 0.01 * h:
                out[word][side] = (int(rows[0]), int(rows[-1]))
        if word == '下身的衣物':
            legs = np.flatnonzero((lab[0] == v).any(1))
            if len(legs) and legs[-1] > L['floor'] - HEM_MAX * h:
                out[word]['hem'] = int(np.percentile(legs, 99.5))
    return out


def arms_onto(V, body, arms):
    """the template's arms moved up / down and forward / back onto `arms` (points (N, 3): x from the axis, y from the
    floor, z from the trunk's depth centre; check_turnaround.rebuilt_arms from the front and the top photo). The
    level outlines do not say how far forward an arm is (seen from the side it is in front of the trunk): the fitted
    template's arm stayed up to 10 cm off, which shows from above and below. The shift fades in from the shoulder"""
    V = V.copy(); h = np.ptp(V[body, 1]); t = V[body]
    trunk = t[np.abs(t[:, 0]) < 0.06 * h][:, 2]; z0 = (trunk.min() + trunk.max()) / 2
    mid = lambda P_: (P_.min(0) + P_.max(0)) / 2
    edges = np.arange(0.14 * h, 0.52 * h, 0.02 * h)
    for side in (-1, 1):
        xs, shifts = [], []
        for a, b in zip(edges[:-1], edges[1:]):          # slice by slice along the arm: an arm may point forward
            ta = t[(side * t[:, 0] >= a) & (side * t[:, 0] < b) & (t[:, 1] > 0.6 * h)]
            ha = arms[(side * arms[:, 0] >= a) & (side * arms[:, 0] < b)]
            if len(ta) >= 5 and len(ha) >= 5:
                xs.append((a + b) / 2); shifts.append(mid(ha[:, 1:]) + [0, z0] - mid(ta[:, 1:]))
        if len(xs) < 3:
            continue
        shifts = np.array(shifts); x = side * V[:, 0]
        sy, sz = np.interp(x, xs, shifts[:, 0]), np.interp(x, xs, shifts[:, 1])
        w = np.clip((x - 0.10 * h) / (0.08 * h), 0, 1) * (V[:, 1] > 0.6 * h)
        V[:, 1] += w * sy; V[:, 2] += w * sz
    return V


def fit(masks, L, cache=None):
    """the template fitted to the level outlines {angle: mask}: (vertices (N, 3) in the pipeline's frame, faces).
    cache: a folder; the same outlines are fitted once"""
    import trimesh
    if len(masks) < MIN_SIDE or not {0, 180} & set(masks) or not {90, 270} & set(masks):
        raise ValueError('a shape needs the front or back outline and a side outline')
    key = hashlib.sha1(b''.join(np.packbits(m).tobytes() + bytes([a // 45]) for a, m in sorted(masks.items()))
                       + json.dumps([L['s'], L['floor'], L['cx']]).encode()).hexdigest()[:16]
    d = np.load(TEMPLATE)
    F = template_faces(d)
    path = os.path.join(cache, f'shape_{key}.npy') if cache else None
    if path and os.path.exists(path):
        return np.load(path), F
    tmp = tempfile.mkdtemp(prefix='shape_guide_')
    try:
        v, f = carve(masks, L)
        trimesh.Trimesh(v, f, process=True).export(os.path.join(tmp, 'body33s.ply'))
        shutil.copy(TEMPLATE, os.path.join(tmp, 'mh_prep.npz'))
        cams = {}
        for a, m in masks.items():
            n = f'level_{a:03d}'
            cams[n] = spec_camera(a, 0.0, L); cv2.imwrite(os.path.join(tmp, f'mask_{n}.png'), m.astype(np.uint8) * 255)
        json.dump(cams, open(os.path.join(tmp, 'cams33.json'), 'w'))
        r = subprocess.run([sys.executable, os.path.join(HERE, 'steps', 'mh_fit.py'), tmp], capture_output=True, text=True)
        out = os.path.join(tmp, 'mh_fit.npz')
        if not os.path.exists(out):
            raise RuntimeError('the template could not be fitted: ' + (r.stderr or r.stdout)[-300:])
        p = np.load(out)['posed'].astype(float)
        V = np.c_[p[:, 0], p[:, 2], -p[:, 1]]             # Blender -> the pipeline's frame
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if path:
        os.makedirs(cache, exist_ok=True); np.save(path, V)
    return V, F


def surface(V, F, cam, shape):
    """what a camera sees of the mesh, per pixel of a picture `shape` large (the camera is for a picture cam['size']
    large): (points (h, w, 3), NaN where nothing; cosine of the surface to the camera (h, w))"""
    h, w = shape; k = h / cam.get('size', h)
    col, row = camera.project(V, cam); xy = np.stack([col, row], 1) * k
    _, _, f = camera.axes(cam['phi'], cam['th'])
    tri = V[F]; n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    if (np.einsum('ij,ij->i', n, tri.mean(1) - V[np.unique(F)].mean(0)) > 0).mean() < 0.5:
        n = -n                                             # outward normals
    order = np.argsort(camera.depth(tri.mean(1), cam))
    P = np.round(xy[F] * 4).astype(np.int32); ids = np.zeros((h, w, 3), np.uint8)
    for i in order:
        q = int(i) + 1
        cv2.fillConvexPoly(ids, P[i], (q & 255, (q >> 8) & 255, (q >> 16) & 255), shift=2)
    idx = ids[..., 0].astype(np.int64) | (ids[..., 1].astype(np.int64) << 8) | (ids[..., 2].astype(np.int64) << 16)
    ys, xs = np.nonzero(idx > 0); fi = idx[ys, xs] - 1
    a, b, c = (xy[F[fi, j]] for j in range(3)); p = np.stack([xs, ys], 1).astype(float)
    v0, v1, v2 = b - a, c - a, p - a
    den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]; den = np.where(np.abs(den) < 1e-9, 1e-9, den)
    l1 = np.clip((v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / den, 0, 1)
    l2 = np.clip((v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / den, 0, 1 - l1)
    X = np.full((h, w, 3), np.nan); cosv = np.zeros((h, w), np.float32)
    X[ys, xs] = (1 - l1 - l2)[:, None] * V[F[fi, 0]] + l1[:, None] * V[F[fi, 1]] + l2[:, None] * V[F[fi, 2]]
    cosv[ys, xs] = n[fi] @ f
    return X, cosv


def carry(V, F, labels, cams, target, shape=(SIZE, SIZE), seen_by=None, fill=None, fill_heights=None, fill_skip=None):
    """the label pictures of the source photos {name: uint8 (h, w)} seen by `target`: (labels (h, w), 0 where no
    source sees the surface well; the figure's outline as the shape gives it). cams: {name: camera} of the sources;
    seen_by: {name: surface(...)} of the sources when the caller keeps them. fill: {name: label picture} of photos
    that only label what no source did (the side photos on her flanks: the front and the back photo define what
    she wears wherever they see her). fill_heights: (low, high) on the body, the fill photos label only there (the
    trunk: down the legs the near leg hides the far one and a side photo says nothing new); fill_skip: (row0, row1) of
    the fill photos that are not read (the raised arm seen end-on lies over the chest there)"""
    Xt, _ = surface(V, F, target, shape)
    figure = ~np.isnan(Xt[..., 0]); ys, xs = np.nonzero(figure); X = Xt[ys, xs]
    out = np.zeros(shape, np.uint8); best = np.zeros(len(X), np.float32); first = len(labels)
    for i, (n, lab) in enumerate(list(labels.items()) + list((fill or {}).items())):
        if i == first:                                 # the fill photos: only where no source labelled
            best = np.where(out[ys, xs] > 0, 2.0, 0.0).astype(np.float32)
        c = cams[n]; Xs, cs = seen_by[n] if seen_by and n in seen_by else surface(V, F, c, shape)
        _, _, f = camera.axes(c['phi'], c['th']); k = shape[0] / c.get('size', shape[0])
        zs = np.where(np.isnan(Xs[..., 0]), -9.0, Xs @ f)
        col, row = camera.project(X, c); ci, ri = np.round(col * k).astype(int), np.round(row * k).astype(int)
        ok = (ci >= 0) & (ci < shape[1]) & (ri >= 0) & (ri < shape[0])
        ci, ri = np.clip(ci, 0, shape[1] - 1), np.clip(ri, 0, shape[0] - 1)
        face = cs[ri, ci]
        good = ok & (X @ f >= zs[ri, ci] - 0.012) & (face > FACING) & (lab[ri, ci] > 0) & (face > best)
        if i >= first:                                 # a fill photo is read only where it looks at the surface squarely
            good &= face > FILL_FACING
        if i >= first and fill_heights is not None:
            good &= (X[:, 1] > fill_heights[0]) & (X[:, 1] < fill_heights[1])
        if i >= first and fill_skip is not None:
            good &= (ri < fill_skip[0]) | (ri > fill_skip[1])
        out[ys[good], xs[good]] = lab[ri, ci][good]; best[good] = face[good]
    return out, figure


def front_garments(lab, L, size):
    """which labels of the front photo are skin, the top and the trousers, by where they lie: the arm away from the
    body is skin, the chest under the arms is the top, the thighs are the trousers. {'上身的衣物': label, ...};
    a part that is skin (a bare chest) is left out. Names by colour mistook dark hair for dark trousers"""
    k = size / L['shape'][0]; top, floor, cx = L['top'] * k, L['floor'] * k, L['cx'] * k; h = floor - top
    def mode(r0, r1, c0, c1):
        v = lab[int(r0):int(r1), int(c0):int(c1)]; v = v[v > 0]
        return int(np.bincount(v).argmax()) if len(v) > 50 * k * k else 0
    arm0, arm1 = L['arm_top'] * k, L['arm_bot'] * k
    skin = mode(arm0, arm1, cx + 0.25 * h, cx + 0.40 * h) or mode(arm0, arm1, cx - 0.40 * h, cx - 0.25 * h)
    chest = mode(arm1 + 0.03 * h, arm1 + 0.10 * h, cx - 0.06 * h, cx + 0.06 * h)
    thigh = mode(floor - 0.45 * h, floor - 0.32 * h, cx - 0.12 * h, cx + 0.12 * h)
    out = {}
    if chest and chest != skin:
        out['上身的衣物'] = chest
    if thigh and thigh != skin and thigh != chest:
        out['下身的衣物'] = thigh
    return out, skin


def tidy(lab, garments):
    """a label picture with each garment reduced to its large pieces (specks of a garment's colour in the hair, on the
    lips or along the outline are not garments): a piece smaller than a tenth of the largest becomes 'unknown'"""
    out = lab.copy()
    for v in garments.values():
        n, cc, st, _ = cv2.connectedComponentsWithStats((lab == v).astype(np.uint8), connectivity=8)
        if n > 2:
            area = st[1:, cv2.CC_STAT_AREA]
            for i in np.flatnonzero(area < 0.1 * area.max()):
                out[cc == i + 1] = 0
    return out


def borders(lab, label, others, min_run=60, k=1.0):
    """pixels of `label` that touch one of the labels `others` (where a garment meets the skin or another garment;
    not where the labelled area ends, not a shadow inside it), runs shorter than min_run px left out"""
    m = lab == label
    other = np.isin(lab, list(others)).astype(np.uint8)
    n, cc, st, _ = cv2.connectedComponentsWithStats(other, connectivity=8)
    for i in range(1, n):                              # a sliver of 'skin' inside a garment is a fold or a shadow
        if st[i, cv2.CC_STAT_AREA] < 300 * k * k:
            other[cc == i] = 0
    n = 2 * int(round(k)) + 1                          # at the photos' size the two are a pixel or two apart: mixed colours between
    out = m & (cv2.dilate(other, np.ones((n, n), np.uint8)) > 0)
    n, cc, st, _ = cv2.connectedComponentsWithStats(out.astype(np.uint8), connectivity=8)
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] < min_run * k:
            out[cc == i] = False
    return out


def garment_distance(carried, photo, garments, skin, px_per_mm, k=1.0):
    """{garment: how far (mm, mean) the photo's border of that garment lies from the carried one}. One way: every
    point of a carried line must have the photo's border near it; a border the photo has where nothing was carried
    (the side no source sees) is not counted"""
    e = 2 * int(round(4 * k)) + 1
    known = cv2.erode((carried > 0).astype(np.uint8), np.ones((e, e), np.uint8)) > 0
    a_lab = tidy(np.where(known, carried, 0), garments); b_lab = tidy(photo, garments)
    out = {}
    for word, v in garments.items():
        others = {skin} | (set(garments.values()) - {v})
        a, b = borders(a_lab, v, others, k=k), borders(b_lab, v, others, min_run=20, k=k)
        if a.sum() < 40 * k:
            continue
        if b.sum() < 40 * k:
            out[word] = float('inf')                       # the photo has no such border at all
            continue
        out[word] = float(cv2.distanceTransform((~b).astype(np.uint8), cv2.DIST_L2, 5)[a].mean() / px_per_mm)
    return out


def label_picture(image, mask, cen, fam, strip=256):
    """part_compare.parts of a picture of any size, a strip of rows at a time (it holds every pixel against every
    colour at once: a 2048 px photo in one piece is a gigabyte)"""
    out = np.zeros(mask.shape, np.uint8); pad = 8
    for r in range(0, mask.shape[0], strip):
        a, b = max(0, r - pad), min(mask.shape[0], r + strip + pad)
        if mask[a:b].any():
            out[r:r + strip] = pc.parts(image[a:b], mask[a:b], cen, fam)[r - a:r - a + strip]
    return out


def even_edges(lab, labels, k=1.0):
    """a label picture whose parts end in even edges: a pixel takes the label most of its neighbours have (within about
    4 mm). Where a garment meets the skin the colour of single pixels flips with every fold, shadow and block of the
    JPEG; the edge that is carried to another angle is the one a person would draw through them"""
    n = 2 * int(round(4 * k)) + 1; best = np.zeros(lab.shape, np.float32); out = lab.copy()
    for v in labels:
        share = cv2.blur((lab == v).astype(np.float32), (n, n))
        take = share > best; out[take] = v; best[take] = share[take]
    out[lab == 0] = 0
    return out


def finer(V, F):
    """the template's surface with every triangle split in four and rounded (Loop): its triangles are 2-3 cm, and
    the outline of the body drawn from them was a row of straight pieces"""
    import trimesh
    used = np.unique(F); idx = np.full(len(V), -1); idx[used] = np.arange(len(used))
    v, f = trimesh.remesh.subdivide_loop(V[used], idx[F], iterations=1)
    return np.asarray(v), np.asarray(f)


def _ink(im, alpha, colour):
    """draw `colour` on the image through a soft mask (0-255)"""
    a = (alpha.astype(np.float32) / 255)[..., None]
    im[:] = (im * (1 - a) + np.array(colour, np.float32) * a + 0.5).astype(np.uint8)


def hair_colour(photos, masks, L):
    """the colour (BGR) of her hair in the photos that are there: the middle colour of the top of her head seen from
    behind (all hair), else of the very top of it in the front photo; None when neither is there"""
    for a, part in ((180, 0.07), (0, 0.03)):
        if a in photos and a in masks:
            m = np.asarray(masks[a]) > 0; r0 = int(L['top']); r1 = int(L['top'] + part * (L['floor'] - L['top']))
            px = np.asarray(photos[a])[r0:r1][m[r0:r1]]
            if len(px) > 50:
                return tuple(float(v) for v in np.median(px, axis=0))
    return None


class Shape:
    """the fitted template of a set of level photos and the labels of its source photos, for guides.py.
    photos: {angle: BGR image}; masks: {angle: outline}; L: guides.front_lines"""

    def __init__(self, photos, masks, L, cache=None, arms=None):
        self.L = L; self.full = masks[0].shape[0]; self.photos = photos; self.masks = masks; self._level = None
        self.curves = None; self._fine = None      # the figure's garment edges (figure_garments), set by whoever has the photos
        self.front = masks.get(0); self.side = next(((masks[a], a) for a in (90, 270) if a in masks), None)
        # the shape is the four photos that define her: the front, the back and the two sides. The diagonals add
        # nothing to it (from the fourth photo on every point of her surface is seen within 45 degrees) and can only
        # take away: the fit carves, so a diagonal drawn 25-30 px to the side cut the arms 21 % short (Gemini
        # avatar_001 v067: hand tip to hand tip 654 px against the front photo's 829; with the four alone, 0.78 m to
        # each side as in the front photo). Their colours are still laid on it (self.photos)
        four = {a: m for a, m in masks.items() if a in (0, 90, 180, 270)}
        shaped = four if {0, 180} & set(four) and {90, 270} & set(four) and len(four) >= MIN_SIDE else masks
        self.V, self.F = fit(shaped, L, cache)
        # the hair of her model (model_wear), on the template as it was fitted to her photos: it follows that head
        self.hair_colour = hair_colour(photos, masks, L) or HAIR_GREY      # her hair in her photos (for whoever asks)
        if arms is not None:                          # where the top photo puts the arms (floor-based heights)
            self.V = arms_onto(self.V, np.unique(self.F), arms)
        self.V, self.F = finer(self.V, self.F)
        # everything is done at the photos' own size. At 1024 px and doubled for the guide, every edge was a staircase
        self.size = self.full; self.k = k = self.size / SIZE
        small = lambda m: cv2.resize(m.astype(np.uint8), (SIZE, SIZE), interpolation=cv2.INTER_NEAREST) > 0
        self.cen, self.fam = pc.palette([(cv2.resize(photos[a], (SIZE, SIZE), interpolation=cv2.INTER_AREA), small(masks[a])) for a in photos])
        shots = {a: (photos[a], masks[a] > 0) for a in photos}
        self.lab = {a: label_picture(im, m, self.cen, self.fam) for a, (im, m) in shots.items()}
        # the outermost pixels of a photo's figure are its colour mixed with the white behind it: trousers there read
        # as skin, and carried round to her flank that was a strip of 'skin' down the hip. Not read
        rim = 2 * int(round(RIM * k / 2)) + 1
        inner = {a: cv2.erode(m.astype(np.uint8), np.ones((rim, rim), np.uint8)) > 0 for a, (_, m) in shots.items()}
        self.garments, self.skin = front_garments(self.lab[0], L, self.size)
        even = {a: even_edges(self.lab[a], [self.skin] + list(self.garments.values()), k) for a in self.lab}
        carried_from = {a: np.where(inner[a], even[a], 0).astype(np.uint8) for a in self.lab}
        self.sources = {a: carried_from[a] for a in SOURCES if a in self.lab}
        self.fill = {a: carried_from[a] for a in FILL if a in self.lab}
        self._src = {a: surface(self.V, self.F, self.cam(a), (self.size, self.size)) for a in list(self.sources) + list(self.fill)}
        ys = self.V[np.unique(self.F), 1]; self.low, self.tall = float(ys.min()), float(np.ptp(ys))
        self.hems = self._hems()

    def _hems(self):
        """{-1 | 1 (which leg, by the sign of x on the body): the height on the body where the trousers end}, read
        off the front photo: the lowest of the trousers on each leg. A hem is a level line round the leg, so it is
        drawn from this height all the way round; borders carried from photos break up where one leg hides the other"""
        v = self.garments.get('下身的衣物')
        if v is None or 0 not in self.sources:
            return {}
        X = self._src[0][0]; m = (self.sources[0] == v) & ~np.isnan(X[..., 0]); out = {}
        for sign in (-1, 1):
            h = X[..., 1][m & (np.sign(np.nan_to_num(X[..., 0])) == sign)]
            if len(h) > 200 and np.percentile(h, 1) - self.low < HEM_MAX * self.tall:      # shorts end above: no hem line
                out[sign] = float(np.percentile(h, 1))
        return out

    def cam(self, angle, tilt=0.0):
        return dict(spec_camera(angle, tilt, self.L), size=self.full)

    def seen(self, angle, tilt=0.0):
        """(carried labels, the shape's outline), both at the photos' size"""
        k = 1.0; arm = (self.L['arm_bot'] - self.L['arm_top']) * k
        lab, figure = carry(self.V, self.F, self.sources, {a: self.cam(a) for a in self._src}, self.cam(angle, tilt),
                            shape=(self.size, self.size), seen_by=self._src,
                            fill=self.fill, fill_heights=(self.low + TRUNK * self.tall, self.low + NECK * self.tall),
                            fill_skip=(self.L['arm_top'] * k - 0.5 * arm, self.L['arm_bot'] * k + 0.5 * arm))
        return lab, figure

    def pasted(self, angle, tilt=0.0, base=None, facing=0.15, near=0.02):
        """the level photos laid on the shape and looked at from another camera (the user, 2026-12-01: "當我有 8 張圖的
        時候，是不是圖應該直接貼上模型，再輸出其他圖的輪廓？一定要做"): (the picture, the figure's outline, the share of
        the figure some level photo sees). Each point of the surface takes its colour from the level photo that
        looks at it most squarely and is not hidden from it. Above the neck nothing is laid on: the model is bald,
        hair has no surface to lie on, and a face laid on from eight sides is crooked; the head is drawn from the
        photo that is handed over with the guide. What no level photo sees (the tops of the arms, the top of the
        head, the insteps) is the shape itself, shaded grey. base: the model's own picture from this camera
        (model_picture); when the model wears a hair, the head above the neck is taken from it"""
        size = self.size; cam = self.cam(angle, tilt)
        X, cosv = surface(self.V, self.F, cam, (size, size)); ok = ~np.isnan(X[..., 0]); pts = X[ok]
        if self._level is None:
            self._level = {a: surface(self.V, self.F, self.cam(a), (size, size)) for a in self.photos}
        best = np.full(len(pts), facing); col = np.zeros((len(pts), 3)); got = np.zeros(len(pts), bool)
        for a, (Xs, cs) in self._level.items():
            u, v = camera.project(pts, self.cam(a)); ui = np.round(u).astype(int); vi = np.round(v).astype(int)
            inside = (ui >= 0) & (ui < size) & (vi >= 0) & (vi < size)
            ui = np.clip(ui, 0, size - 1); vi = np.clip(vi, 0, size - 1)
            seen = np.linalg.norm(np.nan_to_num(Xs[vi, ui], nan=9e9) - pts, axis=1) < near      # this very point, nothing before it
            w = np.where(inside & seen & (self.masks[a][vi, ui] > 0), cs[vi, ui], 0)
            take = w > best; best[take] = w[take]; col[take] = self.photos[a][vi, ui][take]; got |= take
        body = pts[:, 1] <= self.low + NECK * self.tall
        # what no photo is laid on is this same shape, shaded grey: one figure in the picture. Laid over the model
        # picture (`base`: the model where the spec puts it, not this shape where her photos have her), the guide
        # showed two hands at each end, a grey one and hers (ChatGPT avatar_001 v099, the top view). `base` is kept
        # for callers and not used
        out = np.full((size, size, 3), 255, np.uint8)
        grey = (205 * (0.42 + 0.58 * np.clip(np.abs(cosv[ok]), 0, 1)))[:, None].repeat(3, 1)
        use = got & body; out[ok] = np.where(use[:, None], col, grey).astype(np.uint8)
        if WEAR.get('hair') and base is not None and base.shape[:2] == (size, size):
            # above the neck the picture is the model's own: its head with its hair on, as its picture from this camera
            # has it (`base`). This shape is the template fitted to her photos, and her photos have her hair: its head
            # is as large as head and hair together, and the model's hair laid on it stood a second time round it
            # (Gemini avatar_001 v118, 2026-12-03: a mass of hair a third larger than the hair's own outline)
            head = np.zeros((size, size), bool); head[ok] = ~body
            under_body = np.zeros((size, size), bool); under_body[ok] = body
            out[head] = 255
            k = 2 * int(round(0.08 * self.L['s'])) + 1
            near = cv2.dilate(head.astype(np.uint8), np.ones((k, k), np.uint8)) > 0
            take = (base.min(2) < 250) & near & ~under_body
            out[take] = base[take]
            ok = (ok & ~head) | take
        return out, ok, float((got & body).sum() / max(1, body.sum()))

    def label(self, image, mask):
        """the label picture of a photo, in this figure's colours"""
        return even_edges(label_picture(image, mask > 0, self.cen, self.fam), [self.skin] + list(self.garments.values()), self.k)

    def measure(self, image, mask, angle, tilt=0.0):
        """{garment: mm} of a photo against the garments carried to its angle"""
        carried, _ = self.seen(angle, tilt)
        return garment_distance(carried, self.label(image, mask), self.garments, self.skin, self.L['s'] / 1000, k=self.k)

    def draw(self, im, angle, tilt=0.0, colours=None, body=None):
        """the garments' borders (and, with body=colour, the shape's outline below the shoulders) on a guide image.
        Returns the share of the shape's figure the carried labels cover"""
        carried, figure = self.seen(angle, tilt)
        Xt, _ = surface(self.V, self.F, self.cam(angle, tilt), (self.size, self.size))
        height = np.nan_to_num(Xt[..., 1], nan=0.0) - self.low; tall = self.tall
        covered = float((carried > 0).sum() / max(1, figure.sum())); carried = tidy(carried, self.garments)
        h, w = im.shape[:2]; thick = max(3, h // 400)
        up = lambda m: cv2.resize(m.astype(np.uint8), (w, h), interpolation=cv2.INTER_NEAREST)
        if body is not None:
            # the head and hair are not the template's: left out by height on the body, not by a row of the picture
            # (seen from above or below a raised arm is higher in the picture than the neck, and was cut off)
            trunk = up(figure & (height < NECK * tall))
            # no outline round the head (the user, 2026-11-29: the outline needs no head; the model picture under
            # the guide shows it). head_ring stays for whoever wants the head of the photos at another angle
            if getattr(self, 'curves', None) and self.curves.get('dots'):
                # with the garments as points, the body's outline is a row of points too (the person, 2026-12-03:
                # 「輪廓圖應該一個一個點」)
                import figure_garments
                figure_garments.outline_dots(im, trunk > 0, body)
            else:
                cs, _ = cv2.findContours(trunk, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
                keep = np.zeros((h, w), np.uint8); cv2.drawContours(keep, cs, -1, 255, thick, cv2.LINE_AA)
                _ink(im, keep, body)
        colours = colours or {}
        if getattr(self, 'curves', None):
            # the figure's one set of garment edges, fixed to the model (figure_garments): this picture is that set seen
            # from this camera. The edges are not found again in the labels carried from the photos
            import figure_garments
            if self._fine is None:
                self._fine = finer(self.V, self.F)
            if self.curves.get('dots'):                # the garments as their points (the person, 2026-12-03: 「不要 curve，
                seen_ = figure_garments.dots_seen(self.curves, *self._fine, self.V, self.F, self.cam(angle, tilt), self.size,      # 我只有點」)
                                                  shape=(h, w), surface=Xt if (h, w) == Xt.shape[:2] else None)
                figure_garments.draw_dots(im, seen_, {k: colours.get(figure_garments.KINDS[k], (150, 60, 200)) for k in seen_})
                return covered
            placed = figure_garments.place(self.curves, *self._fine)
            lines = figure_garments.seen(placed, self.V, self.F, self.cam(angle, tilt), self.size, shape=(h, w),
                                         surface=Xt if (h, w) == Xt.shape[:2] else None)
            for kind, runs in lines:
                line = np.zeros((h, w), np.uint8)
                figure_garments.draw(line, [(kind, runs)], {kind: 255}, thick)
                _ink(im, cv2.GaussianBlur(line, (0, 0), 0.7), colours.get(figure_garments.KINDS[kind], (150, 60, 200)))
            return covered
        for word, v in self.garments.items():
            b = borders(carried, v, {self.skin} | (set(self.garments.values()) - {v}), k=self.k)
            if word == '下身的衣物':                    # the waistband only: a stroke down a leg is where the two legs
                b &= height > 0.57 * tall              # overlap or a fold, not an edge of the garment
                for sign, hem in self.hems.items():    # the hems: the level line round each leg at the front photo's height
                    leg = figure & (np.sign(np.nan_to_num(Xt[..., 0])) == sign) & (height < 0.45 * tall)
                    under = (leg & (height < hem - self.low)).astype(np.uint8)
                    b |= leg & (height >= hem - self.low) & (cv2.dilate(under, np.ones((3, 3), np.uint8)) > 0)
            line = cv2.dilate(up(b), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (thick, thick))) * 255
            _ink(im, cv2.GaussianBlur(line, (0, 0), 0.7), colours.get(word, (150, 60, 200)))
        return covered
