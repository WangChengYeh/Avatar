import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'body3d'))
import neck_skin


def test_dashes_go_and_the_face_and_the_hair_stay():
    r = np.random.default_rng(1); n = 150000
    t, y = r.uniform(-np.pi, np.pi, n), r.uniform(1.30, 1.60, n)
    R = np.where(y > 1.45, 0.09, 0.06)                                 # a head over a neck, the chin at 1.45
    X = np.c_[R * np.sin(t), y, R * np.cos(t)]; N = np.c_[np.sin(t), 0 * t, np.cos(t)]
    c = np.tile([140., 165., 200.], (n, 1))
    dash = (np.abs(y - 1.435) < 0.001) & (np.abs(t) < 1.5); c[dash] += 30
    hair = (np.abs(t) > 2.5); c[hair] = [30, 35, 45]
    face = (y > 1.46) & (np.abs(t) < 1.2); c[face & (np.abs(y - 1.465) < 0.001)] -= 40
    X = np.r_[X, [[0, 0, 0], [0, 1.65, 0]]]; N = np.r_[N, [[0, -1, 0], [0, 1, 0]]]; c = np.r_[c, [[200.] * 3] * 2].astype(np.float32); was = c.copy()
    neck_skin.even(c, X, N, 1.45, log=lambda *_: None)
    d = np.flatnonzero(dash & (np.abs(t) < 1.2)); assert np.abs(c[d] - [140, 165, 200]).mean() < 9
    assert np.abs(c[:n][hair] - was[:n][hair]).max() < 1 and np.abs(c[:n][face] - was[:n][face]).max() < 1
