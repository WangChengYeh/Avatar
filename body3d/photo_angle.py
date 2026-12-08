"""Where the camera of each head close-up really stood (the person, 2026-12-09: 「要去算照片真正轉的角度，帶來模型比較」). An image AI asked for
45 deg draws it from about 45 deg, a little higher or lower; comparing the model at exactly 45 deg then counts the difference in
place as a difference in shape. face_sheet.py moves its camera to the place found here; the model and the photo stay as they are.

The finished model cannot say it: its skin at 45 deg was laid on from the photo at 45 deg, so the two always agree. Here the
model wears the frontal close-up alone, is drawn at the angle, and the places found on the photo say how it must turn.
Checked on the model drawn at 38, 45 and 50 deg as if it were the photo: found within 0.1 deg.
usage: python body3d/photo_angle.py RUN_OUTPUT PHOTOS"""
import glob, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, 'steps'), HERE]
import cv2
import numpy as np

VIEWS = ('head_045deg', 'head_315deg', 'head_090deg', 'head_270deg'); MOST = 8.0      # deg: a pose farther off than this is not believed
SPREAD, GAIN, FEW, ROUNDS, STEP = 1.5, 0.3, 60, 3, 12     # deg the answer may vary between resamples; mm it must bring; points it needs; ...; px between points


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


def pose(V, F, N, ref, front, c, photo, low, high):
    """dict(cam, roll, pivot, spread, points, before, after) of one photo, or None. low, high: the heights (m) of the chin and the brow"""
    import camera, face_sheet
    from scipy.optimize import least_squares
    h, w = photo.shape[:2]; c = dict(c); first = None
    for _ in range(ROUNDS):
        im, S, X = wearing(V, F, N, ref, front, c, h, w)
        if S.sum() < 1000: return None
        ok = (cv2.erode(S, np.ones((9, 9))) > 0) & (X[..., 1] > low) & (X[..., 1] < high + .035) & (X[..., 2] > np.percentile(X[S > 0][:, 2], 20)); A, Q = [], []
        for y in range(0, h, STEP):
            for x in range(0, w, STEP):
                if ok[y, x]:
                    q, sure = face_sheet.found(im, photo, np.array([x, y], float), c['s'])
                    if sure: A.append(X[y, x]); Q.append(q)
        if len(A) < FEW: return None
        A, Q = np.array(A), np.array(Q); mid, pivot = A.mean(0)[None], Q.mean(0); o = Q - pivot

        def cam(t):
            k = dict(c, phi=c['phi'] + t[0], th=c['th'] + t[1]); (u0, v0), (u1, v1) = camera.project(mid, c), camera.project(mid, k)
            return dict(k, cu=float(k['cu'] + u0[0] - u1[0] + t[2]), cv=float(k['cv'] + v0[0] - v1[0] + t[3]))

        def off(t):
            a = np.radians(t[4]); return (np.stack(camera.project(A, cam(t)), 1) - Q + a * np.c_[-o[:, 1], o[:, 0]]) / c['s'] * 1000
        fit = lambda i: least_squares(lambda t: off(t)[i].ravel(), np.zeros(5), loss='soft_l1').x
        t = fit(slice(None)); rng = np.random.default_rng(0); many = [fit(rng.integers(0, len(A), len(A))) for _ in range(12)]; size = lambda e: float(np.median(np.hypot(*e.T)))
        first = size(off(np.zeros(5))) if first is None else first; after = size(off(t)); c = cam(t)
    return dict(cam=c, roll=float(t[4]), pivot=[float(v) for v in pivot], spread=float(np.std(many, 0)[0]), points=len(A), before=first, after=after)


def poses(run, photos, V, F, views=VIEWS):
    """{close-up: its pose}: those that are believed"""
    work = os.path.join(run, 'work'); cams = json.load(open(os.path.join(work, 'cams33.json'))); c0 = cams['head_000deg']; lm = np.load(os.path.join(work, 'face_lm33.npy'))
    y = lambda i: float((c0['cv'] - lm[i, 1]) / c0['s']); low, high = y(152) - .005, y(105); F = F[V[F].mean(1)[:, 1] > low - .08]
    N = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12; out = {}

    def picture(n):
        m = cv2.imread(os.path.join(work, f'mask_{n}.png'), 0); im = cv2.imread(os.path.join(photos, n + '.jpg'))
        return None if m is None or im is None else cv2.resize(im, m.shape[::-1], interpolation=cv2.INTER_AREA)
    front = picture('head_000deg')
    for n in views:
        im = picture(n) if n in cams else None; p = None if im is None or front is None else pose(V, F, N, c0, front, cams[n], im, low, high)
        if p is None: continue
        turn = (p['cam']['phi'] - cams[n]['phi'], p['cam']['th'] - cams[n]['th'], p['roll'])
        if max(map(abs, turn)) <= MOST and p['spread'] <= SPREAD and p['before'] - p['after'] >= GAIN: out[n] = dict(p, turn=turn)
    return out


def tipped(im, p, white=True):
    """the model as its camera saw it (or its mask), with the camera's own tip to one side. The photo is left as it is: it is the camera
    that moves (the person, 2026-12-09: 「是相機轉」「是相機移動」)"""
    M = cv2.getRotationMatrix2D(tuple(p['pivot']), -p['roll'], 1.0)
    return cv2.warpAffine(im, M, im.shape[1::-1], flags=cv2.INTER_LINEAR if im.ndim == 3 else cv2.INTER_NEAREST, borderValue=(255, 255, 255) if white else 0)


if __name__ == '__main__':
    if len(sys.argv) != 3: raise SystemExit(__doc__)
    import part_compare
    glb = sorted(glob.glob(os.path.join(sys.argv[1], '*_rigged.glb')))
    if not glb: raise SystemExit(f'{sys.argv[1]} 沒有成品（*_rigged.glb）')
    V, F = part_compare.load_glb(glb[0])[:2]; got = poses(sys.argv[1], sys.argv[2], V, F)
    for n in VIEWS:
        p = got.get(n); print(f'{n}: ' + ('照檔名的角度' if p is None else f'相機在 {p["cam"]["phi"]:.1f}°（差 {p["turn"][0]:+.1f}°）、高低 {p["turn"][1]:+.1f}°、歪 {p["turn"][2]:+.1f}°；{p["points"]} 點，對不上 {p["before"]:.1f} → {p["after"]:.1f} mm，±{p["spread"]:.1f}°'))
