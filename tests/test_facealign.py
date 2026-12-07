import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'body3d', 'steps'))
import facealign

P = np.random.default_rng(0).uniform(300, 700, (18, 2))


def test_a_picture_whose_features_are_all_off_the_same_way_is_moved():
    d = facealign.move(P, P + [30, 1] + np.random.default_rng(1).normal(0, 2, P.shape))
    assert d is not None and abs(d[0] - 30) < 2 and abs(d[1] - 1) < 2


def test_small_or_scattered_errors_are_left():
    assert facealign.move(P, P + [5, 2]) is None
    assert facealign.move(P, P + [80, 0]) is None
    assert facealign.move(P, P + [30, 0] + np.random.default_rng(1).normal(0, 20, P.shape)) is None
    assert facealign.move(P[:5], P[:5] + [30, 0]) is None
