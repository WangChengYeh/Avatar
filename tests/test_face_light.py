import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'body3d'))
import face_light


def face(dim):
    """a half ball of skin 8 cm wide at head height, her right side (x < 0) darker by `dim`; a floor and a crown"""
    r = np.random.default_rng(1); n = 60000
    t, p = r.uniform(-1.4, 1.4, n), r.uniform(-1.2, 1.2, n)
    X = np.c_[0.08 * np.sin(t) * np.cos(p), 1.55 + 0.10 * np.sin(p), 0.08 * np.cos(t) * np.cos(p)]
    c = np.array([140., 165., 200.]) * (1 - dim * np.clip(-X[:, :1] / 0.04, 0, 1))
    return np.r_[c, [[200.] * 3] * 2].astype(np.float32), np.r_[X, [[0, 0, 0], [0, 1.65, 0]]].astype(np.float32)


def sides(c, X):
    m = (X[:, 1] > 1.49) & (X[:, 1] < 1.58) & (np.abs(X[:, 0]) > 0.05)
    return np.median(c[m & (X[:, 0] < 0)].mean(1)) / np.median(c[m & (X[:, 0] > 0)].mean(1))


def test_the_dark_side_comes_up_to_the_light_one():
    c, X = face(0.15); was = np.median(c[(X[:, 0] > 0.05)].mean(1)); assert sides(c, X) < 0.87
    face_light.even(c, X, 1.45, log=lambda *_: None)
    assert 0.94 < sides(c, X) < 1.03 and np.median(c[(X[:, 0] > 0.05)].mean(1)) > 0.93 * was


def test_an_even_face_keeps_its_colours():
    c, X = face(0.0); was = c.copy()
    face_light.even(c, X, 1.45, log=lambda *_: None)
    assert np.abs(c - was).max() < 1.5
