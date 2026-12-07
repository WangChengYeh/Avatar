import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'body3d'))
import hand_skin


def test_grey_and_white_patches_on_the_hands_take_the_wrists_skin():
    r = np.random.default_rng(0); n = 20000; skin = np.array([140., 165., 200.])
    X = np.c_[r.uniform(0.4, 0.8, n) * r.choice([-1, 1], n), np.full(n, 1.3), r.uniform(-0.03, 0.03, n)]
    N = np.c_[np.zeros(n), r.choice([-1., 1.], n), np.zeros(n)]
    c = np.tile(skin, (n, 1)); hand = np.abs(X[:, 0]) > 0.66
    bad = hand & (r.random(n) < 0.5); c[bad] = np.where(r.random((bad.sum(), 1)) < 0.5, 110., 245.)     # grey, white
    c = c.astype(np.float32); was = c.copy()
    hand_skin.even(c, X, N, 0.66, lambda X_, V: V, log=lambda *_: None)
    assert np.abs(c[hand] - skin).max() < 30                                # 105 off before
    assert np.allclose(c[np.abs(X[:, 0]) < 0.62], was[np.abs(X[:, 0]) < 0.62])     # the arm stays
