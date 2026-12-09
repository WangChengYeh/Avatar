"""Gate 4: where does the finished model differ from the photos, by region of the body?

Why: the final acceptance compared outlines of the whole figure in the full-body photos. The head is a few percent
of that outline and what lies inside an outline (where the hair ends and the face begins, a patch of the wrong
colour) is not in it. Gemini avatar_001 v018 passed all four gates and did not look like its photos: a jaw as wide
as the cheekbones, a bun turned into a cone, a face standing out of its profile.

What (the user's order: the difference over the whole body first, then split by joint):
1. The finished GLB is drawn with the registered camera of every level full-body photo and every head close-up
   (its own texture, no lighting).
2. The difference over the whole figure. Photo and drawing are each split into the few things the figure is made of
   (a full-body photo: hair, skin, each garment, shades of one colour being one thing; a close-up: hair and skin);
   a pixel differs where one of these lies in one picture and not, within a few pixels, in the other. So a wrong
   outline, a boundary in the wrong place and a patch of the wrong colour all count.
3. The split by joint. Every piece of the model's surface belongs to the bone of its own skeleton it lies nearest
   to: head (with the neck), torso, upper arms, forearms, hands, thighs, shins, feet. Drawn with the same camera
   this gives every pixel of the figure a region; the difference is counted per region.
Not everything at once: the report marks the few views that differ most (FIRST) as the ones to fix this round.

Calibrated on 2026-11-28 (body3d 2.34.0, both templates), the largest region in any view:
    perfect photos (luna, synth)   full-body 0.4-0.9 % of the figure   head close-ups 3-4 % of the head
    Gemini avatar_001 v015         full-body 4.0-4.7 %                 head close-ups 7-14 %
usage: python part_compare.py WORK PHOTOS MODEL.glb [--out parts_compare.jpg]"""
import json
import os
import sys

import cv2
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ease

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'steps'))
import camera

# What differs inside one region of the body. Full-body photo: as a share of the whole figure, so a hand (1 % of
# the figure) that is half wrong does not outweigh a torso that is a tenth wrong. Head close-up: the head region
# alone, as a share of the head (the sliver of shoulders in the frame is not judged).
LEVEL_PASS, LEVEL_FAIL = ease.rule('gate4.LEVEL_PASS', 0.015), ease.rule('gate4.LEVEL_FAIL', 0.025)
HEAD_PASS, HEAD_FAIL = ease.rule('gate4.HEAD_PASS', 0.06), ease.rule('gate4.HEAD_FAIL', 0.09)
TILT_PASS, TILT_FAIL = ease.rule('gate4.TILT_PASS', 0.03), ease.rule('gate4.TILT_FAIL', 0.045)           # the two tilted rings (from above, from below): as the level ring, a share of the figure
TILT_KINDS = ('el30', 'low20')
PERFECT = {'main': 0.9, 'head': 4.0, 'tilt': 2.0}         # the largest value on perfect photos, both templates (%), for the report
COLOURS = 7                                  # colour clusters before shades are joined
SAME_HUE, SAME_LIGHT = 7.0, 60.0             # Lab a / b and L: closer than this in every pair = shades of one thing
MIN_PART = 0.02                              # smaller than this share of the figure in both pictures: not reported
MIN_REGION = 0.008                           # a region of the body smaller than this share of the figure: not judged
TOLERANCE = 9                                # px at 1024: a part's edge may sit 4 px off
RIM = 12                                     # px at 1024 (6 mm in a close-up): the rim of a head, where hair mixes with the background
GARMENT_PASS, GARMENT_FAIL = ease.rule('gate4.GARMENT_PASS', 8.0), ease.rule('gate4.GARMENT_FAIL', 12.0)       # mm: the mean distance between a garment's outline in the model and in the photo
PERFECT_GARMENT = 6.9                        # mm: the largest on perfect photos (luna 5.3, synth1 3.5, synth2 6.9)
EDGE_REACH = 0.03                           # m: how far across the model's edge the picture's edge is looked for
EDGE_POINTS = 15                             # points of an edge seen in both pictures, at least, to measure it
EDGE_MIN = 6.0                               # Lab units between neighbours: a weaker change is no edge to measure
GARMENT_ROI = 0.03                          # m around the trunk (the top) or the trunk and the legs (the trousers) where a garment's colour counts as it
END_ON = 0.9                                 # |sin(phi)| above this: the photo looks along the arms
ARM_NEAR = 0.22                              # m around the model's arm in such a photo: the photo's own arm may lie there (the hand
                                             # 15-20 cm down the chest in Gemini v092's side photos)
PIECE, SPECK_FAR = 0.03, 40                  # a speck: a piece under this share of a garment and over this many px (8 cm) from the other picture's
FIRST = 3                                    # the parts that differ most are the ones to fix this round
HAIR_NEAR = 0.06                             # m around the head's region: the hair's colour further from her head than this is not judged as hair
HEAD_FLOOR = 1.40                            # m: a close-up is compared above the shoulders (1.65 m figure)
SIZE = 1024


def load_glb(path, textured=False):
    """(vertices, faces, one BGR colour per face) of the model in the file, node transforms applied.
    textured=True: a fourth value for paint(): (uv of every face corner (F, 3, 2), texture index per face, [BGR textures])"""
    import trimesh
    scene = trimesh.load(path, force='scene', process=False)
    Vs, Fs, Cs, UVs, Ts, texs, off = [], [], [], [], [], [], 0
    for m in scene.dump(concatenate=False):
        V, F = np.asarray(m.vertices, float), np.asarray(m.faces)
        mat = getattr(m.visual, 'material', None)
        img = getattr(mat, 'baseColorTexture', None) or getattr(mat, 'emissiveTexture', None) or getattr(mat, 'image', None)
        uv = getattr(m.visual, 'uv', None)
        if img is None or uv is None or len(F) < 100 or getattr(mat, 'alphaMode', None) in ('BLEND', 'MASK'):
            continue                                   # helper geometry without a texture; the see-through eyelashes
        tex = cv2.cvtColor(np.asarray(img.convert('RGB')), cv2.COLOR_RGB2BGR); h, w = tex.shape[:2]
        c = np.asarray(uv, float)[F].mean(1)
        Cs.append(tex[np.clip(((1 - c[:, 1]) * h).astype(int), 0, h - 1), np.clip((c[:, 0] * w).astype(int), 0, w - 1)])
        UVs.append(np.asarray(uv, float)[F]); Ts.append(np.full(len(F), len(texs))); texs.append(tex)
        Vs.append(V); Fs.append(F + off); off += len(V)
    if not Vs:
        raise ValueError(f'{path}: no textured mesh')
    if textured:
        return np.vstack(Vs), np.vstack(Fs), np.vstack(Cs), (np.vstack(UVs), np.concatenate(Ts), texs)
    return np.vstack(Vs), np.vstack(Fs), np.vstack(Cs)


# the regions of the body, from the model's own skeleton: every piece of the surface belongs to the bone it lies
# nearest to (distance over the limb's usual radius, so the side of the chest is the torso, not the upper arm)
REGIONS = (
    ('頭', 0.13, (('Neck', 'Head'), ('Head', 'HeadTop_End'))),      # with the neck: the head joint sits above the jaw
    ('軀幹', 0.16, (('Hips', 'Spine'), ('Spine', 'Spine1'), ('Spine1', 'Spine2'), ('Spine2', 'Neck'),
                  ('LeftShoulder', 'LeftArm'), ('RightShoulder', 'RightArm'), ('Hips', 'LeftUpLeg'), ('Hips', 'RightUpLeg'))),
    ('左上臂', 0.055, (('LeftArm', 'LeftForeArm'),)), ('左前臂', 0.045, (('LeftForeArm', 'LeftHand'),)),
    ('左手', 0.05, (('LeftHand', 'LeftHandEnd'), ('LeftHand', 'LeftHandMiddle4'), ('LeftHand', 'LeftHandMiddle3'))),
    ('右上臂', 0.055, (('RightArm', 'RightForeArm'),)), ('右前臂', 0.045, (('RightForeArm', 'RightHand'),)),
    ('右手', 0.05, (('RightHand', 'RightHandEnd'), ('RightHand', 'RightHandMiddle4'), ('RightHand', 'RightHandMiddle3'))),
    ('左大腿', 0.09, (('LeftUpLeg', 'LeftLeg'),)), ('左小腿', 0.06, (('LeftLeg', 'LeftFoot'),)),
    ('左腳', 0.06, (('LeftFoot', 'LeftToeBase'), ('LeftToeBase', 'LeftToeEnd'), ('LeftToeBase', 'LeftToe_End'))),
    ('右大腿', 0.09, (('RightUpLeg', 'RightLeg'),)), ('右小腿', 0.06, (('RightLeg', 'RightFoot'),)),
    ('右腳', 0.06, (('RightFoot', 'RightToeBase'), ('RightToeBase', 'RightToeEnd'), ('RightToeBase', 'RightToe_End'))),
)


def glb_joints(path):
    """{bone name: position} of the skeleton in the file, in the model's frame (rest pose)"""
    import struct
    with open(path, 'rb') as f:
        magic, _, _ = struct.unpack('<4sII', f.read(12))
        if magic != b'glTF':
            raise ValueError(f'{path}: not a GLB')
        n, kind = struct.unpack('<I4s', f.read(8))
        doc = json.loads(f.read(n))
    nodes = doc.get('nodes', [])

    def local(nd):
        if 'matrix' in nd:
            return np.array(nd['matrix'], float).reshape(4, 4).T
        M = np.eye(4)
        x, y, z, w = nd.get('rotation', (0, 0, 0, 1))
        R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                      [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                      [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        M[:3, :3] = R * np.array(nd.get('scale', (1, 1, 1)), float)[None]
        M[:3, 3] = nd.get('translation', (0, 0, 0))
        return M
    world = {}

    def walk(i, parent):
        world[i] = parent @ local(nodes[i])
        for c in nodes[i].get('children', []):
            walk(c, world[i])
    kids = {c for nd in nodes for c in nd.get('children', [])}
    for i in range(len(nodes)):
        if i not in kids:
            walk(i, np.eye(4))
    joints = {j for sk in doc.get('skins', []) for j in sk.get('joints', [])}
    return {nodes[i].get('name', str(i)).split(':')[-1]: world[i][:3, 3] for i in joints}


def face_regions(V, F, joints):
    """the region (index into REGIONS) of every face: the bone it lies nearest to; None without a skeleton"""
    segs, owner, rad = [], [], []
    for r, (_, radius, pairs) in enumerate(REGIONS):
        for a, b in pairs:
            if a in joints and b in joints:
                segs.append((joints[a], joints[b])); owner.append(r); rad.append(radius)
    if 'Head' in joints and 'HeadTop_End' not in joints:      # no head-top bone: the head reaches up from its joint
        segs.append((joints['Head'], joints['Head'] + np.array([0, 0.18, 0.0]))); owner.append(0); rad.append(REGIONS[0][1])
    if len({*owner}) < 6:
        return None
    P = V[F].mean(1); best = np.full(len(P), np.inf); out = np.zeros(len(P), int)
    for (a, b), o, r in zip(segs, owner, rad):
        ab = b - a; t = np.clip(((P - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
        d = np.linalg.norm(P - (a + t[:, None] * ab), axis=1) / r
        m = d < best
        best[m] = d[m]; out[m] = o
    return out


def render(V, F, C, cam, size=SIZE, full=2048):
    """the model seen by a registered camera: flat face colours, far faces first. (BGR image, mask) at `size`"""
    _, _, f = camera.axes(cam['phi'], cam['th'])
    col, row = camera.project(V, cam)
    tri = V[F]
    front = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]) @ f > 0
    order = np.argsort(camera.depth(tri.mean(1), cam)); order = order[front[order]]
    P = np.round(np.stack([col, row], 1)[F] * (size / full) * 4).astype(np.int32)
    im = np.full((size, size, 3), 255, np.uint8); mk = np.zeros((size, size), np.uint8)
    for i in order:
        cv2.fillConvexPoly(im, P[i], C[i].tolist(), shift=2); cv2.fillConvexPoly(mk, P[i], 1, shift=2)
    return im, mk > 0


def paint(V, F, skin, cam, size=SIZE, full=2048):
    """the model seen by a registered camera with its texture read pixel by pixel (BGR image, mask) at `size`.
    render() gives a face one colour: on the body of the template, whose triangles are 2-3 cm, the edge of a garment
    became a saw of that size and was compared with the photo's clean edge (2.41.0). skin: the fourth value of
    load_glb(textured=True)"""
    UV, which, texs = skin
    _, _, f = camera.axes(cam['phi'], cam['th'])
    col, row = camera.project(V, cam)
    tri = V[F]
    front = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]) @ f > 0
    order = np.argsort(camera.depth(tri.mean(1), cam)); order = order[front[order]]
    xy = np.stack([col, row], 1) * (size / full)
    P = np.round(xy[F] * 4).astype(np.int32)
    ids = np.zeros((size, size, 3), np.uint8)
    for i in order:                                    # the face each pixel shows, as a 24-bit number
        k = int(i) + 1
        cv2.fillConvexPoly(ids, P[i], (k & 255, (k >> 8) & 255, (k >> 16) & 255), shift=2)
    idx = ids[..., 0].astype(np.int64) | (ids[..., 1].astype(np.int64) << 8) | (ids[..., 2].astype(np.int64) << 16)
    mk = idx > 0
    ys, xs = np.nonzero(mk); fi = idx[ys, xs] - 1
    a, b, c = (xy[F[fi, j]] for j in range(3))
    p = np.stack([xs + 0.5, ys + 0.5], 1) - 0.5        # the pixel's centre in the coordinates the faces were drawn in
    v0, v1, v2 = b - a, c - a, p - a
    den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]; den = np.where(np.abs(den) < 1e-9, 1e-9, den)
    l1 = np.clip((v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / den, 0, 1)
    l2 = np.clip((v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / den, 0, 1 - l1)
    uv = (1 - l1 - l2)[:, None] * UV[fi, 0] + l1[:, None] * UV[fi, 1] + l2[:, None] * UV[fi, 2]
    im = np.full((size, size, 3), 255, np.uint8)
    for t, tex in enumerate(texs):
        sel = which[fi] == t
        if sel.any():
            h, w = tex.shape[:2]
            im[ys[sel], xs[sel]] = tex[np.clip(((1 - uv[sel, 1]) * h).astype(int), 0, h - 1), np.clip((uv[sel, 0] * w).astype(int), 0, w - 1)]
    return im, mk


def _feature(im):
    lab = cv2.cvtColor(cv2.GaussianBlur(im, (0, 0), 1.5), cv2.COLOR_BGR2LAB).astype(np.float32)
    return np.stack([0.5 * lab[..., 0], lab[..., 1], lab[..., 2]], -1)        # lightness counts half: light varies


def families(centres):
    """colour clusters -> family index each. Two groups are joined only while every pair in the joined group
    differs in lightness alone and by less than SAME_LIGHT: light and shade of one thing. Dark hair and fair skin
    of about the same hue are not chained together through a middle shade"""
    k = len(centres); L = centres[:, 0] * 2
    close = lambda i, j: (abs(centres[i, 1] - centres[j, 1]) < SAME_HUE and abs(centres[i, 2] - centres[j, 2]) < SAME_HUE
                          and abs(L[i] - L[j]) < SAME_LIGHT)
    groups = [[i] for i in range(k)]
    while True:
        best = None
        for x in range(len(groups)):
            for y in range(x + 1, len(groups)):
                if all(close(i, j) for i in groups[x] for j in groups[y]):
                    d = max(abs(L[i] - L[j]) for i in groups[x] for j in groups[y])
                    if best is None or d < best[0]:
                        best = (d, x, y)
        if best is None:
            break
        _, x, y = best
        groups[x] += groups[y]; del groups[y]
    fam = np.zeros(k, int)
    for n, g in enumerate(sorted(groups, key=min)):
        fam[g] = n
    return fam


def palette(pictures, seed=3, colours=COLOURS):
    """the figure's colours: (cluster centres, family per cluster). pictures: [(BGR image, mask)].
    colours = 2: a head, its dark and its light part (hair, skin), darker first, no joining"""
    rng = np.random.default_rng(seed); X = []
    for im, m in pictures:
        m = cv2.erode(m.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
        f = _feature(im)[m]
        if len(f):
            X.append(f[rng.choice(len(f), min(len(f), 15000), replace=False)])
    X = np.vstack(X).astype(np.float32)
    cv2.setRNGSeed(seed)
    _, _, cen = cv2.kmeans(X, min(colours, len(X)), None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 60, 0.2),
                           5, cv2.KMEANS_PP_CENTERS)
    if colours == 2:
        cen = cen[np.argsort(cen[:, 0])]
        return cen, np.arange(len(cen))
    return cen, families(cen)


def parts(im, mask, cen, fam):
    """label picture: 0 = background, 1.. = family + 1.
    A head (two colours): within RIM px of the outline a pixel is not given the nearest colour but the colour that,
    mixed with the white background, comes nearest to it. Fine hair at the outline of a photo is half hair, half
    background: light, so the nearest colour is the skin, and a ring of 'skin' around the hair differed from a
    model whose hair ends in a clean edge (Gemini avatar_001 v026, back close-up: 11.2 % of the head, 3.7 % with
    this; perfect photos, whose edges are clean, unchanged)"""
    f = _feature(im)
    L = fam[((f[:, :, None, :] - cen[None, None]) ** 2).sum(-1).argmin(-1)]
    if len(cen) == 2 and mask.any():
        rim = mask & (cv2.erode(mask.astype(np.uint8), np.ones((2 * RIM + 1, 2 * RIM + 1), np.uint8)) == 0)
        white = _feature(np.full((1, 1, 3), 255, np.uint8))[0, 0]
        x = f[rim] - white; dist = []
        for c in cen:                                  # distance to the line from white to this colour
            v = c - white; t = np.clip(x @ v / max(float(v @ v), 1e-9), 0, 1)
            dist.append(np.linalg.norm(x - t[:, None] * v, axis=1))
        L[rim] = fam[np.argmin(dist, 0)]
    L = cv2.medianBlur(L.astype(np.uint8) + 1, 7)
    L[~mask] = 0
    return L


def unmatched(a, b, tol=TOLERANCE):
    """mask: pixels of a part that lie farther than tol / 2 px from the same part in the other picture, both ways"""
    k = np.ones((tol, tol), np.uint8)
    return (a & (cv2.dilate(b.astype(np.uint8), k) == 0)) | (b & (cv2.dilate(a.astype(np.uint8), k) == 0))


def region_map(V, F, region, cam, photo, model, full):
    """every pixel of the figure (photo or model) -> the region of the body it belongs to, 1.. (0 = background).
    The model's regions are drawn with the camera; a pixel only the photo has takes the nearest region"""
    fig = photo | model
    if region is None:
        return fig.astype(np.uint8)
    lut = np.stack([np.arange(1, len(REGIONS) + 1)] * 3, 1).astype(np.uint8)
    im, mk = render(V, F, lut[region], cam, photo.shape[0], full)
    R = np.where(mk, im[..., 0], 0).astype(np.uint8)
    _, lb = cv2.distanceTransformWithLabels((R == 0).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    ys, xs = np.nonzero(R); src = np.zeros(lb.max() + 1, np.uint8); src[lb[ys, xs]] = R[ys, xs]
    return np.where(fig, np.where(R > 0, R, src[lb]), 0).astype(np.uint8)


def edge_distance(a, b):
    """mean distance (px) between the outlines of two masks, both ways; None when one of them has no outline"""
    def edge(m):
        return m & (cv2.erode(m.astype(np.uint8), np.ones((3, 3), np.uint8)) == 0)
    ea, eb = edge(a), edge(b)
    if not ea.any() or not eb.any():
        return None
    da = cv2.distanceTransform((~eb).astype(np.uint8), cv2.DIST_L2, 5)[ea]
    db = cv2.distanceTransform((~ea).astype(np.uint8), cv2.DIST_L2, 5)[eb]
    return float(np.r_[da, db].mean())


def main_pieces(mask, other, share=PIECE, far=SPECK_FAR):
    """a garment without its specks: a connected piece is dropped when it is small (under `share` of the garment) and
    nowhere near the same garment in the other picture (over `far` px). v031 (2026-11-29): a few dark pixels in the
    hair bun of the back photo took the trousers' colour; 30 cm from the trousers, their outline alone made the mean
    distance 15 mm with the waistband exactly in place. A strap is small too, but it has the other picture's strap
    beside it: it stays, and a strap drawn 3 cm off still counts"""
    n, lab, st, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    if n <= 2 or not other.any():
        return mask
    near = cv2.distanceTransform((~other).astype(np.uint8), cv2.DIST_L2, 5) <= far
    keep = [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] >= share * mask.sum() or near[lab == i].any()]
    return np.isin(lab, keep)


def differs(a, b, tol=TOLERANCE):
    """pixels of a part that lie farther than tol / 2 px from the same part in the other picture, both ways"""
    k = np.ones((tol, tol), np.uint8)
    return int((a & (cv2.dilate(b.astype(np.uint8), k) == 0)).sum() + (b & (cv2.dilate(a.astype(np.uint8), k) == 0)).sum())


def names(cen, fam, front_head, back_head, front_body):
    """a word for every family: the skin (middle of the face in the frontal close-up), the hair (upper back of the
    head in the back close-up), garments by where they sit in the frontal full-body photo. label pictures in"""
    n = fam.max() + 1; out = {}

    def most(L, rows, cols, skip=()):
        ys, xs = np.nonzero(L)
        if not len(ys):
            return None
        y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
        box = L[int(y0 + rows[0] * (y1 - y0)):int(y0 + rows[1] * (y1 - y0)), int(x0 + cols[0] * (x1 - x0)):int(x0 + cols[1] * (x1 - x0))]
        cnt = np.bincount(box[box > 0], minlength=n + 1)
        for s in skip:
            cnt[s + 1] = 0
        return int(cnt.argmax()) - 1 if cnt.sum() else None
    skin = most(front_head, (0.45, 0.75), (0.35, 0.65)) if front_head is not None else None
    hair = most(back_head, (0.05, 0.45), (0.25, 0.75), skip=() if skin is None else (skin,)) if back_head is not None else None
    if skin is not None:
        out[skin] = '皮膚'
    if hair is not None:
        out[hair] = '頭髮'
    ys = np.nonzero(front_body.any(1))[0] if front_body is not None else []
    used = {}
    for k in range(n):
        if k in out:
            continue
        # a shade between the hair's and the skin's colour (the shadow under the chin, a highlight in the hair)
        near = [j for j in (skin, hair) if j is not None and
                np.abs(cen[fam == k][:, 1:].mean(0) - cen[fam == j][:, 1:].mean(0)).max() < 1.5 * SAME_HUE]
        where = None
        if len(ys):
            r = np.nonzero((front_body == k + 1).any(1))[0]
            where = (r.mean() - ys[0]) / max(1, ys[-1] - ys[0]) if len(r) else None
        if near and (where is None or (front_body == k + 1).sum() < 0.03 * (front_body > 0).sum()):
            base = '膚色與髮色之間的顏色'
        elif where is None:
            base = '其他顏色'
        else:
            base = '上身的衣物' if where < 0.40 else '下身的衣物'          # the waist is about 0.4 of the height down
        used[base] = used.get(base, 0) + 1
        out[k] = base if used[base] == 1 else f'{base} {used[base]}'
    return [out[k] for k in range(n)]


def garment_zones(photos, work, V, F):
    """which garment every face of the product lies under, by the figure's garment outline (figure_garments: the one
    set of garment edges on her model, found from her garment pictures): per face 0 none, 1 the top, 2 the trousers;
    None when the figure has no garment pictures. The person, 2026-12-03: 「使用剛剛的輪廓圖處理分區」. The model, cut
    along the outline, is stood where the product stands (same height, same axis, same middle of the trunk) and every
    face of the product takes what the nearest point of the model wears"""
    try:
        import figure_garments
        import guides
        import shape_guide
        from scipy.spatial import cKDTree
        d = os.path.abspath(photos); lock = None
        for _ in range(4):                             # the figure's own model, when its folder has one locked
            if os.path.isfile(os.path.join(d, 'model_lock.json')):
                lock = json.load(open(os.path.join(d, 'model_lock.json'), encoding='utf-8')); break
            d = os.path.dirname(d)
        if lock:
            guides.the_model(dict(lock.get('build') or {}, follow=bool(lock.get('fitted_to')), fitted=lock.get('fitted_to')), os.path.join(d, 'model'))
        P = guides.Photos(photos); m0 = P.mask(guides.FULL[0])
        if m0 is None:
            return None
        L = guides.front_lines(m0); G = figure_garments.of(P, L, os.path.join(work, 'garment_cache'))
        if not G or not G.get('curves'):
            return None
        (Vm, Fm), _ = figure_garments.model_level(L); Vc, Fc, faces = figure_garments.cut(G, Vm, Fm)
        wear = np.zeros(len(Vc), np.uint8)
        for i, kind in enumerate(figure_garments.KINDS):
            if kind in faces:
                wear[np.unique(Fc[faces[kind]])] = i + 1
        body = np.unique(F); lo = V[body, 1].min(); tall = float(np.ptp(V[body, 1]))
        X = (V - [(V[body, 0].min() + V[body, 0].max()) / 2, lo, 0]) / tall
        trunk = X[body][np.abs(X[body, 0]) < 0.06][:, 2]; X[:, 2] -= (trunk.min() + trunk.max()) / 2
        _, near = cKDTree(Vc).query(X[F].mean(1))
        return wear[near]
    except Exception as error:                         # no garment pictures, no model: the parts by their colours alone
        print(f'  （分區：沒有衣服輪廓可用，只照顏色分：{type(error).__name__}: {error}）')
        return None


ZONE_NAMES = ['皮膚', '頭髮', '上身的衣物', '下身的衣物']      # model_zones' labels 1-4
COVERED = 0.008                                 # m: her skin this close under a garment of her model is the garment's


def model_zones(work):
    """her model as it lies in the product (vertices, faces, label per face: 1 her skin, 2 her hair, 3 the top, 4 the
    trousers), or None when the model wears nothing or the run did not keep it. The person, 2026-12-05: 「不要再用顏色區
    分」「有輪廓圖」: what part of her a pixel is comes from her model, not from colour groups. The product's body is the
    fitted body of her model (mh_fit.npz, the same mesh; its head was replaced), so what the model wears lies on it
    as it lies on the model; the head and the hair are the ones headfuse laid on the product (model_head.npz)"""
    try:
        import model_wear
        import shape_guide
        from scipy.spatial import cKDTree
        rec = json.load(open(os.path.join(work, 'mh_model.json'), encoding='utf-8'))
        build = rec.get('build') or {}; wear = model_wear.worn(build); fit = model_wear.fitted(build)
        if not wear:
            return None
        prep = np.load(os.path.join(work, 'mh_prep.npz'), allow_pickle=True); body = prep['body']
        p = np.load(os.path.join(work, 'mh_fit.npz'))['posed']; W = np.c_[p[:, 0], p[:, 2], -p[:, 1]]
        F0 = shape_guide.template_faces(prep); F0 = F0[body[F0].all(1)]
        head = None
        if os.path.isfile(os.path.join(work, 'model_head.npz')):
            head = np.load(os.path.join(work, 'model_head.npz'))
            F0 = F0[(W[F0][:, :, 1] < float(head['cut'])).any(1)]          # its head is the one laid on the product
        parts = []
        sheets = {}
        for k in ('top', 'bottom'):
            if wear.get(k):
                hv, hf = model_wear.on(k, wear[k], W); sheets[k] = (np.asarray(hv), np.asarray(hf))
        skin = np.ones(len(F0), bool)
        for hv, hf in sheets.values():                # the skin a garment covers is not drawn (it showed through as specks)
            pts = np.r_[hv, hv[hf].mean(1)]
            skin &= cKDTree(pts).query(W[F0].mean(1))[0] > COVERED
        parts.append((W, F0[skin], 1))
        if head is not None:
            parts.append((head['head_v'], head['head_f'], 1))
            if len(head['wig_f']):
                parts.append((head['wig_v'], head['wig_f'], 2))
        elif wear.get('hair'):
            hv, hf = model_wear.on('hair', wear['hair'], W, fit=fit); parts.append((np.asarray(hv), np.asarray(hf), 2))
        for k, lab in (('top', 3), ('bottom', 4)):
            if k in sheets:
                parts.append(sheets[k] + (lab,))
        off = np.cumsum([0] + [len(q[0]) for q in parts])
        Vm = np.vstack([np.asarray(q[0], float) for q in parts]); Fm = np.vstack([np.asarray(q[1]) + o for q, o in zip(parts, off)])
        return Vm, Fm, np.concatenate([np.full(len(q[1]), q[2], np.uint8) for q in parts])
    except Exception as error:
        print(f'  （分區：沒有模型的輪廓可用：{type(error).__name__}: {error}）')
        return None


def zone_picture(model, cam, figure, full):
    """every pixel of the figure (photo or product, `figure`) -> what part of her model it is (ZONE_NAMES, 1-4; 0 not
    the figure): her model drawn with the camera; a pixel of the figure the model does not cover takes the nearest"""
    Vm, Fm, lab = model
    lut = np.zeros((5, 3), np.uint8); lut[:, 0] = np.arange(5) * 50
    im, mk = render(Vm, Fm, lut[lab], cam, figure.shape[0], full)
    Z = np.where(mk, np.round(im[..., 0] / 50.0), 0).astype(np.uint8)
    if not Z.any():
        return np.zeros(figure.shape, np.uint8)
    # the hair is cards and a garment's sheet stands off the skin here and there: the edges come out in steps and the
    # skin shows through a garment in specks (v151). Smoothed, and a speck of skin inside a part is that part (the
    # keyhole in the back of her top is a twentieth of it, and stays)
    k = 2 * max(1, int(round(figure.shape[0] / 300))) + 1
    Z = np.where(mk, cv2.medianBlur(Z, k), 0).astype(np.uint8)
    for z in (2, 3, 4):
        part = (Z == z).astype(np.uint8)
        if not part.any():
            continue
        n_, lab_, st, _ = cv2.connectedComponentsWithStats(((Z != z) & mk).astype(np.uint8), connectivity=4)
        h_, w_ = Z.shape; filled = part.copy(); fm = np.zeros((h_ + 2, w_ + 2), np.uint8)
        cv2.floodFill(filled, fm, (0, 0), 1)                         # all that the outside reaches
        inside = filled == 0                                           # holes of the part
        for i in range(1, n_):
            if st[i, cv2.CC_STAT_AREA] < 0.03 * part.sum() and inside[lab_ == i].all():
                Z[lab_ == i] = z
    _, lb = cv2.distanceTransformWithLabels((Z == 0).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    ys, xs = np.nonzero(Z); src = np.zeros(lb.max() + 1, np.uint8); src[lb[ys, xs]] = Z[ys, xs]
    return np.where(figure, np.where(Z > 0, Z, src[lb]), 0).astype(np.uint8)


def edge_offsets(img, Z, a, b, keep, reach, step=4):
    """where the edge between parts a and b of her model (Z) lies in a picture: along the line across the model's edge,
    the place within `reach` px where the colour changes most (Lab, the change between neighbours, smoothed); per
    point of the model's edge every `step` px: (x, y, offset in px or nan). The model says where to look; the picture
    says where the edge is"""
    A = (Z == a).astype(np.float32); Bm = Z == b
    edge = (cv2.dilate(A, np.ones((3, 3), np.uint8)) > 0) & Bm & keep
    ys, xs = np.nonzero(edge)
    if len(ys) < 10:
        return np.zeros((0, 3))
    order = np.lexsort((xs, ys))[::step]; ys, xs = ys[order], xs[order]
    sm = cv2.GaussianBlur(A, (0, 0), 3); gy, gx = np.gradient(sm)
    n = np.stack([gx[ys, xs], gy[ys, xs]], 1); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)      # toward a
    lab_ = cv2.cvtColor(cv2.GaussianBlur(img, (0, 0), 1.2), cv2.COLOR_BGR2LAB).astype(np.float32)
    t = np.arange(-reach, reach + 1, dtype=np.float32)
    X = np.clip(xs[:, None] + n[:, :1] * t[None], 0, img.shape[1] - 1); Y = np.clip(ys[:, None] + n[:, 1:] * t[None], 0, img.shape[0] - 1)
    prof = cv2.remap(lab_, X.astype(np.float32), Y.astype(np.float32), cv2.INTER_LINEAR)        # (points, 2 reach + 1, 3)
    ch = np.linalg.norm(np.diff(prof, axis=1), axis=2)
    ch = (ch[:, :-2] + ch[:, 1:-1] + ch[:, 2:]) / 3
    best = ch.argmax(1); strong = ch.max(1) > EDGE_MIN
    i = np.clip(best, 1, ch.shape[1] - 2); r_ = np.arange(len(ch))
    l_, c_, h_ = ch[r_, i - 1], ch[r_, i], ch[r_, i + 1]
    sub = np.clip(0.5 * (l_ - h_) / np.where(np.abs(l_ - 2 * c_ + h_) > 1e-6, l_ - 2 * c_ + h_, 1e-6), -0.5, 0.5)   # the peak between pixels
    off = np.where(strong, t[1:-2][i] + 0.5 + sub, np.nan)
    return np.c_[xs, ys, off]


def zone_map(V, F, zone, cam, figure, full):
    """every pixel of the figure -> the garment zone it lies in (0 none, 1 the top, 2 the trousers): the product's zones
    drawn with the camera; a pixel only the photo has takes the nearest"""
    lut = np.stack([np.arange(0, 3)] * 3, 1).astype(np.uint8) + 1
    im, mk = render(V, F, lut[zone], cam, figure.shape[0], full)
    Z = np.where(mk, im[..., 0], 0).astype(np.uint8)
    if not Z.any():
        return np.zeros(figure.shape, np.uint8)
    _, lb = cv2.distanceTransformWithLabels((Z == 0).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    ys, xs = np.nonzero(Z); src = np.zeros(lb.max() + 1, np.uint8); src[lb[ys, xs]] = Z[ys, xs]
    return np.where(figure, np.where(Z > 0, Z, src[lb]), 1).astype(np.uint8) - 1


def _solid(m, share=0.1):
    """a garment's mask as one piece: its holes filled, pieces under `share` of it dropped"""
    if not m.any():
        return m
    n, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=8)
    big = [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] >= share * m.sum()]
    keep = np.isin(lab, big).astype(np.uint8)
    flood = keep.copy(); h, w = keep.shape; mask = np.zeros((h + 2, w + 2), np.uint8)
    cv2.floodFill(flood, mask, (0, 0), 1)
    return (keep > 0) | (flood == 0)


def model_colours(photos):
    """the garment colours of the figure's model ({'top': '#rrggbb', 'bottom': ...}) from the model_lock.json in the
    photos' folder or the ones above it; {} when there is none"""
    d = os.path.abspath(photos)
    for _ in range(4):
        f = os.path.join(d, 'model_lock.json')
        if os.path.isfile(f):
            try:
                return dict((json.load(open(f, encoding='utf-8')).get('build') or {}).get('colours') or {})
            except (OSError, ValueError):
                return {}
        d = os.path.dirname(d)
    return {}


def garment_hue(L, im, cen, fam, skin, garment, colour):
    """a label picture in which a pixel taken for her skin is the garment when its hue (Lab a, b: lightness left out)
    lies nearer the garment colour of her model than any shade of her skin. Gemini avatar_001 v150: the dusty-pink
    top (#9e7377) and her skin were one colour family; only the top's shaded band was 'the top', in the photo on one
    side and in the product on the other, and its edge was 12-48 mm off where the garment itself was 2-10 mm"""
    h = colour.lstrip('#')
    ref = _feature(np.array([[[int(h[4:6], 16), int(h[2:4], 16), int(h[0:2], 16)]]], np.uint8))[0, 0]
    f = _feature(im)
    sk = cen[fam == skin][:, 1:]
    ds = ((f[:, :, None, 1:] - sk[None, None]) ** 2).sum(-1).min(-1)
    dt = ((f[..., 1:] - ref[1:]) ** 2).sum(-1)
    flip = cv2.medianBlur(((L == skin + 1) & (dt < ds)).astype(np.uint8), 7) > 0
    out = L.copy(); out[flip & (L > 0)] = garment + 1
    return out


def _by_zone(L, Z, names_):
    """a label picture read with the garment outline: inside a garment's zone a pixel is that garment unless it has the
    colour of her skin (her skin showing where the garment should be is a difference; a shade of the garment that fell
    into another colour group is not)"""
    out = L.copy(); skin = names_.index('皮膚') + 1 if '皮膚' in names_ else -1
    for z, word in ((1, '上身的衣物'), (2, '下身的衣物')):
        if word in names_:
            out[(Z == z) & (L > 0) & (L != skin)] = names_.index(word) + 1
    return out


def _hair_on_the_head(L, hair, head_zone):
    """a label picture in which hair is only on and around her head (`head_zone`): a pixel labelled hair elsewhere
    takes the label nearest to it that is not hair"""
    off = (L == hair) & ~head_zone; other = (L > 0) & (L != hair)
    if not off.any() or not other.any():
        return L
    _, lb = cv2.distanceTransformWithLabels((~other).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    src = np.zeros(lb.max() + 1, L.dtype); src[lb[other]] = L[other]
    out = L.copy(); out[off] = src[lb[off]]
    return out


def compare(work, photos, glb, picture=None):
    """{'parts': [names], 'views': [{view, kind, level, worst, parts: {name: (photo %, model %, differs %)}}], 'level'}"""
    cams = json.load(open(os.path.join(work, 'cams33.json')))
    views = [n for n, c in sorted(cams.items()) if c.get('kind') in ('main', 'head') + TILT_KINDS]
    V, F, C, skin = load_glb(glb, textured=True)
    shots = {}
    for n in views:
        im = cv2.imread(os.path.join(photos, n + '.jpg')); m = cv2.imread(os.path.join(work, f'mask_{n}.png'), 0)
        if im is None or m is None:
            continue
        full = m.shape[0]
        ph = cv2.resize(im, (SIZE, SIZE), interpolation=cv2.INTER_AREA)
        pm = cv2.resize(m, (SIZE, SIZE), interpolation=cv2.INTER_NEAREST) > 0
        rim, rm = paint(V, F, skin, cams[n], SIZE, full)
        if cams[n].get('kind') == 'head':              # the head and neck: above the shoulders
            cut = int((cams[n]['cv'] - cams[n]['s'] * HEAD_FLOOR) * SIZE / full)
            pm[max(cut, 0):] = False; rm[max(cut, 0):] = False
        shots[n] = (ph, pm, rim, rm)
    if not shots:
        return dict(parts=[], views=[], level='PASS')
    kind = lambda n: 'head' if cams[n].get('kind') == 'head' else 'tilt' if cams[n].get('kind') in TILT_KINDS else 'main'
    pal, lab, nm, diffmaps = {}, {}, {}, {}
    model = model_zones(work); zones = {}
    if model is not None:
        # what part of her every pixel is, from her model seen with the photo's own camera (the person, 2026-12-05:
        # 「不要再用顏色區分」「有輪廓圖」): one label picture for the photo and the product alike, so they differ where
        # their outlines do; where her garments' and her hair's edges lie in each is measured below, from the pictures
        for n, (ph_, pm_, rim_, rm_) in shots.items():
            full_ = cv2.imread(os.path.join(work, f'mask_{n}.png'), 0).shape[0]
            Z = zone_picture(model, cams[n], pm_ | rm_, full_); zones[n] = Z
            lab[n] = (np.where(pm_, Z, 0).astype(np.uint8), np.where(rm_, Z, 0).astype(np.uint8))
        nm = {k: list(ZONE_NAMES) for k in ('main', 'head', 'tilt')}
    else:                                              # no model of hers to part by: the colour groups, as before 2.66.25
        for k in ('main', 'head'):
            mine = [n for n in shots if kind(n) == k]
            if not mine:
                continue
            pal[k] = palette([(shots[n][0], shots[n][1]) for n in mine], colours=2 if k == 'head' else COLOURS)
            for n in mine + ([m for m in shots if kind(m) == 'tilt'] if k == 'main' else []):      # the tilted rings: the level ring's colours
                lab[n] = (parts(shots[n][0], shots[n][1], *pal[k]), parts(shots[n][2], shots[n][3], *pal[k]))
        pick = lambda tag: next((lab[n][0] for n in shots if kind(n) == 'main' and tag in n), None)
        if 'main' in pal:                                  # the skin and the hair of the full-body photos: where the
            front = pick('_000deg'); back = pick('_180deg')    # head is (the top 13 % of the figure)
            top = lambda L: None if L is None else np.where(np.arange(L.shape[0])[:, None] < np.nonzero(L.any(1))[0][0] + 0.13 * np.ptp(np.nonzero(L.any(1))[0]), L, 0)
            nm['main'] = nm['tilt'] = names(pal['main'][0], pal['main'][1], top(front), top(back), front)
            # a garment of about her skin's colour: what of her 'skin' has the hue of her model's garment is the garment
            worn_colours = model_colours(photos); fams = nm['main']
            if '皮膚' in fams:
                for key, word in (('top', '上身的衣物'), ('bottom', '下身的衣物')):
                    if worn_colours.get(key) and word in fams:
                        sk, g_ = fams.index('皮膚'), fams.index(word)
                        for n in [m for m in lab if kind(m) in ('main', 'tilt')]:
                            lab[n] = (garment_hue(lab[n][0], shots[n][0], *pal['main'], sk, g_, worn_colours[key]),
                                      garment_hue(lab[n][1], shots[n][2], *pal['main'], sk, g_, worn_colours[key]))
        if 'head' in pal:
            nm['head'] = ['頭髮', '皮膚'][:len(pal['head'][0])]
    try:
        region = face_regions(V, F, glb_joints(glb))
    except Exception:                                  # a model without a readable skeleton: one region, the figure
        region = None
    worn = garment_zones(photos, work, V, F) if model is None else None
    rows, garments = [], []
    for n, (Lp, Lr) in lab.items():
        head = kind(n) == 'head'
        tot = max(1, int((Lp > 0).sum()))
        full = cv2.imread(os.path.join(work, f'mask_{n}.png'), 0).shape[0]
        R = region_map(V, F, region, cams[n], Lp > 0, shots[n][3], full)
        # the hair's colour away from her head is not judged as hair. The shaded part of a dusty-pink top fell into
        # the auburn hair's colour group, in the photo in one place and in the product in another, and the trunk
        # 'differed' by 2.5-4.9 % of the figure in every diagonal view (Gemini avatar_001: 4 FAIL and 5 WARN of gate 4
        # were this). Within HAIR_NEAR of the head's region the labels stand; further away a pixel of that colour is
        # what lies around it, in the photo and in the product alike. (Long hair lying on the trunk is then not
        # compared as hair there: its outline still is, by the figure's outline)
        # the parts by the garment outline first (the person, 2026-12-03: 「使用剛剛的輪廓圖處理分區」): what lies inside a
        # garment's outline, on the model, is that garment in the photo and in the product alike
        if worn is not None and not head:
            Z = zone_map(V, F, worn, cams[n], (Lp > 0) | (Lr > 0), full)
            Lp, Lr = _by_zone(Lp, Z, nm[kind(n)]), _by_zone(Lr, Z, nm[kind(n)]); lab[n] = (Lp, Lr)
        if model is None and region is not None and not head and '頭髮' in nm[kind(n)]:
            rad = max(1, int(round(HAIR_NEAR * cams[n]['s'] * Lp.shape[0] / full)))
            zone = cv2.dilate((R == 1).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * rad + 1, 2 * rad + 1))) > 0
            h_ = nm[kind(n)].index('頭髮') + 1
            Lp, Lr = _hair_on_the_head(Lp, h_, zone), _hair_on_the_head(Lr, h_, zone); lab[n] = (Lp, Lr)
        # 1. the difference over the whole figure: where a part lies in one picture and not in the other
        bad = np.zeros(Lp.shape, bool); by_part = {}
        for k, word in enumerate(nm[kind(n)]):
            a, b = Lp == k + 1, Lr == k + 1
            if a.sum() < MIN_PART * tot and b.sum() < MIN_PART * tot:
                continue
            d = unmatched(a, b)
            bad |= d; by_part[word] = d
        bad = cv2.morphologyEx(bad.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
        # 2. split by the regions of the body the model's joints give (R, above)
        # a photo that looks along the arms draws its arm across the chest where the model's arm is a small disc at the
        # shoulder: what differs there is the arm's place, not the torso (the bake does not paint the torso right around the
        # model's arm either: whopaints.py). Gemini v091 / v092: the trunk 4-8% off in every side view, all of it around the arm
        near = None
        if region is not None and not head and abs(np.sin(np.radians(cams[n]['phi']))) > END_ON:
            arms = np.isin(R, [i + 1 for i, r_ in enumerate(REGIONS) if r_[0][-2:] in ('上臂', '前臂') or r_[0].endswith('手')])
            rad = max(1, int(round(ARM_NEAR * cams[n]['s'] * Lp.shape[0] / full)))
            near = cv2.dilate(arms.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * rad + 1, 2 * rad + 1))) > 0
            bad &= ~near
        row = {}
        for r in range(1, int(R.max()) + 1):
            area = int((R == r).sum())
            if area < MIN_REGION * tot:
                continue
            d = bad & (R == r)
            main = max(by_part, key=lambda w: int((by_part[w] & d).sum())) if by_part and d.any() else ''
            # (the region's share of the figure, the share of the region that differs, the part that differs most,
            #  that difference as a share of the figure)
            row[REGIONS[r - 1][0] if region is not None else '全身'] = (100 * area / tot, 100 * d.sum() / area, main,
                                                                    100 * d.sum() / tot)
        judged = {k: (v[1] if head else v[3]) for k, v in row.items() if not head or k in ('頭', '全身')}
        worst = max(judged.items(), key=lambda kv: kv[1]) if judged else ('', 0.0)
        lo, hi = (HEAD_PASS, HEAD_FAIL) if head else (TILT_PASS, TILT_FAIL) if kind(n) == 'tilt' else (LEVEL_PASS, LEVEL_FAIL)
        level = 'FAIL' if worst[1] > 100 * hi else 'WARN' if worst[1] > 100 * lo else 'PASS'
        rows.append(dict(view=n, kind=kind(n), level=level, worst=worst[0], value=round(float(worst[1]), 2),
                         differs=round(100 * bad.sum() / tot, 2),
                         regions={k: [round(float(v[0]), 1), round(float(v[1]), 1), v[2], round(float(v[3]), 2)]
                                  for k, v in row.items()}))
        diffmaps[n] = (bad, R)
        if kind(n) == 'main':
            # 3. the garments one by one: how far the edge of each lies from the photo's (2.41.0). The share of the
            # figure that differs is small for a strap two centimetres off; its distance is not
            mm = 1000 * full / (cams[n]['s'] * Lp.shape[0]); items = {}
            # Not on her head, and not where a photo that looks along the arms draws its arm across the chest: the
            # colour of the top takes in her lips, brows and the edges of her hair, in the photo and in the product,
            # and their outlines counted as the top's (Gemini avatar_001 v150: the top 12-36 mm off in the level views,
            # its own outline 3-10 mm; 6 FAIL of gate 4 were this)
            off = (R == 1) if region is not None else np.zeros(Lp.shape, bool)
            if near is not None:
                off = off | near
            if model is not None:
                # each edge of her model (the top's, the trousers' against her skin) looked for in the photo
                # and in the product across the model's edge: how far apart the two are, the median of its points
                ph_, pm_, rim_, rm_ = shots[n]; Z = zones[n]
                keep = cv2.erode((pm_ & rm_).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
                if near is not None:
                    keep &= ~near
                reach = max(4, int(round(EDGE_REACH * cams[n]['s'] * Lp.shape[0] / full)))
                # the garments only: on the back of her head the edge found in the photo was her ear's, not her hair's
                # (v151 180 deg: 15.5 mm, half of it the ear); her hair's outline is in the differences by part above
                for word, z_ in (('上身的衣物', 3), ('下身的衣物', 4)):
                    P_ = edge_offsets(ph_, Z, z_, 1, keep, reach); Q_ = edge_offsets(rim_, Z, z_, 1, keep, reach)
                    ok = np.isfinite(P_[:, 2]) & np.isfinite(Q_[:, 2]) if len(P_) else np.zeros(0, bool)
                    if ok.sum() >= EDGE_POINTS:
                        items[word] = round(float(np.median(np.abs(P_[ok, 2] - Q_[ok, 2]))) * mm, 1)
            for k, word in enumerate(nm['main'] if model is None else []):
                a, b = (Lp == k + 1) & ~off, (Lr == k + 1) & ~off
                if '衣物' not in word or a.sum() < MIN_PART * tot or b.sum() < MIN_PART * tot:
                    continue
                if region is not None and word in ('上身的衣物', '下身的衣物'):
                    # where the garment can be: the top on the trunk, the trousers on the trunk and the legs (by the
                    # model's joints), GARMENT_ROI around; there as one piece, its holes filled
                    rr = max(1, int(round(GARMENT_ROI * cams[n]['s'] * Lp.shape[0] / full)))
                    on = [i + 1 for i, r_ in enumerate(REGIONS) if r_[0] == '軀幹' or (word == '下身的衣物' and r_[0][1:] in ('大腿', '小腿'))]
                    roi = cv2.dilate(np.isin(R, on).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * rr + 1, 2 * rr + 1))) > 0
                    if word == '上身的衣物':
                        # on the trunk what is not her skin and not the trousers is the top: its shaded side falls into
                        # another colour group, in the photo on one side and in the product on the other (v150, 0-315 deg)
                        other = [names_k + 1 for names_k, w_ in enumerate(nm['main']) if w_ in ('皮膚', '下身的衣物')]
                        a, b = (Lp > 0) & ~np.isin(Lp, other), (Lr > 0) & ~np.isin(Lr, other)
                    a, b = _solid(a & roi & ~off), _solid(b & roi & ~off)
                    if a.sum() < MIN_PART * tot or b.sum() < MIN_PART * tot:
                        continue
                d = edge_distance(main_pieces(a, b), main_pieces(b, a))
                if d is not None:
                    items[word] = round(d * mm, 1)
            if items:
                w = max(items.values())
                garments.append(dict(view=n, items=items, worst=max(items, key=items.get),
                                     level='FAIL' if w > GARMENT_FAIL else 'WARN' if w > GARMENT_PASS else 'PASS'))
    # what to fix this round: the few that differ most, measured against their own limit (a close-up's parts are
    # larger shares of a smaller figure)
    over = sorted(((r['value'] / (100 * {'head': HEAD_FAIL, 'tilt': TILT_FAIL}.get(r['kind'], LEVEL_FAIL)), r['view'])
                   for r in rows if r['level'] == 'FAIL'), reverse=True)
    first = [v for _, v in over[:FIRST]]
    for r in rows:
        r['first'] = r['view'] in first
    level = 'FAIL' if any(r['level'] == 'FAIL' for r in rows) else 'WARN' if any(r['level'] == 'WARN' for r in rows) else 'PASS'
    if picture:
        draw(picture, rows, shots, lab, pal, kind, diffmaps)
    return dict(parts=sorted({w for v in nm.values() for w in v}), views=rows, level=level, first=first, garments=garments)


def draw(path, rows, shots, lab, pals, kind, diffmaps, most=6):
    """the views to fix first, then the ones that differ most: photo, the model, and where they differ (red) over
    the regions of the body (their borders in grey)"""
    limit = lambda r: 100 * {'head': HEAD_FAIL, 'tilt': TILT_FAIL}.get(r['kind'], LEVEL_FAIL)
    order = sorted(rows, key=lambda r: (not r.get('first'), -r['value'] / limit(r)))[:most]
    tiles = []
    for r in order:
        ph, pm, rim, rm = shots[r['view']]; bad, R = diffmaps[r['view']]
        ys, xs = np.nonzero(pm | rm)
        y0, y1, x0, x1 = max(ys.min() - 20, 0), min(ys.max() + 20, SIZE), max(xs.min() - 20, 0), min(xs.max() + 20, SIZE)
        edge = cv2.morphologyEx(R, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0
        cells = []
        for pic in (ph, rim):
            cells.append(pic); marked = (0.45 * pic + 140).clip(0, 255).astype(np.uint8)
            marked[~(pm | rm)] = 255; marked[edge] = (150, 150, 150); marked[bad] = (40, 40, 230)
            cells.append(marked)
        out = []
        for c in (cells[0], cells[2], cells[1]):          # photo, model, the difference by region
            c = c[y0:y1, x0:x1]; f = 420 / max(c.shape[:2])
            c = cv2.resize(c, (max(1, int(c.shape[1] * f)), max(1, int(c.shape[0] * f))))
            pad = np.full((420, 420, 3), 255, np.uint8); pad[:c.shape[0], :c.shape[1]] = c
            out.append(pad)
        tiles.append(np.hstack(out))
    cv2.imwrite(path, np.vstack(tiles), [cv2.IMWRITE_JPEG_QUALITY, 88])


def lines(res):
    """the report lines of the acceptance: one per view; the regions of the body, most different first"""
    out = []
    for r in res['views']:
        head = r['kind'] == 'head'
        tilt = r['kind'] == 'tilt'
        lo, hi = (HEAD_PASS, HEAD_FAIL) if head else (TILT_PASS, TILT_FAIL) if tilt else (LEVEL_PASS, LEVEL_FAIL)
        if head:
            reg = [(k, v) for k, v in r['regions'].items() if k in ('頭', '全身')]
            txt = '、'.join(f'{k} {v[1]:.0f}%' for k, v in reg) or '沒有可比的區域'
            rule = f'頭部放大圖：頭這一區對不上的比例應 ≤ {100 * lo:g}%，> {100 * hi:g}% 判 FAIL；完美照片 ≤ {PERFECT["head"]:g}%'
        else:
            reg = sorted(r['regions'].items(), key=lambda kv: -kv[1][3])
            txt = '、'.join(f'{k} {v[3]:.1f}%（該區的 {v[1]:.0f}%）' for k, v in reg[:4] if v[3] >= 0.1) or '各區都對得上'
            rule = (f'{"俯角／仰角圖" if tilt else "全身圖"}：每一區對不上的面積佔整個人物的比例應 ≤ {100 * lo:g}%，> {100 * hi:g}% 判 FAIL；'
                    f'完美照片 ≤ {PERFECT["tilt" if tilt else "main"]:g}%')
        msg = f'[{r["level"]}] {r["view"]} 分區差異: {txt}（整個人物有 {r["differs"]:.1f}% 對不上；{rule}）'
        if r['level'] != 'PASS':
            main = r['regions'][r['worst']][2]
            msg += f' → 成品在這個角度的「{r["worst"]}」和照片對不上' + (f'，主要是{main}' if main else '') + '。'
            if r.get('first'):
                msg += '【這一輪先修】差最多的幾個之一：看 parts_compare.jpg 最上面幾列紅色的地方'
            elif r['level'] == 'FAIL':
                msg += '這一輪先修標了【這一輪先修】的那幾個，重跑後再看這一張'
            else:
                msg += '看 parts_compare.jpg 紅色的地方'
        out.append(msg)
    return out


def garment_lines(res):
    """the report lines of the garments' edges: one per level full-body photo"""
    out = []
    for g in res.get('garments', []):
        txt = '、'.join(f'{k} {v:.1f} mm' for k, v in g['items'].items())
        msg = (f'[{g["level"]}] {g["view"]} 衣物的邊界: {txt}（成品裡這件衣物的邊界和照片裡的平均距離；應 ≤ {GARMENT_PASS:g} mm，'
               f'> {GARMENT_FAIL:g} mm 判 FAIL；完美照片 ≤ {PERFECT_GARMENT:g} mm）')
        if g['level'] != 'PASS':
            msg += (f' → 這張照片的「{g["worst"]}」（領口、肩帶、下襬或褲頭）和成品差最多。成品的衣服是所有照片合起來的結果：'
                    '差得多的那幾張，就是和其他角度畫得不一樣的那幾張')
        out.append(msg)
    return out


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(description='成品與原圖的差異，依關節分區')
    ap.add_argument('work'); ap.add_argument('photos'); ap.add_argument('glb'); ap.add_argument('--out')
    a = ap.parse_args()
    res = compare(a.work, a.photos, a.glb, a.out)
    print('分成：' + '、'.join(res['parts']))
    print('\n'.join(lines(res)))
    if res.get('first'):
        print('這一輪先修：' + '、'.join(res['first']))
    sys.exit(1 if res['level'] == 'FAIL' else 0)
