"""The light on the arms (2.66.117). In the T-pose the top of the arms is painted by the view from above and the photos
from 30 degrees up, which the image tool may light from above: on Gemini avatar_001 the top of the left forearm came out
33 of 255 brighter than its front and back, a pale band down the outside of the arm once it is lowered. Along each arm
and round it the skin's lightness is set against the front and the back: up to KEEP of the difference stays (a natural
shade), the rest is taken out. An arm that is even already (ChatGPT avatar_001) keeps its colours."""
import numpy as np
import skin_tone

KEEP = 0.05            # ln: 5 %, about 9 of 255
MOST = 0.25            # ln: nothing is changed by more
STEP = 0.03            # m along the arm
TURNS = 24             # sectors round the arm
FROM = (0.15, 0.19)    # m from the middle, for 1.65 m: from here out (the straps and the shoulder stay)
TO = (0.60, 0.66)      # to the wrist
BARE = (0.20, 0.25)    # m: from here out all of it is skin (the tops have no sleeves)
COLOUR = 0.6           # how far the skin's colour (a, b) goes to the arm's own (grey or pale bands)


def even(final, X, N, skin=None, log=print):
    """final (n, 3) BGR 0-255, changed in place; X positions (m, y up), N normals"""
    k = float(np.ptp(X[:, 1])) / 1.65; y = X[:, 1] - X[:, 1].min(); ax = np.abs(X[:, 0])
    ramp = (skin_tone.smoothstep(FROM[0] * k, FROM[1] * k, ax) * (1 - skin_tone.smoothstep(TO[0] * k, TO[1] * k, ax))).astype(np.float32)
    ramp[y < 1.15 * k] = 0                             # in the T-pose the arms are up here; the hips are not
    sel = np.flatnonzero(ramp > 0)
    if len(sel) < 1000:
        return None
    # past the shoulder there is nothing but skin: a pale or grey texel there is skin the photos lit, and counts as well
    w = np.maximum(skin_tone.skin_weight(final[sel]), skin_tone.smoothstep(BARE[0] * k, BARE[1] * k, ax[sel])).astype(np.float32); ok = w > 0.5
    lum = np.log(np.maximum(final[sel] @ np.array([0.114, 0.587, 0.299], np.float32), 8.0))
    turn = np.arctan2(N[sel, 1], N[sel, 2])            # 0 the front, pi/2 up, pi the back
    sec = (np.floor((turn / (2 * np.pi) + 0.5 / TURNS) * TURNS).astype(int)) % TURNS
    big = 0.0
    for sg in (1, -1):
        s = np.flatnonzero(X[sel, 0] * sg > 0)
        b = ((ax[sel[s]] - FROM[0] * k) / STEP).astype(int); nb = int(b.max()) + 1 if len(s) else 0
        if nb < 4:
            continue
        M = np.full((nb, TURNS), np.nan); cell = b * TURNS + sec[s]; good = ok[s]
        o = np.argsort(cell[good], kind='stable'); c_, l_ = cell[good][o], lum[s][good][o]
        at = np.flatnonzero(np.r_[True, c_[1:] != c_[:-1]]); end = np.r_[at[1:], len(c_)]
        for p, q in zip(at, end):
            if q - p >= 40:
                M[c_[p] // TURNS, c_[p] % TURNS] = np.median(l_[p:q])
        e = TURNS // 8                                 # 45 degrees to either side of the front and of the back
        fb = [j % TURNS for j in range(-e + 1, e)] + [(TURNS // 2 + j) % TURNS for j in range(-e + 1, e)]
        with np.errstate(all='ignore'):
            d = M - np.nanmean(M[:, fb], 1, keepdims=True)
        have = np.isfinite(d); d = np.where(have, d, 0.0)
        for pad, axis in ((1, 1), (1, 1), (1, 0), (1, 0)):      # smooth round the arm and along it
            f = lambda a: (np.roll(a, 1, 1) + 2 * a + np.roll(a, -1, 1)) if axis else (np.r_[a[:1], a[:-1]] + 2 * a + np.r_[a[1:], a[-1:]])
            num, den = f(d * have), f(have.astype(float)); d = np.where(den > 0, num / np.maximum(den, 1e-9), 0); have = den > 0
        fix = -np.clip(np.sign(d) * np.maximum(np.abs(d) - KEEP, 0), -MOST, MOST); big = max(big, float(np.abs(fix).max()))
        u = np.clip((ax[sel[s]] - FROM[0] * k) / STEP - 0.5, 0, nb - 1); i0 = np.floor(u).astype(int); i1 = np.minimum(i0 + 1, nb - 1); fu = u - i0
        v = (turn[s] / (2 * np.pi) * TURNS) % TURNS; j0 = np.floor(v).astype(int) % TURNS; j1 = (j0 + 1) % TURNS; fv = v - np.floor(v)
        g = (1 - fu) * ((1 - fv) * fix[i0, j0] + fv * fix[i0, j1]) + fu * ((1 - fv) * fix[i1, j0] + fv * fix[i1, j1])
        final[sel[s]] *= np.exp(g * ramp[sel[s]] * w[s])[:, None].astype(final.dtype)
        c = skin_tone.lab_of(final[sel[s]]); mid = np.median(c[good][:, 1:], 0) if good.any() else None
        if mid is not None:
            c[:, 1:] += (COLOUR * ramp[sel[s]] * w[s] * skin_tone.smoothstep(BARE[0] * k, BARE[1] * k, ax[sel[s]]))[:, None] * (mid - c[:, 1:])
            final[sel[s]] = skin_tone.bgr_of(c)
    log('手臂：上下面的亮度照前後面調，最多 %.0f%%' % (100 * (np.exp(big) - 1)))
    return big
