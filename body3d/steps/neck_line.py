"""the outline of the neck across the cut, where the body's neck meets the head's: one even curve (2.66.130)"""
import numpy as np

LOW, HIGH = -0.016, 0.026        # m below and above the cut the curve is read from
FRONT = (0.5, 0.0)               # how far to the side (cosine from the front): the throat and the jaw are left
WIDE = 0.080                     # m from the neck's middle: further out are the jaw and the shoulders


def even(P, cut, centre):
    """points P (x, depth with the front negative, height; the Blender frame) with the sides and the back of the neck
    within LOW..HIGH of the cut on one cubic from the body to the head at each angle. The two meshes meet at the cut with
    5 mm as wide as the cut above a body that flares: a small step in the outline on both sides of the neck
    (Gemini avatar_001 Release 0.11), which smoothing vertex by vertex keeps"""
    P = np.asarray(P, float); out = P.copy()
    q = P[:, :2] - centre; r = np.hypot(q[:, 0], q[:, 1]); h = P[:, 2] - cut; a = np.arctan2(q[:, 1], q[:, 0])
    at = np.flatnonzero((h > LOW) & (h < HIGH) & (r < WIDE) & (r > 0.02))
    ramp = lambda v: np.clip(v, 0, 1)
    for i in at:
        ahead = -q[i, 1] / r[i]
        w = ramp((FRONT[0] - ahead) / (FRONT[0] - FRONT[1])) * ramp((h[i] - LOW) / 0.008) * ramp((HIGH - h[i]) / 0.010)
        if w <= 0:
            continue
        d = np.abs((a[at] - a[i] + np.pi) % (2 * np.pi) - np.pi); near = at[d < 0.22]
        if len(near) < 12 or np.ptp(h[near]) < 0.6 * (HIGH - LOW):
            continue
        # each height counts the same, however many vertices the finer mesh has there
        b = np.floor((h[near] - LOW) / 0.004).astype(int); n = np.bincount(b, minlength=12)
        u = h[near] / HIGH; W = np.sqrt(1.0 / n[b]); A = np.stack([np.ones(len(u)), u, u ** 2, u ** 3], 1)
        k = np.linalg.lstsq(A * W[:, None], r[near] * W, rcond=None)[0]; t = h[i] / HIGH
        new = r[i] + w * float(np.clip(k @ [1, t, t * t, t ** 3] - r[i], -0.004, 0.004))
        out[i, :2] = centre + q[i] * new / r[i]
    return out
