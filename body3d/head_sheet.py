"""the outline sheet of a rebuilt head: the eight head close-ups with the photo's outline (green) and the result's (red), the lips
and the eyes where the angle shows them, and how far apart the two outlines are (how to read it: docs/Model-Tuning.md).
usage: python body3d/head_sheet.py WORK PHOTOS OUT.jpg"""
import glob, json, os, sys
_HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(_HERE, 'steps'), _HERE]
import numpy as np
from face_marks import EYES

ANGLES = (0, 45, 90, 270, 315, 135, 180, 225); GREEN, RED = (0, 160, 0), (0, 0, 225); K = 2


def apart(photo, result):
    """(mean, worst): how far the result's outline lies from the photo's, in the points' own unit"""
    from scipy.spatial import cKDTree
    d = cKDTree(photo).query(result)[0]
    return float(d.mean()), float(d.max())


def drawn_face(glb, cams, photos, work):
    """{angle: the 468 landmarks, px} found on the finished model itself, drawn with the photo's camera as gate 4 draws it. The
    red eyes used to be the front photo's own landmarks laid on the model: from the front the same line as the green
    (the person, 2026-12-09: 「正面模型沒有眼睛框」)"""
    import cv2, facemesh, feature_compare, part_compare
    V, F, _, skin = part_compare.load_glb(glb, textured=True); out = {}
    for n in feature_compare.FACE_VIEWS:
        im = cv2.imread(os.path.join(photos, n + '.jpg')); m = cv2.imread(os.path.join(work, f'mask_{n}.png'), 0)
        if im is None or m is None: continue
        L = facemesh.find(part_compare.paint(V, F, skin, cams[n], im.shape[0], m.shape[0])[0])
        if L is not None: out[int(n[5:8])] = L[:, :2] * m.shape[::-1]
    return out


def sheet(work, photos, out):
    """draw the sheet; {angle: (mean mm, worst mm)}"""
    import cv2, camera, trimesh
    from scipy.spatial import cKDTree
    from headfuse import LIPS, INNER_LIPS
    at = lambda n: os.path.join(work, n)
    cams = json.load(open(at('cams33.json'))); H = np.load(at('fused_head.npz')); v = H['v']; V = np.c_[v[:, 0], v[:, 2], -v[:, 1]]; F = H['f']; cut = float(H['cut'])
    lm = np.load(at('face_lm33.npy')); c0 = cams['head_000deg']; px = np.c_[(lm[:, 0] - c0['cu']) / c0['s'], (c0['cv'] - lm[:, 1]) / c0['s']]
    P = trimesh.sample.sample_surface(trimesh.Trimesh(V, F, process=False), 600000, seed=1)[0]; P = P[P[:, 2] > 0]; tree = cKDTree(P[:, :2])
    L = np.array([np.r_[p, P[tree.query_ball_point(p, .0015) or [tree.query(p)[1]], 2].max()] for p in px])     # her face's points on the result
    glb = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(work)), '*_rigged.glb')))
    if not glb:
        raise SystemExit(f'{work} 旁邊沒有成品（*_rigged.glb）')
    red = drawn_face(glb[0], cams, photos, work); tiles, said = [], {}
    for a in ANGLES:
        n = f'head_{a:03d}deg'; c = cams[n]; m = cv2.imread(at(f'mask_{n}.png'), 0); im = cv2.imread(os.path.join(photos, n + '.jpg'))
        if im is None:
            raise SystemExit(f'{photos} 沒有 {n}.jpg')
        im = (cv2.resize(im, m.shape[::-1]) * .5 + 127).astype(np.uint8); im = cv2.resize(im, None, fx=K, fy=K, interpolation=cv2.INTER_CUBIC); m = cv2.resize(m, None, fx=K, fy=K)
        to = lambda X: (np.stack(camera.project(X, c), 1) * K).round().astype(np.int32)
        q = to(V); g = np.zeros(m.shape, np.uint8)
        for t in q[F]: cv2.fillConvexPoly(g, t, 255)
        g = cv2.morphologyEx(g, cv2.MORPH_CLOSE, np.ones((3, 3))); r = int((c['cv'] - (cut + .004) * c['s']) * K)     # down to the neck's cut
        line = []
        for x in (m > 127, g > 0):
            x = x.astype(np.uint8); x[r:] = 0; line.append(max(cv2.findContours(x, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=len)[:, 0])
        said[a] = tuple(d / K / c['s'] * 1000 for d in apart(*(x[x[:, 1] < r - 6] for x in line)))
        for x, colour in zip(line, (GREEN, RED)):
            for p, p2 in zip(x[:-1], x[1:]):
                if max(p[1], p2[1]) < r - 4: cv2.line(im, tuple(map(int, p)), tuple(map(int, p2)), colour, 6 if colour == GREEN else 3)
        if a in (0, 45, 315, 90, 270):
            side = a in (90, 270); toward = np.sign(camera.axes(c['phi'], c['th'])[2][0]); f = at('face_lm33.npy' if a == 0 else f'face_lm33_{a:03d}.npy')
            for ring in (LIPS, INNER_LIPS, *EYES):
                p = L[ring]; eye = ring in EYES
                if side:
                    if eye and np.sign(p[:, 0].mean() - px[168, 0]) != toward: continue               # the eye on the far side
                    p = p[toward * (p[:, 0] - px[1, 0]) > -.001]
                if side:
                    cv2.polylines(im, [to(p)], eye, RED, 3); continue
                for q, colour, wide in ((np.load(f)[:, :2] if os.path.exists(f) else None, GREEN, 5), (red.get(a), RED, 2)):      # red last and thinner: both are seen
                    if q is not None: cv2.polylines(im, [(q[ring] * K).round().astype(np.int32)], True, colour, wide, cv2.LINE_AA)
        x0, x1 = line[0][:, 0].min() - 40, line[0][:, 0].max() + 40; top = min(x[:, 1].min() for x in line) - 60; z = 700 / (r + 30 - top)
        o = cv2.warpAffine(im, np.float32([[z, 0, 350 - (x0 + x1) // 2 * z], [0, z, -top * z]]), (700, 700), borderValue=(255, 255, 255), flags=cv2.INTER_AREA)
        cv2.putText(o, f'{a:03d}   mean {said[a][0]:.1f} mm   worst {said[a][1]:.1f} mm', (12, 34), 0, .85, (0, 0, 0), 2, cv2.LINE_AA); tiles.append(o)
    cv2.imwrite(out, np.vstack([np.hstack(tiles[i:i + 2]) for i in range(0, len(tiles), 2)]), [cv2.IMWRITE_JPEG_QUALITY, 92])
    return said


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    for a, (mean, worst) in sheet(*sys.argv[1:4]).items():
        print(f'head_{a:03d}deg  mean {mean:.1f} mm  worst {worst:.1f} mm')
