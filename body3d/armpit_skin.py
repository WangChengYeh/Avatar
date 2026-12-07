"""The skin round the armpits (2.66.149) and over the shoulders. In the T-pose the photos show the armpit's hollow, with its shade and its folds; with the
arms down it faces the front, and the shade is a ring on the skin like a ball joint's (the person, 2026-12-08: 「腋窩不自然」).
That skin takes the colour round it, SOFT wide, and so does the top of the shoulder (2.66.150), where the view from above
leaves grey crumbs (Gemini avatar_001) or an orange patch (ChatGPT avatar_001): it also takes the arm's own colour. The clothes and the rest of the arm stay."""
import numpy as np
from scipy import ndimage as ndi
import skin_tone

VOX, SOFT = 0.003, 0.022   # m: the grid, and the Gaussian's sigma
GUARD = 0.008              # m: so near the top nothing changes
MUCH = 0.85                # how much of it
BARE = (0.18, 0.21)        # m from the middle: from here out nothing but skin, whatever its colour


def even(final, X, top=None, log=print):
    """final (n, 3) BGR 0-255, changed in place; X positions (m, y up, T-pose); top: which texels lie under her model's top"""
    s = skin_tone.smoothstep; k = float(np.ptp(X[:, 1])) / 1.65; done = 0
    for sg in (1, -1):
        x = sg * X[:, 0]; arm = (x > 0.30 * k) & (x < 0.34 * k) & (X[:, 1] > X[:, 1].min() + 1.1 * k)
        if arm.sum() < 50:
            continue
        low = (X[arm, 1].min() + X[arm, 1].max()) / 2 - X[:, 1]; t = x - 0.155 * k       # below the arm's axis, out from the shoulder joint
        w = s(-0.06 * k, -0.02 * k, t) * (1 - s(0.09 * k, 0.15 * k, t)) * s(-0.035 * k, 0.005 * k, low) * (1 - s(0.12 * k, 0.16 * k, low))
        over = s(-0.03 * k, 0.02 * k, t) * (1 - s(0.13 * k, 0.19 * k, t)) * (1 - s(-0.035 * k, 0.005 * k, low)); w = np.maximum(w, over)
        sel = np.flatnonzero((t > -0.13 * k) & (t < 0.21 * k) & (low > -0.10 * k) & (low < 0.22 * k)); P, C = X[sel], final[sel].astype(np.float32)
        skin = np.maximum(skin_tone.skin_weight(C), s(BARE[0] * k, BARE[1] * k, x[sel]) * (low[sel] < 0.04 * k)).astype(np.float32)
        ijk = np.floor((P - P.min(0)) / VOX).astype(int); dims = tuple(ijk.max(0) + 1); at = np.ravel_multi_index(ijk.T, dims); size = int(np.prod(dims))
        sm = lambda v: ndi.gaussian_filter(np.bincount(at, v, size).reshape(dims).astype(np.float32), SOFT * k / VOX, mode='constant').ravel()[at]
        if top is not None and top.any() and (~top[sel] & (skin > 0.5)).any():     # the top as painted: what is nearer its colour than the skin's
            ab = skin_tone.lab_of(C)[:, 1:]; ct = np.median(skin_tone.lab_of(final[top])[:, 1:], 0); cs = np.median(ab[~top[sel] & (skin > 0.5)], 0); d = cs - ct
            if np.hypot(*d) > 4:
                cloth = ((ab - ct) @ d / (d @ d) < 0.5) & (x[sel] < BARE[1] * k); grid = np.ones(dims, bool); grid.ravel()[at[cloth]] = False
                if cloth.any():
                    skin = skin * s(0.002 * k, GUARD * k, ndi.distance_transform_edt(grid).ravel()[at] * VOX).astype(np.float32)
        n = np.bincount(at, skin, size)[at]; per = skin / np.maximum(n, 1e-6)      # each voxel counts once
        den = sm(per); a = (MUCH * w[sel] * skin * (den > 1e-5))[:, None]
        new = np.stack([sm(per * C[:, j]) for j in range(3)], 1) / np.maximum(den, 1e-5)[:, None]
        own = np.median(skin_tone.lab_of(final[arm])[:, 1:], 0); lab = skin_tone.lab_of(new.astype(np.float32))
        lab[:, 1:] += (0.75 * over[sel])[:, None] * (own - lab[:, 1:]); new = np.where(over[sel][:, None] > 0.01, skin_tone.bgr_of(lab), new)
        final[sel] = (1 - a) * C + a * new; done += int((a > 0.1).sum())
    log('腋窩：皮膚抹勻，%d 個貼圖點' % done)
    return done
