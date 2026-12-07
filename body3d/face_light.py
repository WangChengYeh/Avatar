"""The light on the face (2.66.121). Each side of the face is painted from its own close-ups, which the image tool may
light differently: on Gemini avatar_001 her right cheek came out grey and dark beside her left. A face under even light
is as light on one side as on the other: the broad tone (Lab, over FAR) of the skin is compared with the one mirrored,
and both sides go to a tone between them, nearer the lighter side's. Detail finer than FAR (features, pores) stays."""
import numpy as np
import skin_tone

CELL = 0.006           # m: the tone is kept in cells this large
FAR = 0.016            # m: what is broader than this is light, what is finer is the face
TO_LIGHT = 0.7         # where both sides go: 0.5 the middle, 1 the lighter side's tone
MOST = (22.0, 8.0, 8.0)     # L, a, b: no texel is changed by more
KEEP = (1.5, 0.7, 0.7)      # a difference this small stays


def _tone(P, c, at, r):
    """the mean of c (points P) round each of `at` (a Gaussian of r), and how many points said so"""
    from scipy.spatial import cKDTree
    d, i = cKDTree(P).query(at, k=min(48, len(P)), distance_upper_bound=2.5 * r)
    hit = np.isfinite(d); w = np.where(hit, np.exp(-0.5 * (np.where(hit, d, 0) / r) ** 2), 0); i = np.where(hit, i, 0)
    s = w.sum(1)
    return (c[i] * w[..., None]).sum(1) / np.maximum(s, 1e-9)[:, None], s


def even(final, X, chin, top=None, log=print):
    """final (n, 3) BGR 0-255, changed in place; X positions (m, y up, x = 0 her middle); chin the height of the chin"""
    from scipy.spatial import cKDTree
    k = float(np.ptp(X[:, 1])) / 1.65; y = X[:, 1] - chin
    high = (top - chin) if top is not None else 0.20 * k
    ramp = skin_tone.smoothstep(-0.05 * k, -0.015 * k, y) * (1 - skin_tone.smoothstep(high - 0.02 * k, high, y))
    ramp = ramp * (np.abs(X[:, 0]) < 0.12 * k)
    sel = np.flatnonzero(ramp > 0)
    if len(sel) < 1000:
        return None
    w = skin_tone.skin_weight(final[sel]).astype(np.float32); ok = w > 0.5
    if ok.sum() < 1000:
        return None
    P, c = X[sel], skin_tone.lab_of(final[sel])
    key = np.floor(P / CELL).astype(np.int64); key = (key[:, 0] + 4096) * 10**8 + (key[:, 1] + 4096) * 10**4 + key[:, 2] + 4096
    u, inv = np.unique(key[ok], return_inverse=True); n = np.bincount(inv)
    mean = lambda a: np.stack([np.bincount(inv, a[ok][:, j]) / n for j in range(3)], 1)
    big = n >= 4; Pc, Cc = mean(P)[big], mean(c)[big]
    if len(Pc) < 60:
        return None
    r = FAR * k; mirror = Pc * [-1, 1, 1]
    own, s0 = _tone(Pc, Cc, Pc, r); other, s1 = _tone(Pc, Cc, mirror, r)
    have = np.minimum(1.0, s1 / np.maximum(s0, 1e-9)) * (s1 > 0.5)
    share = np.where((own[:, :1] >= other[:, :1]), 1 - TO_LIGHT, TO_LIGHT)     # the darker side goes further
    side = skin_tone.smoothstep(0.0, 0.03 * k, np.abs(Pc[:, 0]))[:, None]      # both sides meet in the middle
    d = other - own; d = np.sign(d) * np.maximum(np.abs(d) - KEEP, 0)
    fix = np.clip((share * side + 0.5 * (1 - side)) * d * have[:, None], -np.array(MOST), MOST)
    fix, _ = _tone(Pc, fix, Pc, r / 2)                   # no step between cells
    dd, i = cKDTree(Pc).query(P, k=min(8, len(Pc))); wi = np.exp(-0.5 * (dd / CELL) ** 2) + 1e-12
    g = (fix[i] * wi[..., None]).sum(1) / wi.sum(1, keepdims=True)
    g *= (ramp[sel] * w * (dd[:, 0] < 2 * CELL))[:, None]
    final[sel] = skin_tone.bgr_of(c + g)
    log('臉：左右兩邊的明暗調成一樣，亮度最多改 %.0f' % np.abs(g[:, 0]).max())
    return g
