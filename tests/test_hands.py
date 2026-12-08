import ast, json, os, sys
import cv2
import numpy as np
from scipy.spatial import cKDTree
B = os.path.join(os.path.dirname(__file__), '..', 'body3d')
sys.path[:0] = [B, os.path.join(B, 'steps')]


def functions(*names):
    """mh_fit.py is a script that runs on import: only these functions of it"""
    src = open(os.path.join(B, 'steps', 'mh_fit.py'), encoding='utf-8').read()
    keep = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name in names]
    ns = {'np': np, 'os': os, 'cv2': cv2, 'cKDTree': cKDTree}
    exec(compile(ast.Module(keep, []), 'mh_fit', 'exec'), ns)
    return [ns[n] for n in names]


def test_the_fingertips_are_the_photos(tmp_path):
    tips, = functions('photo_tips')
    cams = {'f': dict(kind='main', phi=0, cu=500, s=500), 'b': dict(kind='main', phi=180, cu=500, s=500), 'x': dict(kind='el30', phi=0, cu=500, s=500)}
    m = np.zeros((100, 1000), np.uint8); m[40:60, 180:831] = 255
    t = tips(cams, {'f': m, 'b': m[:, ::-1], 'x': m})
    assert abs(t[1] - .661) < .004 and abs(t[-1] - .641) < .004


def test_the_arms_as_thick_as_the_photos():
    import camera
    soft, axis, widths = functions('soft', 'arm_axis', 'arm_widths_to')
    g = {'np': np, 'cv2': cv2, 'soft': soft, 'arm_axis': axis, 'camera_project': lambda X, c: (c['cu'] + (1 if c['phi'] == 0 else -1) * c['s'] * X[:, 0], 1500 - c['s'] * X[:, 1])}
    widths.__globals__.update(g); axis.__globals__.update(g)
    n, t = 80, 24; a = np.linspace(0, 2 * np.pi, t, endpoint=False); P = []; T = []
    for q, sg in enumerate((1, -1)):
        for i, x in enumerate(np.linspace(.15, .7, n)):
            P += [(sg * x, 1.3 + .030 * np.sin(b), .03 * np.cos(b)) for b in a]
            if i:
                T += [tri for j in range(t) for o in [q * n * t + (i - 1) * t] for tri in ((o + j, o + (j + 1) % t, o + t + j), (o + (j + 1) % t, o + t + (j + 1) % t, o + t + j))]
    X = np.r_[np.array(P), [[0, 0, 0]]]; cams = {k: dict(kind='main', phi=p, cu=800, s=1000) for k, p in (('f', 0), ('b', 180))}
    photo = np.zeros((1600, 1600), bool); photo[1500 - 1333:1500 - 1266, 100:1500] = True        # 66 mm thick: 10 % more
    Y = widths(X, np.array(T), cams, {k: photo for k in cams}, 1.65); mid = np.abs(np.abs(X[:, 0]) - .42) < .05
    assert 1.07 < np.ptp(Y[mid, 1]) / np.ptp(X[mid, 1]) < 1.13
    hand = np.abs(X[:, 0]) > .61
    assert np.allclose(Y[hand], X[hand])
