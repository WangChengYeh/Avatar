"""corners_back: only front to back, and only at the outer corners"""
import os, sys
import numpy as np
sys.path[:0] = [os.path.join(os.path.dirname(__file__), '..', 'body3d'), os.path.join(os.path.dirname(__file__), '..', 'body3d', 'steps')]
import head_outline as H


def test_corners_back():
    px = np.zeros((468, 2)); px[[1, 4, 168]] = [[0, 1.50], [0, 1.50], [0, 1.53]]
    for s, o, n, m in ((-1, 33, 133, 61), (1, 263, 362, 291)):
        px[o] = [s * 0.045, 1.53]; px[n] = [s * 0.017, 1.53]; px[m] = [s * 0.026, 1.46]
    V = np.array([[0.048, 1.53, 0.06], [-0.048, 1.53, 0.06], [0.017, 1.53, 0.06], [0, 1.50, 0.09], [0.027, 1.46, 0.06], [0.048, 1.53, -0.06]])
    D = H.corners_back(V, px, 0.0) - V
    assert (D[:, :2] == 0).all()
    assert D[0, 2] < -0.5 * H.EYE_BACK and np.isclose(D[0, 2], D[1, 2])
    assert D[4, 2] < -0.2 * H.MOUTH_BACK
    assert np.abs(D[[2, 3, 5], 2]).max() < 0.0005


def test_face_held():
    V = np.array([[0, 1.50, 0.09], [0, 1.50, -0.09], [0, 1.70, 0.05]])
    assert np.allclose(H.face(V, 0.0, 1.42, 1.60), [1, 0, 0])


def test_the_diagonals_from_behind_are_placed_on_the_heads_outline():
    import trimesh, cv2, camera
    M = trimesh.creation.icosphere(4, 0.1); V = np.asarray(M.vertices) * [1, 1.2, 1.1] + [0, 1.5, 0]; F = np.asarray(M.faces); cams, masks = {}, {}
    for n, phi in (('head_045deg', 45.0), ('head_225deg', 225.0)):
        c = dict(phi=phi, th=0.0, s=2000.0, cu=512.0, cv=3512.0, kind='head'); m = np.zeros((1024, 1024), np.uint8)
        for t in np.round(np.stack(camera.project(V, dict(c, cu=520.0)), 1)).astype(int)[F]: cv2.fillConvexPoly(m, t.astype(np.int32), 1)      # drawn 4 mm to the right
        cams[n], masks[n] = c, m
    got = H.placed(V, F, cams, masks, 1.0, 1.5)
    assert set(got) == {'head_225deg'} and abs(got['head_225deg'][1] - 4) < 0.6 and abs(got['head_225deg'][0]) < 0.6
    assert abs(cams['head_225deg']['cu'] - 520) < 1.5 and cams['head_225deg']['ring']['cu'] == 512 and cams['head_045deg']['cu'] == 512
