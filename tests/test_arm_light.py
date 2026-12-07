import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'body3d'))
import arm_light

SKIN = np.array([140., 165., 200.])


def arm(up):
    """two arms 0.2-0.6 m out, their top brighter by `up`, and a floor point so the height is 1.65 m"""
    r = np.random.default_rng(0); n = 60000
    x = r.uniform(0.19, 0.58, n) * r.choice([-1, 1], n); t = r.uniform(-np.pi, np.pi, n)
    N = np.c_[np.zeros(n), np.sin(t), np.cos(t)]; X = np.c_[x, 1.35 + 0.04 * np.sin(t), 0.04 * np.cos(t)]
    X = np.r_[X, [[0, 0, 0], [0, 1.65, 0]]]; N = np.r_[N, [[0, 0, 1], [0, 0, 1]]]
    c = SKIN * (1 + up * np.clip(N[:, 1:2], 0, 1) ** 2)
    return c.astype(np.float32), X.astype(np.float32), N.astype(np.float32)


def top_over_front(c, X, N):
    m = np.abs(X[:, 0]).__gt__(0.25); L = c.mean(1)
    return np.median(L[m & (N[:, 1] > 0.9)]) / np.median(L[m & (np.abs(N[:, 2]) > 0.9)])


def test_a_bright_top_comes_down_to_the_front_and_back():
    c, X, N = arm(0.18); assert top_over_front(c, X, N) > 1.14
    arm_light.even(c, X, N, log=lambda *_: None)
    assert 1.0 <= top_over_front(c, X, N) < 1.08


def test_an_even_arm_keeps_its_colours():
    c, X, N = arm(0.03); was = c.copy()
    arm_light.even(c, X, N, log=lambda *_: None)
    assert np.abs(c - was).max() < 0.5
