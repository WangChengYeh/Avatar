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
    assert D[0, 2] < -0.004 and np.isclose(D[0, 2], D[1, 2])
    assert D[4, 2] < -0.002
    assert np.abs(D[[2, 3, 5], 2]).max() < 0.0005


def test_face_held():
    V = np.array([[0, 1.50, 0.09], [0, 1.50, -0.09], [0, 1.70, 0.05]])
    assert np.allclose(H.face(V, 0.0, 1.42, 1.60), [1, 0, 0])
