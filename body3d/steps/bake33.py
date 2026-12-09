"""Bake body + head textures from all 33 views (orthographic cameras in cams33.json).
weight = (n . view)^P  x  visibility (z-buffer per view)  x  distance from the photo silhouette edge  x  view weight
Head close-ups dominate on the head (highest resolution); the frontal one alone paints the features, its share falling
smoothly to nothing at the face outline (facemask.py). Unseen texels are filled by diffusion over the surface.
Memory: the two 4K textures have ~14–17 M texels; per-texel arrays are float32 and every per-view pass runs in
chunks of CHUNK texels (peak footprint was 8.6 GB before, killed on 9.7 GiB machines)."""
import json, os, sys
import cv2, numpy as np
from scipy.ndimage import distance_transform_edt

D = sys.argv[1]
SRC = sys.argv[2]
S_BODY = S_HEAD = int(os.environ.get('BODY3D_TEX', 4096))
CHUNK = 2_000_000
cams = json.load(open(os.path.join(D, 'cams33.json')))
M = np.load(os.path.join(D, 'uvmesh.npz'))
pos, nrm, tri, uv, grp = M['pos'], M['nrm'], M['tri'], M['uv'], M['grp']

# ---------- rasterise triangle ids into UV space
SIZES = {0: S_BODY, 1: S_HEAD}
JJ, II, T, G = [], [], [], []
for g, Sg in SIZES.items():
    ids = np.full((Sg, Sg), -1, np.int32)
    pts = np.round(np.stack([uv[..., 0] * Sg, (1 - uv[..., 1]) * Sg], -1) * 16 - 8).astype(np.int32)
    for i in np.nonzero(grp == g)[0]:
        cv2.fillConvexPoly(ids, pts[i], int(i), lineType=cv2.LINE_8, shift=4)
    j_, i_ = np.nonzero(ids >= 0)
    JJ.append(j_); II.append(i_); T.append(ids[j_, i_]); G.append(np.full(len(j_), g))
jj, ii, t, tg = (np.concatenate(JJ).astype(np.int32), np.concatenate(II).astype(np.int32),
                 np.concatenate(T).astype(np.int32), np.concatenate(G).astype(np.int8))
del JJ, II, T, G, ids
NT = len(t)
X = np.empty((NT, 3), np.float32); N = np.empty((NT, 3), np.float32)
for a0 in range(0, NT, CHUNK):                       # barycentric position / normal of every texel, in chunks
    sl = slice(a0, a0 + CHUNK); t_ = t[sl]
    Spx = np.where(tg[sl] == 0, SIZES[0], SIZES[1])
    p = np.c_[(ii[sl] + 0.5) / Spx, 1 - (jj[sl] + 0.5) / Spx]
    a, b, c = uv[t_, 0], uv[t_, 1], uv[t_, 2]
    v0, v1, v2 = b - a, c - a, p - a
    d00 = (v0 * v0).sum(1); d01 = (v0 * v1).sum(1); d11 = (v1 * v1).sum(1); d20 = (v2 * v0).sum(1); d21 = (v2 * v1).sum(1)
    den = d00 * d11 - d01 ** 2; den[np.abs(den) < 1e-20] = 1e-20
    w1 = (d11 * d20 - d01 * d21) / den; w2 = (d00 * d21 - d01 * d20) / den
    bc = np.clip(np.c_[1 - w1 - w2, w1, w2], 0, 1); bc /= bc.sum(1, keepdims=True)
    X[sl] = (pos[tri[t_]] * bc[..., None]).sum(1)
    n_ = (nrm[tri[t_]] * bc[..., None]).sum(1); N[sl] = n_ / (np.linalg.norm(n_, axis=1, keepdims=True) + 1e-9)
del p, a, b, c, v0, v1, v2, d00, d01, d11, d20, d21, den, w1, w2, bc, n_
print('texels', NT, flush=True)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import garment_edges
NEAR = garment_edges.near_edges(D, X, tg)          # near her model's garment edges the best view wins (2.66.29)
print('texels near a garment edge', int(NEAR.sum()), flush=True)


def voxel_smooth(X, vals, vs):
    o = X.min(0) - vs
    g_ = np.floor((X - o) / vs).astype(np.int64); dims = g_.max(0) + 2
    key = (g_[:, 0] * dims[1] + g_[:, 1]) * dims[2] + g_[:, 2]
    uk, inv = np.unique(key, return_inverse=True)
    cnt = np.bincount(inv, minlength=len(uk))
    mean = np.stack([np.bincount(inv, vals[:, k], len(uk)) for k in range(vals.shape[1])], -1) / cnt[:, None]
    del key, inv
    out = np.zeros(vals.shape, np.float32)
    for a0 in range(0, len(X), CHUNK):
        sl = slice(a0, a0 + CHUNK)
        f = (X[sl] - o) / vs - 0.5; f0 = np.floor(f).astype(np.int64); fr = f - f0
        acc_ = np.zeros((len(f), vals.shape[1])); wt = np.zeros(len(f))
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    q = f0 + [dx, dy, dz]
                    k2 = (q[:, 0] * dims[1] + q[:, 1]) * dims[2] + q[:, 2]
                    j = np.clip(np.searchsorted(uk, k2), 0, len(uk) - 1); hit = uk[j] == k2
                    w_ = np.abs((1 - dx) - fr[:, 0]) * np.abs((1 - dy) - fr[:, 1]) * np.abs((1 - dz) - fr[:, 2]) * hit
                    acc_ += w_[:, None] * mean[j]; wt += w_
        out[sl] = acc_ / np.maximum(wt, 1e-9)[:, None]
    return out


Ns = voxel_smooth(X, N, 0.012); Ns /= np.linalg.norm(Ns, axis=1, keepdims=True) + 1e-9
del N


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import camera      # orthographic or perspective (c['D']) projection shared by all steps
import facemask    # the part of the face the frontal close-up owns
import whopaints   # the tilted rings only fill in; an end-on photo does not paint around the arm


def remap(img, col, row):
    n = len(col)
    if n == 0:
        return np.zeros((0,) + img.shape[2:], np.float32)
    w_ = 4096; h_ = (n + w_ - 1) // w_
    mx = np.zeros(h_ * w_, np.float32); my = np.zeros(h_ * w_, np.float32)
    mx[:n] = col; my[:n] = row
    out = cv2.remap(img, mx.reshape(h_, w_), my.reshape(h_, w_), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return out.reshape(h_ * w_, -1)[:n].squeeze()


def load_view(n):
    alike = os.path.join(D, 'matched', n + '.png')         # its light as facematch.py brought it to the others'
    im = cv2.imread(alike if os.path.isfile(alike) else os.path.join(SRC, n + '.jpg'))
    m = (cv2.imread(os.path.join(D, f'mask_{n}.png'), 0) > 0).astype(np.uint8)
    H_, W_ = m.shape
    if n == 'top':
        # AI smudges in the top view: light, colourless pixels attached to the body are not skin / hair / clothes
        lab_ = cv2.cvtColor(im, cv2.COLOR_BGR2LAB).astype(np.float32)
        chroma = np.hypot(lab_[..., 1] - 128, lab_[..., 2] - 128)
        smudge = ((chroma < 9) & (lab_[..., 0] > 165)).astype(np.uint8)
        k5 = 2 * int(round(2 * W_ / 2048.0)) + 1          # 5 px on a 2048 px photo (the photos are 1024 or 2048)
        smudge = cv2.morphologyEx(smudge, cv2.MORPH_OPEN, np.ones((k5, k5), np.uint8))
        print('top view smudge pixels removed:', int((smudge & m).sum()))
        m = m & (1 - smudge)
    if cams[n]['kind'] == 'head':
        m = facemask.solid(m, im, cams[n]['s'])        # earrings and wisps give no colour and count as outside
    k5 = 2 * int(round(2 * W_ / 2048.0)) + 1
    m2 = cv2.erode(m, np.ones((k5, k5), np.uint8))
    _, lb = cv2.distanceTransformWithLabels(1 - m2, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    zy, zx = np.nonzero(m2 == 1); lut = np.zeros(lb.max() + 1, np.int64); lut[lb[zy, zx]] = zy * W_ + zx
    bled = im.reshape(-1, 3)[lut[lb]].reshape(im.shape).astype(np.float32)
    mb = m.copy(); mb[0, :] = mb[-1, :] = mb[:, 0] = mb[:, -1] = 0      # image border counts as an edge too
    ed = distance_transform_edt(mb).astype(np.float32)
    return bled, ed, m


VW = {'main': 6.0, 'el30': 1.0, 'low20': 1.0, 'top': 0.5, 'head': 1.0}   # main ring is the best-aligned: it wins where it sees
HEAD_PRI = {'head_000deg': 6.0, 'head_180deg': 3.0}                       # front and back close-ups win where they see
CHEST = 0.66                 # of the height: from here up the level photo's own arm lies in front of the trunk
TRUNK = (0.47, 0.88)         # of the height, from the floor: hips to shoulders, which a photo that looks along the arms does not paint
BETWEEN_X = (0.030, 0.045)   # of the height, from the middle of the body: what faces the other leg within this is between the legs
BETWEEN_Y = (0.44, 0.47)     # of the height, from the floor: below the crotch
GLANCE = (0.20, 0.40)       # the cosine to the best photo below which a texel is filled in from around it, and from which it is its own
TOP_FROM = (0.22, 0.30)     # metres from the middle of the body: the view from above paints from here outward
PW = 12.0                    # sharp: the most frontal view dominates (blending misaligned AI views ghosts)


def smoothstep(lo, hi, values):
    f = np.clip((values - lo) / (hi - lo), 0, 1)
    return f * f * (3 - 2 * f)


EAR_OWN = 50.0               # the side close-up on the ears: no second ear beside it from the diagonals


def shoulder_front_weight(points, normal_z):
    lateral, height = np.abs(points[:, 0]), points[:, 1]
    return (smoothstep(0.065, 0.11, lateral) *
            (1 - smoothstep(0.27, 0.37, lateral)) *
            smoothstep(1.13, 1.22, height) *
            (1 - smoothstep(1.34, 1.41, height)) *
            smoothstep(0.12, 0.62, normal_z))
# ---------- colour match: every non-main view is scaled per channel to agree with the main ring where both
# see the surface well (the top / elevated / low shots are lit a little differently)
rng = np.random.default_rng(0)
sub = rng.choice(len(X), min(400000, len(X)), replace=False)
Xs, Ns_s = X[sub], Ns[sub]


def view_samples(n, c):
    col, row = camera.project(Xs, c)
    img, ed, m = load_view(n)
    H_, W_ = m.shape
    inb = (col >= 1) & (col < W_ - 2) & (row >= 1) & (row < H_ - 2)
    w = np.clip(np.einsum('ij,ij->i', Ns_s, camera.toward(Xs, c)), 0, 1) ** 2 * inb * (remap(ed, col, row) > 8)
    return w, remap(img, col, row)


# 0. how far each side close-up is turned (2.66.110; the person, 2026-12-07, on Gemini Release 0.9: the eyebrow and the
#     eye of the 270 deg close-up stood on the temple, seen from 270 and from 315). The image tool draws a side close-up
#     turned a few degrees from its camera; model_face.py found 090 at -6 and 270 at +6 for both executors' photos, and
#     painted from its camera the 270 photo put its eye 1-2 cm behind the model's. Each close-up but the frontal one is
#     painted from its camera the 270 photo put its eye 1-2 cm behind the model's. The two side close-ups are each
#     turned (up to 8 deg; BAKE_TURN_MAX=0 turns nothing) to where what they see agrees best with the frontal close-up
#     (the brows, the eyes, the lips: the detail left after the light is smoothed away)
TURN_SEARCH = float(os.environ.get('BAKE_TURN_MAX', 8)); TURN_DETAIL = float(os.environ.get('BAKE_TURN_DETAIL', 0.012))
if TURN_SEARCH > 0 and 'head_000deg' in cams:
    _hc = Xs[Xs[:, 1] > np.percentile(X[:, 1], 93)].mean(0)[None]
    _hd = Xs[:, 1] > 1.45
    def _detail(l):                                   # what is left after the light: the brows, the eyes, the lips
        out = np.zeros_like(l); out[_hd] = l[_hd] - voxel_smooth(Xs[_hd], l[_hd, None].astype(np.float32), TURN_DETAIL)[:, 0]; return out
    _wf, _vf = view_samples('head_000deg', cams['head_000deg']); _lf = _detail(_vf @ np.array([0.114, 0.587, 0.299]))
    for n in [n for n, c in cams.items() if c['kind'] == 'head' and n in ('head_090deg', 'head_270deg')]:
        c0 = cams[n]; best = None; curve = []; w0 = None
        for d in np.arange(-TURN_SEARCH, TURN_SEARCH + 0.01, 1.0):
            c2 = dict(c0, phi=c0['phi'] + float(d)); c2['cu'] = c0['cu'] + float(camera.project(_hc, c0)[0][0] - camera.project(_hc, c2)[0][0])
            ws, vs = view_samples(n, c2); ls = _detail(vs @ np.array([0.114, 0.587, 0.299]))
            if d == -TURN_SEARCH or w0 is None:
                w0 = np.minimum(_wf, view_samples(n, c0)[0]) * _hd      # the same surface for every turn: what both see from the cameras as they are
            w = w0 * (ws > 0)
            if w.sum() < 50:
                continue
            a_ = _lf - np.average(_lf, weights=w); b_ = ls - np.average(ls, weights=w)
            ncc = float(np.average(a_ * b_, weights=w) / np.sqrt(np.average(a_ ** 2, weights=w) * np.average(b_ ** 2, weights=w) + 1e-9))
            curve.append(f'{d:+.0f}:{ncc:.3f}')
            if best is None or ncc > best[0]:
                best = (ncc, float(d), c2)
        if best is not None and best[1] != 0:
            cams[n] = best[2]
        print(f'{n} turned {best[1] if best else 0:+.0f} deg (agreement with the frontal close-up {" ".join(curve)})', flush=True)
    if os.environ.get('BAKE_TURN_ONLY'):
        sys.exit(0)

# 1. the level ring among itself (2.45.0; the user, 2026-12-02: brightness is for the program to set, and the marks on
#    the face may well be one photo's cast against the next). Each pair of level photos that sees the same surface
#    says how much brighter one is; one factor per photo is solved from all the pairs, the front photo staying as it
#    is (it is the one the person released). An image tool redraws a photo to the right shape and 20 / 255 too bright
#    or too dark (Gemini avatar_001 v098, v101); where two photos meet on the surface that is a seam
#    2.46.0 (the user, 2026-12-02: "所以現況要整個重跑還是用程式修正？" - the program): one factor per photo does not
#    undo a light that stands beside the camera. The image tool drew every level photo of Gemini avatar_001 with its
#    right 9-14% brighter (the model picture it drew on was lit from the camera's upper right), so the surface two
#    neighbouring photos share is 13 / 255 brighter in the first, all the way round, whatever the factors. What turns
#    toward the camera's right is brighter: the photo's brightness is exp(a + s * (normal . camera right)) times the
#    surface's own. a and s are solved for all photos at once from every surface two of them see; the front photo's a
#    is 0 (it is the one the person released), its s is solved like the others'
GAIN, SIDE = {}, {}
BALANCE = (0.8, 1.25)        # a photo further off than this is not balanced further: the check sends it back (BALANCE_FAIL)
SIDE_MAX = 0.40              # the most a light from the side is undone: 20% from the surface facing the camera to one facing its right
RIGHT = {n: camera.axes(c['phi'], c['th'])[0] for n, c in cams.items()}


def side_of(n, normals):
    """how far each surface point is turned toward the right of photo n's camera, -1 .. 1"""
    return normals @ RIGHT[n]


def ring_balance(S, first, a_first=0.0, sides=True):
    """one ring of photos (S: name -> (weight, colour) on the sample points) balanced among itself: a and s of every
    photo, solved from every surface two of them see. `first` keeps a = a_first. sides=False: a only, s = 0"""
    names = sorted(S); K = len(names); nr = {n: side_of(n, Ns_s) for n in names}; rows, rhs = [], []
    for i, ni in enumerate(names):
        for j in range(i + 1, K):
            nj = names[j]; (wi, ci), (wj, cj) = S[ni], S[nj]
            ov = np.nonzero((wi > 0.25) & (wj > 0.25) & (ci.min(1) > 30) & (cj.min(1) > 30))[0]
            if len(ov) > 1500:
                ov = rng.choice(ov, min(6000, len(ov)), replace=False)
                d = np.log(ci[ov].sum(1) / cj[ov].sum(1)); keep = np.abs(d - np.median(d)) < 0.35      # not a strap against skin
                r = np.zeros((int(keep.sum()), 2 * K))
                r[:, i], r[:, j] = 1, -1
                if sides:
                    r[:, K + i], r[:, K + j] = nr[ni][ov][keep], -nr[nj][ov][keep]
                rows.append(r); rhs.append(d[keep])
    if not rows:
        return {}
    A = np.vstack(rows); b = np.concatenate(rhs); m = len(b)
    anchor = np.zeros(2 * K); anchor[names.index(first)] = 100.0 * np.sqrt(m)
    same = np.hstack([np.zeros((K, K)), np.eye(K) - 1.0 / K]) * np.sqrt(m)         # one light for the ring: the photos' s stay near their mean
    small = 0.02 * np.sqrt(m / K) * np.eye(2 * K)
    sol = np.linalg.lstsq(np.vstack([A, anchor, same, small]), np.r_[b, 100.0 * np.sqrt(m) * a_first, np.zeros(3 * K)], rcond=None)[0]
    return {n: (float(sol[k]), float(sol[K + k])) for k, n in enumerate(names)}


LEVEL = {n: view_samples(n, c) for n, c in cams.items() if c['kind'] == 'main'}
names_ = sorted(LEVEL)
front_ = min(names_, key=lambda n: abs((cams[n]['phi'] + 180) % 360 - 180)) if names_ else None
NR = {n: side_of(n, Ns_s) for n in names_}
for n, (a_, s_) in (ring_balance(LEVEL, front_) if names_ else {}).items():
    GAIN[n] = np.full(3, float(np.clip(np.exp(-a_), *BALANCE))); SIDE[n] = float(np.clip(s_, -SIDE_MAX, SIDE_MAX))
    print(f'gain {n:22s} {GAIN[n][0]:.3f}  side {SIDE[n]:+.3f} (solved {s_:+.3f})  (level ring, front photo = 1)')
ref_acc = np.zeros((len(sub), 3)); ref_w = np.zeros(len(sub))
for n, (w, colv) in LEVEL.items():
    ref_acc += w[:, None] * colv * (GAIN.get(n, np.ones(3))[None, :] * np.exp(-SIDE.get(n, 0.0) * NR[n])[:, None]); ref_w += w
ref = ref_acc / np.maximum(ref_w, 1e-9)[:, None]
del LEVEL, NR
# 2. every other photo (the close-ups, the tilted rings, the top view) against the balanced level ring
for n, c in cams.items():
    if c['kind'] == 'main':
        continue
    w, colv = view_samples(n, c)
    ov = (w > 0.5) & (ref_w > 0.5) & (colv.min(1) > 30) & (ref.min(1) > 30)
    if ov.sum() > 2000 and c['kind'] == 'top':
        GAIN[n] = np.full(3, np.clip(np.median(ref[ov].sum(1) / colv[ov].sum(1)), *BALANCE))      # from above there is no side
    elif ov.sum() > 2000:
        # brightness only, one factor for B, G and R: a per-channel gain measured on the few surfaces both see
        # (shoulders, hair) shifted the hue, and on a pale, nearly colourless top view (R52: B 1.09, G 0.94,
        # R 0.85) it turned the top of the arms grey-green, plain to see with the arms down
        d = np.log(colv[ov].sum(1) / ref[ov].sum(1)); nr = side_of(n, Ns_s[ov]); keep = np.abs(d - np.median(d)) < 0.35
        fit = np.linalg.lstsq(np.c_[np.ones(keep.sum()), nr[keep]], d[keep], rcond=None)[0] if np.ptp(nr[keep]) > 0.5 else (np.median(d), 0.0)
        GAIN[n] = np.full(3, np.clip(np.exp(-fit[0]), *BALANCE)); SIDE[n] = float(np.clip(fit[1], -SIDE_MAX, SIDE_MAX))
        print(f'gain {n:14s} {GAIN[n][0]:.3f}  side {SIDE[n]:+.3f}  overlap {ov.sum()}')
# 2b. the view from above against the ring that looks down at 30 degrees (2.49.0; the user, 2026-12-02, with the result
#     in an app, arms lowered: "手臂黑"). The top of the arms and shoulders is painted by the view from above alone. Its
#     factor used to come from what it shares with the level ring, which is next to nothing but hair (2674 points on
#     Gemini avatar_001): 0.80, the floor of the range, and the top of her arms came out 25-35% darker than the rest of
#     them (the photo shows 176 and 143 of 255 there, the eight photos from 30 degrees up show 160-179). Those eight see
#     the same surface: the view from above is set against their middle value, point by point, and a slope from one
#     arm to the other is taken out with it (the tool lit the view from above from one side: 176 on one arm, 143 on the
#     other)
#     2.50.0 (the user, 2026-12-02: "需要加測" - the picture with the arms down, body3d/pose_view.py): a slope does not
#     describe it. The tool drew the view from above of Gemini avatar_001 with her right arm at 135 of 255 and her
#     left at 181 where the ring shows 165-180 on both; the straight line through the whole body came out at 0.19 per
#     metre (the torso between the arms outweighs them) and the top of the right arm stayed 30 / 255 darker than its
#     front and back: a dark band down the outside of the arm once it is lowered. What the view from above is off by is
#     now read along the arms in steps of CURVE_STEP: the middle value of each step, smoothed, clipped to CURVE_MAX
CURVE = {}                   # photo -> (places from hand to hand, ln of how much brighter the photo is there than its own factor says)
CURVE_STEP = 0.06            # metres
CURVE_MIN = 120              # sample points a step needs to count
CURVE_MAX = 0.35             # ln: 42% brighter or darker at most


def curve_of(n, x):
    if n not in CURVE:
        return 0.0
    return np.interp(x, *CURVE[n])


tops_ = [n for n, c in cams.items() if c['kind'] == 'top']; ring_ = [n for n, c in cams.items() if c['kind'] == 'el30']
if tops_ and len(ring_) >= 4:
    lum_ = np.full((len(ring_), len(sub)), np.nan, np.float32)
    for k, n in enumerate(ring_):
        w, colv = view_samples(n, cams[n])
        g = GAIN.get(n, np.ones(3))[0] * np.exp(-SIDE.get(n, 0.0) * side_of(n, Ns_s))
        ok = (w > 0.15) & (colv.min(1) > 30)
        lum_[k, ok] = (colv[ok].sum(1) * g[ok]).astype(np.float32)
    seen_ = np.isfinite(lum_).sum(0)
    with np.errstate(all='ignore'):
        mid_ = np.nanmedian(lum_, 0)                   # the middle of them: one that looks past the head reads hair, not arm
    del lum_
    for n in tops_:
        w, colv = view_samples(n, cams[n])
        ov = (w > 0.5) & (seen_ >= 3) & (colv.min(1) > 60) & (mid_ > 180)          # skin and cloth, not the hair
        if ov.sum() > 1500:
            d = np.log(colv[ov].sum(1) / mid_[ov]); x = Xs[ov, 0]; keep = np.abs(d - np.median(d)) < 0.35
            a_ = float(np.median(d[keep])); GAIN[n] = np.full(3, np.clip(np.exp(-a_), *BALANCE))
            edges = np.arange(x.min(), x.max() + CURVE_STEP, CURVE_STEP); at = np.digitize(x, edges)
            keep = np.abs(d - a_) < 0.6                # a step may be further off than the whole; hair is further still
            xs_, ds_ = [], []
            for b in range(1, len(edges)):
                q = keep & (at == b)
                if q.sum() >= CURVE_MIN:
                    xs_.append(float(np.median(x[q]))); ds_.append(float(np.median(d[q])) - a_)
            if len(xs_) >= 3:
                ds_ = np.array(ds_); ds_[1:-1] = (ds_[:-2] + 2 * ds_[1:-1] + ds_[2:]) / 4
                CURVE[n] = (np.array(xs_), np.clip(ds_, -CURVE_MAX, CURVE_MAX))
            print(f'gain {n:14s} {GAIN[n][0]:.3f}  overlap {ov.sum()}  (against the ring from 30 degrees up)')
            if n in CURVE:
                print('     along the arms, x in cm: brighter than that by %: ' + '  '.join(f'{100 * u:+.0f}: {100 * (np.exp(v) - 1):+.0f}' for u, v in zip(*CURVE[n])))
# 3. the close-ups among themselves. Each was set against the level ring above, on the little they share with it
#    (neck, shoulders): two close-ups that meet on the cheek then differ by whatever those two fits differ, a line down
#    the cheek (Gemini avatar_001 v097, plainer with step 2 than without). The frontal close-up keeps its fit; the
#    others are solved from the surface of the head two close-ups see
HEADS = {n: view_samples(n, c) for n, c in cams.items() if c['kind'] == 'head'}
if 'head_000deg' in HEADS and 'head_000deg' in GAIN:
    # one brightness each, no light from the side (2.66.7). The side term took the light the AI drew on her face as
    # coming from the right of every close-up's camera, the same for all eight, and undid it: on the frontal close-up
    # that brightened one cheek and darkened the other about the middle of the face, a line down the forehead and the
    # nose with one half warm and the other grey (Gemini avatar_001 v135; the person: 「正面的臉一半亮一半灰」). The
    # light on her face is part of how she was drawn; what has to match is how bright each close-up is
    for n, (a_, s_) in ring_balance(HEADS, 'head_000deg', -float(np.log(GAIN['head_000deg'][0])), sides=False).items():
        GAIN[n] = np.full(3, float(np.clip(np.exp(-a_), *BALANCE))); SIDE[n] = float(np.clip(s_, -SIDE_MAX, SIDE_MAX))
        print(f'gain {n:14s} {GAIN[n][0]:.3f}  side {SIDE[n]:+.3f}  (close-ups among themselves)')
del HEADS
json.dump({n: round(float(g[0]), 4) for n, g in sorted(GAIN.items())}, open(os.path.join(D, 'colour_gain.json'), 'w'), indent=1)
json.dump({n: round(v, 4) for n, v in sorted(SIDE.items())}, open(os.path.join(D, 'colour_side.json'), 'w'), indent=1)

EARS = None
try:
    _c0 = cams['head_000deg']; _fl = np.load(os.path.join(D, 'face_lm33.npy'))
    _hy = lambda i: float((_c0['cv'] - _fl[i, 1]) / _c0['s'])
    EARS = (float(json.load(open(os.path.join(D, 'headfuse.json')))['ear_z_mm']) / 1000, _hy(152), _hy(9))
except (OSError, KeyError, IndexError, TypeError, ValueError):
    pass                              # no template head: no ear to tell
ear_hid = np.zeros(len(X), np.float32); ear_own = np.zeros(len(X), np.float32)      # on the ears, out of the side close-up's sight: the diagonals paint another ear there
acc = np.zeros((len(X), 3), np.float32); wsum = np.zeros(len(X)); wconf = np.zeros(len(X), np.float32)
# the tilted rings and the top view are blended on their own and only fill in what the level ring cannot see
acc_t = np.zeros((len(X), 3), np.float32); wsum_t = np.zeros(len(X)); level_best = np.zeros(len(X), np.float32)
best_nd = np.zeros(len(X), np.float32)     # how squarely the photo that faces a texel most looks at it (2.48.0)
OWN_I, OWN_W, OWN_C = [], [], []      # texels the frontal close-up owns: index, its share (0-1), its colour
# the hands (T-pose: past the wrists): a view that looks along the arm sees the hand end-on, in front of the head
# and body, and a hand that is not exactly where the photo's is (the MakeHuman template hand) takes the hair or the
# clothes behind it (dark / white fingers with the arms down). Only views that see the hand from the side paint it.
HAND_X = 0.55 * (X[:, 1].max() - X[:, 1].min()) / 1.65
hand = np.abs(X[:, 0]) > HAND_X
arm = np.abs(X[:, 0]) > whopaints.ARM_X * (X[:, 1].max() - X[:, 1].min()) / 1.65
chest = ((X[:, 1] - X[:, 1].min()) / (X[:, 1].max() - X[:, 1].min()) > CHEST) & ((X[:, 1] - X[:, 1].min()) / (X[:, 1].max() - X[:, 1].min()) < TRUNK[1])
trunk = ((X[:, 1] - X[:, 1].min()) / (X[:, 1].max() - X[:, 1].min()) > TRUNK[0]) & ((X[:, 1] - X[:, 1].min()) / (X[:, 1].max() - X[:, 1].min()) < TRUNK[1])
for n, c in sorted(cams.items(), key=lambda kv: (kv[1]['kind'] != 'main', kv[0])):     # the level ring first
    kind = c['kind']
    fills = kind not in ('main', 'head')             # a tilted ring or the top view
    end_on = abs(camera.axes(c['phi'], c['th'])[2][0]) > 0.8      # looks along the arms
    frontal_body = kind == 'main' and abs((c['phi'] + 180) % 360 - 180) <= 10 and abs(c['th']) <= 10
    img, ed, m = load_view(n)
    H_, W_ = m.shape
    # z-buffer in image space (cell ~ 4 px on the body views; head close-ups are ~3.5x bigger), built chunk by chunk
    cell = max(1, int(round(4 * W_ / 2048.0)))       # 4 px on a 2048 px photo; fine grid: a coarse one marks mouth corners / under the lips as hidden
    gw, gh = W_ // cell + 1, H_ // cell + 1
    zb = np.full(gw * gh, -1e9)
    shadow = np.zeros(gw * gh, bool)                 # where this photo's own arm may lie (end-on views)
    for a0 in range(0, len(X), CHUNK):
        Xc = X[a0:a0 + CHUNK]
        col, row = camera.project(Xc, c); depth = camera.depth(Xc, c)
        inb = (col >= 1) & (col < W_ - 2) & (row >= 1) & (row < H_ - 2)
        k = np.clip((row / cell).astype(int), 0, gh - 1) * gw + np.clip((col / cell).astype(int), 0, gw - 1)
        np.maximum.at(zb, k[inb], depth[inb])
        if end_on and kind != 'head':
            shadow[k[inb & arm[a0:a0 + CHUNK]]] = True
    zb = cv2.dilate(zb.reshape(gh, gw).astype(np.float32), np.ones((3, 3), np.uint8)).ravel()
    shadow = whopaints.arm_shadow(shadow.reshape(gh, gw), whopaints.ARM_SHADOW * c['s'] / cell).ravel()
    edge_px = 6 if kind != 'head' else 18
    pw = 12.0 if kind == 'head' else PW
    fm = None
    if kind == 'head' and n == 'head_000deg' and os.path.exists(os.path.join(D, 'face_lm33.npy')):
        # the frontal close-up owns the features (brows, eyes, nose, lips) regardless of the (noisy) surface
        # normals, so no side close-up can paste a second eye / mouth; its share falls smoothly to nothing at the
        # face outline (earrings hang just outside), over all the featureless skin in between
        fm = facemask.owner_mask(np.load(os.path.join(D, 'face_lm33.npy')), m.shape, facemask.PAD * c['s'])
    gain0 = GAIN.get(n, np.ones(3))[None, :]; side = SIDE.get(n, 0.0)
    used = 0
    for a0 in range(0, len(X), CHUNK):
        sl = slice(a0, a0 + CHUNK); Xc = X[sl]
        col, row = camera.project(Xc, c); depth = camera.depth(Xc, c)
        ndot = np.einsum('ij,ij->i', Ns[sl], camera.toward(Xc, c))
        gain = (gain0 * np.exp(-side * side_of(n, Ns[sl]) - curve_of(n, Xc[:, 0]))[:, None]).astype(np.float32)       # the photo's own brightness and its light from the side, undone
        inb = (col >= 1) & (col < W_ - 2) & (row >= 1) & (row < H_ - 2)
        k = np.clip((row / cell).astype(int), 0, gh - 1) * gw + np.clip((col / cell).astype(int), 0, gw - 1)
        vis = depth >= zb[k] - 0.012
        edf = np.clip((remap(ed, col, row) - 2) / edge_px, 0, 1)
        w = np.clip(ndot, 0, 1) ** pw * vis * inb * edf * VW[kind] * HEAD_PRI.get(n, 1.0)
        if kind == 'top':
            # the view from above is for what it alone sees, the top of the arms. Beside the head its picture shows the
            # hair and the hair's shadow on the shoulders (Gemini avatar_001: a tenth of those pixels at 76 of 255, the
            # skin there 174), and with the arms lowered that is the outside of the shoulder, dark brown (2.50.0; seen
            # in the picture with the arms down, body3d/pose_view.py). The ring that looks down at 30 degrees sees the
            # shoulders from eight sides without the hair in the way
            w = w * smoothstep(TOP_FROM[0], TOP_FROM[1], np.abs(Xc[:, 0]))
        if end_on:
            # not the hands (seen end-on), and not the torso around the arm: the photo's own arm, drawn foreshortened
            # across the chest or the hip, lies there
            allowed = ~hand[sl] & ~(shadow[k] & ~arm[sl]) if kind != 'head' else ~hand[sl]
            if kind != 'head':
                # nor the trunk at all, from the hips to the shoulders (2.53.0; the user, 2026-12-02: "各種姿勢都要測試").
                # The arm that points at the camera is drawn hanging in front of the chest, down to the hip in the
                # photo from 30 degrees up - far more than ARM_SHADOW around the model's arm - and its skin and its
                # shade were pasted on the side of the bra (Gemini avatar_001: grey-purple blotches, in sight as soon
                # as the arm is raised). The photos from 45 degrees to either side see the side of the trunk at 0.7
                # The level photo's arm covers the chest only (the waist it sees clean, and better than its neighbours)
                allowed = allowed & ~((trunk[sl] if kind != 'main' else chest[sl]) & ~arm[sl])
            w = w * allowed
        headw = np.clip((Xc[:, 1] - 1.36) / 0.05, 0, 1)
        if EARS and n in ('head_090deg', 'head_270deg'):
            ez_ = whopaints.ear_zone(Xc, *EARS, 1 if n == 'head_090deg' else -1); own_ = smoothstep(0.05, 0.30, ndot) * vis * inb * edf
            w = w + EAR_OWN * ez_ * own_
            ear_hid[sl] = np.maximum(ear_hid[sl], (smoothstep(0.2, 0.6, ez_) * (1 - own_)).astype(np.float32))
            ear_own[sl] = np.maximum(ear_own[sl], (ez_ * own_).astype(np.float32))
        if kind == 'head':
            w *= headw                                # close-ups only on the head / upper neck
            if fm is not None:
                # a share of the final colour, applied after the blend. (Adding it to w as a weight of 1000 made
                # the hand-over happen in the far tail of the mask, in 2-4 mm: a line down each cheek, Gemini v015)
                own = remap(fm, col, row) * whopaints.front_owns(ndot) * vis * inb
                ko = np.nonzero(own > 1e-3)[0]
                OWN_I.append(a0 + ko); OWN_W.append(own[ko].astype(np.float32))
                OWN_C.append((remap(img, col[ko], row[ko]) * gain[ko]).astype(np.float32))
        else:
            w *= 1 - headw                            # full-body views never paint the head (they would win on
                                                      # down-facing spots like under the lip and paste their own lips)
            if frontal_body:
                # Keep the front photograph's strap/skin boundary coherent on
                # the shoulder instead of blending the differently registered straps.
                front_confidence = smoothstep(0.18, 0.46, ndot) * smoothstep(4, 15, remap(ed, col, row))
                w += 120 * shoulder_front_weight(Xc, Ns[sl, 2]) * inb * front_confidence * (1 - headw)
        # confidence uses a gentle power (is this texel seen at all?); blending uses the sharp one (who wins)
        wc = np.clip(ndot, 0, 1) ** 2 * vis * inb * edf
        if end_on:
            wc = wc * allowed
        if kind == 'main':
            level_best[sl] = np.maximum(level_best[sl], (np.clip(ndot, 0, 1) * vis * inb * (edf > 0) * (allowed if end_on else 1)).astype(np.float32))
        if kind == 'head':
            wc *= headw
        if kind in ('el30', 'low20', 'top'):
            # the tilted rings and the top view paint no garment edge: each draws the strap a centimetre or more from
            # where the level photos have it, and the top of the shoulders, which mostly they see, came out smeared
            # pink (Gemini avatar_001 Release 0.5). Nobody else sees it well: it is filled from around (diffusion)
            w = np.where(NEAR[sl], 0.0, w); wc = np.where(NEAR[sl], 0.0, wc)
        wconf[sl] += wc
        best_nd[sl] = np.maximum(best_nd[sl], (np.clip(ndot, 0, 1) * vis * inb * (edf > 0) * ((headw > 0) if kind == 'head' else (headw < 1))
                                               * (allowed if end_on else 1)).astype(np.float32))
        w = np.where(NEAR[sl], w ** garment_edges.EDGE_SHARP, w)
        # a weight that brings no colour may not count either: 1e-12 was the floor for the colour alone, and a texel every
        # photo sees at a glance came out black (ChatGPT avatar_001 Release 0.7: specks on the strap and the bun)
        w = np.where(w > 1e-30, w, 0.0)
        sel = np.nonzero(w > 0)[0]
        if len(sel):
            (acc_t if fills else acc)[a0 + sel] += (w[sel, None] * remap(img, col[sel], row[sel]) * gain[sel]).astype(np.float32)
        (wsum_t if fills else wsum)[sl] += w
        used += len(sel)
    print(f'{n:28s} kind {kind:5s} texels used {used:9d}', flush=True)

colr = (acc / np.maximum(wsum, 1e-30)[:, None]).astype(np.float32); del acc
# the tilted views' share: all of it where no level photo (or close-up) saw the surface, none where one faces it
share = whopaints.level_share(level_best, np.clip((X[:, 1] - 1.36) / 0.05, 0, 1)).astype(np.float32)
share = np.where(wsum_t > 1e-30, np.where(wsum > 1e-30, share, 0.0), 1.0).astype(np.float32)[:, None]
colr = share * colr + (1 - share) * (acc_t / np.maximum(wsum_t, 1e-30)[:, None]).astype(np.float32)
print('tilted views fill in %.1f%% of the texels (share > 0.5)' % (100 * float((share < 0.5).mean())), flush=True)
wsum = wsum + wsum_t; del acc_t, wsum_t, share
if OWN_I:
    oi = np.concatenate(OWN_I); ow = np.concatenate(OWN_W)[:, None]; oc = np.concatenate(OWN_C)
    ow = np.where(wsum[oi, None] > 1e-30, ow, 1.0).astype(np.float32)         # nothing else saw it: all frontal
    colr[oi] = ow * oc + (1 - ow) * colr[oi]
    wsum[oi] = np.maximum(wsum[oi], 1e-6)
    print('frontal close-up owns %d texels (share > 0.5: %d)' % (len(oi), int((ow > 0.5).sum())), flush=True)
    del OWN_I, OWN_W, OWN_C, oi, ow, oc
conf = (np.clip(wconf / 0.15, 0, 1) * (wsum > 1e-30)).astype(np.float32); del wconf
if (ear_own > 0.6).any() and (ear_hid > 0.01).any():      # behind the ear: what the side close-up put nearest to it
    h_ = np.flatnonzero(ear_hid > 0.01)
    c_ = whopaints.from_near(X[h_], X[ear_own > 0.6], colr[ear_own > 0.6])
    e_ = ear_hid[h_, None]; colr[h_] = e_ * c_ + (1 - e_) * colr[h_]; conf[h_] = np.maximum(conf[h_], ear_hid[h_])
    del h_, c_, e_
del ear_own
# seen by several photos, and by every one of them at a glancing angle, is not seen: the underside of the jaw, turned
# to the floor, got the chin and the lower lip of the close-ups smeared across it (ChatGPT avatar_001 v109: the ragged
# reddish line under her chin; the user, 2026-12-02: "脖子破碎"). Such texels take the colour of what lies around them
# Only what is turned to the floor: at the hairline beside the eye the same rule let the hair's colour flow onto the
# temple (Gemini avatar_001 v097, a brown patch between eye and ear), where a glancing photo was right all along
under = smoothstep(0.25, 0.45, -Ns[:, 1]).astype(np.float32)
# and only under the jaw, from the neck cut to a little above the chin: the underside of the fringe is turned to the
# floor as well, and there the rule put hair on the temple just the same
if os.path.exists(os.path.join(D, 'fused_head.npz')):
    cut_ = float(np.load(os.path.join(D, 'fused_head.npz'))['cut'])
    under *= (smoothstep(cut_ - 0.03, cut_ - 0.01, X[:, 1]) * (1 - smoothstep(cut_ + 0.05, cut_ + 0.07, X[:, 1]))).astype(np.float32)
else:
    under[:] = 0
conf *= 1 - under * (1 - smoothstep(GLANCE[0], GLANCE[1], best_nd).astype(np.float32))
# between the legs (2.51.0; the user, 2026-12-02, with the result in an app: "衣服不對"): the inside of a thigh faces the
# other leg a few centimetres away. No photo sees it: from the side the other leg stands in front of it, and the test
# for that lets through a strip along the other leg's outline, with what the photo shows at that outline (Gemini
# avatar_001: a light grey-blue stripe, 95 of 255 on leggings of 57, from the crotch 15 cm down the inside of her left
# thigh). What is turned to the other leg, close to the middle of the body and below the crotch, takes the colour of
# what lies around it
H_ = float(X[:, 1].max() - X[:, 1].min()); y_ = (X[:, 1] - X[:, 1].min()) / H_
between = (smoothstep(0.45, 0.75, -np.sign(X[:, 0]) * Ns[:, 0]) * (1 - smoothstep(BETWEEN_X[0], BETWEEN_X[1], np.abs(X[:, 0]) / H_))
           * (1 - smoothstep(BETWEEN_Y[0], BETWEEN_Y[1], y_)) * smoothstep(0.04, 0.06, y_)).astype(np.float32)
conf *= 1 - between
# and what no pose of the photos shows but a pose of the body does (2.53.0): the underside of the crotch (legs apart:
# a light grey smudge) and the underside of the arms (arms raised: rows of dots, the photos from 20 degrees below
# see it at a cosine of 0.34). Both take the colour of what lies around them
crotch = (smoothstep(0.30, 0.55, -Ns[:, 1]) * (1 - smoothstep(BETWEEN_X[0], BETWEEN_X[1], np.abs(X[:, 0]) / H_))
          * smoothstep(0.40, 0.42, y_) * (1 - smoothstep(0.50, 0.52, y_))).astype(np.float32)
under_arm = (smoothstep(0.45, 0.70, -Ns[:, 1]) * smoothstep(0.10, 0.12, np.abs(X[:, 0]) / H_) * (~hand)
             * smoothstep(0.70, 0.72, y_)).astype(np.float32)
conf *= (1 - crotch) * (1 - under_arm)
print('under the crotch and under the arms, filled in from around: %.2f%% and %.2f%%' % (100 * (crotch > 0.5).mean(), 100 * (under_arm > 0.5).mean()), flush=True)
print('between the legs, filled in from around: %.2f%%' % (100 * (between > 0.5).mean()), flush=True)
print('turned to the floor and looked at only at a glance: %.1f%%' % (100 * ((best_nd < GLANCE[0]) & (under > 0.5)).mean()), flush=True)
print('low-confidence texels: %.1f%%' % (100 * (conf < 0.5).mean()), flush=True)

# ---------- fill weak texels by diffusion on a 6 mm voxel grid
vs = 0.006
g_ = np.floor((X - X.min(0)) / vs).astype(np.int64); dims = g_.max(0) + 1
key = (g_[:, 0] * dims[1] + g_[:, 1]) * dims[2] + g_[:, 2]
uk, inv = np.unique(key, return_inverse=True)
cw = np.bincount(inv, conf, len(uk)); cnt = np.bincount(inv, minlength=len(uk))
cc = np.stack([np.bincount(inv, conf * colr[:, k], len(uk)) for k in range(3)], -1)
known = cw / cnt > 0.6
vc = np.where(known[:, None], cc / np.maximum(cw, 1e-9)[:, None], 0)
gx, gy, gz = uk // (dims[1] * dims[2]), (uk // dims[2]) % dims[1], uk % dims[2]
nb = []
for dx in (-1, 0, 1):
    for dy in (-1, 0, 1):
        for dz in (-1, 0, 1):
            if dx == dy == dz == 0: continue
            k2 = ((gx + dx) * dims[1] + gy + dy) * dims[2] + gz + dz
            j = np.clip(np.searchsorted(uk, k2), 0, len(uk) - 1)
            nb.append(np.where(uk[j] == k2, j, -1))
nb = np.stack(nb, 1); have = known.copy()
for it in range(300):
    valid = (nb >= 0) & have[np.maximum(nb, 0)]
    s_ = (vc[np.maximum(nb, 0)] * valid[..., None]).sum(1); n_ = valid.sum(1)
    upd = (~known) & (n_ > 0)
    vc[upd] = s_[upd] / n_[upd, None]
    newly = upd & ~have; have |= upd
    if it > 60 and not newly.any():
        break
fill = vc[inv]
final = conf[:, None] * colr + (1 - conf[:, None]) * fill

garment_edges.clean(D, X, final, tg, conf)         # the edges of the top as one line (2.66.115)
garment_edges.strap_specks(D, X, final, tg)         # dark dashes on the skin above the straps (2.66.131)
import hems
hems.even(X, final)                  # the hem of a garment on a lower leg as one line (2.51.0)
try:                                  # the top of the trousers as one line (2.67.1)
    _b = np.flatnonzero(tg == 0); _pt = garment_edges.parts(D, X[_b]); _c = final[_b]
    if _pt is not None and hems.waist(X[_b], _c, _pt):
        final[_b] = _c
except (OSError, KeyError, ValueError, ImportError) as _e:
    print('褲腰：讀不到模型的衣服，不動：', _e)
if os.path.exists(os.path.join(D, 'fused_head.npz')):
    import hair_specks               # the background seen through the hair (2.66.127)
    hair_specks.even(final, X, float(np.load(os.path.join(D, 'fused_head.npz'))['cut']))

# the body's skin brought to her look (2.66.107, decision 50): the lock's "skin" target; none -> as before
_lock = os.path.join(D, 'mh_model.json')
_lk = json.load(open(_lock)) if os.path.exists(_lock) else {}
_skin = _lk.get('skin') or (_lk.get('build') or {}).get('skin')      # model_lock.json: build.skin, from the order's model
_chin = _top = None
if os.path.exists(os.path.join(D, 'face_lm33.npy')) and 'head_000deg' in cams:
    _c0 = cams['head_000deg']; _chin = float((_c0['cv'] - np.load(os.path.join(D, 'face_lm33.npy'))[152, 1]) / _c0['s'])
if _skin and os.path.exists(os.path.join(D, 'fused_head.npz')):
    import skin_tone
    # which texels lie under her model's top: the skin is told from its colour (2.66.113)
    try:
        _b = np.flatnonzero(tg == 0); _pt = garment_edges.parts(D, X[_b])
        if _pt is not None:
            _top = np.zeros(len(X), bool); _top[_b[_pt == 1]] = True
    except (OSError, KeyError, ValueError, ImportError) as _e:
        print('膚色：讀不到模型的上衣，只照顏色分：', _e)
    skin_tone.match(final, X, float(np.load(os.path.join(D, 'fused_head.npz'))['cut']), _skin, top=_top, chin=_chin)
if _chin is not None:
    import face_light
    face_light.even(final, X, _chin)     # one side of the face against the other (2.66.121)
if _skin and os.path.exists(os.path.join(D, 'fused_head.npz')):      # and its skin in her body's (2.66.127)
    skin_tone.match_face(final, X, float(np.load(os.path.join(D, 'fused_head.npz'))['cut']), _skin, chin=_chin)
if _chin is not None:
    import neck_skin
    if _top is None:
        try:
            _b = np.flatnonzero(tg == 0); _pt = garment_edges.parts(D, X[_b])
            if _pt is not None:
                _top = np.zeros(len(X), bool); _top[_b[_pt == 1]] = True
        except Exception:
            pass
    neck_skin.even(final, X, Ns, _chin, top=_top)    # dashes on the skin under the jaw (2.66.133)
import arm_light
arm_light.even(final, X, Ns)         # the top of the arms against their front and back (2.66.117)
import armpit_skin
armpit_skin.even(final, X, top=_top)     # the armpits' shade, a ring with the arms down (2.66.149)
import hand_skin
hand_skin.even(final, X, Ns, HAND_X, lambda X_, V_: voxel_smooth(X_, V_, 0.006))     # the hands in the wrist's skin (2.66.119)

if _chin is not None:                # one skin: the face, the neck all round and the body (2.66.151)
    import skin_even
    _wig = None
    if os.path.exists(os.path.join(D, 'model_head.npz')):
        _m = np.load(os.path.join(D, 'model_head.npz')); _wig = np.r_[_m['wig_v'], _m['wig_v'][_m['wig_f'].astype(int)].mean(1)] if len(_m['wig_v']) else None
    skin_even.even(final, X, _chin, target=_skin, top=_top, ear_z=EARS[0] if EARS else None, hair=_wig)
for g, Sg in SIZES.items():
    k_ = tg == g
    tex = np.zeros((Sg, Sg, 3), np.float32); tex[jj[k_], ii[k_]] = final[k_]
    occ = np.zeros((Sg, Sg), np.uint8); occ[jj[k_], ii[k_]] = 1
    _, labels = cv2.distanceTransformWithLabels(1 - occ, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    lut = np.zeros(labels.max() + 1, np.int64); lut[labels[jj[k_], ii[k_]]] = jj[k_] * Sg + ii[k_]
    tex = tex.reshape(-1, 3)[lut[labels]].reshape(Sg, Sg, 3)
    cv2.imwrite(os.path.join(D, f'texture_{g}.jpg'), np.clip(tex, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 92])
print('done')
