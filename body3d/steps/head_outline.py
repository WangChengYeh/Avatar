"""The fused head (headfuse.py, the model's head with the model's hair) onto the outlines of the eight head close-ups.

Why (2026-12-08, Gemini 1.0 and ChatGPT 1.3): the head is the model's, and the model is fitted with a handful of sliders.
Its outline is up to 15 mm off the photos': the top of the head pointed from the front, the hair above the forehead too far
forward from the side, the ears standing out past the photo's (the hair behind them is painted on them: a black
ear), the neck thinner.

What: in each close-up, the vertices on the head's own outline move to the photo's outline, in the plane of the photo;
the moves are spread smoothly over the surface and limited (MOST). Views that disagree meet halfway. The face itself stays (tried: the close-ups from the diagonals pulled
the cheeks forward and the jaw wide, and the lips and the nose lost their shape). At the neck's rim
nothing moves up or down, so that the rim stays in its plane. Only outlines are read, never colours."""
import os
import cv2, numpy as np, trimesh
import scipy.sparse as sp
from scipy import ndimage as ndi
from scipy.sparse.linalg import factorized
from scipy.spatial import cKDTree
import camera, facemask

ROUNDS = 5
MOST = 0.015           # m: a vertex moves this far at most
REACH = 0.03           # m: an outline farther than this is another thing's
SMOOTH = 8000.0        # how stiff the surface is against bending (20: the bun came out pointed, a tip on the crown)
EARS = 60.0            # ... and the ears, in a pass of their own
EDGE = 3               # px at half size: this close to the head's own outline counts as on it
RIM = (0.004, 0.02)    # m above the neck's cut: no move up or down below the first, all of it above the second


def own(X, F, c, shape):
    """the head's silhouette in camera c, at half size"""
    P = np.round(np.stack(camera.project(X, c), 1)[F] * 8).astype(np.int32); m = np.zeros((shape[0] // 2, shape[1] // 2), np.uint8)
    for t in P:
        cv2.fillConvexPoly(m, t, 1, shift=4)
    return m


def fit(V, F, cams, masks, cut, rounds=ROUNDS, hold=None, stiff=None):
    """hold: 0-1 per vertex, 1 stays where it is (the face). Returns (the vertices moved, the mean miss in mm on the outlines before, after). masks: name -> uint8 figure mask"""
    X0 = np.asarray(V, float); X = X0.copy(); F = np.asarray(F); n = len(X); cams = {k: c for k, c in cams.items() if k in masks}
    sdf = {k: (cv2.distanceTransform(1 - m, cv2.DIST_L2, 5) - cv2.distanceTransform(m, cv2.DIST_L2, 5)).astype(np.float32) for k, m in masks.items()}
    E = trimesh.Trimesh(X, F, process=False).edges_unique
    A = sp.coo_matrix((np.ones(2 * len(E)), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), shape=(n, n)).tocsr()
    L = sp.diags(np.asarray(A.sum(1)).ravel()) - A; LtL = (L.T @ L).tocsc()
    free = np.ones_like(X); free[:, 1] = np.clip((X0[:, 1] - cut - RIM[0]) / (RIM[1] - RIM[0]), 0, 1)
    if hold is not None:
        free *= (1 - hold)[:, None]
    may = free[:, 0] > 0.5; miss = []
    for it in range(rounds + 1):
        N = trimesh.Trimesh(X, F, process=False).vertex_normals; move = np.zeros_like(X); cnt = np.zeros(n); off = []
        for k, c in cams.items():
            f = camera.axes(c['phi'], c['th'])[2]; col, row = camera.project(X, c); nf = N @ f
            inside = cv2.distanceTransform(own(X, F, c, sdf[k].shape), cv2.DIST_L2, 5)
            at = lambda im, s: ndi.map_coordinates(im, [row / s, col / s], order=1, mode='nearest')
            sd = at(sdf[k], 1) / c['s']
            e = (np.abs(nf) < 0.45) & (at(inside, 2) <= EDGE) & (np.abs(sd) < REACH) & (X0[:, 1] > cut + 0.004) & may
            ip = N[e] - nf[e, None] * f; ip /= np.linalg.norm(ip, axis=1, keepdims=True) + 1e-9
            move[e] -= ip * sd[e, None]; cnt[e] += 1
            if e.any():
                off.append(np.abs(sd[e]).mean())
        miss.append(1000 * float(np.mean(off)) if off else 0.0); has = cnt > 0
        if it == rounds or not has.any():
            break
        move[has] /= cnt[has, None]; W = sp.diags(has + 1e-3); solve = factorized((W + (stiff or SMOOTH) * LtL).tocsc())
        D = X - X0 + np.stack([solve(W @ move[:, j]) for j in range(3)], 1) * free * 0.8
        X = X0 + D * np.minimum(1, MOST / np.maximum(np.linalg.norm(D, axis=1), 1e-9))[:, None]
    return X, miss[0], miss[-1]


def face(V, ear_z, chin_y, hair_y):
    """0-1 per vertex: the face, in front of the ears from under the chin to the hairline"""
    t = lambda a, b, x: np.clip((x - a) / (b - a), 0, 1)
    return t(ear_z + 0.012, ear_z + 0.035, V[:, 2]) * t(chin_y - 0.03, chin_y - 0.015, V[:, 1]) * (1 - t(hair_y - 0.005, hair_y + 0.02, V[:, 1]))


def head(V, F, cams, masks, cut, ear_z, chin_y, brow_y, hair_y):
    """the head without the face, then the ears: (the vertices moved, the mean miss in mm before, after)"""
    X, a, _ = fit(V, F, cams, masks, cut, hold=face(V, ear_z, chin_y, hair_y))
    t = lambda a, b, x: np.clip((x - a) / (b - a), 0, 1); xm = float(np.median(V[:, 0]))
    ears = (t(0.04, 0.025, np.abs(V[:, 2] - ear_z)) * t(chin_y + 0.01, chin_y + 0.025, V[:, 1]) * t(brow_y + 0.02, brow_y + 0.005, V[:, 1])
            * t(0.05, 0.065, np.abs(V[:, 0] - xm)))
    X, _, b = fit(X, F, cams, masks, cut, rounds=3, hold=1 - ears, stiff=EARS)
    return X, a, fit(X, F, cams, masks, cut, rounds=0, hold=face(V, ear_z, chin_y, hair_y))[2]


def masks_of(work, cams):
    out = {}
    for k, c in cams.items():
        f = os.path.join(work, f'mask_{k}.png')
        if c.get('kind') == 'head' and os.path.exists(f):
            out[k] = (facemask.trunk(cv2.imread(f, 0), c['s']) > 0).astype(np.uint8)
    return out


def carried(P, V0, V1):
    """points P moved along with the surface V0 -> V1 (the model's head and hair under it)"""
    d, i = cKDTree(V0).query(P, k=8); w = 1 / (d + 1e-3); w /= w.sum(1, keepdims=True)
    return P + ((V1 - V0)[i] * w[..., None]).sum(1) * np.clip(1 - (d[:, :1] - 0.01) / 0.03, 0, 1)



DIAGONALS = ('head_135deg', 'head_225deg')
SIZE, SHIFT = 0.03, 0.006      # placed: a diagonal close-up's size (a share) and place across (m) change by this much at most


def placed(V, F, cams, masks, cut, eye_y):
    """the two diagonal close-ups' from behind, their own size and place across, on the fused head's outline: {name: (size %, mm to the right)}; the
    cameras are changed. The eight share one camera, and the AI draws the head in each a little larger or smaller and to one
    side (ChatGPT avatar_001 v183: at 135 deg 2 mm to the left, at 225 deg 4 mm to the right): the outline of the whole head lay beside the
    photo's (the person, 2026-12-09: 「眼睛在45度跟輪廓整個偏掉」). The two from the front are placed by the face in them (register_heights,
    facealign): their outlines say otherwise, the face drawn 4 mm beside the head"""
    out = {}
    for n in DIAGONALS:
        if n not in cams or n not in masks:
            continue
        c = cams[n]; m = masks[n]; s, h, w = c['s'], *m.shape
        P = max(cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=len)[:, 0].astype(np.float32)
        P = P[(P[:, 1] < c['cv'] - s * (cut + 0.03)) & (P[:, 1] > 3) & (P[:, 0] > 3) & (P[:, 0] < w - 4)][::4]
        if len(P) < 50:
            continue

        def cam(x):
            return dict(c, s=s * (1 + x[0]), cu=c['cu'] + s * x[1], cv=c['cv'] + s * x[0] * eye_y)

        def off(x):
            g = np.zeros((h, w), np.uint8); q = (np.stack(camera.project(V, cam(x)), 1) * 16).round().astype(np.int32)
            for t in q[F]:
                cv2.fillConvexPoly(g, t, 255, shift=4)
            f = cv2.distanceTransform(g, cv2.DIST_L2, 5) - cv2.distanceTransform(255 - g, cv2.DIST_L2, 5)
            return np.clip(cv2.remap(f, P[:, :1], P[:, 1:], cv2.INTER_LINEAR)[:, 0] / s, -0.010, 0.010)
        x, step, most = np.zeros(2), np.array([0.01, 0.002]), np.array([SIZE, SHIFT])
        for _ in range(8):
            r = off(x); J = np.stack([(off(x + e) - off(x - e)) / (2 * e.sum()) for e in np.diag(step)], 1); k = 1 / (1 + np.abs(r) / 0.002)
            x = np.clip(x - 0.7 * np.linalg.lstsq(J * k[:, None], r * k, rcond=None)[0], -most, most)
        if np.abs(off(x)).mean() < np.abs(off(np.zeros(2))).mean():
            cams[n] = dict(cam(x), ring=c.get('ring') or dict(cu=float(c['cu']), cv=float(c['cv']))); out[n] = (round(100 * float(x[0]), 1), round(1000 * float(x[1]), 1))
    return out


EYE_BACK, MOUTH_BACK = 0.004, 0.011    # m: how much further back the outer corners of the eyes and of the mouth go


def corners_back(V, px, ear_z):
    """the outer corners of the eyes (with the tails of the brows) and of the mouth further back, the surface round them
    following. The template's face is flat across: from the side both eyes were slits of 5 mm (the photos 13) and the
    mouth 9 (15) (Gemini 1.0, ChatGPT 1.3). Only front to back: from the front nothing moves. px: the 468 landmarks of
    the frontal close-up in metres (x, y); V the fused head. The vertices moved"""
    s = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
    xm = float(px[[1, 4, 168], 0].mean()); X = V.copy(); ahead = s(ear_z + 0.015, ear_z + 0.04, V[:, 2])
    for sg in (1, -1):
        pick = lambda a, b: a if sg * (px[a, 0] - xm) > sg * (px[b, 0] - xm) else b
        x = sg * (V[:, 0] - xm); at = lambda i: (sg * (px[i, 0] - xm), px[i, 1])
        o, n = pick(33, 263), (133 if pick(33, 263) == 33 else 362); (ox, oy), (nx, _) = at(o), at(n); mid = 0.6 * nx + 0.4 * ox
        dy = V[:, 1] - oy; up = np.exp(-0.5 * (dy / np.where(dy > 0, 0.020, 0.014)) ** 2)
        X[:, 2] -= EYE_BACK * ahead * up * s(mid, ox + 0.004, x) * (1 - s(ox + 0.006, ox + 0.032, x))
        mx, my = at(pick(61, 291)); dy = V[:, 1] - my
        X[:, 2] -= MOUTH_BACK * ahead * np.exp(-0.5 * (dy / 0.011) ** 2) * s(0.35 * mx, 1.05 * mx, x) * (1 - s(mx + 0.004, mx + 0.028, x))
    return X


JAW = 0.006             # m: the underside of the jaw moves up or down by this much at most


def jaw_seen(V, cams, masks, cut, ear_z, px):
    """the underside of the jaw, from the chin to the neck, at the height the two side close-ups show it (their mean). It
    belongs to the face, which fit() leaves alone, and the voxels made it flat, 2-4 mm too low (ChatGPT avatar_001)"""
    xm, chin, lip = float(px[[1, 4, 168], 0].mean()), float(px[152, 1]), float(px[17, 1]); s = lambda a, b, x: np.clip((x - a) / (b - a), 0, 1)
    zs = np.arange(ear_z + 0.010, V[np.abs(V[:, 1] - chin - 0.008) < 0.004, 2].max() - 0.006, 0.002); seen = []
    for k in ('head_090deg', 'head_270deg'):
        if k not in cams or k not in masks:
            return V
        c, m = cams[k], masks[k]; p = np.radians(c['phi']); top = int(round(c['cv'] - lip * c['s'])); y = np.full(len(zs), np.nan)
        for i, z in enumerate(zs):
            col = int(round(c['cu'] + c['s'] * (xm * np.cos(p) - z * np.sin(p))))
            if 0 <= col < m.shape[1] and 0 < top < m.shape[0] and m[top, col]:
                out = np.flatnonzero(m[top:, col] == 0)
                y[i] = (c['cv'] - top - out[0]) / c['s'] if len(out) else np.nan
        seen.append(y)
    P = V[(np.abs(V[:, 0] - xm) < 0.012) & (V[:, 1] < lip) & (V[:, 1] > cut + 0.004)]
    low = np.array([P[np.abs(P[:, 2] - z) < 0.003, 1].min(initial=9) for z in zs]); d = np.mean(seen, 0) - low
    ok = np.isfinite(d) & (np.abs(d) < 0.012) & (low < 9) & (np.mean(seen, 0) > cut + 0.008)
    if ok.sum() < 8:
        return V
    d = np.clip(ndi.gaussian_filter1d(np.interp(zs, zs[ok], d[ok]), 2), -JAW, JAW)
    w = s(chin + 0.016, chin + 0.002, V[:, 1]) * s(cut + 0.004, cut + 0.012, V[:, 1]) * s(zs[ok][0] - 0.012, zs[ok][0], V[:, 2]) * s(0.060, 0.040, np.abs(V[:, 0] - xm))
    return V + np.c_[np.zeros(len(V)), np.interp(V[:, 2], zs, d) * w, np.zeros(len(V))]


EDGE_OF_EYE = {'head_045deg': 33, 'head_315deg': 263}     # the eye on the far side: MediaPipe's outer corner
EDGE_MOST, EDGE_UP, EDGE_DOWN = 0.010, 0.042, 0.045       # m: moved by this much at most; this far above and below the corner


def eye_gap(m, q, s, d):
    """(heights, gap): how far outside the far eye's outer corner (q: column, row) the photo's outline m lies at each height above
    it, m. d: -1, the far side is to the left; +1, to the right"""
    ys = np.arange(-EDGE_DOWN, EDGE_UP + 1e-9, 0.001); out = np.full(len(ys), np.nan)
    for i, y in enumerate(ys):
        r = int(round(q[1] - y * s)); xs = np.flatnonzero(m[r]) if 0 <= r < m.shape[0] else []
        if len(xs):
            out[i] = d * ((xs[0] if d < 0 else xs[-1]) - q[0]) / s
    ok = np.isfinite(out)
    if ok.sum() < 30:
        return ys, None
    out = ndi.median_filter(np.interp(ys, ys[ok], out[ok]), 7, mode='nearest')                # no eyelash, no loose hair
    return ys, np.maximum(ndi.gaussian_filter1d(out, 2, mode='nearest'), 0)


def eye_edge(V, F, cams, masks, marks, px, ear_z):
    """the outline beside the far eye, from the forehead to the cheek, as far outside the eye's outer corner as in the photo, at 45
    and 315 deg (the person, 2026-12-09: 「45度的時候眼睛的邊要跟輪廓的邊對上」「眼睛的眼尖要跟輪廓的凹對上」). Measured from
    the corner, so it does not matter where in the picture the head was drawn. Only front to back: from the front nothing
    moves. marks: {close-up: its 468 landmarks, px}. (the vertices moved, {close-up: mm off before, after})"""
    X = np.asarray(V, float).copy(); said = {}; t = lambda a, b, x: np.clip((x - a) / (b - a), 0, 1); xm = float(px[[1, 4, 168], 0].mean())
    E = trimesh.Trimesh(X, F, process=False).edges_unique; n = len(X); deg = np.maximum(np.bincount(E.ravel(), minlength=n), 1)
    for k, o in EDGE_OF_EYE.items():
        if k not in cams or k not in masks or marks.get(k) is None:
            continue
        r = camera.axes(cams[k]['phi'], cams[k]['th'])[0]; sg = np.sign(px[o, 0] - xm); d = int(np.sign(sg * r[0])); per = d * r[2]      # per: outward for each metre forward
        ys, gap = eye_gap(masks[k], marks[k][o], cams[k]['s'], d)
        if gap is None or per <= 0.3:
            continue
        x = sg * (X[:, 0] - xm); y = X[:, 1] - px[o, 1]; ahead = X[:, 2] > ear_z; at = np.hypot(X[:, 0] - px[o, 0], y); near = at < 0.0035
        if near.sum() < 3:
            continue
        corner = d * (px[o, 0] * r[0]) + per * np.percentile(X[near & ahead, 2], 70); ox = sg * (px[o, 0] - xm); side = t(ox + 0.001, ox + 0.009, x)
        fade = t(EDGE_UP, EDGE_UP - 0.016, y) * t(-EDGE_DOWN, -EDGE_DOWN + 0.030, y); X0 = X.copy(); said[k] = []
        for it in range(7):
            ext = d * (X[:, 0] * r[0] + X[:, 2] * r[2]) - corner; most = np.array([ext[ahead & (np.abs(y - b) < 0.002) & (x > 0)].max(initial=-1) for b in ys]); most = np.interp(ys, ys[most > -1], most[most > -1])
            over = most - gap; mid = (ys > -0.015) & (ys < 0.010); said[k].append(round(1000 * float(np.abs(over[mid]).mean()), 1))
            if it == 6:
                break
            top = np.interp(y, ys, most); w = side * fade * ahead * (x > 0) * t(top - 0.016, top, ext)
            dz = -np.interp(y, ys, ndi.gaussian_filter1d(over, 1.5)) / per * w * 0.7
            for _ in range(6):
                dz = 0.5 * dz + 0.5 * (np.bincount(E[:, 0], dz[E[:, 1]], n) + np.bincount(E[:, 1], dz[E[:, 0]], n)) / deg
            X[:, 2] = np.clip(X[:, 2] + dz, X0[:, 2] - EDGE_MOST, X0[:, 2] + EDGE_MOST)
        said[k] = (said[k][0], said[k][-1])
    return X, said
