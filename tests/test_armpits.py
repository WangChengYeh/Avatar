import os, sys
import numpy as np
B = os.path.join(os.path.dirname(__file__), '..', 'body3d'); sys.path[:0] = [B, os.path.join(B, 'steps')]
import armpit_skin, skin_smooth


def test_the_chest_wall_stays_and_the_skin_under_the_arm_goes_with_it():
    names = ['Spine2', 'LeftArm', 'LeftForeArm', 'LeftHand']; at = {'LeftArm': np.array([.155, 1.28, 0]), 'LeftForeArm': np.array([.36, 1.28, 0])}
    G = np.array([[.16, 1.15, 0], [.25, 1.235, 0], [.16, 1.35, 0], [.25, 1.235, .2]]); D = np.tile([.5, .5, 0, 0], (4, 1))
    skin_smooth.armpits(D, G, names, at)
    assert np.allclose(D.sum(1), 1) and D[0, 1] < .05 and D[1, 1] > .9
    assert np.allclose(D[2:], [.5, .5, 0, 0])             # over the shoulder, and off the arm: as they were


def test_a_ring_of_shade_goes_and_the_top_stays():
    r = np.random.default_rng(1); n = 200000; x = r.uniform(.08, .4, n); t = r.uniform(-np.pi, np.pi, n)
    X = np.c_[x, 1.28 + .04 * np.sin(t), .04 * np.cos(t)]; c = np.tile([140., 165., 200.], (n, 1)).astype(np.float32)
    ring = np.abs(np.hypot(x - .19, X[:, 1] - 1.265) - .015) < .003; ring &= X[:, 2] > 0; c[ring] -= 35
    cloth = x < .11; c[cloth] = [110, 95, 150]
    X = np.r_[X, [[0, 0, 0], [0, 1.65, 0]]]; c = np.r_[c, [[110, 95, 150]] * 2].astype(np.float32); top = np.r_[cloth, True, True]; was = c.copy()
    armpit_skin.even(c, X, top=top, log=lambda *_: None)
    assert np.abs(c[:n][ring] - [140, 165, 200]).mean() < 15 and np.abs(c[:n][cloth] - was[:n][cloth]).max() < 1
