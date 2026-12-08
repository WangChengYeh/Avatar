"""Where the camera of each head close-up really stood (the person, 2026-12-09: 「要去算照片真正轉的角度，帶來模型比較」). An image AI asked for
45 deg draws it from about 45 deg; comparing the model at exactly 45 deg then counts the difference in
place as a difference in shape. face_sheet.py moves its camera to the place found here; the model and the photo stay as they are.

The finished model cannot say it: its skin at 45 deg was laid on from the photo at 45 deg, so the two always agree. Here the
model wears the frontal close-up alone, is drawn at the angle, and the places found on the photo say how it must turn.


The way (the person, 2026-12-09: 「照片出來，要check角度，差太多的不行，合理的，要記錄，模型就要用這個位置的來比較」):
  1 a close-up is drawn   guides.py measures it on the model it was drawn on (check)
  2 over MOST deg off     it is drawn again
  3 within MOST deg       the place is written down (photo_angle.json, by the photo's own digest), once
  4 every comparison      from the place written down (face_sheet, head_sheet, compare, acceptance); only where in the
                          picture the head lies is found again, so a model that is off cannot hide behind another angle
usage: python body3d/photo_angle.py RUN_OUTPUT PHOTOS [RECORD.json]    what a set without a record shows; RECORD: write it there"""
import glob, hashlib, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, 'steps'), HERE]
import cv2
import numpy as np

VIEWS = ('head_045deg', 'head_315deg', 'head_090deg', 'head_270deg')
MOST = 10.0                                             # deg: drawn farther off than this, a close-up is drawn again (the measure itself is off by up to 3 while there is only the model)
SPREAD, FEW, ROUNDS, STEP = 1.5, 40, 3, 12              # deg the answer may vary between resamples; points it needs; ...; px between points
FILE = 'photo_angle.json'


def surface(V, F, N, c, h, w):
    """(depth, triangle) the camera sees at each pixel"""
    import camera
    f = camera.axes(c['phi'], c['th'])[2]; T = np.stack(camera.project(V, c), 1)[F]; D = (V @ f)[F]; zb, tri = np.full((h, w), -9.), np.full((h, w), -1)
    for t in np.flatnonzero((N @ f > 0) & (T.max(1) > 0).all(1) & (T[..., 0].min(1) < w) & (T[..., 1].min(1) < h)):
        a, b, e = T[t]; x0, y0 = np.floor(T[t].min(0)).astype(int).clip(0); x1, y1 = np.minimum(np.ceil(T[t].max(0)).astype(int), [w - 1, h - 1])
        det = (b[0] - a[0]) * (e[1] - a[1]) - (e[0] - a[0]) * (b[1] - a[1])
        if x1 < x0 or y1 < y0 or abs(det) < 1e-9: continue
        yy, xx = np.mgrid[y0:y1 + 1, x0:x1 + 1]; u = ((xx - a[0]) * (e[1] - a[1]) - (e[0] - a[0]) * (yy - a[1])) / det; v = ((b[0] - a[0]) * (yy - a[1]) - (xx - a[0]) * (b[1] - a[1])) / det
        z = D[t, 0] * (1 - u - v) + D[t, 1] * u + D[t, 2] * v; part = np.s_[y0:y1 + 1, x0:x1 + 1]; ok = (u >= -.01) & (v >= -.01) & (u + v <= 1.01) & (z > zb[part])
        zb[part][ok] = z[ok]; tri[part][ok] = t
    return zb, tri


def wearing(V, F, N, ref, photo, c, h, w):
    """(the model seen by c with one photo, of camera ref, on it; where that photo sees it; the place in space at each pixel)"""
    import camera
    from scipy.ndimage import map_coordinates
    zb, tri = surface(V, F, N, c, h, w); z0, _ = surface(V, F, N, ref, *photo.shape[:2]); ys, xs = np.nonzero(tri >= 0); r, u, f = camera.axes(c['phi'], c['th'])
    P = ((xs - c['cu']) / c['s'])[:, None] * r + ((c['cv'] - ys) / c['s'])[:, None] * u + zb[ys, xs][:, None] * f
    col, row = camera.project(P, ref); at = lambda a, o: map_coordinates(a, [row, col], order=o, mode='nearest'); f0 = camera.axes(ref['phi'], ref['th'])[2]
    im, S, X = np.full((h, w, 3), 255, np.uint8), np.zeros((h, w), np.uint8), np.zeros((h, w, 3))
    im[ys, xs] = np.stack([at(photo[..., k].astype(float), 1) for k in range(3)], 1); S[ys, xs] = (N[tri[ys, xs]] @ f0 > .3) & (P @ f0 > at(z0, 0) - .004); X[ys, xs] = P
    return im, S, X


def silhouette(meshes, c, h, w):
    """px inside (+) or outside (-) the outline of the meshes, at every pixel"""
    import camera
    g = np.zeros((h, w), np.uint8)
    for V, F in meshes:
        for t in np.round(np.stack(camera.project(V, c), 1)[F] * 16).astype(np.int32): cv2.fillConvexPoly(g, t, 255, shift=4)
    return cv2.distanceTransform(g, cv2.DIST_L2, 5) - cv2.distanceTransform(255 - g, cv2.DIST_L2, 5)


def pose(V, F, N, ref, front, c, photo, mask, low, high, meshes, turn=None):
    """dict(cam, turn, spread, points, before, after, outline) of one photo, or None. The camera goes round and
    is moved, never raised or tipped: the ring is level, and how high it stands cannot be told (on the model the side close-ups came out
    10 deg up, on the finished head 2). The face and the outline of the whole head count the same: by the face alone the camera at 45 deg came out 6.7 deg up
    and tipped 2.6 deg, and the hair 30 mm off the photo's. meshes: what the outline is of; low, high: the heights (m) of the chin and the
    brow. turn: the deg round written down: only where the head lies in the picture is found"""
    import camera, face_sheet
    h, w = photo.shape[:2]; c = dict(c); s = c['s']; phi = c['phi']; first = None; free = [0, 1, 2] if turn is None else [1, 2]
    P = max(cv2.findContours((mask > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=len)[:, 0].astype(np.float32)
    P = P[(P[:, 1] < camera.project(np.array([[0, low, 0]]), c)[1][0]) & (P[:, 1] > 3) & (P[:, 0] > 3) & (P[:, 0] < w - 4)][::6]
    if len(P) < 40: return None
    mid = np.array([[0, (low + high) / 2, 0]])

    def moved(c, t):
        k = dict(c, phi=float(c['phi'] + t[0])); (u0,), (u1,) = camera.project(mid, c)[0], camera.project(mid, k)[0]
        return dict(k, cu=float(k['cu'] + u0 - u1 + t[1] * s / 1000), cv=float(k['cv'] + t[2] * s / 1000))
    if turn is not None: c = moved(c, (turn, 0, 0))
    hair = lambda k: np.clip(cv2.remap(silhouette(meshes, k, h, w), P[:, :1], P[:, 1:], cv2.INTER_LINEAR)[:, 0] / s * 1000, -15, 15)
    for round_ in range(ROUNDS if turn is None else 2):
        im, S, X = wearing(V, F, N, ref, front, c, h, w)
        if S.sum() < 1000: return None
        ok = (cv2.erode(S, np.ones((9, 9))) > 0) & (X[..., 1] > low) & (X[..., 1] < high + .035) & (X[..., 2] > np.percentile(X[S > 0][:, 2], 20)); A, Q = [], []
        for y in range(0, h, STEP):
            for x in range(0, w, STEP):
                if ok[y, x]:
                    q, sure = face_sheet.found(im, photo, np.array([x, y], float), s, 11 if round_ else 18)
                    if sure: A.append(X[y, x]); Q.append(q)
        if len(A) < FEW: return None
        A, Q = np.array(A), np.array(Q); at = lambda k: (np.stack(camera.project(A, k), 1) - Q) / s * 1000; size = lambda e: float(np.median(np.hypot(*e.T)))
        first = (size(at(c)), float(np.abs(hair(c)).mean())) if first is None else first
        for _ in range(4):                              # Gauss-Newton; what is far off counts little
            def res(t): k = moved(c, t); return np.r_[at(k).ravel(), hair(k)]
            step = np.eye(3)[free]; r = res(np.zeros(3)); J = np.stack([(res(e) - res(-e)) / 2 for e in step], 1)
            n = 2 * len(A); k = 1 / np.sqrt(1 + r ** 2 / 4); k[:n] *= 1 / np.sqrt(n); k[n:] *= 1 / np.sqrt(len(P)); x = -.8 * np.linalg.lstsq(J * k[:, None], r * k, rcond=None)[0]
            c = moved(c, np.bincount(free, x, 3))
    rng = np.random.default_rng(0); many = []
    for _ in range(30 if turn is None else 0):
        i = np.r_[rng.integers(0, n, n), n + rng.integers(0, len(P), len(P))]; many.append(np.linalg.lstsq((J * k[:, None])[i], (r * k)[i], rcond=None)[0][0])
    return dict(cam=c, turn=c['phi'] - phi, spread=float(np.std(many)) if many else 0., points=len(A), before=first[0], after=size(at(c)), outline=[first[1], float(np.abs(hair(c)).mean())])


def framed(P, a):
    """(vertices m, faces, normals, camera, chin m, brow m, [what its outline is of]) of the model as the close-up of angle `a` is drawn on it (guides.model_head: the same
    camera, the same enlargement, the same fit onto the full-body photo's head), or None"""
    import check_turnaround as ct, guides, shape_guide as sg
    M = guides.head_warp(P, a); pic = guides.model_head(P, a) if M is not None else None
    if pic is None: return None
    d = np.load(sg.TEMPLATE); F0 = sg.template_faces(d); p = d['posed'].astype(float); V0 = np.c_[p[:, 0], p[:, 2], -p[:, 1]]; face = sg.face_points(V0)
    if face is None: return None
    V, F = sg.finer(*sg.finer(V0, F0)); body = np.unique(F); move = np.array([(V[body, 0].min() + V[body, 0].max()) / 2, V[body, 1].min(), 0]); scale = np.ptp(V[body, 1])
    V = (V - move) / scale; trunk = V[body][np.abs(V[body, 0]) < .06][:, 2]; back = (trunk.min() + trunk.max()) / 2; V[:, 2] -= back      # as model_picture stands it
    k = ct.SPEC_HEIGHT; H = P.image(guides.FULL[a]).shape[0]; c = sg.spec_camera(a, 0., sg.picture_frame(H, guides.FRONT_HEIGHT[0]), 'head')
    for A in (M, fit_of(P, a, M)):
        if A is not None: c.update(s=c['s'] * A[0, 0], cu=A[0, 0] * c['cu'] + A[0, 2], cv=A[1, 1] * c['cv'] + A[1, 2])
    c['s'] /= k; V = V * k; y = lambda i: float((face[0][i, 1] - move[1]) / scale * k); low, high = y(152) - .005, y(105)
    F = F[V[F].mean(1)[:, 1] > low - .08]; N = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
    if (N * (V[F].mean(1) - V[F].mean((0, 1)))).sum(1).mean() < 0: F, N = F[:, ::-1], -N
    worn = [((np.asarray(hv) - move) / scale * k - [0, 0, back * k], hf) for kind, hv, hf in sg.worn_meshes(V0) if kind == 'hair']
    return V, F, N, c, low, high, [(V, F)] + worn


def fit_of(P, a, M):
    """the fit of the model's head onto the full-body photo's (guides.model_head does it last)"""
    import check_turnaround as ct, guides, shape_guide as sg
    H, W = P.image(guides.FULL[a]).shape[:2]; k = int(round(ct.HEAD_ZOOM)); big = sg.model_picture(H * k, guides.FRONT_HEIGHT[0], *guides.model_camera(guides.FULL[a]))
    M2 = M.copy(); M2[:, :2] /= k; return guides.fit_head_affine(cv2.warpAffine(big, M2, (W, H), flags=cv2.INTER_AREA, borderValue=(255, 255, 255)), guides.head_reference(P, a)[1])


def drawn(P, a):
    """the pose of a close-up as it is drawn (no run yet): the model the photos are drawn on, wearing head_000deg; None when it cannot be had"""
    n = f'head_{a:03d}deg'; f, g = framed(P, 0), framed(P, a); front, im = P.image('head_000deg'), P.image(n)
    return None if f is None or g is None or front is None or im is None else pose(*f[:3], f[3], front, g[3], im, P.mask(n), *g[4:])


def digest(path):
    return hashlib.sha1(open(path, 'rb').read()).hexdigest()[:12]


def believed(p):
    return p is not None and p['spread'] <= SPREAD


def records(photos):
    """where a record may be, the one to write to first: beside the photos, or (an executor's version folder vNNN) beside the
    versions; then what the repository keeps of each avatar"""
    d = os.path.dirname(os.path.abspath(photos)); v = os.path.basename(d); d = os.path.dirname(d) if v[:1] == 'v' and v[1:].isdigit() else d
    return [os.path.join(d, FILE)] + sorted(glob.glob(os.path.join(HERE, '..', 'avatars', '*', '*', FILE)))


def load(f):
    try:
        with open(f, encoding='utf-8') as h: got = json.load(h)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def recorded(photos, name):
    """what is written down of a photo: {'turn': deg or None, ...}; None when it has not been measured. The frontal close-up
    it was measured against is part of it: drawn again, it counts no more"""
    at = lambda n: os.path.join(photos, n + '.jpg')
    if not all(os.path.isfile(at(n)) for n in (name, 'head_000deg')): return None
    key, front = digest(at(name)), digest(at('head_000deg'))
    for f in records(photos):
        r = load(f).get(key)
        if r and r.get('front') == front: return r
    return None


def write_down(photos, name, p, f=None):
    """the pose of a photo (pose) in the record; what cannot be measured is written down as that, turn None"""
    f = f or records(photos)[0]; at = lambda n: os.path.join(photos, n + '.jpg'); r = dict(photo=name, front=digest(at('head_000deg')), turn=None)
    if believed(p): r.update(turn=round(float(p['turn']), 1), points=p['points'], spread=round(p['spread'], 1), face_mm=[round(p['before'], 1), round(p['after'], 1)], outline_mm=[round(x, 1) for x in p['outline']])
    got = load(f); got[digest(at(name))] = r; tmp = f + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as h: json.dump(got, h, indent=1)
    os.replace(tmp, f); return r


def check(P, a):
    """the angle of a close-up just drawn: what is written down of it, measured now when nothing is; None without the photos for it"""
    n = f'head_{a:03d}deg'
    if n not in VIEWS or not P.has(n) or not P.has('head_000deg'): return None
    return recorded(P.folder, n) or write_down(P.folder, n, drawn(P, a))


def said(a, turn):
    return f'檔名 {a}°，實際約 {a + turn:.0f}°（差 {turn:+.1f}°，最多 {MOST:g}°）'


def poses(run, photos, V, F, views=VIEWS, anew=False):
    """{close-up: its pose in a run}: the place written down, or, where nothing is, the one measured on the finished model"""
    work = os.path.join(run, 'work'); cams = json.load(open(os.path.join(work, 'cams33.json'))); c0 = cams['head_000deg']; lm = np.load(os.path.join(work, 'face_lm33.npy'))
    y = lambda i: float((c0['cv'] - lm[i, 1]) / c0['s']); low, high = y(152) - .005, y(105); F = F[V[F].mean(1)[:, 1] > low - .08]
    N = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12; out = {}

    def picture(n):
        m = cv2.imread(os.path.join(work, f'mask_{n}.png'), 0); im = cv2.imread(os.path.join(photos, n + '.jpg'))
        return (None, None) if m is None or im is None else (cv2.resize(im, m.shape[::-1], interpolation=cv2.INTER_AREA), m > 127)
    front = picture('head_000deg')[0]
    for n in views:
        im, mask = picture(n) if n in cams else (None, None); r = None if anew else recorded(photos, n)
        if im is None or front is None or (r and r['turn'] is None): continue
        p = pose(V, F, N, c0, front, cams[n], im, mask, low, high, [(V, F)], r and r['turn'])
        if p is not None and (r or believed(p)) and abs(p['turn']) <= MOST: out[n] = p
    return out


if __name__ == '__main__':
    if len(sys.argv) not in (3, 4): raise SystemExit(__doc__)
    import part_compare
    glb = sorted(glob.glob(os.path.join(sys.argv[1], '*_rigged.glb')))
    if not glb: raise SystemExit(f'{sys.argv[1]} 沒有成品（*_rigged.glb）')
    V, F = part_compare.load_glb(glb[0])[:2]; got = poses(sys.argv[1], sys.argv[2], V, F, anew=len(sys.argv) == 4)
    for n in VIEWS:
        p = got.get(n); print(f'{n}: ' + ('量不準，照檔名的角度' if p is None else f'{said(int(n[5:8]), p["turn"])}；臉 {p["points"]} 點對不上 {p["before"]:.1f} → {p["after"]:.1f} mm，頭的輪廓 {p["outline"][0]:.1f} → {p["outline"][1]:.1f} mm，±{p["spread"]:.1f}°'))
        if len(sys.argv) == 4: write_down(sys.argv[2], n, p, sys.argv[3])
