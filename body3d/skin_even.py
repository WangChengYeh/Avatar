"""One skin from head to foot (2.66.151). The close-ups and the full-body photos drew her skin in different colours: an
orange nape under a pink face (ChatGPT avatar_001 1.3), a pale face on a warmer body and a dark throat (Gemini
avatar_001 1.0). Nothing is redrawn: the slow changes of colour over the skin are brought to one tone. What is finer
than WIDE (the features, folds, knuckles) stays; light and dark over the body half; the face moves as one piece, so its
own light stays as drawn."""
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
import skin_tone

VOX, WIDE = 0.006, 0.025    # m: the grid; the Gaussian's sigma
COLOUR, LIGHT = 0.85, 0.5   # how much of the slow change of colour (Lab a, b) and of lightness goes
FACE = 0.85                 # the face is what is looked at: halfway, it came out yellower and darker than its close-ups (ChatGPT avatar_001 Release 1.6)
MOST = (9.0, 9.0)           # Lab: at most this much lightness, colour


def even(final, X, chin, target=None, top=None, ear_z=None, hair=None, log=print):
    """final (n, 3) BGR 0-255 changed in place; X positions (feet at 0, y up, z front); chin: its height; target: the
    look's skin (the lock's "skin"), or a tone FACE of the way from her neck and chest to her face"""
    s = skin_tone.smoothstep; k = float(np.ptp(X[:, 1])) / 1.65; ear_z = -0.03 * k if ear_z is None else ear_z
    w = skin_tone.skin_weight(final).astype(np.float32)
    if top is not None and top.any():
        low = (1 - s(chin - 0.03, chin, X[:, 1])).astype(np.float32); t = skin_tone.against_top(final, X, top, low)
        if t is not None:
            w = np.where(low > 0, np.minimum(w, t), w)
    # the light on the hair has the skin's colour too: what lies under the model's hair is not skin, and neighbours decide together
    V = skin_tone.VOX; g = np.floor((X - X.min(0)) / V).astype(int)
    up = np.flatnonzero(X[:, 1] > chin - 0.07 * k); u = g[up] - g[up].min(0) + 2; dims = tuple(u.max(0) + 3); at = np.ravel_multi_index(u.T, dims); size = int(np.prod(dims))
    bl = lambda v: ndi.gaussian_filter(np.bincount(at, v, size).reshape(dims).astype(np.float32), 2.0).ravel()[at]
    w[up] = np.minimum(1.0, s(0.35, 0.75, bl(w[up]) / np.maximum(bl(np.ones(len(up))), 1e-6))) * np.where(skin_tone.skin_weight(final[up]) > 0, 1, 0.6)
    if hair is not None and len(hair):
        d = cKDTree(hair).query(X[up], distance_upper_bound=0.02)[0]; w[up] *= s(0.005, 0.012, np.minimum(d, 0.02))
    face = (s(chin - 0.012 * k, chin + 0.006 * k, X[:, 1]) * s(ear_z - 0.02 * k, ear_z + 0.005 * k, X[:, 2])).astype(np.float32)
    sel = np.flatnonzero(w > 0.02)
    if len(sel) < 5000:
        return None
    lab = np.concatenate([skin_tone.lab_of(c) for c in np.array_split(final[sel], max(1, len(sel) // 1_000_000))]).astype(np.float32)
    ws, fs, P = w[sel], face[sel], X[sel]
    sure = ws > 0.6; on = sure & (fs > 0.9); chest = sure & (fs < 0.1) & (P[:, 2] > 0) & (P[:, 1] > chin - 0.16 * k) & (np.abs(P[:, 0]) < 0.12 * k)
    if on.sum() < 1000 or chest.sum() < 1000:
        return None
    F, B = np.median(lab[on], 0), np.median(lab[chest], 0)
    T = np.array([target[c] for c in 'Lab']) if target else FACE * F + (1 - FACE) * B
    g = np.floor((P - P.min(0)) / VOX).astype(int) + 2; dims = tuple(g.max(0) + 3); at = np.ravel_multi_index(g.T, dims); size = int(np.prod(dims))
    wb = ws * (1 - fs); blur = lambda v: ndi.gaussian_filter(np.bincount(at, v, size).reshape(dims).astype(np.float32), WIDE * k / VOX, mode='constant', truncate=3).ravel()
    den = blur(wb)[at]; shift = np.zeros_like(lab)
    for j in range(3):
        near = np.where(den > 1e-3, blur(wb * lab[:, j])[at] / np.maximum(den, 1e-3), B[j])
        d = (T[j] - near) * (LIGHT if j == 0 else COLOUR)
        if j == 0:                                                           # what the median of the body is off goes whole
            d += (1 - LIGHT) * np.clip(T[0] - B[0], -6, 6)
        m = MOST[0 if j == 0 else 1]; shift[:, j] = (1 - fs) * np.clip(d, -m, m) + fs * np.clip(T[j] - F[j], -m, m)
    lab += shift * ws[:, None]; lab[:, 0] = np.clip(lab[:, 0], 0, 98)
    new = np.concatenate([skin_tone.bgr_of(c) for c in np.array_split(lab, max(1, len(lab) // 1_000_000))]); final[sel] = new
    log('膚色：臉 L* %.1f a %.1f b %.1f、胸前 L* %.1f a %.1f b %.1f → 都調成 L* %.1f a %.1f b %.1f' % (*F, *B, *T))
    return dict(face=F.tolist(), chest=B.tolist(), target=T.tolist())
