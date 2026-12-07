import os, sys
import numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'body3d')
sys.path[:0] = [ROOT, os.path.join(ROOT, 'steps')]
import camera, facering


def test_the_ring_moves_onto_the_face_whatever_its_depth():
    rng = np.random.default_rng(0); P = rng.normal(0, .04, (12, 3)) + [0, 1.5, .08]
    for phi in (0., 45., 315.):
        r, u, _ = camera.axes(phi, 0.)
        see = lambda c: np.c_[c['cu'] + c['s'] * (P @ r), c['cv'] - c['s'] * (P @ u)]
        cb = dict(s=547., cu=512., cv=963.); true = dict(s=2190., cu=512., cv=3850.); off = dict(true, cu=518., cv=3871.)
        assert np.allclose(facering.shift(see(true), see(cb), off, cb), (-6, -21))


def test_views_that_do_not_agree_move_nothing():
    assert np.allclose(facering.pooled([(-8, -20), (-6, -21), (10, -22)], 1024), (-6, -21))
    assert facering.pooled([(0, -20), (0, 5), (0, 1)], 1024) is None
    assert facering.pooled([(0, -20)], 1024) is None and facering.pooled([(0, -90), (0, -91)], 1024) is None
