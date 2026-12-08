"""The fused head (headfuse.py, the model's head with the model's hair) onto the outlines of the eight head close-ups.

Why (2026-12-08, Gemini 1.0 and ChatGPT 1.3): the head is the model's, and the model is fitted with a handful of sliders.
Its outline is up to 15 mm off the photos': the top of the head pointed from the front, the nose flat and the forehead
too far forward from the side, the ears standing out past the photo's (the hair behind them is painted on them: a black
ear), the neck thinner.

What: in each close-up, the vertices on the head's own outline move to the photo's outline, in the plane of the photo;
the moves are spread smoothly over the surface and limited (MOST). Views that disagree meet halfway. At the neck's rim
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
SMOOTH = 20.0          # how stiff the surface is against bending
EDGE = 3               # px at half size: this close to the head's own outline counts as on it
RIM = (0.004, 0.02)    # m above the neck's cut: no move up or down below the first, all of it above the second


def own(X, F, c, shape):
    """the head's silhouette in camera c, at half size"""
    P = np.round(np.stack(camera.project(X, c), 1)[F] * 8).astype(np.int32); m = np.zeros((shape[0] // 2, shape[1] // 2), np.uint8)
    for t in P:
        cv2.fillConvexPoly(m, t, 1, shift=4)
    return m


def fit(V, F, cams, masks, cut, rounds=ROUNDS):
    """(the vertices moved, the mean miss in mm on the outlines before, after). masks: name -> uint8 figure mask"""
    X0 = np.asarray(V, float); X = X0.copy(); F = np.asarray(F); n = len(X); cams = {k: c for k, c in cams.items() if k in masks}
    sdf = {k: (cv2.distanceTransform(1 - m, cv2.DIST_L2, 5) - cv2.distanceTransform(m, cv2.DIST_L2, 5)).astype(np.float32) for k, m in masks.items()}
    E = trimesh.Trimesh(X, F, process=False).edges_unique
    A = sp.coo_matrix((np.ones(2 * len(E)), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), shape=(n, n)).tocsr()
    L = sp.diags(np.asarray(A.sum(1)).ravel()) - A; LtL = (L.T @ L).tocsc()
    free = np.ones_like(X); free[:, 1] = np.clip((X0[:, 1] - cut - RIM[0]) / (RIM[1] - RIM[0]), 0, 1)
    miss = []
    for it in range(rounds + 1):
        N = trimesh.Trimesh(X, F, process=False).vertex_normals; move = np.zeros_like(X); cnt = np.zeros(n); off = []
        for k, c in cams.items():
            f = camera.axes(c['phi'], c['th'])[2]; col, row = camera.project(X, c); nf = N @ f
            inside = cv2.distanceTransform(own(X, F, c, sdf[k].shape), cv2.DIST_L2, 5)
            at = lambda im, s: ndi.map_coordinates(im, [row / s, col / s], order=1, mode='nearest')
            sd = at(sdf[k], 1) / c['s']
            e = (np.abs(nf) < 0.45) & (at(inside, 2) <= EDGE) & (np.abs(sd) < REACH) & (X0[:, 1] > cut + 0.004)
            ip = N[e] - nf[e, None] * f; ip /= np.linalg.norm(ip, axis=1, keepdims=True) + 1e-9
            move[e] -= ip * sd[e, None]; cnt[e] += 1
            if e.any():
                off.append(np.abs(sd[e]).mean())
        miss.append(1000 * float(np.mean(off)) if off else 0.0); has = cnt > 0
        if it == rounds or not has.any():
            break
        move[has] /= cnt[has, None]; W = sp.diags(has + 1e-3); solve = factorized((W + SMOOTH * LtL).tocsc())
        D = X - X0 + np.stack([solve(W @ move[:, j]) for j in range(3)], 1) * free * 0.8
        X = X0 + D * np.minimum(1, MOST / np.maximum(np.linalg.norm(D, axis=1), 1e-9))[:, None]
    return X, miss[0], miss[-1]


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
