"""MakeHuman template, step 2: fit the T-posed template to the photos: inflate it to the hull body33s.ply, fit it
to the hull (Laplacian-regularised non-rigid ICP; hands and feet rigid, placed on the hull's), then refine it on
the 24 full-body silhouettes; carry the displacement to the helper vertices (they define the joints) and back to the
rest pose (inverse linear blend skinning). Also exports the hull's head (hull_head.npz) for mh_build.
    python mh_fit.py WORK_DIR        (reads mh_prep.npz, body33s.ply, cams33.json, mask_*.png; writes mh_fit.npz,
                                      hull_head.npz)
Pipeline frame: X her left, Y up, Z toward the front camera. Blender: (x, y, z)_bl -> (x, z, -y)."""
import os, sys
import numpy as np, trimesh, scipy.sparse as sp
from scipy.sparse.linalg import factorized
from scipy.spatial import cKDTree
D = WORK = sys.argv[1]
PREP, HULL, OUT, RELIEF = (os.path.join(D, f) for f in ('mh_prep.npz', 'body33s.ply', 'mh_fit.npz', 'face_relief.npz'))
d = np.load(PREP, allow_pickle=True)
bl2gl = lambda a: np.c_[a[:, 0], a[:, 2], -a[:, 1]]
gl2bl = lambda a: np.c_[a[:, 0], -a[:, 2], a[:, 1]]
P0 = bl2gl(d['posed']); body = d['body']; region = d['region']
faces = [f[:n] for f, n in zip(d['faces'], d['nfv'])]
hull = trimesh.load(HULL)
H = hull.vertices
# --- global: uniform scale to the hull height, feet on the floor, centre on the hull's rotation axis
B = P0[body]
k = (H[:, 1].max() - H[:, 1].min()) / (B[:, 1].max() - B[:, 1].min())
P = (P0 - [0, B[:, 1].min(), 0]) * k + [0, H[:, 1].min(), 0]
# torso band (waist to chest, arms excluded): bounding-box centres in x / z (feet would pull a centroid forward)
def band_centre(V):
    t = V[(V[:, 1] > 0.55 * V[:, 1].max()) & (V[:, 1] < 0.72 * V[:, 1].max()) & (np.abs(V[:, 0]) < 0.2)]
    return (t[:, [0, 2]].min(0) + t[:, [0, 2]].max(0)) / 2
P[:, [0, 2]] += band_centre(H) - band_centre(P[body])
print('scale', round(k, 4))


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



def photo_tips(work, hull):
    """{1: how far out the left hand's tip is, -1: the right's}, m, from the outlines of the front and the back photo; the
    hull's where there are none. The hull's own hands end at the knuckles (fingers are thinner than what round33 opens):
    5 cm short a side on both avatars, and every photo showed it (2.66.150)"""
    out = {s: [float((s * hull[:, 0]).max())] for s in (1, -1)}; f = os.path.join(work, 'cams33.json')
    if os.path.exists(f):
        import json, cv2
        got = {1: [], -1: []}
        for n, c in json.load(open(f)).items():
            m = cv2.imread(os.path.join(work, f'mask_{n}.png'), 0) if c.get('kind') == 'main' and round(c['phi']) % 180 == 0 else None
            if m is not None and (m > 0).any():
                u = np.flatnonzero((m > 0).any(0)); side = 1 if round(c['phi']) % 360 == 0 else -1
                for s, col in ((side, u[-1] + 0.5), (-side, u[0] - 0.5)):
                    got[s].append(abs(col - c['cu']) / c['s'])
        out = {s: got[s] or out[s] for s in out}
    return {s: float(np.mean(v)) for s, v in out.items()}


TIPS = photo_tips(WORK, np.asarray(H))
print('fingertips (photos): left %.3f right %.3f m; the hull ends at %.3f %.3f' % (TIPS[1], TIPS[-1], H[:, 0].max(), -H[:, 0].min()))
P = arm_length(P, body & (region == 1), TIPS, float(H[:, 1].max() - H[:, 1].min()))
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
# pass through each other: on the polished photos 5000 faces (19 %) intersected the mesh itself, 2000 of them on the
# head, and the two layers z-fight as dark / light specks in the app. The hull is carved from silhouettes and has
# no nose, lips or eye sockets, so the face only takes its position and size from the cheeks and temples
# (least-squares translation and uniform scale within ±5 %); hands and feet follow their arm / leg. Each part is blended into the fitted field over BLEND metres.
top = X0[:, 1].max()
hb = X0[(X0[:, 1] > top - 0.24)]
face = (X0[:, 1] > top - 0.25) & (X0[:, 1] < top - 0.06) & (X0[:, 2] > (hb[:, 2].min() + hb[:, 2].max()) / 2) \
    & (np.abs(X0[:, 0]) < 0.08)
PARTS = {'face': face, 'hand_l': (reg == 1) & (X0[:, 0] > 0), 'hand_r': (reg == 1) & (X0[:, 0] < 0),
         'foot_l': (reg == 2) & (X0[:, 0] > 0), 'foot_r': (reg == 2) & (X0[:, 0] < 0)}
BLEND = 0.04
FLOOR = float(H[:, 1].min())                       # the hull's floor (the photos' feet)
FACE_SCALE = (0.95, 1.05)
# the hull's 3D opening (round33) shaves off the nose and lips, so only the cheeks / temples place the face
FACE_DATA = face & (np.abs(X0[:, 0]) > 0.035)
base_w = np.where(reg > 0, 0.0, np.where(face, 0.0, 1.0))
part_w = {}
for k, m in PARTS.items():
    t = np.clip(1 - cKDTree(X0[m]).query(X0)[0] / BLEND, 0, 1)
    part_w[k] = t * t * (3 - 2 * t)
print('rigid parts (vertices):', {k: int(m.sum()) for k, m in PARTS.items()})


def rigid_parts(D, cp, w_data):
    """replace the fitted field on every part by one translation (face: translation + uniform scale to the hull)"""
    out = D.copy()
    for k, m in PARTS.items():
        if k == 'face':
            ww = w_data[m]
            if ww.sum() > 1:
                c = X0[m].mean(0); A = X0[m] - c; B = cp[m] - c
                t = (ww[:, None] * (B - A)).sum(0) / ww.sum()
                sc = float(np.clip((ww * (A * (B - t)).sum(1)).sum() / (ww * (A * A).sum(1)).sum(), *FACE_SCALE))
                Dp = (sc - 1) * (X0 - c) + t
            else:
                Dp = np.broadcast_to(D[m].mean(0), D.shape)
        else:
            Dp = np.broadcast_to(D[m].mean(0), D.shape).copy()
            if k.startswith('hand'):
                # the fingertips reach where the photos' do (TIPS): the arm field alone
                # left the template hand a few cm short or long (luna-v1: wrist missing, fingertips extra)
                sx = np.sign(X0[m, 0].mean())
                tip_t = (sx * (X0[m, 0] + Dp[m, 0])).max()
                tip_h = TIPS[int(sx)]
                Dp[:, 0] += sx * (tip_h - tip_t)
                # then turn the hand as one piece about its centre to lie in the hull's hand (palm direction,
                # finger spread plane): weighted Kabsch to the hull's closest points
                A_ = X0[m] + Dp[m]
                cpa, dd, ins, _ = closest(A_)
                ww = np.where(ins, 0.3, 1.0) * (dd < 0.04)
                if ww.sum() > 10:
                    ca = (ww[:, None] * A_).sum(0) / ww.sum(); cb = (ww[:, None] * cpa).sum(0) / ww.sum()
                    Hm = ((A_ - ca) * ww[:, None]).T @ (cpa - cb)
                    U_, _, Vt = np.linalg.svd(Hm)
                    R_ = Vt.T @ U_.T
                    if np.linalg.det(R_) < 0:
                        Vt[-1] *= -1; R_ = Vt.T @ U_.T
                    ang = np.degrees(np.arccos(np.clip((np.trace(R_) - 1) / 2, -1, 1)))
                    if ang < 35:
                        Dp = Dp + ((X0 + Dp - ca) @ R_.T + cb - (X0 + Dp))
                        Dp[:, 0] += sx * (tip_h - (sx * (X0[m, 0] + Dp[m, 0])).max())      # (the hull's hand is short)
            if k.startswith('foot'):
                # the feet stand on the floor: the leg field alone let a thin hull pull them 5 cm under it (R17;
                # pre-bake check 'mesh on the floor')
                Dp[:, 1] += FLOOR - (X0[m, 1] + Dp[m, 1]).min()
                # and on the photos' footprint: the leg field carried the template foot a few cm forward of it
                # (luna-v1: heel missing, toes extra in every side view). Centre the sole on the hull's sole.
                sole_t = X0[m] + Dp[m]; sole_t = sole_t[sole_t[:, 1] < FLOOR + 0.03]
                sx = np.sign(X0[m, 0].mean())
                sole_h = H[(H[:, 1] < FLOOR + 0.03) & (np.sign(H[:, 0]) == sx)]
                if len(sole_t) > 10 and len(sole_h) > 10:
                    ct = (sole_t[:, [0, 2]].min(0) + sole_t[:, [0, 2]].max(0)) / 2
                    chh = (sole_h[:, [0, 2]].min(0) + sole_h[:, [0, 2]].max(0)) / 2
                    Dp[:, [0, 2]] += chh - ct
        b = part_w[k][:, None]
        out = (1 - b) * out + b * Dp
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
# closest points: dense surface samples + KD-tree (no rtree here); inside = behind the sample's outward normal
S, fid = trimesh.sample.sample_surface_even(hull, 600000, seed=0)
SN = hull.face_normals[fid]; stree = cKDTree(S)


def closest(Q):
    dist, j = stree.query(Q)
    return S[j], dist, ((Q - S[j]) * SN[j]).sum(1) < 0, j
INSIDE_W = 0.1
# The template body (MakeHuman default build, weight 0.45) is a size thinner than most hulls: 7-10 mm inside it
# everywhere on luna-v1, so with the gentle inside pull every silhouette came out too small (final acceptance
# 14.4 %). Inflate the template first: each vertex moves out along its normal by the smoothed depth at which it
# sits inside the hull (body only; face, hands and feet keep their shape), then the fit below starts at the
# hull's size. Concavities the hull bridges (armpits, between the thighs) are deeper than INFLATE_MAX and only
# take the cap, the smoothing keeps neighbouring vertices together.
INFLATE_MAX = 0.02
if INFLATE_MAX > 0:
    _, dist0, inside0, j0 = closest(X0)
    n0 = vnormals(X0)
    ok0 = inside0 & ((n0 * SN[j0]).sum(1) > 0.5)
    off = np.where(ok0, np.minimum(dist0, INFLATE_MAX), 0.0)
    nbr = sp.diags(1 / np.maximum(deg, 1)) @ A
    for _ in range(20):
        off = 0.5 * off + 0.5 * (nbr @ off)
    off *= base_w > 0                                      # not the face, hands or feet
    X0 = X0 + off[:, None] * n0
    X = X0.copy()
    print('inflate: template moved out by median %.1f mm (p90 %.1f) to the hull before the fit'
          % (1000 * np.median(off[off > 0]), 1000 * np.percentile(off[off > 0], 90)))
for it, lam in enumerate((40, 20, 12, 8, 6, 6)):
    cp, dist, inside, j = closest(X)
    # only closest points facing the same way count (standard ICP normal test): a cavity or a fold would match the
    # far wall of the hull and turn inside out
    agree = (vnormals(X) * SN[j]).sum(1) > 0.3
    # the hull is an upper bound of the body (carved from silhouettes): points outside are pulled in firmly,
    # points inside only gently (the hull cannot see concavities)
    # inside: the hull bridges concavities (under the jaw, behind the ears, armpits); pulling both walls of one out
    # to the same hull surface makes them intersect, so inside points are pulled only very gently
    side = np.where(inside, INSIDE_W, 1.0) * agree
    w = base_w * side + 1e-4
    W = sp.diags(w)
    solve = factorized((W + lam * LtL).tocsc())
    rhs = w[:, None] * (cp - X0)
    D = np.stack([solve(rhs[:, c]) for c in range(3)], 1)
    D = rigid_parts(D, cp, side * FACE_DATA)
    X = X0 + D
    print('  iter', it, 'lam', lam, 'mean |d| mm', round(1000 * np.mean(dist), 1), 'outside', int((~inside).sum()),
          'normal-rejected', int((~agree).sum()))
# --- silhouette refinement: the hull is an upper bound (fat between the eight level views) and the template a
# generic body, so the fit above still misses the photos' outline by 1-2 cm here and there (luna-v1: 8.5 % after
# the fit). Fit the outline itself: in every full-body view, a vertex on the model's rim that lands off the photo's
# outline moves along its normal (in the image plane) by that distance; the moves of all views are combined by
# the same smooth solve as above (the level ring counting for more: silfit.py). Face, hands and feet keep their shape; only near-outline misses count (an
# occluded rim lands deep inside the photo silhouette and is ignored).
def with_hands(move, at, free, parts, weight, ring=0.02):
    """the hands go up, down, forward and back with the wrists: the outline moves the forearm and not the hand, and left a
    step of 5 mm where the two meet (ChatGPT avatar_001, 2.66.150). The fingertips keep their reach (no move along the arm)"""
    move = move.copy()
    for k, m in parts.items():
        if k.startswith('hand'):
            near = free & (cKDTree(at[m]).query(at)[0] < ring)
            if near.any():
                t = np.median(move[near], 0); t[0] = 0.0; b = weight[k][:, None]
                move = (1 - b) * move + b * t
    return move


SIL_ITERS = 4
if SIL_ITERS and os.path.exists(os.path.join(WORK, 'cams33.json')):
    import json as _json, cv2
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import silfit
    cams_ = {n: c for n, c in _json.load(open(os.path.join(WORK, 'cams33.json'))).items()
             if c.get('kind') in ('main', 'el30', 'low20')}
    sdfs = {n: silfit.signed(cv2.imread(os.path.join(WORK, f'mask_{n}.png'), 0)) for n in cams_}
    tri_ = np.array([(f[0], f[k], f[k + 1]) for f in ([int(v) for v in f] for f in faces) for k in range(1, len(f) - 1)])
    tri_ = loc[tri_[body[tri_].all(1)]]                         # the body's own surface, in X's numbering
    free = base_w > 0
    for it in range(SIL_ITERS):
        # the level ring has the larger say and every vertex is measured against the model's own outline: silfit.py
        T_, has = silfit.moves(X, vnormals(X), tri_, cams_, sdfs, free)
        Wd = sp.diags(np.where(has, 1.0, 0.0) + 1e-4)
        solve_ = factorized((Wd + 4.0 * LtL).tocsc())
        Dd = np.stack([solve_(Wd @ T_[:, k]) for k in range(3)], 1)
        X = X + with_hands(Dd * free[:, None], X0, free, PARTS, part_w)
        print('  silhouette refinement %d: %d rim vertices, mean move %.1f mm' % (it, has.sum(), 1000 * np.abs(T_[has]).sum(1).mean()))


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


SHOULDER, ARM_ROOT = 0.094, 0.063         # the shoulder joint (share of the height: arm_length's); how much fuller
if SIL_ITERS and os.path.exists(os.path.join(WORK, 'cams33.json')):
    from camera import project as camera_project
    X = arm_widths_to(X, tri_, cams_, {n: sdfs[n] < 0 for n in sdfs}, float(H[:, 1].max() - H[:, 1].min()))
X = arm_roots(X, float(H[:, 1].max() - H[:, 1].min()), ARM_ROOT)
cp, dist, _, _ = closest(X)
fold = (vnormals(X) * vnormals(X0)).sum(1) < 0
print('vertices turned over (normal > 90° from the template):', int(fold.sum()))
print('final mean / p90 distance to hull mm', round(1000 * dist.mean(), 1), round(1000 * np.percentile(dist, 90), 1))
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
# --- the head comes from the hull (mh_build): the template face is a generic face, and fitting it to the person
# (depth relief, mouth cavity, hair bun) left seams, holes and patchwork on the perfect photos, while the hull's head
# (with face33's relief) bakes cleanly on both. Export the hull above HEAD_CUT of the height, Blender frame.
HEAD_CUT = 1.40 / 1.65
hv, hf = np.asarray(hull.vertices), np.asarray(hull.faces)
ycut = float(H[:, 1].min() + HEAD_CUT * (H[:, 1].max() - H[:, 1].min()))
# the cut belongs in the neck itself, between the top of the shoulders and the underside of the chin (2.48.0). At a
# fixed share of the height it went through the chin of ChatGPT avatar_001 (chin at 1.40 m, cut at 1.408): the carved
# head then began with the slab of the chin, the template under it has no underside of a jaw, and the two were joined
# by a flat ledge, the broken line under her chin. Her neck proper is 3 cm tall (1.37-1.39), Gemini's 1.39-1.41
def neck_cut(V, fallback):
    h = float(np.ptp(V[:, 1])); y0 = V[:, 1].min(); xc = float(np.median(V[V[:, 1] > y0 + 0.88 * h][:, 0]))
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
keepf = (hv[hf][:, :, 1] > ycut).all(1)
used = np.unique(hf[keepf]); remap_ = -np.ones(len(hv), int); remap_[used] = np.arange(len(used))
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
np.savez(os.path.join(WORK, 'hull_head.npz'), v=gl2bl(hv[used]), f=remap_[hf[keepf]], cut=ycut)
np.savez(os.path.join(WORK, 'hull_neck.npz'), neck_y=ys_, neck_r=neck_r, neck_c=neck_c)       # its own file: headfuse writes hull_head.npz again
print('hull head: %d vertices above %.3f m for mh_build' % (len(used), ycut))
print('mh_fit: mean distance to the hull %.1f mm' % (1000 * dist.mean()))
