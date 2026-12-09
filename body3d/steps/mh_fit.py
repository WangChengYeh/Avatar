"""MakeHuman template, step 2: the figure's model (T-posed by model33.py) adjusted to the photos: each arm as long as in
the photos, then the body on the 24 full-body silhouettes (silfit.py; hands and feet move as one piece), then the arms'
thickness; the displacement is carried to the helper vertices (they define the joints) and back to the rest pose (inverse
linear blend skinning). Nothing is carved (the person, 2026-12-08: 「把雕刻都移除、都用調整模型去補」).
    python mh_fit.py WORK_DIR        (reads mh_prep.npz, model33.json, cams33.json, mask_*.png; writes mh_fit.npz and
                                      fused_head.npz / model_neck.npz: the model's own head and neck, for headfuse)
Pipeline frame: X her left, Y up, Z toward the front camera. Blender: (x, y, z)_bl -> (x, z, -y)."""
import os, sys
import numpy as np, trimesh, scipy.sparse as sp
from scipy.sparse.linalg import factorized
from scipy.spatial import cKDTree
D = WORK = sys.argv[1]
import json, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import camera, silfit
from camera import project as camera_project
d = np.load(os.path.join(D, 'mh_prep.npz'), allow_pickle=True); OUT = os.path.join(D, 'mh_fit.npz')
bl2gl = lambda a: np.c_[a[:, 0], a[:, 2], -a[:, 1]]
gl2bl = lambda a: np.c_[a[:, 0], -a[:, 2], a[:, 1]]
body = d['body']; region = d['region']
faces = [f[:n] for f, n in zip(d['faces'], d['nfv'])]
at_ = json.load(open(os.path.join(D, 'model33.json'))); HEIGHT, FLOOR = camera.SPEC_HEIGHT, 0.0
P = bl2gl(d['posed']) * at_['scale'] + at_['shift']
cams_ = {n: c for n, c in json.load(open(os.path.join(D, 'cams33.json'))).items() if c.get('kind') in ('main', 'el30', 'low20')}
masks_ = {n: cv2.imread(os.path.join(D, f'mask_{n}.png'), 0) for n in cams_}
sdfs = {n: silfit.signed(m) for n, m in masks_.items()}


def arm_length(P, hands, tips, height, shoulder=0.094, above=0.70):
    """each arm of the template stretched or shortened along itself, shoulder joint to wrist, until its fingertips reach
    the photos' (tips: {1: x of the left hand's tip, -1: the right's, as a distance}). Every point of the arm takes its
    share, the joints' helpers too. Without it the hand alone was moved there (rigid_parts), all of it at the forearm's cost,
    and the elbow bent at the wrong place
    (2.66.143; the person, 2026-12-08: 「Release 0.12 手臂」)"""
    P = P.copy()
    for s in (1, -1):
        x = s * P[:, 0]; hand = hands & (x > 0)
        if not hand.any():
            continue
        start, wrist = shoulder * height, x[hand].min()
        share = np.clip((x - start) / max(wrist - start, 1e-6), 0, 1) * (P[:, 1] > above * height)
        P[:, 0] += s * (tips[s] - x[hand].max()) * share
    return P



def photo_tips(cams, masks):
    """{1: how far out the left hand's tip is, -1: the right's}, m, from the outlines of the front and the back photo"""
    got = {1: [], -1: []}
    for n, c in cams.items():
        m = masks[n] if c.get('kind') == 'main' and round(c['phi']) % 180 == 0 else None
        if m is not None and (m > 0).any():
            u = np.flatnonzero((m > 0).any(0)); side = 1 if round(c['phi']) % 360 == 0 else -1
            for s, col in ((side, u[-1] + 0.5), (-side, u[0] - 0.5)):
                got[s].append(abs(col - c['cu']) / c['s'])
    return {s: float(np.mean(v)) for s, v in got.items() if v}


TIPS = photo_tips(cams_, masks_)
if len(TIPS) == 2:
    print('fingertips (photos): left %.3f right %.3f m' % (TIPS[1], TIPS[-1]))
    P = arm_length(P, body & (region == 1), TIPS, HEIGHT)
# --- body graph Laplacian (uniform)
idx = np.flatnonzero(body); loc = -np.ones(len(P), int); loc[idx] = np.arange(len(idx))
E = set()
for f in faces:
    for a, b in zip(f, list(f[1:]) + [f[0]]):
        a, b = loc[a], loc[b]
        if a >= 0 and b >= 0 and a != b:
            E.add((min(a, b), max(a, b)))
E = np.array(sorted(E)); n = len(idx)
A = sp.coo_matrix((np.ones(2 * len(E)), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), shape=(n, n)).tocsr()
deg = np.asarray(A.sum(1)).ravel()
L = sp.diags(deg) - A
LtL = (L.T @ L).tocsr()
X0 = P[idx].copy(); X = X0.copy()
reg = region[idx]
# Template-detail parts keep their own shape and move as one piece: the face, each hand (fingers) and each foot (toes).
# A smooth non-rigid field squeezes thin features a few mm wide (eyelids, nostrils, lips, fingers, toes) until they
# pass through each other, and the two layers z-fight as dark / light specks in the app. Each part is blended into the
# fitted field over BLEND metres.
top = X0[:, 1].max()
hb = X0[(X0[:, 1] > top - 0.24)]
face = (X0[:, 1] > top - 0.25) & (X0[:, 1] < top - 0.06) & (X0[:, 2] > (hb[:, 2].min() + hb[:, 2].max()) / 2) \
    & (np.abs(X0[:, 0]) < 0.08)
PARTS = {'face': face, 'hand_l': (reg == 1) & (X0[:, 0] > 0), 'hand_r': (reg == 1) & (X0[:, 0] < 0),
         'foot_l': (reg == 2) & (X0[:, 0] > 0), 'foot_r': (reg == 2) & (X0[:, 0] < 0)}
BLEND = 0.04
base_w = np.where(reg > 0, 0.0, np.where(face, 0.0, 1.0))
part_w = {}
for k, m in PARTS.items():
    t = np.clip(1 - cKDTree(X0[m]).query(X0)[0] / BLEND, 0, 1)
    part_w[k] = t * t * (3 - 2 * t)
print('rigid parts (vertices):', {k: int(m.sum()) for k, m in PARTS.items()})


def as_pieces(move, T, has, weight, parts):
    """the smooth field `move` with each hand and foot moved as one piece instead: the one step that brings its own outline
    nearest to the photos' (T: the moves its outline asks for, has: which vertices ask). A hand keeps its reach (the
    fingertips are where the photos have them already), a foot stays on the floor"""
    out = move.copy()
    for k, m in parts.items():
        keep = {'hand': [1, 2], 'foot': [0, 2]}.get(k[:4])
        ask = m & has; t = np.zeros(3)
        if keep and ask.sum() > 8:
            far = np.linalg.norm(T[ask], axis=1); u = T[ask] / np.maximum(far, 1e-9)[:, None]
            g = u[:, keep]; t[keep] = np.linalg.solve(g.T @ g + 0.05 * ask.sum() * np.eye(len(keep)), g.T @ far)
        b = weight[k][:, None]; out = (1 - b) * out + b * t
    return out


# vertex normals of the body (for rejecting closest points on the wrong side: cavities, folds)
tri_ = np.array([[loc[f[0]], loc[f[i]], loc[f[i + 1]]] for f in faces for i in range(1, len(f) - 1)])
tri_ = tri_[(tri_ >= 0).all(1)]


def vnormals(V):
    fn = np.cross(V[tri_[:, 1]] - V[tri_[:, 0]], V[tri_[:, 2]] - V[tri_[:, 0]])
    vn = np.zeros_like(V)
    for k in range(3):
        np.add.at(vn, tri_[:, k], fn)
    return vn / (np.linalg.norm(vn, axis=1, keepdims=True) + 1e-12)
# --- the outline: in every full-body view, a vertex on the model's rim that lands off the photo's outline moves along
# its normal (in the image plane) by that distance; the moves of all views are combined by a smooth solve (the level ring
# counting for more: silfit.py). Stiff first, so that the whole limb moves, then softer. Only near-outline misses count
# (an occluded rim lands deep inside the photo silhouette and is ignored).
SIL = ((60.0, 45), (30.0, 35), (15.0, 25), (8.0, 20), (4.0, 20), (4.0, 20), (4.0, 20), (4.0, 20))      # (stiffness, how near in px on a 2048 px photo)
tri_ = np.array([(f[0], f[k], f[k + 1]) for f in ([int(v) for v in f] for f in faces) for k in range(1, len(f) - 1)])
tri_ = loc[tri_[body[tri_].all(1)]]                         # the body's own surface, in X's numbering
free = ~face
def whole(X, rounds=6):
    """the model moved as one, across and front to back, to where its outlines lie on the photos'"""
    for _ in range(rounds):
        silfit.NEAR = 120; T_, has = silfit.moves(X, vnormals(X), tri_, cams_, sdfs, free & (base_w > 0))
        far = np.linalg.norm(T_[has], axis=1); u = T_[has] / np.maximum(far, 1e-9)[:, None]; u = u[:, [0, 2]]
        t = np.linalg.solve(u.T @ u, u.T @ far); X = X + [t[0], 0, t[1]]
    return X


X1 = whole(X0); print('  the whole model moved (%+.1f, %+.1f) mm across, forward' % tuple(1000 * (X1 - X0)[0, [0, 2]]))
P[:] += (X1 - X0)[0]; X0 = X1; X = X0.copy()
for it, (lam, near) in enumerate(SIL):
    silfit.NEAR = near
    T_, has = silfit.moves(X, vnormals(X), tri_, cams_, sdfs, free)
    use = has & (base_w > 0)
    Wd = sp.diags(np.where(use, 1.0, 0.0) + 1e-4)
    solve_ = factorized((Wd + lam * LtL).tocsc())
    Dd = np.stack([solve_(Wd @ (T_[:, k] * use)) for k in range(3)], 1)
    X = X + as_pieces(Dd * (base_w > 0)[:, None], T_, has, part_w, PARTS)
    for k, m in PARTS.items():                              # the feet stand on the floor
        if k.startswith('foot'):
            X[:, 1] += part_w[k] * (FLOOR - X[m, 1].min())
    print('  silhouettes %d: %d rim vertices, mean miss %.1f mm' % (it, has.sum(), 1000 * np.linalg.norm(T_[has], axis=1).mean()))


def soft(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def arm_axis(X, s, k, height, out=0.60):
    """(x out along the arm, every vertex's offset from the arm's middle line in y and z); None without an arm"""
    x = s * X[:, 0]; arm = (x > 0.20 * k) & (x < out * k) & (X[:, 1] > 0.70 * height + X[:, 1].min()); q = []
    for a in np.arange(0.20, out, 0.02) * k:
        w = X[arm & (x >= a) & (x < a + 0.02 * k)]
        if len(w) > 5:
            q.append([a + 0.01 * k, *((w[:, 1:].min(0) + w[:, 1:].max(0)) / 2)])
    if len(q) < 4:
        return None
    q = np.array(q)
    return x, X[:, 1:] - np.stack([np.polyval(np.polyfit(q[:, 0], q[:, j], 3), np.clip(x, 0.18 * k, out * k)) for j in (1, 2)], 1)


def arm_widths_to(X, tris, cams, photos, height, most=0.15, rounds=2):
    """the arms as thick as in the front and the back photo, slice by slice from the armpit to the wrist (within `most`). The
    smooth solve above cannot follow them: elbows and forearms 2-7 % thin (2.66.150; the person: 「ChatGPT 的手粗度都調對了？」)"""
    k = height / 1.65; at = np.arange(0.24, 0.60, 0.01) * k; level = [(n, c) for n, c in cams.items() if c.get('kind') == 'main' and round(c['phi']) % 180 == 0 and n in photos]
    run = lambda col: (lambda i: np.nan if not len(i) else float(np.flatnonzero(np.diff(np.r_[i, i[-1] + 9]) > 1)[0] + 1))(np.flatnonzero(col))

    def thick(mask, c, s):
        sg = s if round(c['phi']) % 360 == 0 else -s
        col = np.clip(np.round(c['cu'] + sg * c['s'] * at).astype(int), 0, mask.shape[1] - 1)
        return np.array([run(mask[:, j]) for j in col])
    g = np.ones(1)
    for _ in range(rounds):
        own = {}
        for n, c in level:
            u, v = camera_project(X, c); m = np.zeros(photos[n].shape, np.uint8)
            for t in np.round(np.stack([u, v], 1)[tris]).astype(np.int32):
                cv2.fillConvexPoly(m, t, 1)
            own[n] = m > 0
        for s in (1, -1):
            r = [thick(photos[n], c, s) / thick(own[n], c, s) for n, c in level]; ax = arm_axis(X, s, k, height)
            if not r or ax is None:
                continue
            g = np.nanmedian(np.array(r), 0); g = np.where(np.isfinite(g), np.clip(g, 1 - most, 1 + most), 1.0)
            g = np.convolve(np.pad(g, 2, mode='edge'), [.1, .2, .4, .2, .1], 'valid'); x, off = ax
            w = soft(x, 0.24 * k, 0.29 * k) * (1 - soft(x, 0.57 * k, 0.60 * k)) * (1 - soft(np.linalg.norm(off, axis=1), 0.075 * k, 0.11 * k))
            X = X.copy(); X[:, 1:] += off * ((np.interp(x, at, g) - 1) * w)[:, None]
        print('  arm widths: the photos over the model, median %.3f' % np.nanmedian(g))
    return X


def arm_roots(X, height, grow):
    """the upper arm fuller beside the chest, by up to `grow` of its radius, nothing at the elbow (the person, 2026-12-08:
    「可以把上臂靠近胸的地方弄粗一點，可以偏粗但又不會超標」). With the arms down the skin there lies between the chest's
    turn and the arm's and looks pinched. fit_report's arm check stays the limit (the upper arm within 5 % of the photo)"""
    X = X.copy(); k = height / 1.65
    for s in (1, -1):
        ax = arm_axis(X, s, k, height, 0.40)
        if ax is not None:
            x, r = ax; t = x - SHOULDER * height
            X[:, 1:] += r * (grow * soft(t, -0.01 * k, 0.05 * k) * (1 - soft(t, 0.13 * k, 0.23 * k)) * (1 - soft(np.linalg.norm(r, axis=1), 0.075 * k, 0.11 * k)))[:, None]
    return X


def shoulder_tops(X, near, height, rounds=40):
    """the top of each shoulder made even (2.67.1). Turned up into the T-pose the model's skin folds there, a step of 5 mm
    within 2 cm: a notch on the outline, deeper with the arms raised (Gemini avatar_001 Release 1.1). Taubin, whole round
    the joint, nothing at the neck, the elbow, the armpit. near: row-normalised neighbours"""
    k = height / 1.65; x = np.abs(X[:, 0]); y = X[:, 1]; out = X.copy()
    ok = (x > 0.10 * k) & (x < 0.32 * k) & (y > 0.70 * height)
    ring = ok & (x > 0.15 * k) & (x < 0.25 * k)
    if ring.sum() < 20:
        return out
    top = np.percentile(y[ring], 98)
    w = soft(x, 0.11 * k, 0.15 * k) * (1 - soft(x, 0.24 * k, 0.30 * k)) * soft(y, top - 0.075 * k, top - 0.035 * k) * ok
    for i in range(rounds):
        out += (0.5 if i % 2 == 0 else -0.505) * w[:, None] * (near @ out - out)
    return out


def under_cloth(X, tips):
    """the model's bare-skin tips of the chest made round, as under clothes (2.67.2): they stood 3 mm proud through the top
    wherever a light falls on the body (no photo shows them). Each side takes the height, along its own outward direction,
    of a curved sheet through the skin 2 to 4 cm round it. tips: the vertices of each side"""
    out = X.copy()
    for ids in tips:
        c = X[ids].mean(0); d = X - c; r = np.linalg.norm(d, axis=1); ring = (r > 0.020) & (r < 0.040)
        if (ids < 0).any() or ring.sum() < 12:
            continue
        o = np.linalg.svd(d[ring] - d[ring].mean(0))[2][2]; o = o if o[2] > 0 else -o
        u = np.cross([0., 1, 0], o); u /= np.linalg.norm(u); v = np.cross(o, u); a, b, h = d @ u, d @ v, d @ o
        M = np.c_[np.ones(len(a)), a, b, a * a, a * b, b * b]; sheet = M @ np.linalg.lstsq(M[ring], h[ring], rcond=None)[0]
        out += ((1 - soft(r, 0.016, 0.026)) * (h > -0.02) * (sheet - h))[:, None] * o
    return out


TIPS_BARE = np.r_[1778:1794], np.r_[8450:8466]   # MakeHuman's base mesh: every model has these numbers
SHOULDER, ARM_ROOT = 0.094, 0.063         # the shoulder joint (share of the height: arm_length's); how much fuller
X = arm_widths_to(X, tri_, cams_, {n: sdfs[n] < 0 for n in sdfs}, HEIGHT)
X = arm_roots(X, HEIGHT, ARM_ROOT)
X = shoulder_tops(X, sp.diags(1 / np.maximum(deg, 1)) @ A, HEIGHT)
X1 = X; X = under_cloth(X, [loc[i] for i in TIPS_BARE]); print('the chest under the clothes: %d vertices moved, at most %.1f mm' % ((X != X1).any(1).sum(), 1000 * np.linalg.norm(X - X1, axis=1).max()))
fold = (vnormals(X) * vnormals(X0)).sum(1) < 0; far = 1000 * np.linalg.norm(X - X0, axis=1)
print('vertices turned over (normal > 90 deg from the model): %d; the model moved %.1f mm on average, p90 %.1f, at most %.1f' % (fold.sum(), far.mean(), np.percentile(far, 90), far.max()))
# --- helpers follow the nearest body vertices
Pn = P.copy(); Pn[idx] = X
other = np.flatnonzero(~body)
tree = cKDTree(P[idx]); dd, nn = tree.query(P[other], k=8)
wgt = 1 / (dd + 1e-4); wgt /= wgt.sum(1, keepdims=True)
Pn[other] = P[other] + (wgt[..., None] * (X - X0)[nn]).sum(1)
# --- back to the Blender frame and to the rest pose (the global scale / shift is kept in the rest shape too)
Pb = gl2bl(Pn)
Minv = np.linalg.inv(d['Mv'])
R = np.einsum('nij,nj->ni', Minv, np.c_[Pb, np.ones(len(Pb))])[:, :3]
np.savez(OUT, rest=R, posed=Pb)
# --- the head and the neck of the model for headfuse and mh_build: cut in the neck
HEAD_CUT = 1.40 / 1.65
skin = trimesh.Trimesh(X, tri_, process=False)
hv = np.asarray(trimesh.sample.sample_surface(skin, 500000, seed=0)[0])
ycut = HEAD_CUT * HEIGHT
# the cut belongs in the neck itself, between the top of the shoulders and the underside of the chin (2.48.0). At a
# fixed share of the height it went through the chin of ChatGPT avatar_001 (chin at 1.40 m, cut at 1.408): the carved
# head then began with the slab of the chin, the template under it has no underside of a jaw, and the two were joined
# by a flat ledge, the broken line under her chin. Her neck proper is 3 cm tall (1.37-1.39), Gemini's 1.39-1.41
def neck_cut(V, fallback):
    h, y0 = HEIGHT, FLOOR; xc = float(np.median(V[V[:, 1] > y0 + 0.88 * h][:, 0]))
    ys = np.arange(y0 + 0.785 * h, y0 + 0.89 * h, 0.004); w = np.full(len(ys), np.nan); fr = np.full(len(ys), np.nan)
    for k, y in enumerate(ys):
        sl = V[(np.abs(V[:, 1] - y) < 0.004) & (np.abs(V[:, 0] - xc) < 0.11)]
        if len(sl) > 20:
            w[k] = np.ptp(sl[:, 0]); fr[k] = sl[:, 2].max()
    if np.isnan(w).any():
        return fallback, None
    wide = np.nonzero(w > 1.5 * np.nanmin(w))[0]; wide = wide[ys[wide] < ys[int(np.nanargmin(w))]]
    if not len(wide):
        return fallback, None
    top = int(wide.max()); base = float(np.median(fr[top + 1:top + 6]))          # the front of the neck just above the shoulders
    chin = [k for k in range(top + 1, len(ys)) if fr[k] > base + 0.03]
    if not chin:
        return fallback, None
    lo, hi = float(ys[top]) + 0.006, float(ys[chin[0]]) - 0.012
    return (float(np.clip((lo + hi) / 2, lo, max(lo, hi))), (float(ys[top]), float(ys[chin[0]])))


ycut, found_ = neck_cut(hv, ycut)
print('neck cut %.3f m%s' % (ycut, '' if found_ is None else ' (shoulders to %.3f, chin from %.3f)' % found_))
keepf = (X[tri_][:, :, 1] > ycut).all(1)
used = np.unique(tri_[keepf]); remap_ = -np.ones(len(X), int); remap_[used] = np.arange(len(used))
# the neck under the cut, as the photos carved it (2.48.0): how far the surface is from the neck's own middle, at 13
# heights from NECK_BAND below the cut up to it and in 72 directions. mh_build draws the template's neck onto it so that
# the two meet in one outline at the cut. Until then the template's neck (thinner, and standing elsewhere) was bridged
# to the carved head straight across: a ledge all the way round, the broken line under the chin of ChatGPT avatar_001
# v109 and the "collar" of Gemini avatar_001 v097 (the user, 2026-12-02: "脖子破碎")
NECK_BAND, NECK_DIRS, NECK_REACH = 0.05, 72, 0.11
ys_ = np.linspace(ycut - NECK_BAND, ycut, 13); neck_r = np.full((len(ys_), NECK_DIRS), np.nan); neck_c = np.zeros((len(ys_), 2))
for k_, y_ in enumerate(ys_):
    sl_ = hv[(np.abs(hv[:, 1] - y_) < 0.004) & (np.abs(hv[:, 0] - np.median(hv[hv[:, 1] > ycut][:, 0])) < NECK_REACH)]
    if len(sl_) < 30:
        continue
    c_ = np.array([(sl_[:, 0].min() + sl_[:, 0].max()) / 2, (sl_[:, 2].min() + sl_[:, 2].max()) / 2]); neck_c[k_] = c_
    a_ = np.arctan2(sl_[:, 2] - c_[1], sl_[:, 0] - c_[0]); r_ = np.hypot(sl_[:, 0] - c_[0], sl_[:, 2] - c_[1])
    b_ = ((a_ + np.pi) / (2 * np.pi) * NECK_DIRS).astype(int) % NECK_DIRS
    for j_ in range(NECK_DIRS):
        m_ = b_ == j_
        if m_.any():
            neck_r[k_, j_] = r_[m_].max()
    ok_ = ~np.isnan(neck_r[k_])
    if ok_.sum() >= NECK_DIRS // 2:                       # the empty directions from their neighbours, round the circle
        idx_ = np.arange(NECK_DIRS); neck_r[k_] = np.interp(idx_, np.r_[idx_[ok_] - NECK_DIRS, idx_[ok_], idx_[ok_] + NECK_DIRS], np.tile(neck_r[k_][ok_], 3))
np.savez(os.path.join(WORK, 'fused_head.npz'), v=gl2bl(X[used]), f=remap_[tri_[keepf]], cut=ycut)
np.savez(os.path.join(WORK, 'model_neck.npz'), neck_y=ys_, neck_r=neck_r, neck_c=neck_c)       # its own file: headfuse writes fused_head.npz again
print('mh_fit: the model\'s head: %d vertices above %.3f m' % (len(used), ycut))
