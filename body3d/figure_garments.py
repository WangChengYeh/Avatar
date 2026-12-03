"""what the figure wears, as ONE set of closed curves on her model, and the model dressed in it (the person, 2026-12-03:
「我要的是 3D 模型只有一套，圖形只是它的投影」; 「只使用正面背面的圖把衣服 3D curve 找出來，然後要兩個 3D curve 接上，變成
完整的 curve」; 「衣服就是讓整個身體突出一些，所以我們能不能幫模型穿衣服」).

The edge of a garment is a curve in space, fixed to the model's surface. It is found from the two photos that define
the figure, the front and the back, and from nothing else: the front photo gives the piece of each edge on the front of
the model, the back photo the piece on the back, and the two are joined over what neither sees (fit). The model then
wears the garment: the surface inside the curves is raised off the body (dress), so the model's own outline and
shading show the clothes. Every picture that shows a garment's edge (a guide, a retouch sheet, a check) is that curve
seen from a camera; nothing else may find garment edges in a photo by itself.

Each point of a curve is kept as a triangle of the model and three weights, so the same set lies on the model however
it stands: in its own pose, or fitted to the photos' outlines. The set is kept beside the figure's model
(`garment_curves.json`, with the model it was found on)."""
import hashlib
import json
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'steps'))
import camera                                           # noqa: E402

FILE = 'garment_curves.json'
VERSION = '31'                # a set found by an older way of finding it is found again
KINDS = {'top': '上身的衣物', 'bot': '下身的衣物'}
MIN_LOOP = 0.10          # of her height: a closed border shorter than this is a patch, not the edge of a garment (an ankle is 0.13 round)
MIN_PATCH = 0.004        # of her height, squared: a patch of worn / not worn smaller than this is taken back (110 cm2 at 165 cm)
SMOOTH = 0.006           # of her height: how far the fitted curve may leave the border it was cut from (rms)
STEP = 0.004             # of her height: the distance between the points a curve is kept as
SEEN = 0.02              # of her height: a vertex this far from what a photo sees at its pixel is seen by that photo
NEAR = 0.025             # of her height: a point of a curve this far from what the camera sees there is in front
FACING = 0.30            # cos: a photo says what a vertex wears only where it looks at it this squarely
MIN_PIECE = 0.012        # of her height: a piece of border shorter than this is noise
KEY = 0.015              # of her height: the distance between the key points an edge is fitted through (2.5 cm)
UP = 0.6                 # a point of the top's border with the garment this much straight above it is on the lower edge
SIDEWAYS = 0.3           # ... this much away from her axis: the neckline; towards it: an armhole
NECK_X = 0.04            # of her height: with the garment below, this near her axis is the neckline, further out an armhole
RUN = 0.02               # of her height: an edge changes no more often than this along a piece of border
WAIST_ABOVE = 0.40       # of her height: a piece of the trousers' border higher than this is the waist
TOUCH = 0.02             # of her height: two pieces of one photo this close, running on into each other, are one curve
JOIN_MAX = 0.15          # of her height: two ends further apart than this are not the same edge
LEGS = 0.68              # of her height: the trousers are below this
WALL = 0.004             # of her height: the vertices this near a curve wall the garment off from her skin (7 mm)
LIFT = 0.004             # of her height: how far a garment stands off the body (7 mm at 165 cm)
OUTLINE_SIGMA = 0.0015   # of her height: how far a garment's fitted outline may leave its pixel outline (1.3 px)
SIDE = 3                 # (on the sheets) the colour of a key point where an edge reaches her body's outline
NEIGH = 0.025            # of her height: the points of one edge are nearer to each other than this (4 cm)
OFF_LINE = 0.007         # of her height: a point further than this off the line of its neighbours is not on the edge (1.2 cm)
AROUND = 0.015           # of her height: the points within this of a point say which way the edge runs there (2.5 cm)
ALONG = 0.02             # of her height: the neighbours that pull a point in are within this of it along the edge (3.3 cm)
ACROSS = 0.012           # ... and within this of it across the edge (2 cm)
CATCH = 0.03             # of her height: a point by itself falls onto a row within this of it (5 cm)
BESIDE_ROW = 0.004       # of her height: ... at most this far along the row from the row's point nearest to it
SOFT = 0.003             # of her height: a neighbour further than this off the curve pulls less (0.5 cm)
STANDS_OUT = 3.0         # ... and this many times as far off as its neighbours are from the curve of theirs
LINK = 0.018             # of her height: two points of one edge that follow each other are nearer than this (3 cm)
GROUP = 8                # a group of linked points smaller than this is away from every edge
ALONE = 3                # a point with fewer other points than this within NEIGH is by itself
SKIN = 3.5               # how far (in spreads of her arms' colour) a pixel of her body may be from that colour and be her skin
AGREE = 0.02             # of her height: a point is on a garment's outline in another picture when it is this near it there (3 cm)
EDGE_ON = 0.35           # |cos|: a vertex the camera sees more edge-on than this is on her outline in its picture
PULL = 0.5               # a vertex of her outline this far (of her height) from the middle of her body along the line of sight counts as half of it further off in the picture
SNAP = 0.03              # of her height: such a point is this near the model's own outline in the picture, or it is none (5 cm)
POINT_RUN = 0.0125       # of her height: along a straight edge, a point every 2 cm (the person, 2026-12-03: 「點再更小更密」)
POINT_TURN = 6.0         # degrees: and one more for every 6 degrees the edge turns
DOT_CM = 0.1             # cm: the radius of a point on a guide
STANDS = 165.0           # cm: the height the figure stands at
FIGURE = 0.846           # of a picture's height: the figure, as the spec has it
DOT = (0, 0, 255)         # BGR: the one colour of the garments' points (the person: 「不用分顏色」)
MERGE = 0.008            # of her height: two key points closer than this are one (1.3 cm)
FIT = 0.002              # of her height: how far the 3D curve may pass a key point by (rms, 3 mm)
MIN_EDGE = 0.01          # of her height: an edge in a picture shorter than this is a speck
BESIDE = 0.005           # of her height: how far outside the garment the photo is looked at for her body (1 cm)
OUTSIDE = 0.025          # of her height: how far outside the garment the model's body is looked for (4 cm: the model
                         # stands within 1-2 cm of the photo, and a garment's side looked at 2 cm out found the model's body)
EDGE_SIGMA = 0.002       # of her height: how far an edge's fitted curve may leave the garment's outline (rms, 3 mm)
GRAZE = 0.30             # cos: (the 3D curves' key points only) a key point the picture's camera sees more edge-on than this is left out
TRUNK = (0.58, 0.20)     # the top is the trunk's: above this height, within this of the axis; below the neck


def _gauss(x):
    mu = x.mean(0); C = np.cov(x.T) + np.eye(x.shape[1])
    return mu, np.linalg.inv(C), np.log(np.linalg.det(C))


def _ll(f, g):
    d = f - g[0]
    return -0.5 * (np.einsum('...i,ij,...j->...', d, g[1], d) + g[2])


def _feat(im):
    """the colour of a pixel as the top is told from skin by: its hue, and a quarter of how light it is (a shadow
    makes skin darker, not pink)"""
    lab = cv2.cvtColor(cv2.GaussianBlur(im, (0, 0), 2.0), cv2.COLOR_BGR2LAB).astype(np.float64)
    return np.stack([lab[..., 1], lab[..., 2], 0.25 * lab[..., 0]], -1)


def _colours(im, m, L):
    """{'top', 'bot', 'skin': the colours of each}, learnt from one photo where each surely is: the band across the
    bust, the thighs, and the arms and the waist"""
    H, W = m.shape; s = L['floor'] - L['top']; row = lambda h: int(L['floor'] - h * s); cx = int(L['cx']); col = lambda x: max(0, min(W, int(cx + x * s)))
    f = _feat(im); inner = cv2.erode(m.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    box = lambda h1, h0, x0, x1: (slice(row(h1), row(h0)), slice(col(x0), col(x1)))
    top = np.zeros((H, W), bool); top[box(0.745, 0.715, -0.07, 0.07)] = True
    bot = np.zeros((H, W), bool); bot[box(0.44, 0.36, -0.10, -0.04)] = True; bot[box(0.44, 0.36, 0.04, 0.10)] = True
    skin = np.zeros((H, W), bool); skin[box(0.80, 0.74, -9, -0.20)] = True; skin[box(0.80, 0.74, 0.20, 9)] = True
    skin[box(0.635, 0.60, -0.07, 0.07)] = True
    got = {k: v & inner for k, v in (('top', top), ('bot', bot), ('skin', skin))}
    return {k: _gauss(f[v]) for k, v in got.items() if v.sum() >= 50}


def _normals(V, F):
    tri = V[F]; N = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); area = np.linalg.norm(N, axis=1) / 2
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    if (np.einsum('ij,ij->i', N, tri.mean(1) - V[np.unique(F)].mean(0)) > 0).mean() < 0.5:
        N = -N
    VN = np.zeros_like(V)
    for k in range(3):
        np.add.at(VN, F[:, k], N)
    return VN / np.maximum(np.linalg.norm(VN, axis=1, keepdims=True), 1e-12), area


class _Mesh:
    """the neighbours of each vertex, for what is spread over the surface"""

    def __init__(self, V, F):
        e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); e = np.unique(np.sort(e, 1), axis=0)
        self.rows = np.r_[e[:, 0], e[:, 1]]; self.cols = np.r_[e[:, 1], e[:, 0]]; self.n = len(V)
        self.deg = np.maximum(np.bincount(self.rows, minlength=self.n).astype(float), 1); self.edges = e
        area = _normals(V, F)[1]; self.area = np.zeros(self.n)
        for k in range(3):
            np.add.at(self.area, F[:, k], area / 3)

    def fill(self, x, known):
        """what no photo sees (the inner thighs, under the arms) takes what is worn around it: without this the
        edge of what is seen was read as an edge of the garment (a loop between the legs)"""
        x = np.where(known, x, 0.0); k = known.astype(float)
        for _ in range(400):
            if k.min() > 0:
                break
            sx = np.zeros(self.n); sk = np.zeros(self.n); np.add.at(sx, self.rows, (x * k)[self.cols]); np.add.at(sk, self.rows, k[self.cols])
            new = (k == 0) & (sk > 0); x = np.where(new, sx / np.maximum(sk, 1e-9), x); k = np.where(new, 1.0, k)
        return x

    def grown(self, on, rings):
        """a set of vertices grown by so many rings of neighbours (rings < 0: shrunk)"""
        on = on.copy() if rings > 0 else ~on
        for _ in range(abs(rings)):
            n = np.zeros(self.n); np.add.at(n, self.rows, on[self.cols].astype(float)); on = on | (n > 0)
        return on if rings > 0 else ~on

    def smooth(self, x, rounds=6):
        for _ in range(rounds):
            s = np.zeros(self.n); np.add.at(s, self.rows, x[self.cols]); x = 0.5 * x + 0.5 * s / self.deg
        return x

    def without_patches(self, x):
        """a patch of worn (or of not worn) smaller than MIN_PATCH is taken back: a garment has no island the size
        of a hand, and skin shows through none (Gemini avatar_001: a strip of 'no trousers' up the inner thigh, where
        the two legs hide each other from every photo)"""
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        on = x > 0.5; same = on[self.edges[:, 0]] == on[self.edges[:, 1]]; e = self.edges[same]
        g = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(self.n, self.n))
        _, comp = connected_components(g, directed=False); size = np.bincount(comp, weights=self.area)
        small = size[comp] < MIN_PATCH
        return np.where(small, np.where(on, 0.0, 1.0), x), int(len(np.unique(comp[small])))


def _side(im, m, L, cam, V, F, VN, mesh, garment=None):
    """what ONE photo (the front or the back) says: (which vertices it sees squarely, {kind: 0-1 per vertex: wears it})"""
    import shape_guide
    size = m.shape[0]; _, _, f = camera.axes(cam['phi'], cam['th']); Xs, _ = shape_guide.surface(V, F, cam, (size, size))
    u, v = camera.project(V, cam); ui = np.clip(np.round(u).astype(int), 0, size - 1); vi = np.clip(np.round(v).astype(int), 0, size - 1)
    rim = 2 * int(round(shape_guide.RIM * size / shape_guide.SIZE / 2)) + 1      # the photo's outermost pixels are mixed with the background
    inner = cv2.erode(m.astype(np.uint8), np.ones((rim, rim), np.uint8)) > 0
    sees = (np.linalg.norm(np.nan_to_num(Xs[vi, ui], nan=9e9) - V, axis=1) < SEEN) & (VN @ f > FACING) & inner[vi, ui]
    # a pinhole in what it sees (one triangle edge-on, one pixel of the outline) would cut a curve in two there
    sees = mesh.grown(mesh.grown(sees, 3), -3)
    if garment is not None:                            # the image tool's picture of her clothes alone (garment_pictures)
        return sees, {k: (v[vi, ui] & sees).astype(float) for k, v in _pieces(garment).items()}
    C = _colours(im, m, L); ft = _feat(im)[vi, ui]; out = {}
    for kind in KINDS:
        if kind not in C or 'skin' not in C:
            continue
        mine = _ll(ft, C[kind]); rest = np.max([_ll(ft, C[k]) for k in C if k != kind], axis=0)
        out[kind] = ((mine > rest) & sees).astype(float)
    return sees, out


def _pieces(garment, hues=None, back=False):
    """{'top', 'bot': mask} of a garment picture: what is not white, in two by colour (the two clusters of its
    colours; the one that sits higher is the top). hues: {'top', 'bot': the hue of each}, as another picture of the
    same clothes has them (the front one): a picture that shows one garment only, or the two side by side (from above),
    is then split by those. back=True: (the masks, the hues found)"""
    import garment_pictures
    m = garment_pictures.worn(garment); lab = cv2.cvtColor(garment, cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
    on = m.reshape(-1); x = np.ascontiguousarray(lab[on][:, 1:])      # the hue only: a shadow on the pink top is darker, not grey
    if hues:
        lbl = (np.linalg.norm(x - np.array(hues['bot']), axis=1) < np.linalg.norm(x - np.array(hues['top']), axis=1)).astype(int); top = 0
    else:
        _, lbl, _ = cv2.kmeans(x, 2, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.5), 4, cv2.KMEANS_PP_CENTERS)
        rows = np.nonzero(on)[0] // garment.shape[1]; lbl = lbl.ravel()
        top = 0 if rows[lbl == 0].mean() < rows[lbl == 1].mean() else 1
        hues = dict(top=x[lbl == top].mean(0).tolist(), bot=x[lbl != top].mean(0).tolist())
    out = {}
    for kind, which in (('top', top), ('bot', 1 - top)):
        k = np.zeros(on.shape, np.uint8); k[np.nonzero(on)[0][lbl == which]] = 1; k = k.reshape(m.shape)
        k = cv2.morphologyEx(k, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        n, cc, st, _ = cv2.connectedComponentsWithStats(k)                  # the garment is its large pieces; specks go
        if n < 2:                                      # this view shows none of this garment
            out[kind] = np.zeros(m.shape, bool); continue
        keep = [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] >= 0.05 * st[1:, cv2.CC_STAT_AREA].max()]
        piece = np.isin(cc, keep).astype(np.uint8)
        # a garment has no holes: what is inside its outline is the garment (a fold or a shadow left a speck of the
        # other colour, and a border round it)
        cs, _ = cv2.findContours(piece, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        full = np.zeros_like(piece); cv2.drawContours(full, cs, -1, 1, -1); out[kind] = full > 0
    return (out, hues) if back else out


def pictures(P):
    """the garment pictures of the figure whose photos P are ({0: picture, 180: picture}), found from the photos' folder
    upward; None, and why, when there are none or they were drawn from other photos than these"""
    import garment_pictures
    import guides
    d = os.path.abspath(P.folder)
    for _ in range(4):
        g = os.path.join(d, garment_pictures.FOLDER)
        if os.path.isdir(g):
            out = {}
            for a, key in ((0, 'front'), (180, 'back')):
                photo, name, word = garment_pictures.NAMES[key]; pic = os.path.join(g, name + '.jpg'); src = os.path.join(g, f'source_{key}.jpg')
                if not os.path.isfile(pic):
                    return None, f'衣服圖還沒有{word}那一張'
                if not os.path.isfile(src) or open(src, 'rb').read() != open(P.path(guides.FULL[a]), 'rb').read():
                    return None, f'衣服圖的{word}是照另一張{word}照畫的（照片換過）'
                out[a] = cv2.imread(pic)
            return out, '衣服圖'
        d = os.path.dirname(d)
    return None, '沒有衣服圖'


def all_pictures(P):
    """every garment picture of the figure whose photos P are, drawn from the photo P has now: {'front' | 'back' |
    'left' | 'right' | 'top': (picture, the photo's name, angle, tilt)} (the person, 2026-12-03: 「衣服的點要正面背面
    左側右側的點」「還要俯視」)"""
    import garment_pictures
    d = os.path.abspath(P.folder); out = {}
    for _ in range(4):
        g = os.path.join(d, garment_pictures.FOLDER)
        if os.path.isdir(g):
            for key, (photo, name, word) in garment_pictures.NAMES.items():
                pic = os.path.join(g, name + '.jpg'); src = os.path.join(g, f'source_{key}.jpg')
                if os.path.isfile(pic) and os.path.isfile(src) and P.has(photo) and open(src, 'rb').read() == open(P.path(photo), 'rb').read():
                    out[key] = (cv2.imread(pic), photo) + tuple(garment_pictures.ANGLES[key])
            break
        d = os.path.dirname(d)
    return out


def _on_outline(q, u, v, edge_on, pull, s):
    """the vertex of the model a point of her outline in a picture is: among the vertices this camera sees edge-on
    (`edge_on`) within SNAP of the point in the picture, the nearest, one further from the middle of her body along the
    camera's line of sight (`pull`) counting as further away. Her outline in a front photo, under her arm, is her
    flank: on a model with a large bust the nearest outline was the side of the breast, 5 cm forward, and the points
    of the armhole there ran off (the person, 2026-12-03: 「腋下的點跑掉了」). -1 when there is none"""
    d = np.hypot(u - q[0], v - q[1]); ok = edge_on & (d <= SNAP * s)
    if not ok.any():
        return -1
    i = np.nonzero(ok)[0]
    return int(i[np.argmin(d[i] / s + PULL * pull[i])])


def skin_of(photo, figure, garment):
    """where a photo shows her skin: of her figure outside the garments, what has the colour of her arms (the part of
    her figure furthest to the left and to the right, which in every photo of the set is her arms or hands). What is
    left is her hair. Seen from above her head and hair lie over her top: the garment's outline against them is where
    they hide it, not an edge of the garment, and has no points (the person, 2026-12-03: 「俯視圖要修」)"""
    body = figure & ~garment; ys, xs = np.nonzero(body)
    if len(xs) < 200:
        return body
    lo, hi = np.percentile(xs, [12, 88]); arms = body & ((np.arange(body.shape[1])[None, :] < lo) | (np.arange(body.shape[1])[None, :] > hi))
    lab = cv2.cvtColor(cv2.GaussianBlur(photo, (0, 0), 1.5), cv2.COLOR_BGR2LAB).astype(np.float64)
    if arms.sum() < 100:
        return body
    g = _gauss(lab[arms]); d = lab - g[0]; far = np.einsum('...i,ij,...j->...', d, g[1], d)
    skin = body & (far < SKIN ** 2)
    return cv2.morphologyEx(skin.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)) > 0


def _off_line(pts, tree=None):
    """how far each point lies off the curve its neighbours make (those within NEIGH of it, itself left out): the
    points of one edge follow one another, so a point of the edge is on that curve. The curve is a parabola in the
    plane the neighbours lie nearest to (a straight line took the points out of every bend: the armhole under her arm,
    the top of a strap). 0 for a point with fewer than four neighbours"""
    tree = tree or __import__('scipy.spatial', fromlist=['cKDTree']).cKDTree(pts); d = np.zeros(len(pts))
    for i, near in enumerate(tree.query_ball_point(pts, NEIGH)):
        near = [j for j in near if j != i]
        if len(near) < 4:
            continue
        q = pts[near]; c = q.mean(0); _, _, vt = np.linalg.svd(q - c)
        u, v = (q - c) @ vt[0], (q - c) @ vt[1]; p = pts[i] - c
        fit = np.polyfit(u, v, 2 if len(near) >= 6 and np.ptp(u) > 1e-4 else 1)
        d[i] = float(np.hypot(p @ vt[1] - np.polyval(fit, p @ vt[0]), p @ vt[2]))
    return d


def _drawn_in(pts, rounds=3):
    """the points with every one drawn onto the curve its neighbours along the edge make, as if they pulled it (the
    person, 2026-12-03: 「有沒有一種演算法可以像引力一樣，把離群的吸引過來？」): moving least squares. For each point:
    the direction the edge runs in there (the long axis of the points around it); its neighbours along that direction
    (ALONG to each side, ACROSS to the sides: the other edge of a strap, 2-3 cm away, is not among them); a parabola
    through them, a neighbour far off it counting little; the point is moved onto the parabola, keeping its place
    along the edge. A point that stood out comes back to the row; two rows of one edge, measured from two pictures a
    centimetre apart, come together in one. Nothing is taken out"""
    from scipy.spatial import cKDTree
    pts = pts.copy()
    for _ in range(rounds):
        tree = cKDTree(pts); new = pts.copy(); row = np.zeros(len(pts), bool); runs = np.zeros_like(pts)
        for i, around in enumerate(tree.query_ball_point(pts, AROUND)):
            if len(around) < 4:
                continue
            q = pts[around]; _, _, vt = np.linalg.svd(q - q.mean(0)); t = vt[0]
            cand = tree.query_ball_point(pts[i], 1.3 * ALONG); d = pts[cand] - pts[i]; al = d @ t
            side = np.linalg.norm(d - al[:, None] * t, axis=1); use = [j for j, a_, s_ in zip(cand, al, side) if abs(a_) <= ALONG and s_ <= ACROSS and j != i]
            if len(use) < 4:
                continue
            q = pts[use]; c = q.mean(0); rel = q - c; u = rel @ t; rest = rel - u[:, None] * t
            _, _, v2 = np.linalg.svd(rest); e2 = v2[0]; v = rest @ e2
            if np.ptp(u) < 1e-4:
                continue
            p = pts[i] - c; u0 = float(p @ t)
            if u0 < u.min() - 0.3 * np.ptp(u) or u0 > u.max() + 0.3 * np.ptp(u):       # beyond the end of its neighbours: left where it is
                continue
            w = np.ones(len(u)); deg = 2 if len(use) >= 6 else 1
            for _ in range(3):
                fit = np.polyfit(u, v, deg, w=w); w = 1 / (1 + ((v - np.polyval(fit, u)) / SOFT) ** 2)
            new[i] = c + u0 * t + float(np.polyval(fit, u0)) * e2; row[i] = True; runs[i] = t
        pts = new
    # a point that is in no row (it stands by itself, a few centimetres from an edge: carried onto the model from a
    # picture that saw that place at a slant) falls onto the nearest row within CATCH, beside the point of the row it
    # is nearest to
    if row.any() and (~row).any():
        on = np.nonzero(row)[0]; far, j = cKDTree(pts[on]).query(pts[~row]); j = on[j]; loose = np.nonzero(~row)[0]
        for i, jj, d in zip(loose, j, far):
            if d <= CATCH:
                a = float(np.clip((pts[i] - pts[jj]) @ runs[jj], -BESIDE_ROW, BESIDE_ROW)); pts[i] = pts[jj] + a * runs[jj]
    return pts


def _on_their_line(pts):
    """(the points without the few that lie off the curve of their neighbours, how many were taken out). Only a point
    that stands out is taken: further off than OFF_LINE and more than STANDS_OUT times as far off as its neighbours
    are from theirs. Where one edge was measured from two pictures its points lie in two rows a centimetre apart: every
    point there is as far off as its neighbours, none stands out, and all of them stay (the person, 2026-12-03, of a
    rule that took 65 of 400: 「丟太多點了」; the points are real, only 「離群的幾個」 go)"""
    from scipy.spatial import cKDTree
    n0 = len(pts)
    while len(pts) > 8:
        tree = cKDTree(pts); d = _off_line(pts, tree); near = tree.query_ball_point(pts, NEIGH)
        usual = np.array([np.median(d[[j for j in nb if j != i]]) if len(nb) > 1 else 0.0 for i, nb in enumerate(near)])
        over = np.where(d > np.maximum(OFF_LINE, STANDS_OUT * usual), d, 0.0); i = int(over.argmax())
        if over[i] <= 0:
            break
        pts = np.delete(pts, i, axis=0)
    return pts, n0 - len(pts)


def garment_word(key):
    import garment_pictures
    return garment_pictures.NAMES[key][2]


def dots_of(P, L, V, F, say=lambda *a: None):
    """the garments' points on the model, from every garment picture there is (all_pictures), by the person's rule
    (2026-12-03): where the garment's outline has her body beside it, points (many where it bends, few where it is
    straight); where it has the background beside it, none; where the three meet, a point. Her body beside a garment is
    what the photo shows of her there. Each point is carried onto the model through the camera of its picture.
    Returns ({kind: points (n, 3)}, {view: how many})"""
    import garment_pictures
    import shape_guide
    _, _, Lm = shape_guide.model_surface(L); s = L['floor'] - L['top']; VN, _ = _normals(V, F)
    from scipy import ndimage
    views = all_pictures(P); found = []; seen_by = {}; confirm = {}
    hues = _pieces(views['front'][0], back=True)[1] if 'front' in views else None
    for key, (pic, photo, angle, tilt) in views.items():
        m = P.mask(photo); size = m.shape[0]
        if pic.shape[:2] != m.shape[:2] or tilt:      # not the picture from above (the person, 2026-12-03: 「不要俯視圖的」): her head
            continue                                   # and hair lie over her top there, and little of a garment's edge is seen
        cam = dict(shape_guide.spec_camera(angle, tilt, Lm), size=size); X, cosv = shape_guide.surface(V, F, cam, (size, size))
        _, _, f = camera.axes(cam['phi'], cam['th']); u, v = camera.project(V, cam)
        edge_on = np.abs(VN @ f) < EDGE_ON; fh = np.array([f[0], 0.0, f[2]]); pull = np.abs(V @ fh)
        away, (ny, nx) = ndimage.distance_transform_edt(np.isnan(X[..., 0]), return_indices=True)
        g = garment_pictures.worn(pic); body = skin_of(P.original(photo) if hasattr(P, 'original') else P.image(photo), m, g) if tilt else m & ~g
        edges, _ = edges_2d(pic, L, body, size, outside=BESIDE, plain=True, hues=None if key == 'front' else hues, ground=~m)
        line = np.zeros((size, size), np.uint8)
        for _, _, c, _ in edges:
            cv2.polylines(line, [np.round(c).astype(np.int32)], False, 1, 1)
        if angle in (90.0, 270.0):                     # a side picture confirms a point the front or the back picture could only place by guess
            confirm[key] = (cam, X, ndimage.distance_transform_edt(line == 0), size)
        if not tilt and angle in (0.0, 180.0):         # the front and the back picture can say of another picture's point whether it is on a garment's edge
            # (in a side picture her arm hides the armhole, and the points of the back picture there were dropped):
            seen_by[key] = (cam, X, ndimage.distance_transform_edt(line == 0), size)
        for kind, _, c, ends in edges:
            d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
            if d[-1] < MIN_EDGE * s:
                continue
            pts = _by_bend(c, d, s); q = np.round(pts).astype(int); q[:, 0] = q[:, 0].clip(0, size - 1); q[:, 1] = q[:, 1].clip(0, size - 1)
            P3 = X[q[:, 1], q[:, 0]]; ok = ~np.isnan(P3[:, 0])
            # a point of the garment's edge that falls just beside the model in the picture (the photo's figure is a
            # little wider there than the model) is drawn to the model's nearest point, not dropped (the person,
            # 2026-12-03: 「輪廓圖的點丟太多」)
            miss = ~ok & (away[q[:, 1], q[:, 0]] <= SNAP * s)
            P3[miss] = X[ny[q[miss, 1], q[miss, 0]], nx[q[miss, 1], q[miss, 0]]]; ok |= miss
            guess = np.zeros(len(pts), bool)
            for i, end in ((0, ends[0]), (len(pts) - 1, ends[1])):
                if end:
                    j = _on_outline(pts[i], u, v, edge_on, pull, s)
                    if j >= 0:
                        P3[i] = V[j]; ok[i] = True; guess[i] = True
            found.append((key, kind, P3[ok], guess[ok]))
    # one set of points on the model, and every picture a view of it: a point one picture gave must lie on a garment's
    # outline in every level picture that sees it. What a picture shows of a garment's outline is also where something
    # nearer hides the garment (her arm in a side picture, her head and hair from above), and those points land far from
    # any garment's outline in the other pictures (on her thigh, on her chest): they are dropped
    out = {k: [] for k in KINDS}; count = {}; dropped = {}
    unsure = 0
    for key, kind, pts, guess in found:
        keep = np.ones(len(pts), bool)
        # where an edge reaches her outline, how deep the point is on the model was a guess (her flank, the top of her
        # shoulder). Once there are side pictures they show those stretches themselves: a guessed point stays only if
        # a side picture has a garment's edge there (the person, 2026-12-03: 「有些奇異點有沒有辦法消掉」)
        if confirm and guess.any():
            seen_right = np.zeros(len(pts), bool)
            for cam, X, far, size in confirm.values():
                u, v = camera.project(pts, cam); ui = np.clip(np.round(u).astype(int), 0, size - 1); vi = np.clip(np.round(v).astype(int), 0, size - 1)
                seen_right |= (np.linalg.norm(np.nan_to_num(X[vi, ui], nan=9e9) - pts, axis=1) < NEAR) & (far[vi, ui] <= AGREE * s)
            unsure += int((guess & ~seen_right).sum()); keep &= ~(guess & ~seen_right)
        for other, (cam, X, far, size) in seen_by.items():
            if other == key or not len(pts):
                continue
            u, v = camera.project(pts, cam); ui = np.clip(np.round(u).astype(int), 0, size - 1); vi = np.clip(np.round(v).astype(int), 0, size - 1)
            sees = np.linalg.norm(np.nan_to_num(X[vi, ui], nan=9e9) - pts, axis=1) < NEAR
            keep &= ~(sees & (far[vi, ui] > AGREE * s))
        out[kind].append(pts[keep]); count[key] = count.get(key, 0) + int(keep.sum()); dropped[key] = dropped.get(key, 0) + int((~keep).sum())
    say('別的方向看不是衣服輪廓、丟掉的點：' + '、'.join(f'{garment_word(k)} {n} 個' for k, n in dropped.items()))
    # a point by itself is no outline (the person, 2026-12-03: 「有些奇異點有沒有辦法消掉」): the points of an edge follow one
    # another 2 cm apart, so each has others near it. One with fewer than ALONE others within NEIGH is dropped; twice,
    # since a pair of stray points keep each other the first time only if they are a pair
    from scipy.spatial import cKDTree
    out = {k: np.concatenate(v) if v else np.zeros((0, 3)) for k, v in out.items()}; lone = 0
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    for k in out:
        for _ in range(2):
            if len(out[k]) > ALONE:
                near = np.array([len(x) - 1 for x in cKDTree(out[k]).query_ball_point(out[k], NEIGH)])
                lone += int((near < ALONE).sum()); out[k] = out[k][near >= ALONE]
        # ... and a few points away from the rest are no edge either (the person, 2026-12-03: 「幫我清除離群的幾個點」): the
        # points are linked to those within LINK of them, and a group of fewer than GROUP is dropped
        if len(out[k]) > GROUP:
            pairs = cKDTree(out[k]).query_pairs(LINK, output_type='ndarray')
            n = len(out[k]); _, comp = connected_components(coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(n, n)), directed=False)
            big = np.bincount(comp)[comp] >= GROUP; lone += int((~big).sum()); out[k] = out[k][big]
        # every point that is left has to be one the image tool can be held to (the person, 2026-12-03: 「輪廓線那個點一個
        # 一個都是真實的，都必須要遵守；離群的要修掉，這樣就會變成一個標準的基石」): a point of an edge lies on the line its
        # neighbours along the edge make. The point furthest off that line is taken out, one at a time, until none is
        # more than OFF_LINE off
        out[k] = _drawn_in(out[k])
    say(f'位置是猜的、側面圖沒有證實而丟掉的點：{unsure} 個；落單、丟掉的點：{lone} 個')
    return out, count


EDGES = {'top': ('hem', 'neck', 'arm_r', 'arm_l'), 'bot': ('waist', 'leg_r', 'leg_l')}
EDGE_WORD = dict(hem='下緣', neck='領口', arm_r='右袖口', arm_l='左袖口', waist='褲腰', leg_r='右褲腳', leg_l='左褲腳')


def _which(kind, piece, VN_at):
    """which edge of the garment each point of a piece of border is on, as runs: [(edge, points)]. A top has four
    edges and trousers three, always (the person, 2026-12-03: 「上衣就是四條曲線，褲子就是三條」). A piece is asked point
    by point, by the side the garment lies on: above it, the lower edge; away from her axis, the neckline; towards her
    axis, an armhole (the two edges of a strap run side by side on her shoulder and are told apart by this, not by which
    is nearer; the person: 「因為衣服在肩上是細的，所以會誤判正面相連結，實際是跟後面連結」). Under her arm the top is a
    few centimetres tall and one piece of border can run from the armhole down into the lower edge: it is cut there"""
    mid = (piece[1:] + piece[:-1]) / 2; d = np.diff(piece, axis=0); lo = VN_at.low
    if kind == 'bot':
        h = np.median(mid[:, 1]) - lo; x = float(np.median(mid[:, 0]))
        return [('waist' if h > WAIST_ABOVE else ('leg_l' if x > 0 else 'leg_r'), piece)]
    n = VN_at(mid); g = np.cross(n, d); g /= np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-12)   # towards the garment
    # 'up' and 'away from her axis' as they lie on the surface there: under her bust the surface faces down, and up
    # along it is into her body
    def along(axis):
        t = axis - (n @ axis)[:, None] * n
        return t / np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-12)
    up = (g * along(np.array([0.0, 1.0, 0.0]))).sum(1)
    out_ = (g * np.stack([along(np.array([1.0, 0.0, 0.0]))[i] * np.sign(mid[i, 0]) for i in range(len(mid))])).sum(1)
    lab = np.where(up > UP, 0, np.where(out_ > SIDEWAYS, 1, np.where(out_ < -SIDEWAYS, 2, np.where(np.abs(mid[:, 0]) < NECK_X, 1, 2))))
    w = max(3, int(round(RUN / max(np.median(np.linalg.norm(d, axis=1)), 1e-6))))
    votes = np.stack([np.convolve((lab == k).astype(float), np.ones(w), 'same') for k in range(3)]); lab = votes.argmax(0)
    if os.environ.get('GARMENT_DEBUG'):
        print('      labels', ''.join('hna'[k] for k in lab[::max(1, len(lab) // 60)]))
    runs = []; start = 0
    for i in range(1, len(lab) + 1):
        if i == len(lab) or lab[i] != lab[start]:
            seg = piece[start:i + 1]; k = lab[start]; x = float(np.median(seg[:, 0]))
            runs.append((('hem', 'neck', 'arm_l' if x > 0 else 'arm_r')[k], seg)); start = i
    return runs




def _leg_ring(edge, pts, V, F):
    """a trouser hem: where the plane through its key points cuts her leg (a hem goes once round the leg, and the two
    ends of it that the pictures see edge-on give no key points: an ankle is 6 cm across). With fewer than 3 key points
    the plane is level, at their height. Returns (points, length, how many key points) or (None, 0, n)"""
    if not len(pts):
        return None, 0.0, 0
    side = 1.0 if edge == 'leg_l' else -1.0; c = pts.mean(0)
    n = np.array([0.0, 1.0, 0.0])
    if len(pts) >= 3:
        _, _, vt = np.linalg.svd(pts - c); n = vt[2] * np.sign(vt[2][1] or 1.0)
        if n[1] < 0.8:                                 # a hem is near level: a plane tipped further is a bad fit
            n = np.array([0.0, 1.0, 0.0])
    leg = (np.sign(V[:, 0]) == side) & (V[:, 1] - V[:, 1].min() < 0.3)
    x = np.where(leg, ((V - c) @ n > 0).astype(float), 1.0)
    loops = [(ch, whole) for ch, whole in _loops(x, V, F) if whole]
    if not loops:
        return None, 0.0, len(pts)
    ch = min(loops, key=lambda t: np.linalg.norm(t[0].mean(0) - c))[0]
    ch = ch[np.r_[True, np.linalg.norm(np.diff(ch, axis=0), axis=1) > 1e-6]]
    if np.linalg.norm(ch[0] - ch[-1]) < 1e-6:
        ch = ch[:-1]
    from scipy.interpolate import splev, splprep                # the cut, smoothed: it zigzags across the triangles
    tck, _ = splprep(ch.T, per=True, s=len(ch) * FIT ** 2, k=3)
    ring = np.array(splev(np.linspace(0, 1, 200, endpoint=False), tck)).T
    face, bary = _fix(ring, V, F); ring = (bary[:, :, None] * V[F[face]]).sum(1)
    length = float(np.linalg.norm(np.diff(np.r_[ring, ring[:1]], axis=0), axis=1).sum())
    k = max(40, int(length / STEP)); idx = np.linspace(0, len(ring), k, endpoint=False).astype(int)
    return ring[idx], length, len(pts)


_GRAPH = {}


def _over(a, b, V, F):
    """the model's surface from point a to point b, the short way: the vertices of the shortest path over its edges,
    starting at a and ending at b"""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import dijkstra
    from scipy.spatial import cKDTree
    k = (id(V), len(F))
    if k not in _GRAPH:
        e = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0)
        w = np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1)
        _GRAPH.clear(); _GRAPH[k] = (coo_matrix((np.r_[w, w], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(len(V),) * 2).tocsr(), cKDTree(V))
    g, tree = _GRAPH[k]; i, j = int(tree.query(a)[1]), int(tree.query(b)[1])
    if i == j:
        return np.array([a, b])
    _, pred = dijkstra(g, indices=i, return_predecessors=True, limit=float(np.linalg.norm(a - b)) * 4 + 0.05)
    p = [j]
    while p[-1] != i and pred[p[-1]] >= 0:
        p.append(int(pred[p[-1]]))
    mid = V[p[::-1]][1:-1] if p[-1] == i else np.zeros((0, 3))
    return np.r_[[a], mid, [b]][:-1]


def _closed_curve(edge, pts, V, F, tree):
    """ONE closed smooth curve in space through the key points of an edge, those of the front picture and those of the
    back together (the person, 2026-12-03: 「找幾個衣服正面背面圖上的衣服關鍵點，對應在模型的 3D 位置，使用 3D curve
    fitting」). The key points are put in their order round the edge (an angle: round the vertical for the lower edge,
    the neckline, the waist and a hem; round her side-to-side axis for an armhole), two closer than MERGE are one, and a
    closed cubic spline is fitted through them in space. What neither picture sees (her flank, the top of her
    shoulder, under her arm) is where the spline runs from the front key points to the back ones. Every point of the
    spline is then laid on the model's surface (the nearest point of its triangles).
    Returns (points, its length, how many key points), or (None, 0, n) with fewer than 4 key points"""
    from scipy.interpolate import splev, splprep
    # the chains end to end: from the longest on, the next is the one with an end nearest to where the loop has got to
    # (turned round if need be); the front one and the back one are joined at both ends (the person, 2026-12-03: 「要
    # 兩個 3D curve 接上，變成完整的 curve」). Their order along the edge is kept as the pictures have it: an order read
    # off an angle round the edge went wrong where a racer back's armhole bends deep in towards her spine
    chains = [np.asarray(c) for c in pts if len(c)]
    chains.sort(key=len, reverse=True); loop = [chains.pop(0)]
    while chains:
        end = loop[-1][-1]
        d = [(min(np.linalg.norm(c[0] - end), np.linalg.norm(c[-1] - end)), i) for i, c in enumerate(chains)]
        _, i = min(d); c = chains.pop(i)
        loop.append(c if np.linalg.norm(c[0] - end) <= np.linalg.norm(c[-1] - end) else c[::-1])
    key = np.concatenate(loop); keep = [0]
    for i in range(1, len(key)):
        if np.linalg.norm(key[i] - key[keep[-1]]) >= MERGE:
            keep.append(i)
    key = key[keep]
    if len(key) > 2 and np.linalg.norm(key[0] - key[-1]) < MERGE:
        key = key[:-1]
    if len(key) < 4:
        return None, 0.0, len(key)
    # from each key point to the next over the model's surface, the short way: a curve fitted to the key points alone
    # cut through her body between the front ones and the back ones, and laid back on the surface it had corners
    path = []
    for i in range(len(key)):
        path.append(_over(key[i], key[(i + 1) % len(key)], V, F))
    dense = np.concatenate(path); dense = dense[np.r_[True, np.linalg.norm(np.diff(dense, axis=0), axis=1) > 1e-6]]
    if np.linalg.norm(dense[0] - dense[-1]) < 1e-6:
        dense = dense[:-1]
    tck, _ = splprep(dense.T, per=True, s=len(dense) * FIT ** 2, k=3)
    curve = np.array(splev(np.linspace(0, 1, 400, endpoint=False), tck)).T
    face, bary = _fix(curve, V, F); curve = (bary[:, :, None] * V[F[face]]).sum(1)
    length = float(np.linalg.norm(np.diff(np.r_[curve, curve[:1]], axis=0), axis=1).sum())
    k = max(60, int(length / STEP)); idx = np.linspace(0, len(curve), k, endpoint=False).astype(int)
    return curve[idx], length, len(key)


def _loops(x, V, F, inside=None, VN=None):
    """the border where x crosses a half, as chains of points in space: [(points, closed)]. inside: per vertex, only
    triangles wholly inside are cut (what one photo sees: the chain ends where the photo stops seeing). VN (the
    surface's outward normals): every chain runs with x > half on its left, seen from outside"""
    segs = []; tris = []
    for t in (F if inside is None else F[inside[F].all(1)]):
        a = x[t] > 0.5
        if a.all() or (~a).all():
            continue
        pts = []
        for i, j in ((0, 1), (1, 2), (2, 0)):
            if a[i] != a[j]:
                w = (0.5 - x[t[i]]) / (x[t[j]] - x[t[i]]); pts.append(((min(t[i], t[j]), max(t[i], t[j])), V[t[i]] * (1 - w) + V[t[j]] * w))
        if len(pts) == 2:
            segs.append(pts); tris.append(t)
    at = {}
    for k, (p, q) in enumerate(segs):
        at.setdefault(p[0], []).append(k); at.setdefault(q[0], []).append(k)
    used = np.zeros(len(segs), bool); out = []

    def run(k0, first):                                # the chain from segment k0, leaving it by its end `first`
        pts = [segs[k0][first][1]]; key = segs[k0][first][0]; keys = [key]
        while True:
            nx = [k for k in at[key] if not used[k]]
            if not nx:
                return pts, keys
            k = nx[0]; used[k] = True; p, q = segs[k]; other = q if p[0] == key else p; pts.append(other[1]); key = other[0]; keys.append(key)

    for k0 in range(len(segs)):
        if used[k0]:
            continue
        used[k0] = True; fwd, fk = run(k0, 1); whole = fk[-1] == segs[k0][0][0] and len(fwd) > 2
        back = [] if whole else run(k0, 0)[0]
        chain = np.array(back[::-1] + fwd) if not whole else np.array([segs[k0][0][1]] + fwd)
        if VN is not None:                             # which way round: the worn side on the left
            t = tris[k0]; p, q = segs[k0][0][1], segs[k0][1][1]; nrm = VN[t].mean(0); on = x[t] > 0.5
            if np.cross(nrm, q - p) @ (V[t][on].mean(0) - (p + q) / 2) < 0:
                chain = chain[::-1]
        out.append((chain, whole))
    return out


def _spline(chain, closed):
    """the chain as a smooth curve in space: (points every STEP, its length), or (None, length) for a border too
    short to be a garment's"""
    from scipy.interpolate import splev, splprep
    chain = chain[np.r_[True, np.linalg.norm(np.diff(chain, axis=0), axis=1) > 1e-5]]         # a joint repeats its point
    length = float(np.linalg.norm(np.diff(chain, axis=0), axis=1).sum())
    if length < MIN_LOOP or len(chain) < 8:
        return None, length
    pts = chain[:-1] if closed and np.linalg.norm(chain[0] - chain[-1]) < 1e-5 else chain
    tck, _ = splprep(pts.T, per=closed, s=len(pts) * SMOOTH ** 2, k=3)
    return np.array(splev(np.linspace(0, 1, max(60, int(length / STEP))), tck)).T, length


def _fix(points, V, F):
    """each point as (the model's triangle it lies on, its three weights): the nearest point of the surface"""
    from scipy.spatial import cKDTree
    tri = V[F]; _, near = cKDTree(tri.mean(1)).query(points, k=24)
    best = np.full(len(points), 9e9); face = np.zeros(len(points), int); bary = np.zeros((len(points), 3))
    for j in range(near.shape[1]):
        fi = near[:, j]; a, b, c = tri[fi, 0], tri[fi, 1], tri[fi, 2]; q, w = _closest(points, a, b, c)
        d = np.linalg.norm(q - points, axis=1); take = d < best; best[take] = d[take]; face[take] = fi[take]; bary[take] = w[take]
    return face, bary


def _closest(p, a, b, c):
    """the nearest point of each triangle (a, b, c) to each p, and its weights: the point in the triangle's plane,
    pulled back inside (weights cut at 0 and made to add to 1 again: exact inside, close enough just outside)"""
    v0, v1, v2 = b - a, c - a, p - a
    d00 = (v0 * v0).sum(1); d01 = (v0 * v1).sum(1); d11 = (v1 * v1).sum(1); d20 = (v2 * v0).sum(1); d21 = (v2 * v1).sum(1)
    den = np.maximum(d00 * d11 - d01 * d01, 1e-18); v = (d11 * d20 - d01 * d21) / den; w = (d00 * d21 - d01 * d20) / den
    bw = np.clip(np.stack([1 - v - w, v, w], 1), 0, None); bw /= np.maximum(bw.sum(1, keepdims=True), 1e-12)
    return bw[:, :1] * a + bw[:, 1:2] * b + bw[:, 2:] * c, bw


def level(shape):
    """the surface of a shape (the model fitted to the photos' outlines) at the level the curves are fixed to: split
    once more (triangles of 6-8 mm: an edge cut through 3 cm triangles is a row of straight pieces)"""
    import shape_guide
    return shape_guide.finer(shape.V, shape.F)


def model_level(L):
    """the figure's model itself, standing where the front photo has her, at the level the curves are fixed to:
    (vertices, faces, the lines L in the model's units)"""
    import shape_guide
    V, F, Lm = shape_guide.model_surface(L)
    return shape_guide.finer(*shape_guide.finer(V, F)), Lm


def outline_2d(mask, sigma):
    """the outer outline of a garment in its picture, fitted with ONE smooth closed curve (the person, 2026-12-03:
    「衣服圖先把外圍輪廓 curve fitting」): (points every pixel or so (n, 2) as (col, row), the direction into the garment
    at each (n, 2)). sigma: px, how far the fitted curve may leave the pixel outline (rms)"""
    from scipy.interpolate import splev, splprep
    cs, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    out = []
    for c in cs:
        c = c[:, 0, :].astype(float)
        if len(c) < 40:
            continue
        tck, _ = splprep(c.T, per=True, s=len(c) * sigma ** 2, k=3)
        n = int(cv2.arcLength(c.astype(np.float32).reshape(-1, 1, 2), True))
        u = np.linspace(0, 1, n, endpoint=False); p = np.array(splev(u, tck)).T; d = np.array(splev(u, tck, der=1)).T
        d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9); inward = np.stack([-d[:, 1], d[:, 0]], 1)
        probe = np.round(p + 4 * inward).astype(int); probe[:, 0] = np.clip(probe[:, 0], 0, mask.shape[1] - 1); probe[:, 1] = np.clip(probe[:, 1], 0, mask.shape[0] - 1)
        if mask[probe[:, 1], probe[:, 0]].mean() < 0.5:
            inward = -inward
        out.append((p, inward))
    return out


def _edge_of_2d(kind, p, inward, cx, s):
    """which edge each point of a garment's outline in a front or back picture is on, by the side the garment lies on
    (in the picture: rows grow downwards): 0 the lower edge / the waist, 1 the neckline / a leg's hem, 2 an armhole,
    -1 none (a side of the garment where it goes on round her body)"""
    up = -inward[:, 1]; away = inward[:, 0] * np.sign(p[:, 0] - cx)
    if kind == 'bot':                                  # the waist has the trousers below it, a hem above it
        return np.where(up < -UP, 0, np.where(up > UP, 1, -1))
    return np.where(up > UP, 0, np.where(away > SIDEWAYS, 1, np.where(away < -SIDEWAYS, 2,
                    np.where(np.abs(p[:, 0] - cx) < NECK_X * s, 1, 2))))


def edges_2d(pic, L, body, size, outside=None, plain=False, hues=None, ground=None):
    """the edges of the garments in one garment picture, each fitted with its own smooth curve in the picture (the
    person, 2026-12-03: 「Python code 把衣服圖 curve fitting」): [(kind, 0 | 1 | 2 (see _edge_of_2d), points (n, 2))],
    and the outline with the label of every point, for the sheet. body: the model's figure seen by this picture's
    camera. A point of the outline is on an edge only where the model's body is just outside the garment (skin): where
    nothing is, the garment goes on round her side and the outline there is no edge of it"""
    from scipy.interpolate import splev, splprep
    s = L['floor'] - L['top']; cx = L['cx']; out = []; shown = []
    for kind, mask in _pieces(pic, hues).items():
        for p, inward in outline_2d(mask, OUTLINE_SIGMA * s):
            lab = np.zeros(len(p), int) if plain else _edge_of_2d(kind, p, inward, cx, s)      # plain: body outside or not, no more
            q = np.round(p - inward * (OUTSIDE if outside is None else outside) * s).astype(int); q[:, 0] = q[:, 0].clip(0, size - 1); q[:, 1] = q[:, 1].clip(0, size - 1)
            lab = np.where(body[q[:, 1], q[:, 0]], lab, -1)
            bg = ground[q[:, 1], q[:, 0]] if ground is not None else np.ones(len(p), bool)      # the background is beside it there
            w = max(3, int(RUN * s)); votes = np.stack([np.convolve(np.r_[lab[-w:], lab, lab[:w]] == k, np.ones(w), 'same')[w:-w] for k in (-1, 0, 1, 2)])
            lab = np.array([-1, 0, 1, 2])[votes.argmax(0)]; shown.append((kind, p, lab)); n = len(p)
            start = np.nonzero(lab != np.roll(lab, 1))[0]
            runs = [(0, n)] if len(start) == 0 else [(b, start[(i + 1) % len(start)] if start[(i + 1) % len(start)] > b else start[(i + 1) % len(start)] + n) for i, b in enumerate(start)]
            for b, e in runs:
                idx = np.arange(b, e) % n
                if lab[b] < 0 or len(idx) < 8:          # against the background alone: no edge, and no key points
                    continue
                seg = p[idx]; tck, _ = splprep(seg.T, s=len(seg) * (EDGE_SIGMA * s) ** 2, k=3)
                # which of its two ends is where her body's outline is: the stretch before it, or after it, is against the background
                ends = (bool(lab[(b - 1) % n] < 0 and bg[(b - 1) % n]), bool(lab[e % n] < 0 and bg[e % n]))
                out.append((kind, int(lab[b]), np.array(splev(np.linspace(0, 1, max(8, len(seg))), tck)).T, ends))
    return out, shown


def _by_bend(c, d, s):
    """the key points of one fitted edge (points c, their distance d along it): many where it bends, few where it runs
    straight (the person, 2026-12-03: 「斜率高的點多，斜率低的點少」). Along the edge, a point is due every POINT_RUN of
    length and every POINT_TURN of turning, whichever comes first; the two ends are key points"""
    t = np.unwrap(np.arctan2(np.gradient(c[:, 1]), np.gradient(c[:, 0])))
    turn = np.r_[0, np.cumsum(np.abs(np.diff(t)))]
    m = d / (POINT_RUN * s) + turn / np.radians(POINT_TURN)
    n = max(2, int(np.ceil(m[-1])) + 1)
    at = np.interp(np.linspace(0, m[-1], n), m, np.arange(len(c)))
    return np.stack([np.interp(at, np.arange(len(c)), c[:, j]) for j in (0, 1)], 1)


def key_points(drawn, L, V, F, size, say=lambda *a: None, bodies=None):
    """the key points of every edge, in 3D on the model: {kind: {edge: [points]}}, and for the sheet {angle: (the
    outline with its labels, the fitted edges, the key points in the picture)}. Points KEY apart along each fitted edge
    are carried onto the model through the camera of its picture: the point of the model that camera sees at that
    pixel. One the camera sees edge-on, or where the model is not, is no key point"""
    import shape_guide
    _, _, Lm = shape_guide.model_surface(L)
    s = L['floor'] - L['top']; got = {k: {e: [] for e in EDGES[k]} for k in KINDS}; shown = {}; meets = []
    for a, pic in drawn.items():
        cam = dict(shape_guide.spec_camera(a, 0.0, Lm), size=size); X, cosv = shape_guide.surface(V, F, cam, (size, size))
        # her body beside a garment is what the photo shows of her there: the photo's figure that is not garment (the
        # model's figure was used before: its calves are wider than the photo's and its bust another shape, and what
        # is body and what is background beside the garment came out wrong)
        import garment_pictures
        body = (bodies[a] & ~garment_pictures.worn(pic)) if bodies is not None else shape_guide.model_picture(size, None, float(a), 0.0, L=L, parts=True)[1]
        edges, outline = edges_2d(pic, L, body, size, outside=BESIDE if bodies is not None else None); keys = []
        # an edge of a garment ends where it reaches her body's outline against the background: that end is a key point
        # (the person, 2026-12-03: 「如果是身體跟背景的交界要點」), on the model where the model's own outline is, seen by
        # this camera. Where the garment's outline is against the background alone there are none (「衣服只跟背景的不能點」)
        from scipy import ndimage
        there = ~np.isnan(X[..., 0]); rim = there & ~ndimage.binary_erosion(there)
        far, (ry, rx) = ndimage.distance_transform_edt(~rim, return_indices=True)
        for kind, k_, c, ends in edges:
            d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
            if d[-1] < MIN_EDGE * s:                   # a speck of outline, no edge
                keys.append((np.zeros((0, 2)), np.zeros(0, bool))); continue
            pts = _by_bend(c, d, s)
            q = np.round(pts).astype(int); q[:, 0] = q[:, 0].clip(0, size - 1); q[:, 1] = q[:, 1].clip(0, size - 1)
            P3 = X[q[:, 1], q[:, 0]]; ok = ~np.isnan(P3[:, 0]) & (np.abs(cosv[q[:, 1], q[:, 0]]) > GRAZE)
            met = np.zeros(len(pts), bool)
            for i, end in ((0, ends[0]), (len(pts) - 1, ends[1])):
                if end and far[q[i, 1], q[i, 0]] <= SNAP * s:
                    P3[i] = X[ry[q[i, 1], q[i, 0]], rx[q[i, 1], q[i, 0]]]; ok[i] = True; met[i] = True
            keys.append((pts[ok], met[ok]))
            if ok.sum():
                mx = float(np.median(P3[ok][:, 0]))
                edge = ('hem', 'neck', 'arm_l' if mx > 0 else 'arm_r')[k_] if kind == 'top' else ('waist' if k_ == 0 else ('leg_l' if mx > 0 else 'leg_r'))
                got[kind][edge].append(P3[ok])        # one chain: the key points of this edge in this picture, in order along it
                meets.append(P3[ok][met[ok]])
        shown[a] = (outline, edges, keys)
    return got, shown, np.concatenate(meets) if meets else np.zeros((0, 3))


def fit(P, L, say=lambda *a: None):
    """the set of a figure, from her two garment pictures (the image tool's drawing of her clothes alone, from the front
    and from the back photo; garment_pictures.py) and her model, and nothing else (the person, 2026-12-03: 「只用正面
    背面衣服圖＋模型圖」; 「使用 3D curve fitting，找幾個衣服正面背面圖上的衣服關鍵點，對應在模型的 3D 位置」):
      1. each garment's outer outline in each picture is fitted with a smooth closed curve (outline_2d)
      2. each point of it is one of the garment's edges, by the side the garment lies on: a top has four (its lower
         edge, the neckline, two armholes), trousers three (the waist, two hems), always (「上衣就是四條曲線，褲子就是
         三條」); the sides, where the garment goes on round her body, are none
      3. key points KEY apart are carried onto the model through the picture's camera (key_points)
      4. through the key points of each edge, front and back together, ONE closed curve is fitted in space and laid on
         the model (_closed_curve): what neither picture sees (her flank, the top of her shoulder, under her arm) is
         where it runs from the front key points to the back ones
      5. the model is dressed: the surface the pictures show the garment on wears it (dress() raises it)
    Returns {'curves': [{'kind', 'edge', 'closed', 'length', 'face', 'bary'}], 'wear': {kind: [vertices]}, 'on':
    triangles, 'missing': [edges not found]}, or None when there are no garment pictures for these photos"""
    import guides
    import shape_guide
    from scipy.spatial import cKDTree
    drawn, source = pictures(P); say(f'衣服圖：{source}')
    if not drawn:
        return None
    (V, F), Lm = model_level(L); mesh = _Mesh(V, F); VN, _ = _normals(V, F); size = P.mask(guides.FULL[0]).shape[0]; tree = cKDTree(V)
    got, shown, meets = key_points(drawn, L, V, F, size, say, bodies={a: P.mask(guides.FULL[a]) for a in drawn})
    curves = []; missing = []
    for kind in KINDS:
        line = []
        for edge in EDGES[kind]:
            chains = got[kind][edge]; pts = np.concatenate(chains) if chains else np.zeros((0, 3))
            c, length, keys = _leg_ring(edge, pts, V, F) if edge.startswith('leg') else (_closed_curve(edge, chains, V, F, tree) if len(pts) else (None, 0.0, 0))
            if c is None:
                missing.append(edge); line.append(f'{EDGE_WORD[edge]} 找不到（{len(pts)} 個關鍵點）'); continue
            face, bary = _fix(c, V, F)
            curves.append(dict(kind=kind, edge=edge, closed=True, length=round(length, 4), face=face.tolist(), bary=np.round(bary, 5).tolist()))
            line.append(f'{EDGE_WORD[edge]} {keys} 個關鍵點、長 {length:.2f}')
        say(f'{KINDS[kind]}：' + '；'.join(line))
    # dressed: a vertex wears a garment where the picture that sees it squarest shows it; what neither sees takes what
    # is worn around it
    wear = {}; known = np.zeros(len(V), bool); x = {k: np.zeros(len(V)) for k in KINDS}
    for a, pic in drawn.items():
        sees, said = _side(None, P.mask(guides.FULL[a]), L, dict(shape_guide.spec_camera(a, 0.0, Lm), size=size), V, F, VN, mesh, garment=pic)
        for k in KINDS:
            x[k] = np.where(sees & ~known, said.get(k, 0.0), x[k])
        known |= sees
    for k in KINDS:
        wear[k] = np.nonzero(mesh.smooth(mesh.fill(x[k], known), 2) > 0.5)[0].tolist()
    points = {e: np.concatenate(got[k][e]).round(5).tolist() for k in KINDS for e in EDGES[k] if got[k][e]}
    points['meets'] = meets.round(5).tolist()      # those of them that are where an edge reaches her body's outline
    dots = {}; found, count = dots_of(P, L, V, F, say)
    for k, pts_ in found.items():                  # each garment's points as (triangle, weights): they lie on the model however it stands
        if len(pts_):
            face, bary = _fix(pts_, V, F); dots[k] = dict(face=face.tolist(), bary=np.round(bary, 5).tolist())
    say('衣服的點：' + '、'.join(f'{garment_word(k)} {n} 個' for k, n in count.items()))
    say(f'邊碰到身體輪廓（身體和背景交界）的點：{len(meets)} 個')
    return dict(curves=curves, wear=wear, on=int(len(F)), missing=missing, photos=[guides.FULL[0], guides.FULL[180]], points=points, dots=dots,
                source=source, shown={str(a): dict(outline=[(k, p[::3].round(1).tolist(), lab[::3].tolist()) for k, p, lab in o],
                                                   edges=[(k, int(e), c.round(1).tolist()) for k, e, c, _ in ed],
                                                   keys=[(kp.round(1).tolist(), m.tolist()) for kp, m in ks]) for a, (o, ed, ks) in shown.items()})


def _split(V, F, f, others=()):
    """the surface (V, F) cut where the field f (per vertex) crosses 0: each triangle f crosses is split into three
    along the crossing, the new vertices shared by the two triangles of an edge. others: more fields per vertex, carried
    onto the new vertices. Returns (V, F, f, others)"""
    V = list(V); f = list(f); others = [list(o) for o in others]; at = {}; out = []

    def mid(i, j):
        k = (min(i, j), max(i, j))
        if k not in at:
            t = f[i] / (f[i] - f[j]); at[k] = len(V); V.append(V[i] + t * (V[j] - V[i])); f.append(0.0)
            for o in others:
                o.append(o[i] + t * (o[j] - o[i]))
        return at[k]
    for a, b, c in F:
        s = [f[a] > 0, f[b] > 0, f[c] > 0]
        if s[0] == s[1] == s[2]:
            out.append((a, b, c)); continue
        t = [a, b, c]
        r = next(r for r in range(3) if s[r] != s[(r + 1) % 3] and s[r] != s[(r + 2) % 3])     # the odd corner first
        p, q, w = t[r], t[(r + 1) % 3], t[(r + 2) % 3]
        m1, m2 = mid(p, q), mid(p, w)
        out += [(p, m1, m2), (m1, q, w), (m1, w, m2)]
    return np.array(V), np.array(out), np.array(f), [np.array(o) for o in others]


def _field(curves, V, F, tall):
    """for one garment, its signed field on the surface: positive on the garment, negative off it, 0 on its curves.
    The surface is walled off along the curves and the piece that every curve bounds is the garment; near a curve the
    field is the distance to it, signed by the side of it the garment is on. None when no piece is bounded by all"""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    VN, _ = _normals(V, F); mesh = _Mesh(V, F); pts, tang, which = [], [], []
    for i, c in enumerate(curves):
        t = np.roll(c, -1, 0) - np.roll(c, 1, 0); pts.append(c); tang.append(t / np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-12)); which.append(np.full(len(c), i))
    pts, tang, which = np.concatenate(pts), np.concatenate(tang), np.concatenate(which)
    d, j = cKDTree(pts).query(V); wall = d < WALL * tall; band = 2.5 * WALL * tall
    e = mesh.edges[~wall[mesh.edges[:, 0]] & ~wall[mesh.edges[:, 1]]]
    _, comp = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(V),) * 2), directed=False)
    comp[wall] = -1; near = (d < band) & ~wall; touch = {}
    for cc, w in zip(comp[near], which[j[near]]):
        touch.setdefault(int(cc), set()).add(int(w))
    area = np.bincount(comp[comp >= 0], weights=mesh.area[comp >= 0])
    cand = [cc for cc, ws in touch.items() if len(ws) == len(curves)]
    if not cand:
        return None, 0.0
    inside = comp == max(cand, key=lambda cc: area[cc])
    side = np.einsum('ij,ij->i', np.cross(VN, tang[j]), V - pts[j]); sign = np.ones(len(curves))
    for i in range(len(curves)):
        m = near & (which[j] == i)
        if m.any() and np.mean(np.sign(side[m]) == np.where(inside[m], 1, -1)) < 0.5:
            sign[i] = -1.0
    f = np.where(d < band, np.clip(side * sign[which[j]] * d / np.maximum(np.abs(side), 1e-12) / band, -1, 1), np.where(inside, 1.0, -1.0))
    # in the band, a vertex whose piece is known and that the signed distance puts on the other side (across a strap
    # narrower than the band) keeps its piece
    f = np.where(~wall & (comp >= 0) & (np.sign(f) != np.where(inside, 1, -1)), np.where(inside, 0.5, -0.5), f)
    return np.where(f == 0, 1e-6, f), float(area[comp[inside][0]] if inside.any() else 0.0)


def cut(G, V, F):
    """the model cut along the curves (the person, 2026-12-03: 「需要用它切模型」): (vertices, faces, {kind: per face,
    True on that garment}). The top is the piece of her surface its four curves bound, the trousers the piece their
    three bound; the rest is her skin. Every triangle a curve crosses is split along it, so the edge of a garment is
    the curve itself, not a row of whole triangles"""
    if len(F) != G['on']:
        raise ValueError(f'這一套衣服定在 {G["on"]} 個三角形的模型上，這個模型有 {len(F)} 個：不是同一個模型')
    tall = float(np.ptp(V[np.unique(F), 1])); placed = place(G, V, F); fields = {}
    for kind in KINDS:
        curves = [c for k, _, c in placed if k == kind]
        if len(curves) == len(EDGES[kind]):
            f, _ = _field(curves, V, F, tall)
            if f is not None:
                fields[kind] = f
    kinds = list(fields)
    for i, kind in enumerate(kinds):
        V, F, fields[kind], rest = _split(V, F, fields[kind], [fields[k] for k in kinds if k != kind])
        for k, o in zip([k for k in kinds if k != kind], rest):
            fields[k] = o
    return V, F, {k: fields[k][F].mean(1) > 0 for k in kinds}


_DRESSED = {}


def dress(G, V, F, lift=None):
    """the model with its clothes on (the person, 2026-12-03: 「衣服就是讓整個身體突出一些，所以我們能不能幫模型穿衣服」):
    the model cut along the curves (cut), and each garment's piece raised off the body by LIFT, its edge on the curve.
    Returns (vertices, faces, {kind: per face, True where the garment is})"""
    key = (id(G), len(F), round(float(V[:, 1].sum()), 6), lift)
    if key in _DRESSED:
        return _DRESSED[key]
    V, F, faces = cut(G, V, F)
    VN, _ = _normals(V, F); tall = float(np.ptp(V[np.unique(F), 1])); up = np.zeros(len(V))
    for kind, on in faces.items():
        vs = np.unique(F[on]); up[vs] = (LIFT if lift is None else lift) * tall
    edge = np.zeros(len(V), bool)                      # the cut itself is on the body: the garment rises from it
    for kind, on in faces.items():
        edge[np.intersect1d(np.unique(F[on]), np.unique(F[~on]))] = True
    up[edge] = 0.0
    _DRESSED.clear(); _DRESSED[key] = (V + VN * up[:, None], F, faces)
    return _DRESSED[key]


def place(G, V, F):
    """the curves in space on a model standing as (V, F) has it: [(kind, closed, points (n, 3))]. (V, F): the model's
    surface at the level the set is fixed to (level(shape), or any model of the same build split as often)"""
    if len(F) != G['on']:
        raise ValueError(f'這一套衣服的邊線定在 {G["on"]} 個三角形的模型上，這個模型有 {len(F)} 個：不是同一個模型')
    out = []
    for c in G['curves']:
        f = np.asarray(c['face'], int); b = np.asarray(c['bary'], float); tri = V[F[f]]
        out.append((c['kind'], c['closed'], (b[:, :, None] * tri).sum(1)))
    return out


def seen(placed, V, F, cam, size, shape=None, surface=None):
    """the curves as a camera sees them: [(kind, [runs of (col, row) in a picture `size` large])], only where the
    curve is in front of the body. surface: what this camera sees of the model, when the caller has it already"""
    import shape_guide
    shape = shape or (size, size); Xs = surface if surface is not None else shape_guide.surface(V, F, cam, shape)[0]
    k = shape[0] / cam.get('size', shape[0]); out = []
    for kind, closed, c in placed:
        if closed:
            c = np.r_[c, c[:1]]
        u, v = camera.project(c, cam); u, v = u * k, v * k
        ui = np.clip(np.round(u).astype(int), 0, shape[1] - 1); vi = np.clip(np.round(v).astype(int), 0, shape[0] - 1)
        vis = np.linalg.norm(np.nan_to_num(Xs[vi, ui], nan=9e9) - c, axis=1) < NEAR
        runs = []; start = None
        for i in range(len(c) + 1):
            if i < len(c) and vis[i]:
                start = i if start is None else start
            elif start is not None:
                if i - start >= 2:
                    runs.append(np.stack([u[start:i], v[start:i]], 1))
                start = None
        out.append((kind, runs))
    return out


def dots_seen(G, Vf, Ff, V, F, cam, size, shape=None, surface=None):
    """the garments' points as a camera sees them: {kind: (n, 2) (col, row) in a picture `shape` large}, only those in
    front of the body. (Vf, Ff): the model at the level the set is fixed to; (V, F): the surface to hide them behind"""
    import shape_guide
    shape = shape or (size, size); Xs = surface if surface is not None else shape_guide.surface(V, F, cam, shape)[0]
    k = shape[0] / cam.get('size', shape[0]); out = {}
    for kind, d in G.get('dots', {}).items():
        f = np.asarray(d['face'], int); b = np.asarray(d['bary'], float); pts = (b[:, :, None] * Vf[Ff[f]]).sum(1)
        u, v = camera.project(pts, cam); u, v = u * k, v * k
        ui = np.clip(np.round(u).astype(int), 0, shape[1] - 1); vi = np.clip(np.round(v).astype(int), 0, shape[0] - 1)
        vis = np.linalg.norm(np.nan_to_num(Xs[vi, ui], nan=9e9) - pts, axis=1) < NEAR
        out[kind] = np.stack([u[vis], v[vis]], 1)
    return out


def dot(im, x, y, colour, r=None):
    """one point: a disc DOT_CM in radius at the figure's own scale (the person, 2026-12-03: 「每個點它的半徑要在
    0.1 cm」; the points of an edge are 0.5 cm apart in a picture, so they stay apart). The figure is FIGURE of the
    picture's height and STANDS cm tall: at 1024 px the disc is 0.53 px in radius, a little over one pixel across"""
    r = r or DOT_CM / STANDS * FIGURE * im.shape[0]
    cv2.circle(im, (int(round(x * 16)), int(round(y * 16))), max(1, int(round(r * 16))), colour, -1, cv2.LINE_AA, shift=4)


def draw_dots(im, seen_, colours=None, r=None):
    """the points of dots_seen on a picture: very small dots of one colour (the person, 2026-12-03: 「點再更小更密，不用
    分顏色」; 「在輪廓圖中，用這個當做衣服的輪廓」)"""
    for kind, pts in seen_.items():
        for x, y in pts:
            dot(im, x, y, DOT, r)
    return im


def outline_dots(im, mask, colour, apart=None, r=None):
    """the outline of a figure (a mask as large as the picture) as a row of the same very small dots (the person,
    2026-12-03: 「青色也改成是點」), `apart` px from one to the next"""
    apart = apart or max(4.0, im.shape[0] / 170)
    cs, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    for c in cs:
        c = c[:, 0, :].astype(float)
        if len(c) < 20:
            continue
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
        for t in np.arange(0, d[-1], apart):
            dot(im, np.interp(t, d, c[:, 0]), np.interp(t, d, c[:, 1]), colour, r)
    return im


def on_model(G, im, angle, tilt=0.0, share=None, L=None, colours=None, thick=None):
    """the set drawn on a picture of the model itself (shape_guide.model_picture with the same size, share and L): the
    side guides, drawn before any shape is fitted to her side photos, show the garments' edges as the set has them"""
    import shape_guide
    size = im.shape[0]; Lp = shape_guide.picture_frame(size, share, L)
    d = np.load(shape_guide.TEMPLATE); F0 = shape_guide.template_faces(d)
    V, F, Lm = shape_guide.model_surface(dict(Lp, shape=(size, size)))
    Vf, Ff = shape_guide.finer(*shape_guide.finer(V, F))
    cam = dict(shape_guide.spec_camera(angle, tilt, Lm), size=size)
    if G.get('dots'):                                  # the garments are shown as their points, not as lines
        return draw_dots(im, dots_seen(G, Vf, Ff, V, F, cam, size), colours or dict(top=RED, bot=BLUE))
    lines = seen(place(G, Vf, Ff), V, F, cam, size)
    return draw(im, lines, colours or dict(top=RED, bot=BLUE), thick)


def draw(im, lines, colours, thick=None):
    """the lines of seen() on a picture as large as they were asked for"""
    thick = thick or max(2, im.shape[0] // 400)
    for kind, runs in lines:
        for r in runs:
            cv2.polylines(im, [np.round(r * 4).astype(np.int32)], False, colours[kind], thick, cv2.LINE_AA, shift=2)
    return im


def of(P, L, cache=None, ws=None, say=lambda *a: None):
    """the set this figure's pictures are drawn from: the one kept in its folder (`ws`, or found from the photos'
    folder upward), else the one found in the front and back photo that are there now (kept in `cache` by what it was
    found from). None while there is no back photo. A kept set that is fixed to another model is an error"""
    import guides
    import shape_guide
    d = os.path.abspath(ws or P.folder)
    for _ in range(5):
        if os.path.isfile(os.path.join(d, FILE)):
            G = load(d, shape_guide.TEMPLATE); G['kept'] = d
            return G
        if ws or d == os.path.dirname(d):
            break
        d = os.path.dirname(d)
    two = [guides.FULL[0], guides.FULL[180]]
    if not all(P.has(n) and P.image(n) is not None for n in two) or P.image(two[1]).shape != P.image(two[0]).shape:
        return None
    drawn, _ = pictures(P)
    got = ''.join(hashlib.sha1(drawn[a].tobytes()).hexdigest()[:12] for a in (0, 180)) if drawn else 'none'
    key = hashlib.sha1((model_key(shape_guide.TEMPLATE) + ''.join(n + P.digest(n) for n in two) + got + VERSION
                        + json.dumps([L['top'], L['floor'], L['cx']])).encode()).hexdigest()[:16]
    path = os.path.join(cache, f'garments_{key}.json') if cache else None
    if path and os.path.isfile(path):
        return json.load(open(path))
    G = fit(P, L, say)
    if path:
        os.makedirs(cache, exist_ok=True); json.dump(G, open(path, 'w'), ensure_ascii=False)
    return G


def model_key(template):
    """which model a set is fixed to: the model file's own digest"""
    return hashlib.sha1(open(template, 'rb').read()).hexdigest()[:16]


def save(folder, G, template=None):
    G = dict(G, model=model_key(template) if template else None)
    path = os.path.join(folder, FILE); json.dump(G, open(path, 'w'), ensure_ascii=False)
    return path


def load(folder, template=None):
    """the figure's set, or None when there is none; a set fixed to another model than `template` is an error (the
    model was fitted again: the set has to be found again on it)"""
    path = os.path.join(folder, FILE)
    if not os.path.isfile(path):
        return None
    G = json.load(open(path))
    if template and G.get('model') and G['model'] != model_key(template):
        raise ValueError(f'{path} 是定在另一個模型上的（模型重新調過）：要在現在的模型上重新找一次')
    return G


RED, BLUE = (40, 40, 230), (230, 120, 0)
VIEWS = [(a, 0.0) for a in range(0, 360, 45)] + [(45, 30.0), (225, 30.0), (135, -20.0), (315, -20.0)]


def key_sheet(G, P, out):
    """the two garment pictures with their fitted edges, each in its colour (green: the lower edge, the waist; pink: the
    neckline, the hems; orange: an armhole; grey: a side, no edge), and the key points carried onto the model (dots)"""
    drawn, _ = pictures(P); tiles = []
    colour = {0: (0, 170, 0), 1: (230, 0, 230), 2: (0, 140, 255), -1: (160, 160, 160), SIDE: (255, 200, 0)}
    for a in (0, 180):
        if not drawn:
            continue
        im = drawn[a].copy(); sh = G.get('shown', {}).get(str(a), {})
        for kind, p, lab in sh.get('outline', []):
            p = np.array(p); lab = np.array(lab)
            for i in np.nonzero(lab < 0)[0]:
                cv2.circle(im, tuple(np.round(p[i]).astype(int)), 1, colour[-1], -1)
        for (kind, e, c), (kp, met) in zip(sh.get('edges', []), sh.get('keys', [])):
            for q, m_ in zip(kp, met):                 # an end on her body's outline: larger, ringed
                cv2.circle(im, tuple(np.round(q).astype(int)), 9 if m_ else 6, (0, 0, 0), -1, cv2.LINE_AA)
                cv2.circle(im, tuple(np.round(q).astype(int)), 6 if m_ else 4, colour[SIDE] if m_ else colour[e], -1, cv2.LINE_AA)
        m = im.min(2) < 250; ys, xs = np.nonzero(m); im = im[max(0, ys.min() - 20):ys.max() + 20, max(0, xs.min() - 40):xs.max() + 40]
        tiles.append(cv2.resize(im, (int(im.shape[1] * 900 / im.shape[0]), 900)))
    if tiles:
        cv2.imwrite(out, np.hstack(tiles), [cv2.IMWRITE_JPEG_QUALITY, 90])
    return out


def rule_sheet(P, L, out, outside=None, on='photo'):
    """every garment picture's photo with the points by the person's rule (2026-12-03: 「衣服&身體 要點，衣服跟背景不要點，
    衣服&身體&背景要點」): where the garment's outline has her body beside it, points (red; many where it bends, few
    where it is straight); where it has the background beside it, none; where the three meet, a point (blue). Small
    points. Returns (the file, {view: (red, blue)})"""
    import garment_pictures
    views = all_pictures(P); s = L['floor'] - L['top']; tiles = []; count = {}
    hues = _pieces(views['front'][0], back=True)[1] if 'front' in views else None
    for key, (pic, photo, angle, tilt) in views.items():
        if tilt:
            continue
        m = P.mask(photo); size = m.shape[0]; g = garment_pictures.worn(pic); im = (P.original(photo) if hasattr(P, 'original') else P.image(photo)).copy()
        body = skin_of(im, m, g) if tilt else m & ~g
        edges, _ = edges_2d(pic, L, body, size, outside=BESIDE if outside is None else outside, plain=True, hues=None if key == 'front' else hues, ground=~m)
        n_edge = n_meet = 0; r = max(1, size // 500)
        for kind, _, c, ends in edges:
            d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
            if d[-1] < MIN_EDGE * s:
                continue
            pts = _by_bend(c, d, s)
            for i, q in enumerate(pts):
                meet = (i == 0 and ends[0]) or (i == len(pts) - 1 and ends[1]); n_meet += meet; n_edge += not meet
                dot(im, q[0], q[1], DOT)
        count[key] = (n_edge, n_meet)
        ys, xs = np.nonzero(g); pad = int(0.06 * s)
        if tilt:                                       # from above: the picture round the garment
            x0, x1 = max(0, xs.min() - 3 * pad), min(size, xs.max() + 3 * pad); y0, y1 = max(0, ys.min() - 3 * pad), min(size, ys.max() + 3 * pad)
        else:
            cx = int((xs.min() + xs.max()) / 2); half = int(0.3 * s) if angle in (0.0, 180.0) else int(0.14 * s)
            x0, x1 = max(0, cx - half), min(size, cx + half); y0, y1 = max(0, ys.min() - pad), min(size, ys.max() + pad)
        im = im[y0:y1, x0:x1]; h = 1000 if not tilt else 500
        im = cv2.resize(im, (max(1, int(im.shape[1] * h / im.shape[0])), h))
        if im.shape[0] < 1000:
            im = np.pad(im, ((0, 1000 - im.shape[0]), (0, 0), (0, 0)), constant_values=255)
        cv2.putText(im, key, (8, 28), 0, 0.9, (0, 0, 0), 2, cv2.LINE_AA); tiles.append(im)
    cv2.imwrite(out, np.hstack(tiles), [cv2.IMWRITE_JPEG_QUALITY, 90])
    return out, count


def point_sheet(G, P, L, out):
    """the key points alone, no lines (the person: 「不要 curve，我只有點」): on the model and on the photo, from the
    same twelve sides as the curves. Each edge in its colour; a point hidden behind the body is not drawn"""
    import guides
    import shape_guide
    (V, F), Lm = model_level(L); size = P.mask(guides.FULL[0]).shape[0]; tiles = []
    col = dict(hem=(0, 170, 0), waist=(0, 170, 0), neck=(230, 0, 230), leg_l=(230, 0, 230), leg_r=(230, 0, 230), arm_l=(0, 140, 255), arm_r=(0, 140, 255),
               meets=(255, 200, 0))
    for a, tilt in VIEWS:
        name = guides.FULL[a] if not tilt else f'{"el30" if tilt > 0 else "low20"}_{a:03d}deg'
        im = P.image(name) if P.has(name) else None
        mod = shape_guide.model_picture(size, None, float(a), tilt, L=L).copy()
        cam = dict(shape_guide.spec_camera(a, tilt, Lm), size=size); Xs, _ = shape_guide.surface(V, F, cam, (size, size))
        im = np.full_like(mod, 255) if im is None or im.shape[0] != size else im.copy()
        r = max(4, size // 170)
        for e, pts in G.get('points', {}).items():
            pts = np.array(pts); u, v = camera.project(pts, cam)
            ui = np.clip(np.round(u).astype(int), 0, size - 1); vi = np.clip(np.round(v).astype(int), 0, size - 1)
            vis = np.linalg.norm(np.nan_to_num(Xs[vi, ui], nan=9e9) - pts, axis=1) < NEAR
            for x, y, ok in zip(u, v, vis):
                if ok:
                    for pic in (mod, im):
                        cv2.circle(pic, (int(round(x)), int(round(y))), r, (0, 0, 0), -1, cv2.LINE_AA)
                        cv2.circle(pic, (int(round(x)), int(round(y))), r - 2, col[e], -1, cv2.LINE_AA)
        m = mod.max(2) < 250; ys, xs = np.nonzero(m); y0, y1 = max(0, ys.min() - 10), min(size, ys.max() + 10); c = int(xs.mean())
        x0, x1 = max(0, c - int(0.22 * size)), min(size, c + int(0.22 * size))
        t = np.hstack([mod[y0:y1, x0:x1], im[y0:y1, x0:x1]]); t = cv2.resize(t, (460, int(t.shape[0] * 460 / t.shape[1])))
        cv2.putText(t, name, (6, 18), 0, 0.5, (0, 0, 0), 1, cv2.LINE_AA); tiles.append(t)
    hh = max(t.shape[0] for t in tiles); tiles = [np.pad(t, ((0, hh - t.shape[0]), (0, 0), (0, 0)), constant_values=255) for t in tiles]
    cv2.imwrite(out, np.vstack([np.hstack(tiles[i:i + 4]) for i in range(0, 12, 4)]), [cv2.IMWRITE_JPEG_QUALITY, 90])
    return out


def sheet(G, P, L, out):
    """for the person to look at before the set is used: the dressed model with the curves, and the same curves on
    the photo, from twelve sides. The curves are the model's: on a photo whose figure is not the model's shape they
    lie where the model has them"""
    import guides
    import shape_guide
    (V0, F0), Lm = model_level(L); placed = place(G, V0, F0); V, F, _ = dress(G, V0, F0); size = P.mask(guides.FULL[0]).shape[0]; tiles = []
    for a, tilt in VIEWS:
        name = guides.FULL[a] if not tilt else f'{"el30" if tilt > 0 else "low20"}_{a:03d}deg'
        im = P.image(name) if P.has(name) else None
        mod = shape_guide.model_picture(size, None, float(a), tilt, L=L, dress=G).copy()
        lines = seen(placed, V, F, dict(shape_guide.spec_camera(a, tilt, Lm), size=size), size); draw(mod, lines, dict(top=RED, bot=BLUE))
        im = np.full_like(mod, 255) if im is None or im.shape[0] != size else draw(im.copy(), lines, dict(top=RED, bot=BLUE))
        m = mod.max(2) < 250; ys, xs = np.nonzero(m); y0, y1 = max(0, ys.min() - 10), min(size, ys.max() + 10); c = int(xs.mean())
        x0, x1 = max(0, c - int(0.22 * size)), min(size, c + int(0.22 * size))
        t = np.hstack([mod[y0:y1, x0:x1], im[y0:y1, x0:x1]]); t = cv2.resize(t, (460, int(t.shape[0] * 460 / t.shape[1])))
        cv2.putText(t, name, (6, 18), 0, 0.5, (0, 0, 0), 1, cv2.LINE_AA); tiles.append(t)
    hh = max(t.shape[0] for t in tiles); tiles = [np.pad(t, ((0, hh - t.shape[0]), (0, 0), (0, 0)), constant_values=255) for t in tiles]
    cv2.imwrite(out, np.vstack([np.hstack(tiles[i:i + 4]) for i in range(0, 12, 4)]), [cv2.IMWRITE_JPEG_QUALITY, 90])
    return out


def main(argv=None):
    """figure_garments.py PHOTOS FOLDER [--cache DIR] [--model MODEL_LOCK]: find the set of the figure in PHOTOS, keep
    it in FOLDER and draw the sheet to look at"""
    import argparse
    import guides
    import shape_guide
    ap = argparse.ArgumentParser(); ap.add_argument('photos'); ap.add_argument('folder'); ap.add_argument('--cache'); ap.add_argument('--model')
    a = ap.parse_args(argv)
    if a.model:                                        # the figure's locked model, as figure_model.use loads it
        lock = json.load(open(a.model, encoding='utf-8')); cache = os.path.join(os.path.dirname(os.path.abspath(a.model)), 'model')
        if guides.the_model(dict(lock.get('build') or {}, follow=bool(lock.get('fitted_to')), fitted=lock.get('fitted_to')), cache) is None:
            print('鎖住的模型載不到'); return 1
        print('模型：', shape_guide.TEMPLATE)
    P = guides.Photos(a.photos); L = guides.front_lines(P.mask(guides.FULL[0]))
    import time
    t0 = time.time(); G = fit(P, L, say=print); os.makedirs(a.folder, exist_ok=True); print(f'{time.time() - t0:.0f} 秒')
    if G is None:
        print('沒有衣服圖：找不到衣服的邊線'); return 1
    print(save(a.folder, G, shape_guide.TEMPLATE)); print(sheet(G, P, L, os.path.join(a.folder, 'garment_curves.jpg')))
    print(key_sheet(G, P, os.path.join(a.folder, 'garment_keys.jpg'))); print(point_sheet(G, P, L, os.path.join(a.folder, 'garment_points.jpg')))
    print(rule_sheet(P, L, os.path.join(a.folder, 'garment_rule.jpg')))
    for c in G['curves']:
        print(' ', KINDS[c['kind']], EDGE_WORD.get(c.get('edge'), ''), f'長 {c["length"]:.2f}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
