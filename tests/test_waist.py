"""the top of the trousers is one line round the waist (2.67.1)"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'body3d', 'steps'))
import hems

SKIN, CLOTH = np.array([150., 180., 220.]), np.array([70., 66., 66.])


def body(step):
    rng = np.random.default_rng(1); a = rng.uniform(-np.pi, np.pi, 120000); y = rng.uniform(0.85, 1.12, 120000)
    P = np.c_[0.14 * np.cos(a), y, 0.10 * np.sin(a)]
    edge = 1.0 + np.where(a > 0.6, step, 0.0)
    return P, np.where((y > edge)[:, None], SKIN, CLOTH), np.where(y > 1.0, 0, 2)


def test_a_step_in_the_waist_becomes_one_line():
    P, C, part = body(0.006)
    assert hems.waist(P, C, part, log=lambda *_: None) > 100
    up = np.abs(C - SKIN).sum(1) < np.abs(C - CLOTH).sum(1); ang = np.arctan2(P[:, 2] / 0.10, P[:, 0] / 0.14)
    at = [P[(np.abs(ang - b) < 0.05) & up, 1].min() for b in np.arange(-3, 3.1, 0.1)]
    assert np.abs(np.diff(at)).max() < 0.003                       # it was 6 mm, at two places


def test_what_is_not_a_step_is_left_alone():
    P, C, part = body(0.15); was = C.copy()
    assert hems.waist(P, C, part, log=lambda *_: None) == 0 and (C == was).all()      # not the waist's edge
    P, C, part = body(0.0); C[:] = CLOTH
    assert hems.waist(P, C, part, log=lambda *_: None) == 0                          # one colour
