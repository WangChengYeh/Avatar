import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'body3d'))
import hair_specks, skin_tone


def test_a_white_speck_in_the_hair_goes_and_a_brown_sheen_and_skin_stay():
    g = np.stack(np.meshgrid(np.arange(0, 0.2, 0.002), np.arange(1.5, 1.7, 0.002)), -1).reshape(-1, 2)
    X = np.c_[g, np.zeros(len(g))]
    lab = np.tile([18.0, 6, 9], (len(X), 1)); skin = X[:, 0] > 0.14; lab[skin] = [68, 10, 15]
    speck = np.hypot(X[:, 0] - 0.05, X[:, 1] - 1.60) < 0.005; lab[speck] = [60, 1, 4]
    sheen = np.hypot(X[:, 0] - 0.05, X[:, 1] - 1.65) < 0.005; lab[sheen] = [32, 8, 14]
    eye = np.hypot(X[:, 0] - 0.18, X[:, 1] - 1.60) < 0.005; lab[eye] = [80, 0, 2]
    ear = np.hypot(X[:, 0] - 0.05, X[:, 1] - 1.55) < 0.005; lab[ear] = [58, 7, 15]
    f = skin_tone.bgr_of(lab).astype(np.float32); was = f.copy()
    hair_specks.even(f, X, 1.4, log=lambda *a: None)
    after = skin_tone.lab_of(f)
    assert after[speck, 0].max() < 22
    for same in (sheen, eye, skin, ear):
        assert np.abs(f[same] - was[same]).max() < 1.5
