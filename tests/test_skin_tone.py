"""skin_tone (2.66.107): the bake brings the skin below the chin to the lock's target, and leaves the face, the pink
top and the hair alone."""
import os, sys
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'body3d'))
import skin_tone  # noqa: E402

DARK_SKIN = (95, 120, 160)      # BGR, L* about 53
PINK_TOP = (140, 120, 190)
HAIR = (30, 45, 75)
TARGET = dict(L=70.3, a=8.5, b=15.2)


def texels(colour, y, n=4000):
    X = np.zeros((n, 3), np.float32); X[:, 1] = y
    return np.tile(np.array(colour, np.float32), (n, 1)), X


def test_skin_below_the_chin_reaches_the_target():
    c, X = texels(DARK_SKIN, 1.0)
    L0 = skin_tone.lab_of(c)[0, 0]
    assert L0 < 60
    r = skin_tone.match(c, X, 1.38, TARGET, log=lambda *_: None)
    lab = skin_tone.lab_of(c)
    assert r is not None
    assert abs(np.median(lab[:, 0]) - TARGET['L']) < 1.5
    assert abs(np.median(lab[:, 1]) - TARGET['a']) < 1.5 and abs(np.median(lab[:, 2]) - TARGET['b']) < 1.5


def test_face_top_and_hair_left_alone():
    skin, Xs = texels(DARK_SKIN, 1.0)
    face, Xf = texels(DARK_SKIN, 1.50, 500)
    top, Xt = texels(PINK_TOP, 1.1, 500)
    hair, Xh = texels(HAIR, 1.2, 500)
    c = np.concatenate([skin, face, top, hair]); X = np.concatenate([Xs, Xf, Xt, Xh])
    before = c.copy()
    skin_tone.match(c, X, 1.38, TARGET, log=lambda *_: None)
    n = len(skin)
    assert np.abs(c[n:] - before[n:]).max() < 1.0          # face above the ramp, the top, the hair: unchanged
    assert np.abs(c[:n] - before[:n]).max() > 10


def test_measure_leaves_out_the_top_of_the_picture():
    img = np.full((200, 100, 3), 255, np.uint8)
    img[:60] = (60, 90, 200)           # a light face up top, left out
    img[100:] = DARK_SKIN
    m = skin_tone.measure(img, below=0.33)
    assert m and abs(m['L'] - skin_tone.lab_of(np.array([DARK_SKIN], np.float32))[0, 0]) < 1.0
