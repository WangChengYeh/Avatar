"""The edges of her garments on the product where her model has them (the person, 2026-12-05, on Gemini avatar_001
Release 0.5 seen from above and behind: 「為什麼衣服線條還是壞的，它是模型的？」).

The product wears no garment: its top and its trousers are colour on the body, blended from the photos, and every
photo has the edge a few millimetres elsewhere. Blended, the edge comes out wavy, the top's colour smears onto the
shoulders, and where two photos meet a seam runs down the back. The product's body is her fitted model's (mh_fit.npz,
the same mesh), so what the model wears lies on it exactly and says where the garments' edges are. Near them (near_edges)
the bake takes the colour of the one view that faces a texel best instead of blending, and the tilted rings and the top
view paint none of it: each draws the strap a centimetre or more from where the level photos have it, and the top of
the shoulders, which mostly they see, came out smeared pink. Where the edge lies is still each photo's own: moving the
colour onto the model's edge (tried first) put skin on the bra and pink on the shoulders."""
import json
import os

import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

COVER = 0.012        # m: the body this close under a garment sheet of her model is that garment's
VOX = 0.004          # m: the grid the parts are made whole on (specks and holes under 1-2 cm closed)


def parts(work, X):
    """per point of X (the product's body, the pipeline's frame): 0 her skin, 1 the top, 2 the trousers, by her model's
    garments; None when the model wears none"""
    import model_wear
    rec = json.load(open(os.path.join(work, 'mh_model.json'), encoding='utf-8'))
    wear = model_wear.worn(rec.get('build') or {})
    if not (wear.get('top') or wear.get('bottom')):
        return None
    p = np.load(os.path.join(work, 'mh_fit.npz'))['posed']; W = np.c_[p[:, 0], p[:, 2], -p[:, 1]]
    lab = np.zeros(len(X), np.uint8); best = np.full(len(X), np.inf)
    for z, k in ((1, 'top'), (2, 'bottom')):
        if wear.get(k):
            hv, hf = model_wear.on(k, wear[k], W); hv = np.asarray(hv, float)
            d = cKDTree(np.r_[hv, hv[np.asarray(hf)].mean(1)]).query(X, distance_upper_bound=COVER)[0]
            on = (d < COVER) & (d < best); lab[on] = z; best[on] = d[on]
    # whole parts: on a grid, each garment closed (a sheet standing a little off the skin left holes) and specks dropped
    lo = X.min(0) - 2 * VOX; ijk = np.floor((X - lo) / VOX).astype(int); dims = ijk.max(0) + 3
    out = np.zeros(len(X), np.uint8)
    for z in (1, 2):
        g = np.zeros(dims, bool); g[tuple(ijk[lab == z].T)] = True
        g = ndi.binary_closing(g, ndi.generate_binary_structure(3, 1), iterations=3)
        out[g[tuple(ijk.T)] & (out == 0)] = z
    return out


EDGE_SHARP = 3.0     # within NEAR of a garment's edge the views' weights are raised to this power: the best view wins


def near_edges(work, X, group, body=0, near=0.02):
    """which texels (all of X) lie within `near` of her model's garment edges, on the body; all False without them.
    There the bake takes the colour of the one view that faces the texel best instead of blending several: blended,
    the edges every photo has a few millimetres apart came out wavy, smeared onto the shoulders and seamed down the
    back. Where the edge lies is still each photo's own (moving the colour to the model's edge, version one of this,
    put skin on the bra and pink on the shoulders: the photos' edges and the model's differ by more than a centimetre
    in places)"""
    out = np.zeros(len(X), bool); sel = np.flatnonzero(group == body)
    try:
        lab = parts(work, X[sel])
    except Exception:
        return out
    if lab is None:
        return out
    P = X[sel]
    for z in (0, 1, 2):
        mine = lab == z
        if mine.any() and not mine.all():
            d = cKDTree(P[~mine][::4]).query(P[mine], distance_upper_bound=near)[0]
            out[sel[np.flatnonzero(mine)[d < near]]] = True
    return out


APART = 8.0          # Lab a, b: a top nearer the skin in colour than this cannot be told from it
GRID = 0.003         # m
PRIOR = 0.12         # how much her model's garments count beside what the photos painted (which counts 0-1)


def clean(work, X, final, group, conf, body=0, log=print):
    """the top's edges as one line, in place. Each texel near the top lies somewhere between the top's colour and the
    skin's (Lab a, b: shading does not count). Neighbours decide together which it is, what the photos saw well counting
    most and her model's top a little; a texel painted otherwise takes the colour of its own side close by. ChatGPT
    avatar_001 Release 0.7: the top torn at the armpit, the collar and the straps jagged, and with the arms down patches
    of half pink, half skin on the shoulders. Returns how many texels changed"""
    import cv2
    sel = np.flatnonzero(group == body)
    try:
        lab = parts(work, X[sel])
    except Exception:
        return 0
    if lab is None or (lab == 1).sum() < 2000:
        return 0
    ytop = X[sel][lab == 1, 1]; sel0, lab0 = sel, lab
    near = (X[sel, 1] > np.percentile(ytop, 1) - 0.02) & (X[sel, 1] < ytop.max() + 0.02) & (np.abs(X[sel, 0]) < np.abs(X[sel][lab == 1, 0]).max() + 0.06)
    sel, lab = sel[near], lab[near]; P = X[sel]; C = final[sel].astype(np.float32); c = np.clip(conf[sel], 0.02, 1).astype(np.float32)
    ab = cv2.cvtColor((np.clip(C, 0, 255) / 255).reshape(-1, 1, 3), cv2.COLOR_BGR2LAB).reshape(-1, 3)[:, 1:]
    g = (P - P.min(0)) / GRID + 8; ijk = np.round(g).astype(int); dims = tuple(ijk.max(0) + 9); at = np.ravel_multi_index(ijk.T, dims); size = int(np.prod(dims))
    grid = lambda v: np.bincount(at, v, size).reshape(dims).astype(np.float32)
    inner = lambda m: ndi.gaussian_filter(grid(m.astype(np.float32)), 4) / np.maximum(ndi.gaussian_filter(grid(np.ones(len(P))), 4), 1e-6)
    deep = inner(lab == 1).ravel()[at]
    top, skin = (deep > 0.98) & (c > 0.6), (deep < 0.02) & (c > 0.6)
    if top.sum() < 500 or skin.sum() < 500:
        return 0
    ct, cs = np.median(ab[top], 0), np.median(ab[skin], 0); d = cs - ct; n = float(np.hypot(*d))
    if n < APART:
        log(f'garment_edges: the top and the skin are {n:.1f} apart in colour: the edges are left as painted'); return 0
    t = np.clip((ab - ct) @ d / n ** 2, 0, 1)                                  # 0 the top, 1 the skin
    read = lambda f: np.concatenate([ndi.map_coordinates(f, q.T, order=1) for q in np.array_split(g, max(1, len(g) // 1_000_000))])
    w = c + PRIOR
    num = ndi.gaussian_filter(grid(c * t + PRIOR * (lab != 1)), 1.8); den = ndi.gaussian_filter(grid(w), 1.8)
    e = read(num) / np.maximum(read(den), 1e-6)
    # under the arm the photos tear the edge into teeth 1-2 cm long (the arm hides it from one photo, the chest from the
    # next): there neighbours twice as far away decide
    pit_ = np.clip((np.abs(P[:, 0]) - 0.075) / 0.02, 0, 1) * np.clip((ytop.max() - 0.07 - P[:, 1]) / 0.02, 0, 1)
    wide = read(ndi.gaussian_filter(grid(c * t + PRIOR * (lab != 1)), 5.0)) / np.maximum(read(ndi.gaussian_filter(grid(w), 5.0)), 1e-6)
    e = e + pit_ * (wide - e); a = np.clip((e - 0.42) / 0.16, 0, 1); a = (a * a * (3 - 2 * a)).astype(np.float32)
    def field(m):                                                                  # the colour of one side, carried over to what is not painted so
        out = np.zeros_like(C); left = np.ones(len(P), np.float32)
        for sg in (2.0, 5.0, 14.0):
            dn = read(ndi.gaussian_filter(grid(m * c), sg)); k = left * np.clip(dn / (1e-3 if sg > 10 else 1e-2), 0, 1)
            for ch in range(3):
                out[:, ch] += k * read(ndi.gaussian_filter(grid(m * c * C[:, ch]), sg)) / np.maximum(dn, 1e-9)
            left = left - k
        return out, 1 - left
    ft, ht = field(t < 0.2); fs, hs = field(t > 0.8)
    off = np.abs(t - a); k = np.clip((off - 0.12) / 0.2, 0, 1) * np.minimum(ht, hs).clip(0, 1)
    # the strip ends softly toward the neck: it took the chin's paler skin for half a garment (tried, 2.66.115)
    k *= np.clip((ytop.max() + 0.02 - P[:, 1]) / 0.015, 0, 1)
    want = a[:, None] * fs + (1 - a[:, None]) * ft
    C = C + k[:, None] * (want - C)
    # the skin in and round the armpit, which no photo of a T-pose sees squarely: patches off the skin around them are
    # brought to it (seen with the arms down)
    lab3 = cv2.cvtColor((np.clip(C, 0, 255) / 255).reshape(-1, 1, 3).astype(np.float32), cv2.COLOR_BGR2LAB).reshape(-1, 3)
    ref = np.median(lab3[skin], 0); dist = np.linalg.norm(lab3 - ref, axis=1)
    good = ((dist < 10) & (a > 0.95)).astype(np.float32); dn = read(ndi.gaussian_filter(grid(good), 10.0))
    smooth = np.stack([read(ndi.gaussian_filter(grid(good * C[:, ch]), 10.0)) for ch in range(3)], 1) / np.maximum(dn, 1e-9)[:, None]
    pit = np.clip((np.abs(P[:, 0]) - 0.09) / 0.02, 0, 1) * np.clip((dist - 7) / 6, 0, 1) * np.clip((a - 0.8) / 0.2, 0, 1) * (dn > 1e-4)
    end = np.abs(X[sel0][lab0 == 1, 0]).max() + 0.06; pit *= np.clip((end - np.abs(P[:, 0])) / 0.03, 0, 1)
    C = C + pit[:, None] * (smooth - C)
    final[sel] = C
    log(f'garment_edges: the top and the skin {n:.1f} apart in colour; {100 * (k > 0.5).mean():.1f}% of the texels round the top put on their side of the edge')
    return int((k > 0.5).sum())
