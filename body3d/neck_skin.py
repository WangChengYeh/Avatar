"""The skin under the jaw (2.66.133). Where the close-ups look past the jaw at the throat, each stops at a slightly
different, ragged line: rows of short dashes below the jaw (ChatGPT, Gemini avatar_001). That skin has no detail of its
own finer than 1 cm, so it takes the colour round it. The face, the hair and the clothes stay."""
import numpy as np
from scipy import ndimage as ndi
import skin_tone

VOX, SOFT = 0.002, 0.005   # m: the grid, and the Gaussian's sigma
GUARD = 0.012              # m: so near the top nothing changes; further off fully
LOW, HIGH = -0.06, 0.04    # m from the chin: the band


def even(final, X, N, chin, top=None, log=print):
    """final (n, 3) BGR 0-255, changed in place; X, N positions and normals; chin: the height of the chin;
    top: which texels lie under her model's top, None when not known"""
    s = skin_tone.smoothstep; k = float(np.ptp(X[:, 1])) / 1.65; y = (X[:, 1] - chin) / k
    near = (np.abs(X[:, 0]) < 0.09 * k) & (np.abs(y) < 0.10)
    front = near & (np.abs(y) < 0.01) & (np.abs(X[:, 0]) < 0.03 * k)
    if front.sum() < 20:
        return 0
    zc = float(X[front, 2].max())
    w = s(LOW, LOW + 0.02, y) * (1 - s(HIGH - 0.02, HIGH, y)) * near
    face = s(-0.012, 0.004, y) * np.maximum(s(0.0, 0.35, N[:, 1] + 0.35), s(zc - 0.05 * k, zc - 0.03 * k, X[:, 2]))   # above the jaw's edge
    w = w * (1 - face)
    sel = np.flatnonzero(near & (y > LOW - 0.02) & (y < HIGH + 0.02)); P, C = X[sel], final[sel].astype(np.float32)
    skin = skin_tone.skin_weight(C).astype(np.float32)
    ijk = np.floor((P - P.min(0)) / VOX).astype(int); dims = tuple(ijk.max(0) + 1); at = np.ravel_multi_index(ijk.T, dims); size = int(np.prod(dims))
    sm = lambda v: ndi.gaussian_filter(np.bincount(at, v, size).reshape(dims).astype(np.float32), SOFT * k / VOX, mode='constant').ravel()[at]
    if top is not None and top.any() and (~top[sel] & (skin > 0.5)).any():     # the top as painted: what is nearer its colour than the skin's
        ab = skin_tone.lab_of(C)[:, 1:]; ct = np.median(skin_tone.lab_of(final[top])[:, 1:], 0); cs = np.median(ab[~top[sel] & (skin > 0.5)], 0); d = cs - ct
        if np.hypot(*d) > 4:
            cloth = (top[sel] | ((ab - ct) @ d / (d @ d) < 0.5)) & (P[:, 1] < chin - 0.01 * k)
            grid = np.ones(dims, bool); grid.ravel()[at[cloth]] = False
            far = ndi.distance_transform_edt(grid).ravel()[at] * VOX if cloth.any() else np.full(len(P), 1.0)
            skin = skin * s(0.002 * k, GUARD * k, far).astype(np.float32)
    n = np.bincount(at, skin, size)[at]; per = skin / np.maximum(n, 1e-6)       # each voxel counts once
    den = sm(per); a = (w[sel] * skin * (den > 1e-3))[:, None]
    new = np.stack([sm(per * C[:, j]) for j in range(3)], 1) / np.maximum(den, 1e-3)[:, None]
    final[sel] = (1 - a) * C + a * new
    log('下巴底下：皮膚抹勻，%d 個貼圖點' % int((a > 0.1).sum()))
    return int((a > 0.1).sum())
